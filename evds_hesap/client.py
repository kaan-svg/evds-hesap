"""EVDS3 web servis istemcisi.

- Adres: https://evds3.tcmb.gov.tr/igmevdsms-dis/series=KOD1-KOD2&startDate=GG-AA-YYYY&endDate=...&type=json
  (parametreler '?' olmadan, doğrudan adrese eklenir)
- API anahtarı yalnızca 'key' HTTP başlığında gönderilir; adreste, logda ya da hata mesajında asla görünmez.
- Ağ isteği 'fetch' fonksiyonuyla yapılır; testlerde sahte bir fetch verilir, internet gerekmez.
"""
import json
import os
import re
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

BASE_URL = "https://evds3.tcmb.gov.tr/igmevdsms-dis"
ROW_LIMIT = 1000          # EVDS bir yanıtta en fazla bu kadar satır döndürür ve aralığın BAŞINI keser (21.12.2026'da doğrulandı)
CHUNK_DAYS = 365          # uzun aralıklar bu uzunlukta parçalara bölünür; günlük veride bile 1000'in altında kalır
SOURCE = "TCMB EVDS (evds3.tcmb.gov.tr)"


class EvdsError(Exception):
    """EVDS'den veri alınamadı. Mesaj kullanıcıya gösterilebilir; anahtar içermez."""


def _ddmmyyyy(d):
    if isinstance(d, str):
        d = pd.Timestamp(d)
    return d.strftime("%d-%m-%Y")


def build_url(codes, start, end, base_url=BASE_URL, frequency=None, aggregation=None):
    if isinstance(codes, str):
        codes = [codes]
    if not codes:
        raise ValueError("en az bir seri kodu gerekli")
    for c in codes:
        if not re.fullmatch(r"[A-Za-z0-9_.]+", c):
            raise ValueError(f"geçersiz seri kodu: {c!r}")
    parts = [f"series={'-'.join(codes)}", f"startDate={_ddmmyyyy(start)}", f"endDate={_ddmmyyyy(end)}", "type=json"]
    if frequency is not None:
        parts.append(f"frequency={int(frequency)}")
    if aggregation is not None:
        parts.append(f"aggregationTypes={'-'.join([aggregation] * len(codes))}")
    return base_url.rstrip("/") + "/" + "&".join(parts)


def urllib_fetch(url, headers, timeout=30):
    """Gerçek HTTP isteği. (status, content_type, body_text) döndürür."""
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", "") if e.headers else "", e.read().decode("utf-8", "replace")
    except urllib.error.URLError as e:
        raise EvdsError(f"EVDS'ye bağlanılamadı: {e.reason}") from None


# ---------- yanıt ayrıştırma ----------

_PATTERNS = [
    (re.compile(r"^(\d{2})-(\d{2})-(\d{4})$"), lambda m: date(int(m[3]), int(m[2]), int(m[1]))),     # günlük 02-01-2023
    (re.compile(r"^(\d{4})-(\d{1,2})$"), lambda m: date(int(m[1]), int(m[2]), 1)),                     # aylık 2023-1
    (re.compile(r"^(\d{4})-Q([1-4])$"), lambda m: date(int(m[1]), 3 * int(m[2]) - 2, 1)),              # çeyreklik
    (re.compile(r"^(\d{4})$"), lambda m: date(int(m[1]), 1, 1)),                                        # yıllık
]


def parse_date(text, unixtime=None):
    text = str(text).strip()
    for pat, conv in _PATTERNS:
        m = pat.match(text)
        if m:
            return conv(m)
    if unixtime is not None:
        raw = unixtime.get("$numberLong") if isinstance(unixtime, dict) else unixtime
        try:
            # EVDS zaman damgası Türkiye saatiyle gece yarısı
            return datetime.fromtimestamp(int(raw), tz=timezone(timedelta(hours=3))).date()
        except (TypeError, ValueError):
            pass
    raise EvdsError(f"tanınmayan tarih biçimi: {text!r}")


def _to_float(v):
    if v is None:
        return float("nan")
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if s == "" or s.lower() in ("null", "nan", "nd"):
        return float("nan")
    return float(s.replace(",", "."))


def parse_response(body, codes):
    """EVDS json yanıtını DataFrame'e çevirir: indeks tarih, sütunlar seri kodları (noktalı yazım).
    Yanıt ROW_LIMIT kadar satır içeriyorsa kesilmiş olabilir; df.attrs['kesilmis_olabilir'] = True."""
    if isinstance(codes, str):
        codes = [codes]
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        start = body.lstrip()[:15].lower()
        if start.startswith("<!doctype") or start.startswith("<html"):
            raise EvdsError("EVDS veri yerine bir web sayfası döndürdü. Adres eski (evds2) ya da servis değişmiş olabilir.") from None
        raise EvdsError("EVDS yanıtı json değil.") from None
    items = data.get("items") if isinstance(data, dict) else None
    if items is None:
        raise EvdsError(f"EVDS yanıtında 'items' yok: {str(data)[:200]}")
    rows = {}
    for it in items:
        d = parse_date(it.get("Tarih"), it.get("UNIXTIME"))
        row = {}
        for c in codes:
            key = c.replace(".", "_")
            row[c] = _to_float(it.get(key, it.get(c)))
        rows[d] = row
    df = pd.DataFrame.from_dict(rows, orient="index", columns=codes)
    df.index = pd.DatetimeIndex(df.index, name="tarih")
    df = df.sort_index()
    df.attrs["kesilmis_olabilir"] = len(items) >= ROW_LIMIT
    return df


def date_chunks(start, end, days=None):
    """[start, end] aralığını en fazla 'days' (varsayılan CHUNK_DAYS) günlük, çakışmayan parçalara böler."""
    days = days or CHUNK_DAYS
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    if end < start:
        raise ValueError("bitiş tarihi başlangıçtan önce")
    out = []
    a = start
    while a <= end:
        b = min(a + pd.Timedelta(days=days - 1), end)
        out.append((a, b))
        a = b + pd.Timedelta(days=1)
    return out


def read_env_file(path=".env"):
    """Basit .env okuyucu: ANAHTAR=değer satırları. Yoksa boş sözlük."""
    out = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return out


PROJECT_ENV = Path(__file__).resolve().parent.parent / ".env"


class EvdsClient:
    def __init__(self, api_key=None, base_url=None, fetch=urllib_fetch, env_file=None):
        if api_key is None:
            # Sıra: ortam değişkeni, verilen dosya ya da çalışılan klasördeki .env, proje klasöründeki .env
            # (MCP sunucusu başka bir klasörden başlatılsa da anahtarı bulsun diye)
            files = [env_file] if env_file else [".env", PROJECT_ENV]
            api_key = os.environ.get("EVDS_API_KEY", "")
            for f in files:
                if api_key:
                    break
                api_key = read_env_file(f).get("EVDS_API_KEY", "")
        self.api_key = api_key
        self.base_url = base_url or os.environ.get("EVDS_BASE_URL", BASE_URL)
        self.fetch = fetch

    def get_series(self, codes, start, end, frequency=None, aggregation=None):
        if not self.api_key:
            raise EvdsError("EVDS API anahtarı yok. EVDS_API_KEY ortam değişkenini ayarlayın (evds3.tcmb.gov.tr > Profil).")
        if isinstance(codes, str):
            codes = [codes]
        parts = [self._one(codes, a, b, frequency, aggregation) for a, b in date_chunks(start, end)]
        df = pd.concat(parts)
        df = df[~df.index.duplicated(keep="last")].sort_index()
        df.attrs["kesilmis_olabilir"] = any(p.attrs.get("kesilmis_olabilir") for p in parts)
        if df.attrs["kesilmis_olabilir"]:
            raise EvdsError(f"EVDS yanıtı {ROW_LIMIT} satır sınırına ulaştı; veri eksik olabilir. "
                            "Daha kısa bir aralık ya da daha seyrek bir sıklık deneyin.")
        return df

    def _one(self, codes, start, end, frequency, aggregation):
        url = build_url(codes, start, end, self.base_url, frequency, aggregation)
        status, ctype, body = self.fetch(url, {"key": self.api_key, "Accept": "application/json"})
        if status in (401, 403):
            raise EvdsError("EVDS isteği reddetti (403). API anahtarı geçersiz ya da eksik olabilir.")
        if status == 404:
            raise EvdsError("EVDS adresi bulunamadı (404). Servis adresi değişmiş olabilir.")
        if status >= 400:
            raise EvdsError(f"EVDS hata döndürdü: HTTP {status}.")
        return parse_response(body, codes)
