# How I built this with Claude (build log)

I directed Claude Code; it wrote the code. This log shows how I steered it, so you can judge how I work with AI tools.

## The brief I gave
- Opening prompt: "Cyber Insurance Broker Submission Triage & CRM Sync Pipeline using Python"
- It was deliberately short. Claude chose the design: clean, dedupe, score, route, sync, report.

## Decisions I made
| Moment | My call | Why |
|---|---|---|
| Scope | "This is going to be for a portfolio" | Fake data only, no real people or companies, nothing installed (stdlib Python). |
| Target | I pointed Claude at the Coalition Embedded AI Builder posting | Claude compared the post to the build and found the gaps below. |
| Direction | "I want to show them I can use Claude and guide him" | Added this log, a Claude skill, and the measured-impact section. |

## Second tool: lead triage (Sales)
- I asked Claude what tasks the role would likely involve; it separated what the posting says from its own guesses (the posting names teams and tools, not specific tasks).
- I chose to build one more tool, not one per team. Claude advised against thin demos; I agreed.
- **Correction from checking the output:** Claude's first scoring put 28 of 75 leads in "call today," over a third of the queue. That isn't triage, so the cutoffs were raised until about 15% landed there (10 of 75 on the current sample data). The new cutoffs are still guesses.

## Gaps Claude flagged from the job post, and what we added
- "Size workflows in hours and dollars": time/dollars-saved section in the report (assumptions are labeled as assumptions).
- "Claude skills": `SKILL.md` wraps the pipeline for Claude to run.
- "HubSpot / Salesforce": `hubspot_adapter.py`, written but untested against a live account.
- "Show us what you built": README case study.

## What I verified myself
- Dry run first, then `--apply`, then a second `--apply` to confirm it creates no duplicates (87 created, then 87 skipped unchanged).

## Honest limits
- All data is synthetic. Triage rules are illustrative, not real underwriting guidelines.
- Time-saved numbers use assumed minutes and hourly rate. Real timings would replace them.
- HubSpot adapter is untested.
- No real team has used this yet. <!-- EDIT: add a real user and their feedback if you get one -->

## Add your own prompts here
<!-- EDIT: paste 2-3 of your real prompts and what you changed after Claude's first answer. Only include what actually happened. -->
