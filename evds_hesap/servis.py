"""Araçların mantığı: tarihleri okur, gereken EVDS serilerini çeker, hesap.py ile hesaplar.

MCP'den bağımsızdır; testler sahte bir istemciyle buradan yapılır. Her sonuç kaynak bilgisi taşır
(EVDS kullanım şartları: veriler kaynak gösterilerek kullanılabilir).
"""
import re
import time
from datetime import date

import pandas as pd

from . import hesap
from .client import SOURCE, EvdsClient, EvdsError

TUFE = "TP.TUKFIY2025.GENEL"     # TÜFE 2025=100 (Ocak 2005'ten). Eski TP.FG.J0 Ocak 2026'da durdu.
USD = "TP.DK.USD.A.YTL"          # TCMB ABD doları döviz alış kuru, günlük
BUGUN_KELIMELERI = {"bugün", "bugun", "today", "son", "latest", ""}


class Servis:
    def __init__(self, client=None, tufe_kodu=TUFE, usd_kodu=USD, bugun=None, ttl=3600):
        self.client = client or EvdsClient()
        self.tufe_kodu, self.usd_kodu = tufe_kodu, usd_kodu
        self._bugun = bugun
        self.ttl = ttl
        self._cache = {}

    # ---------- yardımcılar ----------

    def bugun(self):
        return pd.Timestamp(self._bugun or date.today()).normalize()

    def tarih(self, metin, ad="tarih"):
        """'2024-01-15', '2024-01' (ayın 1'i) ya da 'bugün'. Gelecek tarih kabul edilmez."""
        s = str(metin or "").strip().lower()
        if s in BUGUN_KELIMELERI:
            return self.bugun()
        if re.fullmatch(r"\d{4}-\d{1,2}", s):
            s += "-01"
        if not re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}", s):
            raise ValueError(f"{ad} anlaşılamadı: {metin!r}. Biçim: YYYY-AA-GG, YYYY-AA ya da 'bugün'.")
        t = pd.Timestamp(s)
        if t > self.bugun():
            raise ValueError(f"{ad} gelecekte: {t.date()}")
        if t < pd.Timestamp("2005-01-01"):
            raise ValueError(f"{ad} 2005'ten önce; TÜFE (2025=100) serisi Ocak 2005'te başlıyor.")
        return t

    def seri(self, kod, baslangic):
        """Kodun 'baslangic'tan bugüne verisi; aynı oturumda tekrar istenirse önbellekten."""
        bas = pd.Timestamp(baslangic).replace(day=1)
        anahtar = (kod, bas)
        hit = self._cache.get(anahtar)
        if hit and time.monotonic() - hit[0] < self.ttl:
            return hit[1]
        s = self.client.get_series(kod, bas, self.bugun())[kod]
        self._cache[anahtar] = (time.monotonic(), s)
        return s

    def _paket(self, sonuc, seriler):
        d = sonuc.as_dict()
        d["kaynak"] = f"{SOURCE}; seriler: {', '.join(seriler)}"
        return d

    # ---------- araçlar ----------

    def enflasyon_duzelt(self, tutar, baslangic, hedef="bugün"):
        a, b = self.tarih(baslangic, "başlangıç"), self.tarih(hedef, "hedef")
        endeks = self.seri(self.tufe_kodu, min(a, b))
        r = hesap.enflasyon_duzelt(float(tutar), a, b, endeks, self.tufe_kodu, self.bugun())
        return self._paket(r, [self.tufe_kodu])

    def kumulatif_enflasyon(self, baslangic, bitis="bugün"):
        a, b = self.tarih(baslangic, "başlangıç"), self.tarih(bitis, "bitiş")
        if b < a:
            raise ValueError("bitiş başlangıçtan önce")
        r = hesap.kumulatif_enflasyon(a, b, self.seri(self.tufe_kodu, a), self.tufe_kodu, self.bugun())
        return self._paket(r, [self.tufe_kodu])

    def reel_getiri(self, baslangic_degeri, bitis_degeri, baslangic, bitis="bugün"):
        a, b = self.tarih(baslangic, "başlangıç"), self.tarih(bitis, "bitiş")
        if b < a:
            raise ValueError("bitiş başlangıçtan önce")
        r = hesap.reel_getiri(float(baslangic_degeri), float(bitis_degeri), a, b,
                              self.seri(self.tufe_kodu, a), self.tufe_kodu, self.bugun())
        return self._paket(r, [self.tufe_kodu])

    def dolar_mi_tl_mi(self, tutar, baslangic, bitis="bugün"):
        a, b = self.tarih(baslangic, "başlangıç"), self.tarih(bitis, "bitiş")
        if b <= a:
            raise ValueError("bitiş başlangıçtan sonra olmalı")
        kur = self.seri(self.usd_kodu, a - pd.Timedelta(days=10))
        r = hesap.dolar_mi_tl_mi(float(tutar), a, b, kur, self.seri(self.tufe_kodu, a),
                                 self.usd_kodu, self.tufe_kodu, self.bugun())
        return self._paket(r, [self.usd_kodu, self.tufe_kodu])

    def yillik_enflasyon(self, ay="son"):
        hedef = self.tarih(ay, "ay")
        endeks = self.seri(self.tufe_kodu, hedef - pd.DateOffset(months=13))
        y = hesap.yillik_degisim(endeks)
        if y.empty:
            raise ValueError("yıllık değişim için en az 13 aylık veri gerekli")
        p = hedef.to_period("M")
        notlar = [n for n in [hesap.bayatlik_notu(hesap._aylik(endeks), self.bugun(), self.tufe_kodu)] if n]
        if p not in y.index:
            if p > y.index[-1]:
                notlar.append(f"{p} verisi henüz yok; son yayımlanan {y.index[-1]} verildi.")
                p = y.index[-1]
            else:
                raise ValueError(f"{p} için yıllık değişim hesaplanamadı")
        r = hesap.Sonuc(float(y[p]), f"{p} itibarıyla yıllık TÜFE değişimi {y[p]:+.2%}.",
                        {"seri": self.tufe_kodu, "ay": str(p)}, notlar)
        return self._paket(r, [self.tufe_kodu])


def guvenli(fn, *args, **kwargs):
    """Araç hatalarını modele anlaşılır bir sözlük olarak döndürür (anahtar içermez)."""
    try:
        return fn(*args, **kwargs)
    except (EvdsError, ValueError) as e:
        return {"hata": str(e)}
