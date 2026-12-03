# email-triage

**Used by:** Email Organizer (hourly inbox cleanup and Phase 2 backlog sweep)

Today each run rebuilds its classifier from `phase2-senders.json` and re-reads the 131 KB `state.md`. This script makes that step the same every time.

## Commands
```
python3 email_triage.py classify RESULTS.json [--senders /workspace/email-organizer/phase2-senders.json] [--rules rules.json] [--batch 20] [--json]
python3 email_triage.py windows [--state /workspace/email-organizer/state.md] [--outlook-days 1] [--gmail-days 3] [-n 5]
```
`RESULTS.json` is the connector's search output, saved with `write_to_file`: a list, or `{messages|value|results: [...]}` with `message_id`/`id`, `from` (a string or Graph `emailAddress`) and `subject`.

Precedence:
1. **Protected** (`rules.json`): bank, Wealthsimple, Tesla, Interac, CRA/gov domains, Chexy, and Ashley by address, display name or subject. These are never touched. A lookalike domain like `td.com.evil.ru` is not protected.
2. **scam** list: trash.
3. **promoAlways**: trash unless the subject is a strong keep (your order, receipt, confirm, statement, security, verify, password).
4. **promo**: trash unless the subject trips the keep regex (order, shipping, receipt, account, booking, code, trip, payment...).
5. **approved**: Wesley's Nov 28 "all mail, any age" list (Indeed/LinkedIn job alerts, Credit Karma, Borrowell, Sezzle, crypto exchanges, Calm, Substack, Spotify...). Trashed unless the subject is a strong keep, which sends it to review. Conditional approvals (WestJet "code", Myprotein "Shipping", PC Financial savings, Coinbase price alerts) aren't encoded and go to review.
6. Everything else goes to **review**, which is the bot's call (see `skills/email-review-bucket`).

The output has counts by sender, REVIEW/KEEP lines, and `BATCH n: [ids]` capped at 20 IDs for `batch_move` / `batch_modify_labels`.

`windows` reads the cursor bullets in state.md and prints the next backward KQL/Gmail queries. It only reads real `- key: value` bullets, not prose that mentions a key (the Schedule-plan paragraph mentions `outlook_oldest_reached: yes`, and an early draft wrongly read that).

## Exit codes
0 something to trash · 10 nothing to trash

## Tested
6 unit tests. Real runs on 4 saved search results in `raw/`: Altitude 50/50 trash; Indeed 33 trash (approved list); scam-keyword set 31 trash / 9 protected / 4 keep / 6 review (Amazon returns, TELUS order and Questrade correctly left for review); Gmail 30d 18 trash / 18 review. `windows` gave Outlook `received:2022-08-26..2022-08-27` and Gmail `before:2017/01/31`, which match state.md.
