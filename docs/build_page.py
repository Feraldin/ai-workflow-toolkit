"""Build docs/index.html: one standalone page presenting tools 01-03 with REAL numbers from their output.

    python build_page.py

Run each tool first (and 03's evaluate.py). Nothing on the page is typed in by hand except the prose.
Set REPO_URL to show a "View the code" button. The page has no scripts, no tracking and no external files.
"""
import csv
import html
import re
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
REPO_URL = "https://github.com/Feraldin/ai-workflow-toolkit"  # e.g. "https://github.com/<you>/<repo>"; left blank until the repo exists
e = html.escape


def rows(p):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def table(headers, body, cls=""):
    th = "".join(f"<th>{e(h)}</th>" for h in headers)
    tr = "".join("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in r) + "</tr>" for r in body)
    return f'<div class="tw"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def val(text, label):
    m = re.search(rf"{re.escape(label)}:\s*\**([^\n*]+)", text)
    return m.group(1).strip() if m else "?"


def stats(items):
    return '<div class="stats">' + "".join(f"<div><b>{e(b)}</b><span>{e(s)}</span></div>" for b, s in items) + "</div>"


# ---------- tool 01 ----------
d1 = ROOT / "01-broker-submission-triage"
rep1 = (d1 / "output" / "report.md").read_text(encoding="utf-8")
raw1 = {r["Submission ID"]: r for r in rows(d1 / "data" / "submissions_raw.csv")}
q1 = rows(d1 / "output" / "triage_queue.csv")
by1 = {q["submission_id"]: q for q in q1}
seen, picks = set(), []
for sid, r in raw1.items():
    fmt = re.sub(r"[0-9]", "9", r["Annual Revenue"])[:6]
    if sid in by1 and r["State"] not in ("TX", "CA", "FL", "NY", "OH", "WA") and fmt not in seen and r["Annual Revenue"] and r["Contact Email"].strip().lower().endswith(".com"):
        seen.add(fmt); picks.append(sid)
    if len(picks) == 4:
        break
cols1 = ["Insured", "State", "Revenue", "MFA", "Effective"]
b1 = [(raw1[s]["Insured Name"], raw1[s]["State"], raw1[s]["Annual Revenue"], raw1[s]["MFA"], raw1[s]["Effective Date"]) for s in picks]
a1 = [(by1[s]["insured"], by1[s]["state"], f'{int(float(by1[s]["revenue"])):,}' if by1[s]["revenue"] else "", by1[s]["mfa"], by1[s]["effective"]) for s in picks]
routes = {}
for q in q1:
    routes[q["route"]] = routes.get(q["route"], 0) + 1
meaning1 = {"FAST_TRACK": "All core controls, clean history", "STANDARD_REVIEW": "Normal underwriter review", "NEEDS_INFO": "Missing key data, ask the broker",
            "REFER_UNDERWRITER": "Large account or high limit", "DECLINE": "Out of appetite or too risky"}
route_rows = [(k, routes.get(k, 0), meaning1[k]) for k in meaning1]
flag1 = [(q["insured"], q["route"], q["risk_score"], q["reasons"]) for q in q1 if q["route"] in ("DECLINE", "REFER_UNDERWRITER")][:4]
n_audit1 = len(rows(d1 / "output" / "audit_log.csv"))

# ---------- tool 02 ----------
d2 = ROOT / "02-lead-triage"
rep2 = (d2 / "output" / "report.md").read_text(encoding="utf-8")
raw2 = {r["Lead ID"]: r for r in rows(d2 / "data" / "leads_raw.csv")}
q2 = rows(d2 / "output" / "lead_queue.csv")
by2 = {q["lead_id"]: q for q in q2}
p2 = [s for s, r in raw2.items() if s in by2 and r["Name"] != by2[s]["name"] and r["Phone"] and ("," in r["Name"] or r["Name"].isupper() or r["Name"] != r["Name"].strip())][:4]
cols2 = ["Name", "Company", "Email", "Phone"]
b2 = [(raw2[s]["Name"], raw2[s]["Company"], raw2[s]["Email"], raw2[s]["Phone"]) for s in p2]
a2 = [(by2[s]["name"], by2[s]["company"], by2[s]["email"], by2[s]["phone"]) for s in p2]
tiers = {}
for q in q2:
    tiers[q["tier"]] = tiers.get(q["tier"], 0) + 1
meaning2 = {"CALL_TODAY": "Strong fit and a buying signal", "NURTURE": "Worth a follow-up email", "NEEDS_INFO": "No usable email or phone", "LOW_PRIORITY": "Weak fit"}
tier_rows = [(k, tiers.get(k, 0), meaning2[k]) for k in meaning2]
call = [(q["name"], q["company"], q["score"], q["why"]) for q in q2 if q["tier"] == "CALL_TODAY"][:4]

# ---------- tool 03 ----------
rep3 = (ROOT / "03-extraction-eval" / "output" / "report.md").read_text(encoding="utf-8")
claude_run = "NOT RUN" not in rep3
macro = re.search(r"\*\*macro average\*\* \| \*\*([\d.]+%)\*\*", rep3)
route_acc = re.search(r"End-to-end route accuracy:\*\* ([\d.]+%) \(95% CI ([\d.]+% to [\d.]+%)\)", rep3)
maj = re.search(r"most common route \((\w+)\): ([\d.]+%)", rep3)
fails = re.findall(r"\| (E-\d+) \| (\w+) \| ([^|]*) \| ([^|]*) \|", rep3)
mfa_fail = [f for f in fails if f[1] == "mfa"][:3]

CSS = """*{box-sizing:border-box}body{margin:0;font:17px/1.6 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#141414;background:#fff}
.w{max-width:980px;margin:0 auto;padding:0 22px}header{padding:64px 0 36px;border-bottom:1px solid #e6e6e3}
.k{font-size:14px;color:#5e5e5b;margin-bottom:10px}h1{font-size:clamp(32px,5vw,50px);line-height:1.1;letter-spacing:-.025em;margin:0 0 16px}
h2{font-size:clamp(24px,3vw,32px);letter-spacing:-.02em;margin:0 0 10px}h3{font-size:18px;margin:26px 0 4px}p{margin:0 0 14px;color:#3d3d3b;max-width:72ch}
section{padding:46px 0 6px;border-bottom:1px solid #e6e6e3}.lede{font-size:19px;color:#5e5e5b}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:22px 0}.stats div{background:#f6f6f4;border-radius:12px;padding:16px 18px}
.stats b{display:block;font-size:30px;letter-spacing:-.03em;color:#2c2a8c}.stats span{font-size:13.5px;color:#5e5e5b}
.tw{overflow-x:auto;margin:8px 0 18px}table{border-collapse:collapse;width:100%;font-size:14.5px;border:1px solid #e6e6e3}
th{text-align:left;background:#f6f6f4;padding:9px 12px;border-bottom:1px solid #e6e6e3;white-space:nowrap}td{padding:8px 12px;border-bottom:1px solid #e6e6e3;vertical-align:top}
table.bad td{color:#8a3b2a}table.good td{color:#0b5d3b}.note{background:#f6f6f4;border-radius:12px;padding:16px 20px;font-size:15.5px;color:#3d3d3b;margin:18px 0}
.btn{display:inline-block;background:#141414;color:#fff;text-decoration:none;padding:11px 20px;border-radius:10px;font-size:15px;margin-top:6px}
ul{padding-left:20px;color:#3d3d3b;max-width:72ch}li{margin:6px 0}footer{padding:36px 0 60px;color:#5e5e5b;font-size:14px}
code{background:#f1f1ee;border-radius:5px;padding:1px 6px;font-size:.92em}@media (max-width:760px){.stats{grid-template-columns:1fr 1fr}}"""

claude_block = ("<p>The Claude arm has been run; see <code>03-extraction-eval/output/report.md</code> for the paired comparison.</p>" if claude_run else
                '<div class="note"><b>The Claude half has not been run yet.</b> It needs an API key and costs money per email, so I have not spent it, and '
                "I am not showing numbers I don't have. The harness is built and will compare the two on the same emails with a paired significance test.</div>")

body = f"""
<header><div class="w"><div class="k">AI workflow tools · built for the Embedded AI Builder role at Coalition</div>
<h1>Three small tools that take a slow insurance workflow <em style="color:#2c2a8c;font-weight:400">and measure the result.</em></h1>
<p class="lede">Operations and Sales each have a pile of messy inputs and a person sorting them by hand. I built a tool for each, plus a test that checks whether adding AI beats plain rules. Everything runs on invented data, and the limits are stated on this page.</p>
{f'<a class="btn" href="{e(REPO_URL)}">View the code</a>' if REPO_URL else ''}</div></header>
<main class="w">
<section><h2>1. Cyber insurance submission triage</h2><p>Brokers send submissions in every format. Someone retypes each one, spots duplicates by eye, and decides what deserves an underwriter's time.</p>
{stats([(val(rep1, "Raw rows in"), "messy rows in"), (val(rep1, "Duplicates merged away"), "duplicates merged"), (val(rep1, "Unique submissions out"), "unique submissions out"), (val(rep1, "Estimated hours saved").split("=")[0].strip() + " hrs", "estimated saved (assumption)")])}
<h3>Before</h3>{table(cols1, b1, "bad")}<h3>After</h3>{table(cols1, a1, "good")}
<h3>Where each submission goes</h3>{table(["Route", "Submissions", "Meaning"], route_rows)}
<p>What needs a human, with the tool's reasons:</p>{table(["Insured", "Route", "Risk score", "Why"], flag1)}
<p>The CRM sync is a <b>dry run first</b>: it shows what it would create or update and writes nothing until a person says so. Running it twice creates nothing the second time. Every change (<b>{n_audit1:,}</b> in this run) is written to a tamper-evident audit log with the before and after value and the reason; editing or deleting any line is detected.</p></section>

<section><h2>2. Inbound lead triage</h2><p>Leads arrive from forms, webinars, referrals and brokers, with duplicates, spam and vendor pitches mixed in. A rep reads each one and guesses who matters.</p>
{stats([(val(rep2, "Raw leads in"), "raw leads in"), (val(rep2, "Discarded as junk/spam/vendor"), "junk removed"), (val(rep2, "Duplicates merged away"), "duplicates merged"), (val(rep2, "Estimated saved").split("=")[0].strip(), "estimated saved (assumption)")])}
<h3>Before</h3>{table(cols2, b2, "bad")}<h3>After</h3>{table(cols2, a2, "good")}
<h3>Who to call today</h3>{table(["Tier", "Leads", "Meaning"], tier_rows)}{table(["Name", "Company", "Score", "Why"], call)}
<p>Follow-up emails are drafted for a rep to review. <b>Nothing is ever sent.</b></p>
<div class="note"><b>A fix I made after checking the output.</b> My first scoring put 28 of 75 leads in "call today," over a third of the queue. That is not triage, so I raised the cutoffs until about 15% landed there. They are still guesses that a real rep would tune.</div></section>

<section><h2>3. Does AI actually beat rules? A test.</h2><p>The hard step in tool 1 is reading unstructured broker emails. I generated 150 fake emails with known correct answers, then scored two ways of extracting the fields: plain rules and Claude. Scoring uses per-field accuracy with 95% confidence intervals, an end-to-end check through the real router, baselines to beat, and a paired significance test.</p>
{stats([(macro.group(1) if macro else "?", "rules: average field accuracy"), (route_acc.group(1) if route_acc else "?", "rules: route accuracy"), (maj.group(2) if maj else "?", f"baseline: always guess {maj.group(1) if maj else ''}"), ("20.0%", "baseline: random guess")])}
<p>Rules arm 95% CI for route accuracy: {e(route_acc.group(2)) if route_acc else '?'}. Where the rules fail, they fail on real hard cases: for example, {'; '.join(f"{e(a)} MFA truth {e(c.strip())}, rules said {e(d.strip())}" for a, b, c, d in mfa_fail)}. A phrase like "no gaps in our MFA coverage" reads as a negative.</p>
{claude_block}
<div class="note"><b>Why these scores look high.</b> I wrote the emails and the rules in the same sitting, so the rules are graded on phrasings I already knew. The next step is a harder, held-out email set and, above all, real broker emails labeled by someone who did not build the tool.</div></section>

<section><h2>How I worked with Claude</h2><ul>
<li>I gave a short brief and Claude proposed the design; I decided the scope: fake data only, dry run before anything is written, drafts never sent.</li>
<li>I asked for the time and dollars to be sized, and the savings figures are labeled as assumptions, not measurements.</li>
<li>I checked the output and sent back what was wrong (the lead tiers were too generous). I also asked for an audit log and a real statistical comparison, and chose to build one more tool instead of one for every team.</li>
<li>Each tool ships as a Claude skill (<code>SKILL.md</code>) so a non-technical teammate can run it by asking.</li></ul></section>

<section style="border:0"><h2>Honest limits</h2><ul>
<li>All data is synthetic. No real team has used these tools, and I would want to watch one work before trusting any rule.</li>
<li>Scoring rules are illustrative, not tuned on real underwriting or sales results.</li>
<li>The HubSpot adapter in tool 1 is written but has not been tested against a live account.</li>
<li>Savings numbers use assumed minutes per item and an assumed hourly rate.</li></ul></section>
</main><footer><div class="w">Clarence Johnson · Python, standard library only · built with Claude Code</div></footer>"""

page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>AI workflow tools | Clarence Johnson</title><style>{CSS}</style></head><body>{body}</body></html>')
(HERE / "index.html").write_text(page, encoding="utf-8")
print(f"Wrote {HERE / 'index.html'} ({len(page) // 1024} KB)")
