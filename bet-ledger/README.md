# bet-ledger

**Used by:** Market Analyst (open-bets monitor), Bet Scout (settlements), Finance Bot (combined weekly loss tracker)

Reads `/workspace/market-analyst/predictions.csv` and `/workspace/bet-scout/picks.csv` and never writes to them.

## Commands
```
python3 bet_ledger.py open   [--predictions PATH] [--date D] [--json]   # taken=yes & outcome empty
python3 bet_ledger.py pnl    --stake 25 (--fill 0.71 | --odds +150) --result won|lost
python3 bet_ledger.py weekly [--date D] [--limit 50] [--usdcad 1.40] [--json]
python3 bet_ledger.py lint   [--predictions PATH]
```
- `open` lists each bet with its status (`open`, `due-today`, `past-expiry`) and the total open exposure.
- `pnl`: binary contract win = stake/fill - stake; American odds win = stake x odds/100 (or 100/|odds|); a loss = -stake.
- `weekly` sums settled P/L Monday-Sunday across both bots. Market Analyst rows count on `settled_date` if that column exists, otherwise on `expiry`; Bet Scout rows count on `date`. Market Analyst is in USD and Bet Scout in CAD, so pass `--usdcad` for a true CAD total. Without it the unit is labelled "mixed".
- `lint` catches duplicate taken rows (like the Dec 2 payrolls double-append), taken rows without stake/fill, and outcomes without P/L.

## Exit codes
0 ok · 10 `open`: no open bets (the routine can end silently) · 20 `weekly`: loss limit hit · 30 `lint`: problems found

## Tested
7 unit tests on temp CSVs, plus real runs on both live CSVs: 3 open bets, $35 exposure, lint ok, and nothing settled yet this week.
