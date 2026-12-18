---
name: lead-triage
description: Clean, dedupe, score and tier inbound sales leads from a CSV, then draft (never send) follow-up emails. Use when someone hands over a messy leads export and wants to know who to call today.
---

# Lead triage

Run everything from the repository root. The tool is `02-lead-triage/lead_triage.py`.

1. Confirm the leads CSV path. Only use fake or authorized data.
2. Run: `python 02-lead-triage/lead_triage.py --input <path>`
3. Read `02-lead-triage/output/report.md` back in plain English: counts, tiers, junk discarded, and the savings estimate (say it uses assumptions).
4. Show the top `CALL_TODAY` leads from `02-lead-triage/output/lead_queue.csv` with their `why` reasons.
5. Open `02-lead-triage/output/follow_up_drafts.md`. If asked, improve the wording in the rep's voice. **Never send anything.** The rep reviews and sends.
6. Every change is recorded in `02-lead-triage/output/audit_log.csv`. Offer to verify it: `python 02-lead-triage/audit.py verify 02-lead-triage/output/audit_log.jsonl`
7. Ask for real timings and re-run with `--minutes-per-lead` so the savings number is measured.

Rules: drafts only, never overwrite the raw file, never invent numbers.
