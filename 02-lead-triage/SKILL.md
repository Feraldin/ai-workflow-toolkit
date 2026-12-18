---
name: lead-triage
description: Clean, dedupe, score and tier inbound sales leads from a CSV, then draft (never send) follow-up emails. Use when someone hands over a messy leads export and wants to know who to call today.
---

# Lead triage

1. Confirm the leads CSV path. Do not use real lead data unless the user confirms they are allowed to.
2. Run: `python lead_triage.py --input <path>`
3. Read `output/report.md` back in plain English: counts, tiers, junk discarded, and the savings estimate (say it uses assumptions).
4. Show the top `CALL_TODAY` leads from `output/lead_queue.csv` with the `why` column.
5. Open `output/follow_up_drafts.md`. Improve the wording of each draft in the rep's voice if asked. **Never send anything.** The rep reviews and sends.
6. Ask for real timings and re-run with `--minutes-per-lead` so the savings number is measured.

Rules: drafts only, never overwrite the raw file, delete lead files after the job is done.
