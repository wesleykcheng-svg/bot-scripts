# rotation

**Used by:** Personal Assistant, Fitness Coach, Couple Planner

Works out Wesley's 8-day 4-on/4-off rotation, so no routine has to redo the date math. Day 0 is 2026-11-30. Days 0-3 are off, days 4-5 are day shifts (7 AM-7 PM) and days 6-7 are night shifts (7 PM-7 AM). The same anchor works for Personal Assistant's calendar and Fitness Coach's day numbers.

## Commands
```
python3 rotation.py today [--date YYYY-MM-DD] [--json] [--is SPEC]   # gate: exit 0 match, 10 no match
python3 rotation.py next SPEC [-n 5] [--from DATE]
python3 rotation.py cron SPEC --time HH:MM --start DATE --end DATE [--tz America/Vancouver] [--max 8]
```
SPEC is a comma list of rotation days `0-7` and/or names: `off day night work first-off last-off first-on last-on`.

Example: `cron night --time 17:00 --start 2026-12-01 --end 2027-11-30` prints at most 8 `CRON_TZ=...` lines. Months that share a day list are merged. If more than 8 would still be needed, it merges the pair that adds the fewest spare fires. The month field doesn't carry a year, so only use the output for the date range you gave it (12 months at most). Keep a `today --is` gate in the prompt so that a spare fire sends nothing.

## Exit codes
0 ok/match · 10 date doesn't match `--is` · 2 bad spec

## Inputs/outputs
No files are read or written. `--anchor` overrides day 0 if the rotation ever shifts.

## Tested
Unit tests cover the known days, Fitness Coach's dates and the 8-cron limit. A cross-check against Personal Assistant's hand-made `night.cron`/`morn.cron` found the same fire dates for Dec 2026-Nov 2027. Run `python3 -m unittest discover -s tests`.
