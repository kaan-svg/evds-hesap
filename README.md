# evds-hesap

Calculations on Turkish central bank (TCMB EVDS) data that language models tend to get wrong:
inflation adjustment, real returns, year-on-year change. The code does the arithmetic; every result
says which series and which months it used.

Work in progress. Data source: TCMB Elektronik Veri Dağıtım Sistemi (EVDS), https://evds3.tcmb.gov.tr

## Setup

```
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest
```

Tests need no internet and no API key. For live data, get a free EVDS API key and:

```
export EVDS_API_KEY=...
python scripts/canli_dene.py
```

## Notes

- CPI: TÜİK moved the CPI base year to 2025=100 with the January 2026 data. The old series
  `TP.FG.J0` (2003=100) is archived and ends in January 2026. Use `TP.TUKFIY2025.GENEL`
  (2025=100, from January 2005). Checked against live EVDS data on 21 December 2026.

## Notes

- CPI: TÜİK moved the CPI base year to 2025=100 with the January 2026 data. The old series
  `TP.FG.J0` (2003=100) is archived and ends in January 2026. Use `TP.TUKFIY2025.GENEL`
  (2025=100, from January 2005). Checked against live EVDS data on 21 December 2026.
