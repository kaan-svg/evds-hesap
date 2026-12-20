"""EVDS verisiyle yapılan hesaplar. Model değil kod hesaplar; her sonuç hangi veriyi kullandığını söyler.

Kurallar (README'de de yazılı):
- Fiyat endeksi aylıktır. Bir tarihin endeksi, o tarihin ayının endeksidir (15 Mart 2023 -> Mart 2023).
- Endeks, ayın tamamının ortalama fiyat düzeyidir; ay içindeki gün farkı yok sayılır.
- Hedef ayın endeksi henüz yayımlanmadıysa son yayımlanan ay kullanılır ve sonuçta not düşülür.
  Başlangıç ayının endeksi yoksa hata verilir.
"""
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


def _endeks(aylik, ay, rol, notlar):
    if ay in aylik.index:
        return ay, float(aylik[ay])
    son = aylik.index[-1]
    if rol == "hedef" and ay > son:
        notlar.append(f"{ay} endeksi henüz yok; son yayımlanan {son} kullanıldı.")
        return son, float(aylik[son])
    raise ValueError(f"{ay} için fiyat endeksi yok ({rol}); veri {aylik.index[0]}..{son} arası.")


def enflasyon_duzelt(tutar, baslangic, hedef, endeks, endeks_kodu="fiyat endeksi"):
    """'baslangic' tarihindeki TL tutarını 'hedef' tarihinin fiyatlarına taşır."""
    aylik = _aylik(endeks)
    notlar = []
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


def kumulatif_enflasyon(baslangic, bitis, endeks, endeks_kodu="fiyat endeksi"):
    aylik = _aylik(endeks)
    notlar = []
    a1, e1 = _endeks(aylik, _ay(baslangic), "başlangıç", notlar)
    a2, e2 = _endeks(aylik, _ay(bitis), "hedef", notlar)
    oran = e2 / e1 - 1
    return Sonuc(oran, f"{a1} ile {a2} arasında fiyatlar {oran:+.1%} değişti.",
                 {"seri": endeks_kodu, str(a1): e1, str(a2): e2}, notlar)


def reel_getiri(baslangic_degeri, bitis_degeri, baslangic, bitis, endeks, endeks_kodu="fiyat endeksi"):
    """Nominal TL getirisini enflasyondan arındırır: (1 + nominal) / (1 + enflasyon) - 1."""
    if baslangic_degeri <= 0:
        raise ValueError("başlangıç değeri pozitif olmalı")
    nominal = bitis_degeri / baslangic_degeri - 1
    enf = kumulatif_enflasyon(baslangic, bitis, endeks, endeks_kodu)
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
