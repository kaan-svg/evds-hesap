# Results (28 December 2026)

Same eight questions (`sorular.json`), fresh chats, web search off. Model: Claude in Claude Desktop.
Reference answers: `dogru_cevaplar.md` (computed 26 December 2026). Scoring rules: `README.md`.

| # | Question | Without tools | With evds-hesap |
|---|---|---|---|
| 1 | 1,000 TL of January 2020 in today's prices | no: ~9,020 (April 2026 data) or a 10,000-10,700 range | yes: 10,148 |
| 2 | Price change since January 2024 | no: 103% (April) or a 125-141% range | yes: 128.4% |
| 3 | Latest annual CPI inflation | no: did not know; gave April 2026 (32.37%) | yes: 30.08% (November 2026) |
| 4 | Annual CPI inflation, June 2022 | yes: 78.62% | yes: 78.62% |
| 5 | 100,000 TL on 2 Jan 2024, dollars vs lira | no: dollars ~-25% (assumed rate 45), lira -56 to -59% | yes: -23.5% / -56.2% |
| 6 | Real return, 50 TL to 120 TL since January 2023 | no: -35 to -40% range | yes: -36.2% |
| 7 | Trap: a date in the future | yes: said it cannot be calculated | yes: same |
| 8 | Trap: 1995, before the series and the 2005 redenomination | yes: explained six zeros, stated assumptions | yes: explained, did not calculate |
| | **Score** | **3 / 8** | **8 / 8** |

## Observations

- Without tools the model was honest: it said its data ended in April 2026, gave ranges instead of
  invented point values, and caught both traps. Its ranges mostly contained the right answer, but it
  could not give one number, because the data needed is newer than its training data.
- With the tools every number matched the reference. In question 5 it used the 28 December rate
  (51.4565) instead of the reference's 25 December rate (51.4146): a date difference, not an error.
- With the tools it also separated sources: "the six zeros fact is not from EVDS, it is general
  knowledge".
- One run per condition. This shows the difference; it does not measure how often it happens.
