"""eval/sorular.json'daki soruların doğru cevaplarını gerçek EVDS verisiyle hesaplar ve
eval/dogru_cevaplar.md dosyasına yazar. Anahtar .env'den okunur.

    python scripts/dogru_cevaplar.py
"""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from evds_hesap.servis import Servis, guvenli  # noqa: E402


def hesapla(servis, sorular):
    out = []
    for q in sorular:
        r = guvenli(getattr(servis, q["arac"]), **q["args"])
        out.append({**q, "sonuc": r})
    return out


def markdown(sonuclar, gun):
    lines = [f"# Doğru cevaplar ({gun})", "",
             "evds-hesap araçlarıyla, TCMB EVDS verisinden hesaplandı. Puanlama kuralları eval/README.md'de.", ""]
    for s in sonuclar:
        r = s["sonuc"]
        lines.append(f"## {s['id']}. {s['soru']}")
        if "hata" in r:
            lines.append(f"- Araç: **hata** ({r['hata']})")
        else:
            lines.append(f"- Cevap: {r['aciklama']}")
            if isinstance(r.get("deger"), float) and s["tur"] == "oran":
                lines.append(f"- Sayı: {r['deger']:+.2%}")
            for n in r.get("notlar", []):
                lines.append(f"- Not: {n}")
            lines.append(f"- Kaynak: {r['kaynak']}")
        if s.get("beklenen"):
            lines.append(f"- İyi cevap: {s['beklenen']}")
        lines.append("")
    return "\n".join(lines)


def main():
    sorular = json.loads((ROOT / "eval" / "sorular.json").read_text(encoding="utf-8"))
    gun = date.today().isoformat()
    md = markdown(hesapla(Servis(), sorular), gun)
    (ROOT / "eval" / "dogru_cevaplar.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
