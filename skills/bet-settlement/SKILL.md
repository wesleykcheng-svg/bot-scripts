---
name: bet-settlement
description: Market Analyst and Bet Scout (Finance Bot reads the result). Use when a placed bet may have settled, or on the open-bets monitor run, to settle it, compute P/L with the script, and check the shared weekly loss limit.
---

# Settling bets and checking the shared limit

1. `python3 /workspace/bot-scripts/bet-ledger/bet_ledger.py open` (Market Analyst). Exit 10 = no open bets: end the run silently. Only look up bets marked `due-today` or `past-expiry`, plus any `open` one whose settlement source has new data.
2. For a settled bet, read the result from the contract's own settlement source (BLS, NWS station, CNN F&G...). Cite the link and the time you read it. Never infer the result from a headline.
3. Get P/L from the script, not by hand:
   - binary contract: `bet_ledger.py pnl --stake 25 --fill 0.71 --result won`
   - sportsbook (American odds): `bet_ledger.py pnl --stake 10 --odds +150 --result lost`
   Write `outcome` and `pnl_usd` (picks.csv: `result`, `pl`) into the row, then run `bet_ledger.py lint` (exit 30 = fix the duplicate or blank it points to).
4. Run `bet_ledger.py weekly --limit <Wesley's confirmed number> --usdcad <rate you cite>`. Exit 20 = the combined Monday-to-Sunday limit is hit, so no new picks from either bot this week; tell Wesley. Until he confirms a limit, leave out `--limit` and only report the number.
5. Send Finance Bot one line per settled bet: event, bet, odds or fill, stake, result, P/L, and the weekly total from step 4.
