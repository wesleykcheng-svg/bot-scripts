# bot-scripts

These are deterministic scripts and skills that replace work Wesley's Grok Bots were redoing by hand on every routine run: rebuilding a classifier, parsing 400 KB of JSON, doing date math, diffing a sheet in context. Everything is Python 3 stdlib, needs no installs, and reads no secrets from files.

| Script / skill | Owning bot(s) | Replaces | Est. saving | Tests |
|---|---|---|---|---|
| [rotation](rotation/) | Personal Assistant, Fitness Coach, Couple Planner | 8-day rotation math, "is today my day" reasoning, hand-built month-by-month cron lists (they expire Dec 2027) | ~1-3k tokens per gated run; a refresh becomes one command | 7 pass |
| [odds-fetch](odds-fetch/) | Bet Scout | curl + cache + credit bookkeeping + parsing ~860 KB of odds JSON into a board | ~10-20k tokens per slate; credits capped at 12/run | 6 pass (mocked HTTP) |
| [bet-ledger](bet-ledger/) | Market Analyst, Bet Scout, Finance Bot | open-bet filter, P/L math, dedupe, combined Mon-Sun loss limit | open-bets monitor exits at once when nothing's open (3 runs/day); ~2-5k per run | 7 pass |
| [change-gate](change-gate/) | Finance Bot, Couple Planner | "did the sheet change" snapshot diff; "which shows are new" list diff | Finance Bot's 9 PM check exits before any analysis on unchanged days; concert watch reads ~28 new lines instead of ~400 | 5 pass |
| [email-triage](email-triage/) | Email Organizer | rebuilding the sender classifier every run, re-reading state.md rules, slicing IDs into batches of 20 | biggest drain: ~10-20k tokens x up to 24 runs/day | 6 pass |
| [clip-build](clip-build/) | Clip Editor | copying and editing build.py/parse_vtt.py per batch | ~5-10k tokens per batch, and the same output every time | 5 pass (incl. byte-identical regression + real render) |
| [skills/email-review-bucket](skills/email-review-bucket/SKILL.md) | Email Organizer | judgement for senders on no list | - | - |
| [skills/bet-settlement](skills/bet-settlement/SKILL.md) | Market Analyst, Bet Scout, Finance Bot | settle -> P/L -> limit -> report flow | - | - |
| [skills/clip-batch](skills/clip-batch/SKILL.md) | Clip Editor | picking moments, hooks, caption fixes; hands off to clip-build | - | - |

Token savings are estimates from file sizes and run logs on this box, not measured.

## Run the tests
```
make test        # or ./run_tests.sh   -> TEST_RESULTS.txt has the last run
./real_runs.sh   # read-only smoke run against the bots' real files; REAL_RUNS.txt is generated locally by ./real_runs.sh and is not committed
```

## Secrets
`ODDS_API_KEY` (odds-fetch) is read from the environment only. Nothing here touches `FRED_API_KEY`, email credentials or account logins.

## Not scripted (and why)
- **Market Analyst scans / Tech Support advice / Local Growth lead vetting**: these are research and judgement. Their standards already live in `research-standards.md` files. Local Growth Scout is parked.
- **Clip Manager posting / comment replies**: these need a signed-in browser and taste, and there's no API to script against.
- **Personal Assistant day-before reminders and briefings**: these read Outlook through the connector. Only the rotation gate is deterministic.
- **Fitness Coach overload review**: the Hevy/Garmin numbers come through connectors and the call needs judgement. The rotation gate covers its schedule.
- **Kalshi market scan (`market-analyst/ws/scan.py`)**: it already exists as a script and pulled a 322 MB file. It's worth a later pass to page by series instead of `open_markets.json`, but it's out of scope here.
