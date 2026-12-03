#!/usr/bin/env bash
# Smoke-run every script against the bots' real files on this box, read-only.
# Anything a script would write (gate state, ASS/MP4 output) goes to a temp dir.
set -u
cd "$(dirname "$0")"
T=$(mktemp -d)
run() { echo; echo "\$ $*"; "$@"; echo "[exit $?]"; }
echo "real runs $(date '+%Y-%m-%d %H:%M %Z')"
run python3 rotation/rotation.py today
run python3 rotation/rotation.py cron night --time 17:00 --start 2026-12-01 --end 2027-11-30
run python3 rotation/rotation.py today --date 2026-12-06 --is night
run python3 rotation/rotation.py next first-on -n 3
echo; echo "\$ odds board from Bet Scout's real Dec 2 cache (offline, no API call)"
python3 odds-fetch/odds_fetch.py --offline --any-age --hours-ahead 100000 > "$T/board.txt"; echo "[exit $?]"
head -8 "$T/board.txt"; echo "... $(wc -l < "$T/board.txt") lines, $(wc -c < "$T/board.txt") bytes (raw cache: $(cat /workspace/bet-scout/cache/*_odds_*.json | wc -c) bytes)"
run python3 bet-ledger/bet_ledger.py open
run python3 bet-ledger/bet_ledger.py lint
run python3 bet-ledger/bet_ledger.py weekly --limit 50
run python3 change-gate/change_gate.py hash /workspace/budget_csv/Monthly_Spending.csv /workspace/budget_csv/Paycheque.csv --state "$T/fin.json" --name finance
run python3 change-gate/change_gate.py hash /workspace/budget_csv/Monthly_Spending.csv /workspace/budget_csv/Paycheque.csv --state "$T/fin.json" --name finance
python3 change-gate/change_gate.py new /workspace/venue-shows.txt --strip '^[0-9]+\|' --state "$T/cp.json" --name concerts --commit > /dev/null
echo; echo "\$ change_gate new venue-shows-final.txt (after seeding with venue-shows.txt)"
python3 change-gate/change_gate.py new /workspace/venue-shows-final.txt --state "$T/cp.json" --name concerts > "$T/new.txt"; echo "[exit $?]"; head -5 "$T/new.txt"; echo "... $(wc -l < "$T/new.txt") new of $(wc -l < /workspace/venue-shows-final.txt)"
for f in outlook_altitude outlook_indeed_30d outlook_scam_kw gmail_inbox_30d; do
  echo; echo "\$ email_triage classify raw/$f.json"
  python3 email-triage/email_triage.py classify /workspace/email-organizer/raw/$f.json | grep -v '^BATCH' | head -6; echo "[exit ${PIPESTATUS[0]}]"
done
run python3 email-triage/email_triage.py windows -n 2
mkdir -p "$T/f/src"; cp /workspace/clip-batches/2026-12-01-foltyn/src/*.vtt "$T/f/src/"; cp clip-build/example-batch.json "$T/f/batch.json"
run python3 clip-build/clip_build.py captions "$T/f"
for i in 1 2 3 4 5; do cmp -s "$T/f/clips/clip$i.ass" /workspace/clip-batches/2026-12-01-foltyn/clips/clip$i.ass && echo "clip$i.ass identical to Clip Editor's hand-built file" || echo "clip$i.ass DIFFERS"; done
rm -rf "$T"
