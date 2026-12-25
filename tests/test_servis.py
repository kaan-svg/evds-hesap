import asyncio
import json

import pandas as pd
import pytest

from evds_hesap.client import EvdsError
from evds_hesap.servis import TUFE, USD, Servis, guvenli

# TÜFE: Ocak 2023 = 100, her ay %2; Kasım 2026'ya kadar (bugün 2026-12-24)
AYLAR = pd.date_range("2023-01-01", "2026-11-01", freq="MS")
TUFE_SERI = pd.Series([100 * 1.02 ** i for i in range(len(AYLAR))], index=AYLAR)
GUNLER = pd.bdate_range("2022-12-01", "2026-12-24")
USD_SERI = pd.Series([20 + 0.02 * i for i in range(len(GUNLER))], index=GUNLER)


class FakeClient:
    def __init__(self):
        self.calls = []

    def get_series(self, kod, bas, bit):
        self.calls.append((kod, pd.Timestamp(bas), pd.Timestamp(bit)))
        s = {TUFE: TUFE_SERI, USD: USD_SERI}.get(kod)
        if s is None:
            raise EvdsError("bilinmeyen seri")
        s = s[(s.index >= pd.Timestamp(bas)) & (s.index <= pd.Timestamp(bit))]
        return pd.DataFrame({kod: s})


@pytest.fixture
def svc():
    return Servis(client=FakeClient(), bugun="2026-12-24")


def test_dates(svc):
    assert svc.tarih("2024-01") == pd.Timestamp("2024-01-01")
    assert svc.tarih("bugün") == pd.Timestamp("2026-12-24")
    for bad in ("01.02.2024", "2027-01-01", "2004-12-01", "dün"):
        with pytest.raises(ValueError):
            svc.tarih(bad)


def test_inflation_adjust_to_today_uses_latest_month_with_note(svc):
    r = svc.enflasyon_duzelt(1000, "2023-01-15")
    assert r["deger"] == pytest.approx(1000 * 1.02 ** 46)        # Ocak 2023 -> Kasım 2026
    assert any("2026-12" in n and "henüz yok" in n for n in r["notlar"])
    assert "TCMB EVDS" in r["kaynak"] and TUFE in r["kaynak"]


def test_cumulative_and_real_return(svc):
    assert svc.kumulatif_enflasyon("2023-01", "2024-01")["deger"] == pytest.approx(1.02 ** 12 - 1)
    r = svc.reel_getiri(100, 150, "2023-01", "2024-01")
    assert r["deger"] == pytest.approx(1.5 / 1.02 ** 12 - 1)


def test_dollar_vs_tl(svc):
    r = svc.dolar_mi_tl_mi(100_000, "2024-01-02", "2025-01-02")
    i1, i2 = GUNLER.get_loc(pd.Timestamp("2024-01-02")), GUNLER.get_loc(pd.Timestamp("2025-01-02"))
    k1, k2 = USD_SERI.iloc[i1], USD_SERI.iloc[i2]
    assert r["deger"] == pytest.approx(100_000 / k1 * k2)
    assert USD in r["kaynak"]


def test_yearly_inflation(svc):
    r = svc.yillik_enflasyon("2025-06")
    assert r["deger"] == pytest.approx(1.02 ** 12 - 1)
    r = svc.yillik_enflasyon("son")
    assert r["kullanilan"]["ay"] == "2026-11" and r["notlar"]


def test_cache_avoids_repeat_requests(svc):
    svc.kumulatif_enflasyon("2023-01", "2024-01")
    svc.kumulatif_enflasyon("2023-01", "2025-01")
    assert len(svc.client.calls) == 1


def test_errors_become_messages(svc):
    assert "hata" in guvenli(svc.kumulatif_enflasyon, "2025-01", "2024-01")
    assert "hata" in guvenli(svc.enflasyon_duzelt, 100, "garip")
    bad = Servis(client=FakeClient(), tufe_kodu="TP.YOK", bugun="2026-12-24")
    assert guvenli(bad.kumulatif_enflasyon, "2024-01") == {"hata": "bilinmeyen seri"}


def test_mcp_server_tools_end_to_end(svc):
    mcp_mod = pytest.importorskip("mcp")
    from evds_hesap.mcp_server import build_server
    server = build_server(svc)
    names = {t.name for t in asyncio.run(server.list_tools())}
    assert names == {"enflasyon_duzelt", "kumulatif_enflasyon", "reel_getiri", "dolar_mi_tl_mi", "yillik_enflasyon"}
    res = asyncio.run(server.call_tool("kumulatif_enflasyon", {"baslangic": "2023-01", "bitis": "2024-01"}))
    data = json.loads(res.content[0].text)
    assert data["deger"] == pytest.approx(1.02 ** 12 - 1) and "kaynak" in data
    res = asyncio.run(server.call_tool("enflasyon_duzelt", {"tutar": 100, "baslangic": "2030-01"}))
    assert "gelecekte" in json.loads(res.content[0].text)["hata"]
