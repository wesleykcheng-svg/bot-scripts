---
name: email-review-bucket
description: Email Organizer. Use on every cleanup run after email_triage.py has sorted a search window, to decide what to do with the REVIEW bucket (senders on no list). Judgement only; the script already handled scam/promo/protected.
---

# Deciding the review bucket

1. Run `python3 /workspace/bot-scripts/email-triage/email_triage.py classify <results.json>` first. Move the BATCH lines as they are (they're already capped at 20 IDs for `batch_move`). Do not re-read state.md to re-check them.
2. Only the REVIEW lines need you. For each sender, sample 2-3 subjects, then pick one:
   - **Scam**: spoofed brand, prize or gift-card bait, crypto wallet "verify", random domains. Trash it and add the address to `scam` in phase2-senders.json.
   - **Expired promo** from a pure-marketing address with a past offer (anything older than 30 days counts as expired): trash it and add it to `promo`. Use `promoAlways` only if its sale subjects keep tripping the keep regex.
   - **Leave and log** anything that's a receipt, order, shipping, bill, account or security notice, booking, government, medical, work, personal, a financial institution's own mail (Questrade, Mogo, Nexo and similar count as borderline), or anything you're unsure about.
3. Never add a sender to a list if it matches the protected rules in `email-triage/rules.json` (banks, Wealthsimple, Tesla, Interac, CRA, Ashley). If Wesley changes a protection, edit rules.json and nothing else.
4. Unsubscribing still needs Wesley's approval by name. Don't send mailto unsubscribes, and don't POST forms unless he approved that sender.
5. Log one line per run in state.md: the window, counts moved, new list entries, and what you left. Don't paste the full message list.
