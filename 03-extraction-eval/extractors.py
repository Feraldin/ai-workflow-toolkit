"""Two ways to turn an unstructured broker email into structured fields.

  rules_extract(text)   regex + keyword rules, no AI, free, instant
  claude_extract(text)  Claude via the Anthropic API (only runs with --live and an API key; see evaluate.py)

Both return the same dict shape so they can be scored the same way. A field the email doesn't state is None.
"""
import json
import os
import re
import urllib.request

FIELDS = ["insured", "state", "revenue", "employees", "mfa", "edr", "backups", "incidents", "limit"]
NUM_WORDS = {"zero": 0, "no": 0, "one": 1, "single": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60}
STATE_NAMES = {"texas": "TX", "california": "CA", "florida": "FL", "new york": "NY", "ohio": "OH", "washington": "WA"}
NEGATION = re.compile(r"\b(no|not|never|without|yet|planned|plan|evaluating|haven't|don't|do not)\b", re.I)
KEYWORDS = {"mfa": r"\bMFA\b|multi-factor", "edr": r"\bEDR\b|endpoint detection", "backups": r"\bbackups?\b|back up"}


def _money(s):
    m = re.search(r"\$?\s*(\d[\d,]*(?:\.\d+)?)\s*(million|mm|m|k)?\b", s, re.I)
    if not m:
        w = re.search(r"\b(one|two|three|four|five|six|seven|eight|nine)\s+million", s, re.I)
        return NUM_WORDS[w.group(1).lower()] * 1_000_000 if w else None
    n, unit = float(m.group(1).replace(",", "")), (m.group(2) or "").lower()
    return int(round(n * {"million": 1e6, "mm": 1e6, "m": 1e6, "k": 1e3, "": 1}[unit]))


def rules_extract(text):
    out = dict.fromkeys(FIELDS)
    m = re.search(r"Submission for ([A-Z][A-Za-z &.']+?)\.", text)
    out["insured"] = m.group(1).strip() if m else None
    m = re.search(r",\s*([A-Z]{2})\s+\d{5}", text)
    if m:
        out["state"] = m.group(1)
    else:
        for name, abbr in STATE_NAMES.items():
            if name in text.lower():
                out["state"] = abbr
                break
    sentences = re.split(r"(?<=[.!?])\s+", text.replace("\n", " "))
    for s in sentences:
        low = s.lower()
        if "revenue" in low:
            out["revenue"] = _money(s)
        elif re.search(r"\blimit\b|coverage", low):
            out["limit"] = _money(s)
        if re.search(r"employees|staff|people|headcount", low):
            m = re.search(r"\b(\d+)\b", s) or None
            if m:
                out["employees"] = int(m.group(1))
            else:
                w = re.search(r"\b(twenty|thirty|forty|fifty|sixty)(?:-(one|two|three|four|five|six|seven|eight|nine))?\b", low)
                if w:
                    out["employees"] = TENS[w.group(1)] + (NUM_WORDS[w.group(2)] if w.group(2) else 0)
        for field, pat in KEYWORDS.items():
            if re.search(pat, s, re.I):
                out[field] = not NEGATION.search(s)
        if "incident" in low or "claims" in low:
            m = re.search(r"\b(no|zero|one|single|two|three|\d)\b", low)
            if m:
                tok = m.group(1)
                out["incidents"] = int(tok) if tok.isdigit() else NUM_WORDS[tok]
    return out


PROMPT = """Extract these fields from the broker email below. Reply with ONLY a JSON object, no prose.
Keys: insured (string), state (2-letter US code), revenue (integer US dollars), employees (integer),
mfa, edr, backups (true only if the control is actually in place today; false if absent, planned, or being evaluated),
incidents (integer count of security incidents in the past 3 years), limit (integer US dollars requested).
Use null for anything the email does not state. Do not guess.

EMAIL:
"""


def claude_extract(text, model=None, timeout=60):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit("Set ANTHROPIC_API_KEY first (PowerShell: $env:ANTHROPIC_API_KEY = '...'). Never commit it.")
    body = {"model": model or os.environ.get("EVAL_MODEL", "claude-haiku-5-5"), "max_tokens": 300, "temperature": 0,
            "messages": [{"role": "user", "content": PROMPT + text}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(), method="POST",
                                 headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        reply = json.loads(resp.read())["content"][0]["text"]
    parsed = json.loads(re.search(r"\{.*\}", reply, re.S).group(0))
    return {f: parsed.get(f) for f in FIELDS}
