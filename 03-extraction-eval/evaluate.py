"""Evaluate rules-based vs Claude extraction on fake broker emails with known ground truth (stdlib only).

    python generate_emails.py                 # once
    python evaluate.py                        # scores the rules arm; scores Claude only if cached predictions exist
    python evaluate.py --live --limit 150     # CALLS THE CLAUDE API (costs money, needs ANTHROPIC_API_KEY); caches results

What is measured
  1. Field accuracy per field (exact match; money within 1%), with 95% bootstrap confidence intervals.
  2. End-to-end: extracted fields go through the real router from tool 01; compare the route with the true route.
     Accuracy, per-route precision/recall/F1, macro-F1, confusion matrix.
  3. Baselines: always-predict-the-most-common-route, and uniform random guessing.
  4. Rules vs Claude on the SAME emails: McNemar exact test on paired route correctness.
"""
import argparse
import json
import random
import sys
from collections import Counter
from datetime import datetime
from math import comb
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "01-broker-submission-triage"))
from pipeline import triage  # noqa: E402
from extractors import FIELDS, claude_extract, rules_extract  # noqa: E402

OUT = HERE / "output"
ROUTES = ["FAST_TRACK", "STANDARD_REVIEW", "NEEDS_INFO", "REFER_UNDERWRITER", "DECLINE"]
BOOT_ITERS = 2000


def field_ok(field, pred, truth):
    if pred is None or truth is None:
        return pred is None and truth is None
    if field in ("revenue", "limit"):
        try:
            return abs(float(pred) - truth) <= 0.01 * truth
        except (TypeError, ValueError):
            return False
    if field in ("insured", "state"):
        return str(pred).strip().lower() == str(truth).lower()
    if field in ("mfa", "edr", "backups"):
        return pred is truth
    try:
        return int(pred) == truth
    except (TypeError, ValueError):
        return False


def route_of(pred, truth):
    r = {"industry": truth["industry"], "revenue": pred["revenue"], "limit": pred["limit"], "state": pred["state"],
         "mfa": pred["mfa"], "edr": pred["edr"], "backups": pred["backups"], "incidents_3yr": pred["incidents"],
         "records": None, "notes": ""}
    try:
        return triage(r)[1]
    except Exception:
        return "ERROR"


def boot_ci(flags, rng):
    n = len(flags)
    means = sorted(sum(flags[rng.randrange(n)] for _ in range(n)) / n for _ in range(BOOT_ITERS))
    return means[int(0.025 * BOOT_ITERS)], means[int(0.975 * BOOT_ITERS)]


def mcnemar_exact(a_ok, b_ok):
    b = sum(1 for x, y in zip(a_ok, b_ok) if x and not y)
    c = sum(1 for x, y in zip(a_ok, b_ok) if y and not x)
    n = b + c
    if n == 0:
        return b, c, 1.0
    p = min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)
    return b, c, p


def prf(true, pred):
    out = {}
    for cls in ROUTES:
        tp = sum(1 for t, p in zip(true, pred) if t == cls and p == cls)
        fp = sum(1 for t, p in zip(true, pred) if t != cls and p == cls)
        fn = sum(1 for t, p in zip(true, pred) if t == cls and p != cls)
        pr, rc = tp / (tp + fp) if tp + fp else 0.0, tp / (tp + fn) if tp + fn else 0.0
        out[cls] = (pr, rc, 2 * pr * rc / (pr + rc) if pr + rc else 0.0, sum(1 for t in true if t == cls))
    return out


def score_arm(name, preds, data, rng):
    ok = {f: [int(field_ok(f, preds[d["id"]][f], d["truth"][f])) for d in data] for f in FIELDS}
    routes = [route_of(preds[d["id"]], d["truth"]) for d in data]
    true = [d["truth_route"] for d in data]
    route_ok = [int(a == b) for a, b in zip(routes, true)]
    return {"name": name, "ok": ok, "routes": routes, "route_ok": route_ok, "prf": prf(true, routes),
            "field_ci": {f: boot_ci(ok[f], rng) for f in FIELDS}, "route_ci": boot_ci(route_ok, rng)}


def arm_section(a, n):
    L = [f"### {a['name']}", "", "| Field | Accuracy | 95% CI |", "|---|---:|---|"]
    for f in FIELDS:
        acc = sum(a["ok"][f]) / n
        lo, hi = a["field_ci"][f]
        L.append(f"| {f} | {acc:.1%} | {lo:.1%} to {hi:.1%} |")
    macro = sum(sum(a["ok"][f]) / n for f in FIELDS) / len(FIELDS)
    ra = sum(a["route_ok"]) / n
    L += [f"| **macro average** | **{macro:.1%}** | |", "", f"**End-to-end route accuracy:** {ra:.1%} (95% CI {a['route_ci'][0]:.1%} to {a['route_ci'][1]:.1%})", "",
          "| Route | Precision | Recall | F1 | True count |", "|---|---:|---:|---:|---:|"]
    L += [f"| {c} | {p:.2f} | {r:.2f} | {f:.2f} | {k} |" for c, (p, r, f, k) in a["prf"].items()]
    L += [f"| **macro-F1** | | | **{sum(v[2] for v in a['prf'].values()) / len(ROUTES):.2f}** | |", ""]
    return L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="call the Claude API for emails with no cached prediction (COSTS MONEY)")
    ap.add_argument("--limit", type=int, default=150)
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    data = json.loads((HERE / "data" / "test_emails.json").read_text(encoding="utf-8"))
    n = len(data)
    rng = random.Random(1)

    rules = {d["id"]: rules_extract(d["text"]) for d in data}
    cache_path = OUT / "claude_predictions.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    if args.live:
        todo = [d for d in data if d["id"] not in cache][:args.limit]
        print(f"Calling the Claude API for {len(todo)} emails (cached: {len(cache)}). Ctrl+C to stop; progress is saved.")
        for d in todo:
            try:
                cache[d["id"]] = claude_extract(d["text"])
            except Exception as ex:  # keep going; failures are reported, not hidden
                print(f"  {d['id']} failed: {ex}")
            cache_path.write_text(json.dumps(cache, indent=1), encoding="utf-8")
    claude_ids = [d for d in data if d["id"] in cache]
    full_claude = len(claude_ids) == n

    arms = [score_arm("Rules (regex + keywords)", rules, data, rng)]
    if claude_ids:
        sub = claude_ids
        arms.append(score_arm(f"Claude ({len(sub)} of {n} emails)", cache, sub, rng))
        arms.append(score_arm(f"Rules, same {len(sub)} emails", rules, sub, rng))

    true = [d["truth_route"] for d in data]
    maj, maj_n = Counter(true).most_common(1)[0]
    L = ["# Extraction evaluation: rules vs Claude", "", f"Run: {datetime.now():%Y-%m-%d %H:%M} | Emails: {n} (synthetic, ground truth known by construction)", "",
         "## Baselines (route accuracy to beat)", f"- Always predict the most common route ({maj}): {maj_n / n:.1%}",
         f"- Uniform random guess over {len(ROUTES)} routes: {1 / len(ROUTES):.1%} expected", "",
         "## Results", ""]
    for a in arms[:1]:
        L += arm_section(a, n)
    if claude_ids:
        m = len(claude_ids)
        L += arm_section(arms[1], m) + arm_section(arms[2], m)
        b, c, p = mcnemar_exact(arms[2]["route_ok"], arms[1]["route_ok"])
        L += ["## Rules vs Claude on the same emails (paired)", f"- Route correct for rules only: {b}; for Claude only: {c}",
              f"- McNemar exact test p-value: {p:.4f} (p < 0.05 suggests the difference is not chance)", ""]
        for f in FIELDS:
            b, c, p = mcnemar_exact(arms[2]["ok"][f], arms[1]["ok"][f])
            L.append(f"- {f}: rules-only right {b}, Claude-only right {c}, p = {p:.3f}")
        L.append("")
    else:
        L += ["## Claude arm: NOT RUN", "No cached Claude predictions found. Run `python evaluate.py --live` with ANTHROPIC_API_KEY set "
              "(this costs a small amount of money per email). Until then, only the rules arm is reported. No Claude numbers are invented.", ""]

    fails = [(d["id"], f, d["truth"][f], rules[d["id"]][f]) for d in data for f in FIELDS if not field_ok(f, rules[d["id"]][f], d["truth"][f])]
    L += ["## Where the rules arm fails (sample)", "| Email | Field | Truth | Rules said |", "|---|---|---|---|"]
    L += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in fails[:12]]
    L += ["", "## Limits of this test (read these)",
          "- The emails and the truth come from the same generator, so scores measure agreement with my assumptions, not real-world accuracy.",
          "- The rules extractor was written by me after seeing the phrasings, which flatters it. The Claude prompt was not tuned on this set.",
          f"- n = {n}. Confidence intervals are wide for rare cases. Per-route F1 for small classes is unstable.",
          "- Next step that matters most: score both arms on emails written by real brokers, labeled by a person who did not build the tool.", ""]
    (OUT / "report.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
