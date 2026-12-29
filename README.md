# evds-hesap

[![tests](https://github.com/kaan-svg/evds-hesap/actions/workflows/tests.yml/badge.svg)](https://github.com/kaan-svg/evds-hesap/actions/workflows/tests.yml)

An MCP server that does the calculations people ask about Turkish inflation, using the central bank's
data (TCMB EVDS): what an old lira amount is worth today, how much prices rose, the real return of an
investment, and whether holding dollars or lira kept more purchasing power.

The code does the arithmetic, not the model. Every answer says which series and which months it used,
and warns when the data is missing or out of date.

TCMB has its own official EVDS MCP server (October 2026) that gives AI tools the raw data. This project
sits next to it: it does the calculations on that data and is tested against hand-checked examples.

## Result

The same eight questions, asked in fresh Claude chats with web search off
([questions](eval/sorular.json), [reference answers](eval/dogru_cevaplar.md),
[scoring](eval/README.md), [full results](eval/sonuclar.md)):

| | Without tools | With evds-hesap |
|---|---|---|
| Correct answers | 3 / 8 | 8 / 8 |

Without tools Claude was honest: it said its data ended in April 2026 and gave ranges instead of
invented numbers. But it could not answer anything that needs data newer than its training, such as
the latest annual inflation (30.08% for November 2026) or the price change since January 2024
(+128.4%). With the tools every number matched the reference. One run per condition: this shows the
difference, it does not measure how often it happens.

## Tools

| Tool | Example question |
|---|---|
| `enflasyon_duzelt` | 1,000 TL in January 2020 is how much in today's prices? |
| `kumulatif_enflasyon` | How much did prices rise between two dates? |
| `reel_getiri` | A share went from 50 TL to 120 TL. What is the real return? |
| `dolar_mi_tl_mi` | 100,000 TL in January 2024: holding dollars or lira, what is left after inflation? |
| `yillik_enflasyon` | What was annual CPI inflation in a given month? |

Dates are `YYYY-MM-DD`, `YYYY-MM` or `bugün` (today). Errors come back as a message the model can
explain, for example a date in the future or before 2005.

## EVDS pitfalls this handles

Both of these produced wrong results silently during development:

1. **The old CPI series stopped.** TÜİK moved CPI to base year 2025=100 with the January 2026 data. The
   old series `TP.FG.J0` (2003=100) is archived and ends in January 2026, but EVDS still serves it
   without any warning. Code that uses it in late 2026 is ten months out of date. This project uses
   `TP.TUKFIY2025.GENEL` (2025=100, from January 2005) and warns when any series' last value is more
   than two months old.
2. **Responses stop at 1,000 rows and drop the beginning.** A request for three years of daily exchange
   rates returned only the last 1,000 days, starting in March 2024 instead of January 2024, with no
   error. Long requests are now split into one-year parts, and a response that still reaches the limit
   raises an error instead of returning partial data.

Also: the service moved to `evds3.tcmb.gov.tr/igmevdsms-dis`, and the API key has to be sent in the
`key` HTTP header.

Checks against published figures: annual CPI for June 2022 comes out as 78.62%, the figure TÜİK
announced. The new series and the archived one give the same price change from January 2024 to
January 2026.

## Rules for the calculations

- CPI is monthly. A date uses its month's index (15 March 2023 -> March 2023).
- If the target month is not published yet, the latest month is used and the answer says so. A
  missing start month is an error.
- Exchange rates: TCMB USD buying rate. On weekends and holidays the last earlier rate is used, with a
  note.
- No interest, commissions, spreads, taxes or dividends.

## Setup

```
git clone https://github.com/kaan-svg/evds-hesap && cd evds-hesap
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest
```

Tests need no internet and no API key. For live data, get a free API key from
[EVDS](https://evds3.tcmb.gov.tr) (sign up, then Profile), copy `.env.example` to `.env` and put the
key there. Then:

```
python scripts/canli_dene.py     # fetches the dollar rate and CPI, prints one calculation
python scripts/mcp_dene.py       # starts the MCP server and calls its tools
```

### Claude Desktop

Add this to `claude_desktop_config.json` (Settings > Developer > Edit Config) and restart Claude:

```json
{
  "mcpServers": {
    "evds-hesap": {
      "command": "sh",
      "args": ["-c", "cd /path/to/evds-hesap && .venv/bin/python -m evds_hesap.mcp_server"]
    }
  }
}
```

On Windows with the project inside WSL:

```json
"evds-hesap": {
  "command": "wsl.exe",
  "args": ["--cd", "/home/USER/evds-hesap", "-e",
           "/home/USER/evds-hesap/.venv/bin/python", "-m", "evds_hesap.mcp_server"]
}
```

If Claude was installed from the Microsoft Store, the config file may not be in `%APPDATA%\Claude`.
The Edit Config button opens the right one.

## Data and licence

The code is MIT licensed. The data belongs to TCMB: under the EVDS terms of use it may be used and
published with the source given, and commercial use needs TCMB's written permission. Every result
includes its source for this reason.

This is not investment advice. The tools calculate the past; they do not forecast.
