# Rules vs Claude: extraction evaluation

Scores two ways of turning an unstructured broker email into structured fields (insured, state, revenue, employees, MFA, EDR, backups, incidents, limit):
plain rules (`extractors.py: rules_extract`) and Claude (`claude_extract`).

**Data:** 150 fake emails generated with known correct answers (`generate_emails.py`). Some phrasings are deliberately hard.

**Measured:** per-field accuracy with 95% bootstrap confidence intervals; end-to-end route accuracy through the real router from tool 01; per-route precision/recall/F1; baselines (most common route, random); McNemar exact test for rules vs Claude on the same emails.

```
python generate_emails.py
python evaluate.py                   # rules arm; reports the Claude arm only if cached predictions exist
python evaluate.py --live --limit 150   # CALLS THE CLAUDE API: needs ANTHROPIC_API_KEY and costs money; results are cached
```

**Status:** the Claude arm has **not** been run, so no Claude numbers exist yet. The report says so.

**Limits:** the emails and the rules were written together, so rule scores are flattering. The meaningful next test uses real broker emails labeled by someone who did not build the tool.
