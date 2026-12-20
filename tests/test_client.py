import json

import pandas as pd
import pytest

from evds_hesap.client import EvdsClient, EvdsError, build_url, parse_date, parse_response


class FakeFetch:
    def __init__(self, status=200, body="", ctype="application/json"):
        self.status, self.body, self.ctype = status, body, ctype
        self.calls = []

    def __call__(self, url, headers):
        self.calls.append((url, headers))
        return self.status, self.ctype, self.body


DAILY = json.dumps({"totalCount": 3, "items": [
    {"Tarih": "02-01-2023", "TP_DK_USD_A_YTL": "18.6983", "UNIXTIME": {"$numberLong": "1672606800"}},
    {"Tarih": "03-01-2023", "TP_DK_USD_A_YTL": "18.7181", "UNIXTIME": {"$numberLong": "1672693200"}},
    {"Tarih": "04-01-2023", "TP_DK_USD_A_YTL": None, "UNIXTIME": {"$numberLong": "1672779600"}},
]})

MONTHLY_TWO = json.dumps({"totalCount": 2, "items": [
    {"Tarih": "2023-1", "TP_FG_J0": "1203.48", "TP_DK_USD_A_YTL": "18.75"},
    {"Tarih": "2023-2", "TP_FG_J0": "1241.33", "TP_DK_USD_A_YTL": "18.85"},
]})


def test_url_format_and_key_only_in_header():
    f = FakeFetch(body=DAILY)
    EvdsClient(api_key="SECRET", fetch=f).get_series("TP.DK.USD.A.YTL", "2023-01-02", "2023-01-04")
    url, headers = f.calls[0]
    assert url == ("https://evds3.tcmb.gov.tr/igmevdsms-dis/series=TP.DK.USD.A.YTL"
                   "&startDate=02-01-2023&endDate=04-01-2023&type=json")
    assert "SECRET" not in url and headers["key"] == "SECRET"


def test_build_url_options_and_validation():
    u = build_url(["A.B", "C.D"], "2023-01-01", "2023-12-31", frequency=5, aggregation="avg")
    assert "series=A.B-C.D" in u and "frequency=5" in u and "aggregationTypes=avg-avg" in u
    with pytest.raises(ValueError):
        build_url("A.B&key=x", "2023-01-01", "2023-01-02")
    with pytest.raises(ValueError):
        build_url([], "2023-01-01", "2023-01-02")


def test_parse_daily_with_missing_value():
    df = parse_response(DAILY, "TP.DK.USD.A.YTL")
    assert list(df.index) == list(pd.to_datetime(["2023-01-02", "2023-01-03", "2023-01-04"]))
    assert df.iloc[0, 0] == pytest.approx(18.6983)
    assert pd.isna(df.iloc[2, 0])


def test_parse_monthly_multiple_series():
    df = parse_response(MONTHLY_TWO, ["TP.FG.J0", "TP.DK.USD.A.YTL"])
    assert list(df.columns) == ["TP.FG.J0", "TP.DK.USD.A.YTL"]
    assert df.index[1] == pd.Timestamp("2023-02-01")
    assert df.loc["2023-02-01", "TP.FG.J0"] == pytest.approx(1241.33)


@pytest.mark.parametrize("text,expected", [
    ("02-01-2023", "2023-01-02"), ("2023-1", "2023-01-01"), ("2023-12", "2023-12-01"),
    ("2023-Q3", "2023-07-01"), ("2023", "2023-01-01"),
])
def test_parse_date_formats(text, expected):
    assert str(parse_date(text)) == expected


def test_parse_date_falls_back_to_unixtime():
    assert str(parse_date("haftalık?", {"$numberLong": "1672606800"})) == "2023-01-02"
    with pytest.raises(EvdsError, match="tarih"):
        parse_date("garip")


def test_html_response_is_explained():
    f = FakeFetch(body="<!DOCTYPE html><html>EVDS</html>", ctype="text/html")
    with pytest.raises(EvdsError, match="web sayfası"):
        EvdsClient(api_key="k", fetch=f).get_series("A.B", "2023-01-01", "2023-01-02")


@pytest.mark.parametrize("status,msg", [(403, "anahtar"), (404, "adres"), (500, "HTTP 500")])
def test_http_errors(status, msg):
    f = FakeFetch(status=status, body="x")
    with pytest.raises(EvdsError, match=msg) as e:
        EvdsClient(api_key="SECRET", fetch=f).get_series("A.B", "2023-01-01", "2023-01-02")
    assert "SECRET" not in str(e.value)


def test_missing_key(monkeypatch):
    monkeypatch.delenv("EVDS_API_KEY", raising=False)
    f = FakeFetch(body=DAILY)
    with pytest.raises(EvdsError, match="anahtarı yok"):
        EvdsClient(fetch=f).get_series("A.B", "2023-01-01", "2023-01-02")
    assert f.calls == []


def test_key_from_env(monkeypatch):
    monkeypatch.setenv("EVDS_API_KEY", "ENVKEY")
    f = FakeFetch(body=DAILY)
    EvdsClient(fetch=f).get_series("TP.DK.USD.A.YTL", "2023-01-02", "2023-01-04")
    assert f.calls[0][1]["key"] == "ENVKEY"


def test_bad_json():
    with pytest.raises(EvdsError, match="json"):
        parse_response("not json", "A.B")
    with pytest.raises(EvdsError, match="items"):
        parse_response('{"error": "x"}', "A.B")
