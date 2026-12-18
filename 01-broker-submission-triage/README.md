# Cyber Insurance Broker Submission Triage & CRM Sync

**Portfolio sample. All data is fake (invented companies, example.com emails, 555-01xx phones).**

Brokers send submissions in messy formats. This pipeline turns a raw export into a ranked underwriting queue and syncs it to a CRM, with a full audit report.

## Case study
- **Problem:** brokers email submissions in inconsistent formats; someone retypes them, spots duplicates by eye, and decides what's worth an underwriter's time.
- **Built:** a pipeline that cleans, dedupes, triages and syncs, with a dry-run-first workflow and an audit report. Also a Claude skill (`SKILL.md`) and a HubSpot adapter (untested).
- **Impact (estimated, on fake data):** the report sizes hours and dollars saved from labeled assumptions; swap in measured timings from a real team.
- **Next:** watch a real broker or ops team do the task, replace the assumptions, tune the triage rules with an underwriter.
- **How it was built:** see [BUILD_LOG.md](../BUILD_LOG.md).

## What it does
1. **Clean**: names, emails, phones, states, money (`$4.2M`, `4.2 mm`, `500k`), yes/no variants, 4 date formats.
2. **Dedupe**: same insured resubmitted by another broker is merged (newest wins, blanks filled from older).
3. **Triage**: risk score plus a route: `FAST_TRACK`, `STANDARD_REVIEW`, `NEEDS_INFO`, `REFER_UNDERWRITER`, `DECLINE`, each with plain-English reasons.
4. **CRM sync**: create/update/skip by account key. **Dry run by default**; `--apply` writes.
5. **Report**: row counts before/after, what was merged, skipped, or blank, and why.

## Run it (tested on Python 3.13, nothing to install)
```
python generate_sample_data.py
python pipeline.py            # dry run
python pipeline.py --apply    # writes output/mock_crm.db
```
Outputs land in `output/`.

## Notes
- The CRM is a local SQLite stand-in. `SqliteCrm` is the only class to replace for HubSpot/Salesforce.
- Triage rules are illustrative, not real underwriting guidelines. Thresholds live in `triage()` and are easy to change per client.

