# Inbound Lead Triage & Follow-up Drafts (Sales)

**Portfolio sample. All data is fake (invented people and companies, example.com emails, 555-01xx phones).**

## Case study
- **Problem:** inbound leads arrive from web forms, webinars, referrals and brokers in messy formats, with duplicates, spam and vendors mixed in. A rep reads each one, guesses who matters, and writes replies by hand.
- **Built:** a Python tool that cleans leads, drops junk, merges duplicates, scores each one with plain-English reasons, tiers them (`CALL_TODAY`, `NURTURE`, `NEEDS_INFO`, `LOW_PRIORITY`), and drafts follow-up emails for the top tiers.
- **Safety:** drafts are text only. Nothing is ever sent. A human reviews every draft.
- **Impact (estimated, fake data):** the report sizes hours and dollars saved from labeled assumptions. Replace them with timings from a real rep.
- **Next:** watch a real sales rep work their queue, tune the scoring weights with them, connect to a CRM (same adapter pattern as the broker pipeline), and use Claude to write the drafts instead of templates.

## Run it (tested on Python 3.13, nothing to install)
```
python generate_sample_leads.py
python lead_triage.py
```
Outputs land in `output/`; start with `output/report.md`.

## Honest limits
- Scoring weights are illustrative, not tuned on real conversion data.
- Draft emails are simple templates, which a Claude skill can improve (see `SKILL.md`).
- No real sales team has used this yet.
