# Lead Triage Report

Run: 2026-12-18 13:17

## Row counts
- Raw leads in: 88
- Discarded as junk/spam/vendor: 4
- Duplicates merged away: 9
- Unique real leads out: 75

## Tiers
- CALL_TODAY: 10
- NURTURE: 44
- NEEDS_INFO: 3
- LOW_PRIORITY: 18

## Cleaning: values that could not be parsed (left blank)
- email: 22
- employees: 23
- phone: 23
- state: 4

## Estimated time and dollars saved (this run)
- Manual: 88 leads x 5 min = 7.3 hours
- With tool: ~2 min review for each of the 57 leads it surfaces = 1.9 hours
- Estimated saved: 5.4 hours = about $217 at $40/hr
- **Assumptions (5 min/lead, $40/hr, 2 min review), not measurements. Replace with timings from watching a real sales rep.**

## Audit log
- 609 entries so far: every field changed (before and after), every merge, discard and tier decision.
- output/audit_log.jsonl (tamper-evident hash chain) and audit_log.csv (readable). Check it with: `python audit.py verify output/audit_log.jsonl`

## Files
- output/lead_queue.csv, follow_up_drafts.md (not sent), removed_duplicates.csv, discarded_junk.csv, audit_log.jsonl, audit_log.csv

## Discarded leads
- L-3002 (Pat Vendor): spam or vendor pitch
- L-3003 (A): no usable name
- L-3000 (Test Test): spam or vendor pitch
- L-3001 (Sam Spam): spam or vendor pitch
