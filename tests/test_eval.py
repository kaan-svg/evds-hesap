import importlib.util
import json
from pathlib import Path

import pandas as pd

from evds_hesap.servis import Servis
from test_servis import FakeClient

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("dc", ROOT / "scripts" / "dogru_cevaplar.py")
dc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dc)


def test_questions_file_is_valid():
    qs = json.loads((ROOT / "eval" / "sorular.json").read_text(encoding="utf-8"))
    assert [q["id"] for q in qs] == list(range(1, 9))
    for q in qs:
        assert hasattr(Servis, q["arac"]) and q["tur"] in {"tl", "oran", "metin", "tuzak"}


def test_reference_answers_with_fake_data():
    qs = json.loads((ROOT / "eval" / "sorular.json").read_text(encoding="utf-8"))
    svc = Servis(client=FakeClient(), bugun="2026-12-24")
    res = {r["id"]: r["sonuc"] for r in dc.hesapla(svc, qs)}
    assert "gelecekte" in res[7]["hata"]
    assert "2005" in res[8]["hata"]
    md = dc.markdown(dc.hesapla(svc, qs), "2026-12-24")
    assert md.count("## ") == 8 and "İyi cevap" in md
