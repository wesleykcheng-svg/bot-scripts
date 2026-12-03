# odds-fetch

**Used by:** Bet Scout (daily slate routine)

Fetches The Odds API odds for NBA, NFL and MMA. Results are cached, so a response under 3 h old costs nothing, and each run has a hard credit cap (12 by default). The tool prints a compact board: one line per outcome with the best price and book, the bet365 price if it's in the feed, Pinnacle's no-vig fair probability and the edge in points. Only the consensus/Pinnacle line is kept unless you pass `--all-lines`. On Bet Scout's real Dec 2 cache, this turns about 860 KB of raw JSON into a 3.7 KB board for the next 30 h.

Credits are billed as markets x regions. Passing `--bookmakers` with 10 or fewer keys bills as one region, so 3 markets cost 3 credits per sport.

## Command
```
ODDS_API_KEY=... python3 odds_fetch.py [--sports basketball_nba,americanfootball_nfl,mma_mixed_martial_arts]
   [--markets h2h,spreads,totals] [--bookmakers bet365,pinnacle,...] [--cap 12] [--max-age-h 3]
   [--hours-ahead 36] [--cache-dir /workspace/bet-scout/cache] [--offline [--any-age]] [--all-lines] [--json]
```
**Secret:** env var `ODDS_API_KEY`. It's never printed or written to the cache. A failed fetch prints only the error type, so the URL holding the key never appears.

## Outputs
- stdout: the board (`--json` gives the rows as data)
- writes `<cache>/<sport>_odds_<UTCSTAMP>.json` and `.meta.txt` (credits used/remaining) only when it actually calls the API

## Exit codes
0 board printed · 10 no events in window (or every sport skipped by the cap) · 3 `ODDS_API_KEY` missing · 4 fetch failed

## Tested
Unit tests use a mocked HTTP response recorded from Bet Scout's real Dec 2 NBA pull. They check the cap, cache reuse, that the key never shows in the output or cache, the no-vig math and the best-price choice. A real run against `/workspace/bet-scout/cache` with `--offline` made no API call. No live call was made, because the key isn't available to the tests.
