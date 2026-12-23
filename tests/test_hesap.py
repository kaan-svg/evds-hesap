import pandas as pd
import pytest

from evds_hesap.hesap import enflasyon_duzelt, kumulatif_enflasyon, reel_getiri, yillik_degisim

# Yuvarlak, elle hesaplanabilir bir endeks: Ocak 2023 = 100, her ay %10 artış
IDX = pd.Series([100 * 1.1 ** i for i in range(15)],
                index=pd.date_range("2023-01-01", periods=15, freq="MS"))


def test_inflation_adjust_hand_example():
    r = enflasyon_duzelt(1000, "2023-01-15", "2023-03-20", IDX, bugun="2024-04-10")   # mid-month -> month index
    assert r.deger == pytest.approx(1000 * 1.21)
    assert r.kullanilan["2023-01"] == pytest.approx(100)
    assert r.kullanilan["2023-03"] == pytest.approx(121)
    assert r.notlar == []


def test_inflation_adjust_backwards():
    r = enflasyon_duzelt(1210, "2023-03-01", "2023-01-01", IDX)
    assert r.deger == pytest.approx(1000)


def test_target_after_last_month_uses_latest_with_note():
    r = enflasyon_duzelt(1000, "2023-01-01", "2024-12-01", IDX, bugun="2024-04-10")
    assert r.deger == pytest.approx(1000 * 1.1 ** 14)
    assert len(r.notlar) == 1 and "henüz yok" in r.notlar[0] and "2024-03" in r.notlar[0]


def test_start_month_missing_is_an_error():
    with pytest.raises(ValueError, match="2022-12"):
        enflasyon_duzelt(1000, "2022-12-01", "2023-03-01", IDX)
    gap = IDX.drop(pd.Timestamp("2023-05-01"))
    with pytest.raises(ValueError, match="2023-05"):
        enflasyon_duzelt(1000, "2023-05-10", "2023-07-01", gap)


def test_cumulative_inflation():
    assert kumulatif_enflasyon("2023-01-01", "2024-01-01", IDX).deger == pytest.approx(1.1 ** 12 - 1)


def test_real_return():
    # Nominal +50% over two months while prices rose 21%: real = 1.5 / 1.21 - 1
    r = reel_getiri(100, 150, "2023-01-01", "2023-03-01", IDX)
    assert r.deger == pytest.approx(1.5 / 1.21 - 1)
    assert r.kullanilan["nominal_getiri"] == pytest.approx(0.5)
    assert "reel getiri" in r.aciklama
    with pytest.raises(ValueError):
        reel_getiri(0, 150, "2023-01-01", "2023-03-01", IDX)


def test_yearly_change():
    y = yillik_degisim(IDX)
    assert len(y) == 3 and y.iloc[0] == pytest.approx(1.1 ** 12 - 1)
    assert str(y.index[0]) == "2024-01"


def test_bad_index_values():
    with pytest.raises(ValueError, match="boş"):
        enflasyon_duzelt(1, "2023-01-01", "2023-02-01", pd.Series(dtype=float))
    bad = IDX.copy(); bad.iloc[2] = 0
    with pytest.raises(ValueError, match="sıfır"):
        enflasyon_duzelt(1, "2023-01-01", "2023-02-01", bad)


def test_daily_index_input_collapses_to_month():
    daily = pd.Series([100.0, 100.0, 110.0], index=pd.to_datetime(["2023-01-01", "2023-01-31", "2023-02-01"]))
    assert enflasyon_duzelt(100, "2023-01-10", "2023-02-10", daily).deger == pytest.approx(110)
