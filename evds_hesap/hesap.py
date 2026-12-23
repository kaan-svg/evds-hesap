"""EVDS verisiyle yapılan hesaplar. Model değil kod hesaplar; her sonuç hangi veriyi kullandığını söyler.

Kurallar (README'de de yazılı):
- Fiyat endeksi aylıktır. Bir tarihin endeksi, o tarihin ayının endeksidir (15 Mart 2023 -> Mart 2023).
- Endeks, ayın tamamının ortalama fiyat düzeyidir; ay içindeki gün farkı yok sayılır.
- Hedef ayın endeksi henüz yayımlanmadıysa son yayımlanan ay kullanılır ve sonuçta not düşülür.
  Başlangıç ayının endeksi yoksa hata verilir.
- Bayat veri: TÜFE her ayın başında bir önceki ay için yayımlanır. Son veri bugünden iki aydan daha
  eskiyse seri durmuş ya da değişmiş olabilir (ör. 2026'da arşive alınan TP.FG.J0); sonuçta uyarı verilir.
"""
from datetime import date

from dataclasses import dataclass, field

import pandas as pd


@dataclass
class Sonuc:
    deger: float
    aciklama: str
    kullanilan: dict = field(default_factory=dict)
    notlar: list = field(default_factory=list)

    def as_dict(self):
        return {"deger": self.deger, "aciklama": self.aciklama, "kullanilan": self.kullanilan, "notlar": self.notlar}


def _ay(d):
    return pd.Timestamp(d).to_period("M")


def _aylik(endeks):
    """Endeks serisini ay -> değer haline getirir (boşlar atılır)."""
    s = pd.Series(endeks).dropna().astype(float)
    if s.empty:
        raise ValueError("fiyat endeksi boş")
    s.index = pd.DatetimeIndex(s.index).to_period("M")
    s = s[~s.index.duplicated(keep="last")].sort_index()
    if (s <= 0).any():
        raise ValueError("fiyat endeksinde sıfır ya da negatif değer var")
    return s


def bayatlik_notu(aylik, bugun=None, endeks_kodu="fiyat endeksi"):
    """Aylık serinin son verisi beklenenden eskiyse uyarı metni, değilse None."""
    bugun = pd.Timestamp(bugun or date.today()).to_period("M")
    son = aylik.index[-1]
    if (bugun - son).n > 2:
        return (f"UYARI: {endeks_kodu} serisinin son verisi {son}; bugün {bugun}. Seri durmuş ya da "
                f"yeni bir kodla devam ediyor olabilir. Sonuç güncel değil.")
    return None


def _endeks(aylik, ay, rol, notlar):
    if ay in aylik.index:
        return ay, float(aylik[ay])
    son = aylik.index[-1]
    if rol == "hedef" and ay > son:
        notlar.append(f"{ay} endeksi henüz yok; son yayımlanan {son} kullanıldı.")
        return son, float(aylik[son])
    raise ValueError(f"{ay} için fiyat endeksi yok ({rol}); veri {aylik.index[0]}..{son} arası.")


def enflasyon_duzelt(tutar, baslangic, hedef, endeks, endeks_kodu="fiyat endeksi", bugun=None):
    """'baslangic' tarihindeki TL tutarını 'hedef' tarihinin fiyatlarına taşır."""
    aylik = _aylik(endeks)
    notlar = [n for n in [bayatlik_notu(aylik, bugun, endeks_kodu)] if n]
    a1, e1 = _endeks(aylik, _ay(baslangic), "başlangıç", notlar)
    a2, e2 = _endeks(aylik, _ay(hedef), "hedef", notlar)
    deger = tutar * e2 / e1
    return Sonuc(
        deger=deger,
        aciklama=f"{a1} fiyatlarıyla {tutar:,.2f} TL, {a2} fiyatlarıyla {deger:,.2f} TL eder "
                 f"(fiyatlar {e2 / e1 - 1:+.1%} değişti).",
        kullanilan={"seri": endeks_kodu, str(a1): e1, str(a2): e2},
        notlar=notlar,
    )


def kumulatif_enflasyon(baslangic, bitis, endeks, endeks_kodu="fiyat endeksi", bugun=None):
    aylik = _aylik(endeks)
    notlar = [n for n in [bayatlik_notu(aylik, bugun, endeks_kodu)] if n]
    a1, e1 = _endeks(aylik, _ay(baslangic), "başlangıç", notlar)
    a2, e2 = _endeks(aylik, _ay(bitis), "hedef", notlar)
    oran = e2 / e1 - 1
    return Sonuc(oran, f"{a1} ile {a2} arasında fiyatlar {oran:+.1%} değişti.",
                 {"seri": endeks_kodu, str(a1): e1, str(a2): e2}, notlar)


def reel_getiri(baslangic_degeri, bitis_degeri, baslangic, bitis, endeks, endeks_kodu="fiyat endeksi", bugun=None):
    """Nominal TL getirisini enflasyondan arındırır: (1 + nominal) / (1 + enflasyon) - 1."""
    if baslangic_degeri <= 0:
        raise ValueError("başlangıç değeri pozitif olmalı")
    nominal = bitis_degeri / baslangic_degeri - 1
    enf = kumulatif_enflasyon(baslangic, bitis, endeks, endeks_kodu, bugun)
    reel = (1 + nominal) / (1 + enf.deger) - 1
    return Sonuc(
        reel,
        f"Nominal getiri {nominal:+.1%}, aynı dönemde fiyatlar {enf.deger:+.1%} değişti; reel getiri {reel:+.1%}.",
        {**enf.kullanilan, "nominal_getiri": nominal, "enflasyon": enf.deger},
        enf.notlar,
    )


def yillik_degisim(endeks):
    """Aylık endeksten yıllık yüzde değişim serisi (her ay, bir önceki yılın aynı ayına göre)."""
    aylik = _aylik(endeks)
    full = aylik.reindex(pd.period_range(aylik.index[0], aylik.index[-1], freq="M"))
    return (full / full.shift(12) - 1).dropna()


def _kur(seri, gun, rol):
    """Günlük kur serisinde o gün ya da ondan önceki son yayımlanan değer (hafta sonu/tatil için)."""
    s = pd.Series(seri).dropna().astype(float).sort_index()
    s = s[s.index <= pd.Timestamp(gun)]
    if s.empty:
        raise ValueError(f"{pd.Timestamp(gun).date()} veya öncesi için kur yok ({rol})")
    return s.index[-1], float(s.iloc[-1])


def dolar_mi_tl_mi(tutar, baslangic, bitis, kur, endeks, kur_kodu="USD kuru", endeks_kodu="fiyat endeksi", bugun=None):
    """'baslangic'ta elde 'tutar' TL var. TL olarak tutmak ile dolara çevirip tutmak, 'bitis'te nominal ve
    reel olarak karşılaştırılır. Faiz yok, komisyon ve alış-satış farkı yok (README'de yazılı)."""
    g1, k1 = _kur(kur, baslangic, "başlangıç")
    g2, k2 = _kur(kur, bitis, "bitiş")
    dolar = tutar / k1
    dolar_tl = dolar * k2
    enf = kumulatif_enflasyon(baslangic, bitis, endeks, endeks_kodu, bugun)
    reel_tl = tutar / (1 + enf.deger)
    reel_dolar = dolar_tl / (1 + enf.deger)
    notlar = list(enf.notlar)
    if g1.date() != pd.Timestamp(baslangic).date():
        notlar.append(f"Başlangıç günü kur yok; {g1.date()} kuru kullanıldı.")
    if g2.date() != pd.Timestamp(bitis).date():
        notlar.append(f"Bitiş günü kur yok; {g2.date()} kuru kullanıldı.")
    return Sonuc(
        deger=dolar_tl,
        aciklama=(f"{tutar:,.0f} TL: TL olarak tutulsaydı bugünün fiyatlarıyla {reel_tl:,.0f} TL değerinde "
                  f"(alım gücü {reel_tl / tutar - 1:+.1%}). Dolara çevrilseydi ({k1:.4f}) {dolar:,.2f} USD, "
                  f"bitişte ({k2:.4f}) {dolar_tl:,.0f} TL; enflasyondan sonra alım gücü {reel_dolar / tutar - 1:+.1%}."),
        kullanilan={"kur": kur_kodu, "kur_baslangic": (str(g1.date()), k1), "kur_bitis": (str(g2.date()), k2),
                    **enf.kullanilan, "enflasyon": enf.deger},
        notlar=notlar,
    )
