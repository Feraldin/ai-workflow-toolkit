---
name: broker-submission-triage
description: Clean, dedupe, risk-triage and CRM-sync a cyber insurance broker submissions CSV, then report what changed. Use when someone hands over a messy broker submissions export and wants a ranked underwriting queue or an audit report.
---

# Broker submission triage

Run everything from the repository root. The tool is `01-broker-submission-triage/pipeline.py`.

1. Confirm the input CSV path with the user. Only use fake or authorized data.
2. Do a **dry run** first (this is the default and writes nothing to the CRM):
   `python 01-broker-submission-triage/pipeline.py --input <path>`
3. Read `01-broker-submission-triage/output/report.md` back in plain English: row counts, duplicates merged, routes, anything skipped or blank, and the time-saved estimate. Say that estimate uses assumptions, not measurements.
4. Tell the user which submissions need a human: `NEEDS_INFO` (missing data) and `REFER_UNDERWRITER`.
5. Mention the audit log: `01-broker-submission-triage/output/audit_log.csv` holds every change with before and after values. Offer to check it: `python 01-broker-submission-triage/audit.py verify 01-broker-submission-triage/output/audit_log.jsonl`
6. Only after the user says yes, run again with `--apply` (mock CRM). `--crm hubspot` needs a HUBSPOT_TOKEN and a sandbox account first.
7. Ask for real timings and re-run with `--minutes-per-submission` so the savings number is measured, not guessed.

Rules: dry run before apply. Never overwrite the raw file. Never invent numbers; report only what the report says.
