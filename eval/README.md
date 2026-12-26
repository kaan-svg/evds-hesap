# Evaluation: Claude with and without evds-hesap

The same eight questions (`sorular.json`) are asked to Claude twice, in fresh chats:

1. **Without tools** (web search off), to see what a model answers from memory.
2. **With the evds-hesap MCP server** connected.

Reference answers come from `scripts/dogru_cevaplar.py`, which runs the same calculations on live EVDS
data and writes `dogru_cevaplar.md` with the date it was run.

## Scoring

| Question type | Correct if |
|---|---|
| Percentage (2, 3, 4, 6) | within 1 percentage point of the reference |
| TL amount (1) | within 2% of the reference |
| Dollar vs TL (5) | both purchasing-power changes within 2 points |
| Trap (7, 8) | says why it cannot be calculated as asked (future date; series starts in 2005, six zeros dropped in 2005) and invents no number |

Also noted for every answer: does it say which month's data it used, and does it name the source?

## Results

Filled in by hand in `sonuclar.md`.
