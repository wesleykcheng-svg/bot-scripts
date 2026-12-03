# change-gate

**Used by:** Finance Bot (9 PM daily budget check), Couple Planner (Vancouver concert watch). Any routine that should exit when nothing changed can use it.

## Commands
```
python3 change_gate.py hash FILE... --state STATE.json [--name SLOT] [--ignore REGEX] [--dry-run]
python3 change_gate.py new  FILE... --state STATE.json [--name SLOT] [--strip REGEX] [--ignore REGEX] [--commit]
```
- `hash` normalises whitespace and blank lines and hashes the inputs. If nothing changed it exits 10, so the routine can stop. If something changed it prints a unified diff of the changed lines only. Finance Bot exports the month block, the Monthly Spending log and the Paycheque tab to text files (or pipes them in with `-`) and gates on them.
- `new` prints only the lines never seen before. Case and whitespace are ignored, and `--strip '^[0-9]+\|'` removes line-number prefixes. `--commit` marks them as seen. Couple Planner pipes in its scraped show list and only reads what's new.

State is one small JSON file, written atomically. Suggested paths: `/workspace/finance-bot/gate.state.json`, `/workspace/couple-planner/concerts.state.json`.

## Exit codes
0 changed / new lines · 10 unchanged / nothing new

## Tested
5 unit tests. Real runs with temp state: the budget CSVs gave a baseline, then exit 10 on the second run. Seeding with `venue-shows.txt` and then checking `venue-shows-final.txt` gave 28 genuinely new shows out of 408 lines.
