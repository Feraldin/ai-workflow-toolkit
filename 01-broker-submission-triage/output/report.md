# Triage & CRM Sync Report

Run: 2026-12-18 13:17 | Mode: **APPLY**

## Row counts
- Raw rows in: 102
- Skipped (unusable): 0
- Duplicates merged away: 15
- Unique submissions out: 87

## Triage routes
- DECLINE: 17
- FAST_TRACK: 5
- NEEDS_INFO: 12
- REFER_UNDERWRITER: 27
- STANDARD_REVIEW: 26

## CRM sync
- SKIP_UNCHANGED: 87

## Cleaning: values that could not be parsed (set blank, flagged)
- backups: 8
- edr: 9
- email: 36
- mfa: 5
- phone: 27
- revenue: 14

## Estimated time and dollars saved (this run)
- Manual effort: 102 submissions x 12 min = 20.4 hours
- Pipeline run time: under 1 minute; human review only on NEEDS_INFO (12) and REFER (27) at 12 min each = 7.8 hours
- Estimated hours saved: 12.6 = about $567 at $45/hr
- **These are assumptions (12 min/submission, $45/hr), not measurements. Replace them with timings from watching a real team.**

## Audit log
- 1327 entries so far: every field changed (before and after), every merge, skip, route and CRM action.
- output/audit_log.jsonl (tamper-evident hash chain) and audit_log.csv (readable). Check it with: `python audit.py verify output/audit_log.jsonl`

## Files
- output/triage_queue.csv, removed_duplicates.csv, skipped_rows.csv, crm_sync_log.csv, audit_log.jsonl, audit_log.csv
