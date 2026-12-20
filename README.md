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
