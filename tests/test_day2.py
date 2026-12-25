import pandas as pd
import pytest

from evds_hesap.client import EvdsClient, read_env_file
from evds_hesap.hesap import bayatlik_notu, dolar_mi_tl_mi, enflasyon_duzelt, _aylik

IDX = pd.Series([100 * 1.1 ** i for i in range(15)], index=pd.date_range("2023-01-01", periods=15, freq="MS"))
# last month 2024-03


def test_stale_series_warns():
    r = enflasyon_duzelt(1000, "2023-01-01", "2023-03-01", IDX, "TP.FG.J0", bugun="2024-12-21")
    assert any("UYARI" in n and "TP.FG.J0" in n and "2024-03" in n for n in r.notlar)


def test_fresh_series_no_warning():
    # Mart verisi Nisan başında yayımlanır; Mayıs'ta hâlâ normal
    assert bayatlik_notu(_aylik(IDX), "2024-05-20") is None
    assert bayatlik_notu(_aylik(IDX), "2024-06-01") is not None


def test_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("EVDS_API_KEY", raising=False)
    f = tmp_path / ".env"
    f.write_text('# yorum\nEVDS_API_KEY="FROMFILE"\nOTHER=1\n', encoding="utf-8")
    assert read_env_file(f)["EVDS_API_KEY"] == "FROMFILE"
    assert EvdsClient(env_file=f).api_key == "FROMFILE"
    monkeypatch.setenv("EVDS_API_KEY", "ENV")
    assert EvdsClient(env_file=f).api_key == "ENV"          # ortam değişkeni önce gelir
    assert read_env_file(tmp_path / "yok.env") == {}


KUR = pd.Series([20.0, 21.0, 30.0, 40.0],
                index=pd.to_datetime(["2023-01-02", "2023-01-03", "2023-03-01", "2023-03-03"]))


def test_dollar_vs_tl_hand_example():
    # 1000 TL, kur 20 -> 50 USD; bitişte kur 40 -> 2000 TL. Fiyatlar %21 arttı.
    r = dolar_mi_tl_mi(1000, "2023-01-02", "2023-03-03", KUR, IDX, bugun="2023-04-10")
    assert r.deger == pytest.approx(2000)
    assert r.kullanilan["enflasyon"] == pytest.approx(0.21)
    assert "+65.3%" in r.aciklama            # 2000/1.21/1000 - 1
    assert "-17.4%" in r.aciklama            # 1/1.21 - 1
    assert r.notlar == []


def test_weekend_uses_previous_rate_with_note():
    r = dolar_mi_tl_mi(1000, "2023-01-04", "2023-03-05", KUR, IDX, bugun="2023-04-10")
    assert r.kullanilan["kur_baslangic"] == ("2023-01-03", 21.0)
    assert r.kullanilan["kur_bitis"] == ("2023-03-03", 40.0)
    assert len(r.notlar) == 2


def test_no_rate_before_start():
    with pytest.raises(ValueError, match="kur yok"):
        dolar_mi_tl_mi(1000, "2022-12-30", "2023-03-03", KUR, IDX)


def test_project_env_found_from_other_folder(tmp_path, monkeypatch):
    import evds_hesap.client as client
    proj = tmp_path / "proje.env"
    proj.write_text("EVDS_API_KEY=PROJ\n", encoding="utf-8")
    monkeypatch.setattr(client, "PROJECT_ENV", proj)
    assert EvdsClient().api_key == "PROJ"            # çalışılan klasörde .env yok
    (tmp_path / ".env").write_text("EVDS_API_KEY=CWD\n", encoding="utf-8")
    assert EvdsClient().api_key == "CWD"             # çalışılan klasördeki önce gelir
