"""Inbound lead triage + follow-up drafts for a cyber insurance sales team (stdlib only).

Stages: clean -> filter junk -> dedupe -> score -> tier -> draft follow-ups -> report.
Drafts are TEXT ONLY. Nothing is ever sent.

    python lead_triage.py
    python lead_triage.py --minutes-per-lead 5 --hourly-rate 50
"""
import argparse
import csv
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from audit import AuditLog

BASE = Path(__file__).parent
RAW = BASE / "data" / "leads_raw.csv"
OUT = BASE / "output"

STATES = {"texas": "TX", "california": "CA", "florida": "FL", "new york": "NY", "ohio": "OH", "washington": "WA"}
VALID_STATES = set(STATES.values())
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)
FREEMAIL = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com"}
DATE_FORMATS = ["%m/%d/%Y", "%Y-%m-%d", "%b %d, %Y"]
SPAM_WORDS = ["seo", "we sell leads", "partner?", "asdf", "boost your"]
GOOD_INDUSTRIES = {"healthcare", "financial services", "professional services", "technology", "manufacturing", "retail"}
SOURCE_POINTS = {"referral": 20, "broker email": 15, "demo request": 18, "webinar": 10, "trade show": 8, "web form": 5, "cold list": 0}
INTENT = ["quote", "pricing", "renew", "expires", "deadline", "ransomware", "audit", "requires", "board", "asap"]
SENIOR = ["owner", "ceo", "cfo", "ciso", "president", "founder", "vp", "director", "chief"]
JUNIOR = ["intern", "student", "receptionist", "coordinator"]


def clean_name(s):
    s = re.sub(r"\s+", " ", s or "").strip()
    if "," in s:
        last, _, first = s.partition(",")
        s = f"{first.strip()} {last.strip()}"
    return s.title()


def clean_company(s):
    s = re.sub(r"\s+", " ", s or "").strip()
    s = re.sub(r"[, ]*\b(l\.?l\.?c\.?|inc\.?|corp\.?|co\.?)$", "", s, flags=re.I)
    return s.title()


def clean_email(s):
    s = (s or "").strip().lower()
    return s if EMAIL_RE.match(s) and not s.endswith("@a.a") else None


def clean_phone(s):
    d = re.sub(r"\D", "", s or "")
    d = d[1:] if len(d) == 11 and d[0] == "1" else d
    return f"({d[:3]}) {d[3:6]}-{d[6:]}" if len(d) == 10 else None


def clean_state(s):
    s = (s or "").strip()
    s = STATES.get(s.lower(), s.upper())
    return s if s in VALID_STATES else None


def clean_int(s):
    s = (s or "").replace(",", "").strip()
    return int(s) if s.isdigit() else None


def clean_date(s):
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime((s or "").strip(), fmt).date().isoformat()
        except ValueError:
            pass
    return None


def clean_row(r):
    return {
        "lead_id": r["Lead ID"].strip(), "received": clean_date(r["Received"]), "source": r["Source"].strip().title(),
        "name": clean_name(r["Name"]), "title": r["Title"].strip().title(), "company": clean_company(r["Company"]),
        "email": clean_email(r["Email"]), "phone": clean_phone(r["Phone"]), "state": clean_state(r["State"]),
        "industry": r["Industry"].strip().title(), "employees": clean_int(r["Employees"]),
        "message": r["Message"].strip(), "demo": r["Requested Demo"].strip().lower() in {"yes", "y", "true", "1"},
    }


def is_junk(r):
    text = f"{r['message']} {r['name']} {r['email'] or ''}".lower()
    if any(w in text for w in SPAM_WORDS):
        return "spam or vendor pitch"
    if len(r["name"].replace(" ", "")) < 3:
        return "no usable name"
    return None


COLMAP = {"name": "Name", "title": "Title", "company": "Company", "email": "Email", "phone": "Phone", "state": "State",
          "industry": "Industry", "employees": "Employees", "received": "Received", "source": "Source", "demo": "Requested Demo"}


def log_cleaning(log, raw, cleaned):
    """Audit every field whose cleaned value differs from what was submitted."""
    for rr, cr in zip(raw, cleaned):
        for field, col in COLMAP.items():
            before, after = rr[col], cr[field]
            if str(after) == before or (after is None and not before.strip()) or (field == "demo" and after is False and not before.strip()):
                continue
            log.record(cr["lead_id"], "clean", field, before, after,
                       "could not parse, left blank" if after is None else "standardized format")


def dedupe(rows, log=None):
    """Same email (or name+company) = same lead. Newest wins; blanks filled; distinct messages combined."""
    groups = {}
    for r in rows:
        key = r["email"] or f"{r['name'].lower()}|{r['company'].lower()}"
        groups.setdefault(key, []).append(r)
    out, removed = [], []
    for grp in groups.values():
        grp.sort(key=lambda r: r["received"] or "", reverse=True)
        keep = dict(grp[0])
        msgs = [m for m in dict.fromkeys(g["message"] for g in grp) if m]
        keep["message"] = " | ".join(msgs)
        keep["merged_from"] = [keep["lead_id"]]
        for old in grp[1:]:
            for k, v in old.items():
                if keep.get(k) in (None, "", False) and v not in (None, "", False):
                    keep[k] = v
                    if log:
                        log.record(keep["lead_id"], "fill", k, None, v, f"blank filled from older duplicate {old['lead_id']}")
            keep["merged_from"].append(old["lead_id"])
            removed.append({"removed": old["lead_id"], "kept": keep["lead_id"]})
            if log:
                log.record(old["lead_id"], "merge_removed", "lead", old["lead_id"], keep["lead_id"],
                           "same email (or name + company); newest kept, messages combined")
        out.append(keep)
    return out, removed


def score(r):
    pts, why = 0, []
    t = r["title"].lower()
    if any(w in t for w in SENIOR):
        pts += 25; why.append("decision-maker title")
    elif any(w in t for w in JUNIOR):
        pts += 0; why.append("junior title")
    elif "manager" in t:
        pts += 12; why.append("manager")
    else:
        pts += 4
    n = r["employees"]
    if n is not None:
        if 10 <= n <= 500:
            pts += 20; why.append("target company size")
        elif n > 500:
            pts += 10; why.append("large account (route to enterprise rep)")
        else:
            pts += 8
    if r["industry"].lower() in GOOD_INDUSTRIES:
        pts += 10; why.append("good industry fit")
    sp = SOURCE_POINTS.get(r["source"].lower(), 3)
    pts += sp
    if sp >= 15:
        why.append(f"strong source ({r['source'].lower()})")
    hits = [w for w in INTENT if w in r["message"].lower()]
    if hits:
        pts += min(5 * len(hits), 20); why.append("buying signal: " + ", ".join(hits))
    if r["demo"]:
        pts += 15; why.append("asked for a demo")
    if (r["email"] or "").split("@")[-1] in FREEMAIL:
        pts -= 10; why.append("free email address")
    if not r["phone"]:
        pts -= 3
    return max(0, min(pts, 100)), why


def tier(r, pts):
    if not r["email"] and not r["phone"]:
        return "NEEDS_INFO"
    if pts >= 80:  # tuned so only ~15% of leads are "call today"; a top tier that is a third of the queue isn't triage
        return "CALL_TODAY"
    if pts >= 45:
        return "NURTURE"
    return "LOW_PRIORITY"


def draft(r):
    first = r["name"].split()[0] if r["name"] else "there"
    co = r["company"] or "your company"
    msg = r["message"].split(" | ")[0]
    ref = f' You mentioned: "{msg}"' if msg else ""
    if r["tier"] == "CALL_TODAY":
        return (f"Subject: Quick call about cyber coverage for {co}\n\nHi {first},\n\nThanks for reaching out.{ref} "
                f"I'd like to understand where you are today. Do you have 15 minutes this week? Reply with a time that works "
                f"and I'll send an invite.\n\n[Your name]")
    return (f"Subject: Cyber coverage info for {co}\n\nHi {first},\n\nThanks for your interest.{ref} "
            f"Here's a short overview of what we cover and how pricing works. If it makes sense to talk, just reply and "
            f"we'll set up a quick call.\n\n[Your name]")


def write_csv(path, rows):
    if rows:
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=str(RAW))
    ap.add_argument("--minutes-per-lead", type=float, default=5.0,
                    help="ASSUMPTION: manual minutes to read, research, rank and reply to one lead.")
    ap.add_argument("--hourly-rate", type=float, default=40.0, help="ASSUMPTION: loaded hourly cost.")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)

    with open(args.input, newline="", encoding="utf-8") as f:
        raw = list(csv.DictReader(f))
    audit = AuditLog(OUT / "audit_log.jsonl", "lead-triage", args.input, {"input": args.input})
    cleaned = [clean_row(r) for r in raw]
    log_cleaning(audit, raw, cleaned)

    discarded, usable = [], []
    for r in cleaned:
        why = is_junk(r)
        if why:
            discarded.append({"lead_id": r["lead_id"], "name": r["name"], "reason": why})
            audit.record(r["lead_id"], "discard", "lead", r["lead_id"], None, why)
        else:
            usable.append(r)

    leads, removed = dedupe(usable, audit)
    for r in leads:
        pts, why = score(r)
        r["score"], r["tier"], r["why"] = pts, tier(r, pts), "; ".join(why)
        audit.record(r["lead_id"], "route", "tier", None, r["tier"], f"score {pts}: {r['why']}")
        r["draft"] = draft(r) if r["tier"] in ("CALL_TODAY", "NURTURE") else ""
        r["merged_from"] = ",".join(r["merged_from"])
    order = {"CALL_TODAY": 0, "NURTURE": 1, "NEEDS_INFO": 2, "LOW_PRIORITY": 3}
    leads.sort(key=lambda r: (order[r["tier"]], -r["score"]))

    write_csv(OUT / "lead_queue.csv", [{k: v for k, v in r.items() if k != "draft"} for r in leads])
    write_csv(OUT / "removed_duplicates.csv", removed)
    write_csv(OUT / "discarded_junk.csv", discarded)
    drafts = [f"# Follow-up drafts (NOT SENT, review before use)\n"]
    for r in leads:
        if r["draft"]:
            drafts.append(f"## {r['tier']} | score {r['score']} | {r['name']}, {r['company']} ({r['email'] or r['phone']})\n"
                          f"Why: {r['why']}\n\n```\n{r['draft']}\n```\n")
    (OUT / "follow_up_drafts.md").write_text("\n".join(drafts), encoding="utf-8")

    tiers = Counter(r["tier"] for r in leads)
    needs_human = tiers["CALL_TODAY"] + tiers["NURTURE"] + tiers["NEEDS_INFO"]
    saved_min = (len(raw) * args.minutes_per_lead) - (needs_human * 2.0)  # 2 min to review each surfaced lead
    lines = [
        "# Lead Triage Report", "", f"Run: {datetime.now():%Y-%m-%d %H:%M}", "",
        "## Row counts", f"- Raw leads in: {len(raw)}", f"- Discarded as junk/spam/vendor: {len(discarded)}",
        f"- Duplicates merged away: {len(removed)}", f"- Unique real leads out: {len(leads)}", "",
        "## Tiers", *[f"- {k}: {v}" for k, v in sorted(tiers.items(), key=lambda kv: order[kv[0]])], "",
        "## Cleaning: values that could not be parsed (left blank)",
        *[f"- {k}: {v}" for k, v in sorted(Counter(k for r in cleaned for k in ("email", "phone", "state", "employees", "received") if r[k] is None).items())], "",
        "## Estimated time and dollars saved (this run)",
        f"- Manual: {len(raw)} leads x {args.minutes_per_lead:g} min = {len(raw) * args.minutes_per_lead / 60:.1f} hours",
        f"- With tool: ~2 min review for each of the {needs_human} leads it surfaces = {needs_human * 2 / 60:.1f} hours",
        f"- Estimated saved: {saved_min / 60:.1f} hours = about ${saved_min / 60 * args.hourly_rate:,.0f} at ${args.hourly_rate:g}/hr",
        f"- **Assumptions ({args.minutes_per_lead:g} min/lead, ${args.hourly_rate:g}/hr, 2 min review), not measurements. "
        "Replace with timings from watching a real sales rep.**", "",
        "## Audit log", f"- {audit.n} entries so far: every field changed (before and after), every merge, discard and tier decision.",
        "- output/audit_log.jsonl (tamper-evident hash chain) and audit_log.csv (readable). Check it with: `python audit.py verify output/audit_log.jsonl`", "",
        "## Files", "- output/lead_queue.csv, follow_up_drafts.md (not sent), removed_duplicates.csv, discarded_junk.csv, audit_log.jsonl, audit_log.csv", ""]
    if discarded:
        lines += ["## Discarded leads", *[f"- {d['lead_id']} ({d['name']}): {d['reason']}" for d in discarded], ""]
    (OUT / "report.md").write_text("\n".join(lines), encoding="utf-8")
    final = audit.close([OUT / n for n in ("lead_queue.csv", "follow_up_drafts.md", "removed_duplicates.csv", "discarded_junk.csv", "report.md")],
                        {"raw_leads": len(raw), "discarded": len(discarded), "merged_away": len(removed), "unique_out": len(leads)})
    print("\n".join(lines))
    print(f"\nAudit log final hash: {final}")


if __name__ == "__main__":
    main()
