"""Gerçek EVDS'ye bağlanıp iki seriyi çeker. Anahtar gerekir: export EVDS_API_KEY=...

    python scripts/canli_dene.py [TUFE_KODU]

Amaç: adresin, anahtarın ve yanıt biçiminin bugün de bizim varsaydığımız gibi olduğunu görmek.
Seri kodları EVDS'de değişebilir; TÜFE kodu farklıysa argüman olarak ver.
"""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evds_hesap.client import EvdsClient, EvdsError  # noqa: E402
from evds_hesap.hesap import dolar_mi_tl_mi, enflasyon_duzelt  # noqa: E402

USD = "TP.DK.USD.A.YTL"


def main(argv):
    tufe = argv[0] if argv else "TP.TUKFIY2025.GENEL"
    c = EvdsClient()
    end = date.today()
    try:
        usd = c.get_series(USD, end - timedelta(days=10), end)
        print(f"{USD} (USD alış), son günler:\n{usd.tail(5)}\n")
        cpi = c.get_series(tufe, date(end.year - 2, 1, 1), end)
        print(f"{tufe} (fiyat endeksi), son aylar:\n{cpi.tail(4)}\n")
    except EvdsError as e:
        print(f"HATA: {e}")
        return 2
    s = cpi[tufe].dropna()
    if s.empty:
        print("Endeks boş geldi: seri kodu yanlış ya da değişmiş olabilir.")
        return 1
    r = enflasyon_duzelt(1000, s.index[0], s.index[-1], s, tufe)
    print(r.aciklama)
    for n in r.notlar:
        print("Not:", n)
    # Ocak 2024'te 100.000 TL: TL mi dolar mı?
    usd_long = c.get_series(USD, date(2024, 1, 1), end)[USD]
    k = dolar_mi_tl_mi(100_000, "2024-01-02", end, usd_long, s, USD, tufe)
    print("\n" + k.aciklama)
    for n in k.notlar:
        print("Not:", n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
