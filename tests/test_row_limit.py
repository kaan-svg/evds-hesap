"""EVDS bir yanıtta en fazla 1000 satır döndürür ve aralığın başını keser. İstemci bunu parçalayarak aşmalı."""
import json
import re

import pandas as pd
import pytest

from evds_hesap.client import ROW_LIMIT, EvdsClient, EvdsError, date_chunks, parse_response


class CappedEvds:
    """Gerçek EVDS gibi davranan sahte sunucu: her gün için bir satır, en fazla 1000, sondan."""

    def __init__(self, limit=ROW_LIMIT):
        self.limit, self.calls = limit, []

    def __call__(self, url, headers):
        self.calls.append(url)
        a, b = re.search(r"startDate=([\d-]+)&endDate=([\d-]+)", url).groups()
        days = pd.date_range(pd.to_datetime(a, dayfirst=True), pd.to_datetime(b, dayfirst=True))
        days = days[-self.limit:]
        items = [{"Tarih": d.strftime("%d-%m-%Y"), "TP_X": str(d.toordinal() % 1000)} for d in days]
        return 200, "application/json", json.dumps({"items": items})


def test_long_range_is_complete():
    f = CappedEvds()
    df = EvdsClient(api_key="k", fetch=f).get_series("TP.X", "2024-01-01", "2026-12-23")
    assert df.index.min() == pd.Timestamp("2024-01-01")
    assert df.index.max() == pd.Timestamp("2026-12-23")
    assert len(df) == len(pd.date_range("2024-01-01", "2026-12-23"))
    assert df.index.is_unique and len(f.calls) == 3


def test_short_range_single_request():
    f = CappedEvds()
    EvdsClient(api_key="k", fetch=f).get_series("TP.X", "2024-01-01", "2024-01-10")
    assert len(f.calls) == 1


def test_chunks_cover_range_without_overlap():
    ch = date_chunks("2024-01-01", "2026-12-23")
    assert ch[0][0] == pd.Timestamp("2024-01-01") and ch[-1][1] == pd.Timestamp("2026-12-23")
    for (a1, b1), (a2, b2) in zip(ch, ch[1:]):
        assert a2 == b1 + pd.Timedelta(days=1)
    assert all((b - a).days < 365 for a, b in ch)
    with pytest.raises(ValueError):
        date_chunks("2024-02-01", "2024-01-01")


def test_truncation_is_reported_not_silent(monkeypatch):
    # Parçalar sınırdan büyük olursa (ör. ileride sınır düşerse) sessiz eksik veri değil, hata
    import evds_hesap.client as client
    monkeypatch.setattr(client, "CHUNK_DAYS", 5000)
    with pytest.raises(EvdsError, match="satır sınırı"):
        EvdsClient(api_key="k", fetch=CappedEvds()).get_series("TP.X", "2020-01-01", "2026-12-23")


def test_parse_flags_full_page():
    items = [{"Tarih": f"2020-{m}", "TP_X": "1"} for m in range(1, 13)]
    assert parse_response(json.dumps({"items": items}), "TP.X").attrs["kesilmis_olabilir"] is False
