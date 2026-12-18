---
name: broker-submission-triage
description: Clean, dedupe, risk-triage and CRM-sync a cyber insurance broker submissions CSV. Use when someone hands over a messy submissions export and wants a ranked underwriting queue plus an audit report.
---

# Broker submission triage

1. Confirm the input CSV path with the user. Never use real client data unless they say they are authorized to.
2. Run a **dry run** first: `python pipeline.py --input <path>`
3. Read `output/report.md` back to the user in plain English: row counts, duplicates merged, routes, anything skipped or blank, and the time-saved estimate (call out that it uses assumptions).
4. Tell the user which rows need a human: `NEEDS_INFO` (missing data) and `REFER_UNDERWRITER`.
5. Only after the user says yes, run with `--apply` (mock CRM) or `--crm hubspot --apply` (needs HUBSPOT_TOKEN, sandbox first).
6. Ask for real timings (minutes per submission) and re-run with `--minutes-per-submission` so the savings number is measured, not guessed.

Rules: dry run before apply, never overwrite the raw file, delete client files after delivery.
