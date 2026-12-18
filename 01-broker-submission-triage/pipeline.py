"""Cyber insurance broker submission triage + CRM sync (stdlib only).

Stages: ingest -> clean -> dedupe -> score/triage -> CRM sync (dry-run by default) -> report.

Usage:
    python pipeline.py                 # dry run, nothing written to the CRM
    python pipeline.py --apply         # upsert into the mock CRM (SQLite)
"""
import argparse
import csv
import re
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path

from audit import AuditLog

BASE = Path(__file__).parent
RAW = BASE / "data" / "submissions_raw.csv"
OUT = BASE / "output"

STATES = {"alabama": "AL", "california": "CA", "florida": "FL", "new york": "NY", "ohio": "OH",
          "texas": "TX", "washington": "WA"}
VALID_STATES = set(STATES.values())
SUFFIX_RE = re.compile(r"\b(l\.?l\.?c\.?|inc\.?|corp\.?|co\.?|l\.?l\.?p\.?)$", re.I)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)
DATE_FORMATS = ["%m/%d/%Y", "%Y-%m-%d", "%m-%d-%Y", "%b %d, %Y"]
WORD_NUM = {"none": 0, "zero": 0, "one": 1, "two": 2, "three": 3}
PROHIBITED = {"cryptocurrency", "gambling"}  # out of appetite
YES = {"yes", "y", "true", "1", "enabled"}
NO = {"no", "n", "false", "0", "none"}


# ---------- cleaning helpers ----------
def clean_name(s):
    s = re.sub(r"\s+", " ", s or "").strip()
    s = SUFFIX_RE.sub("", s).strip(" ,.")
    return s.title()


def name_key(s):
    return re.sub(r"[^a-z0-9]", "", clean_name(s).lower())


def clean_email(s):
    s = (s or "").strip().lower()
    return s if EMAIL_RE.match(s) else None


def clean_phone(s):
    d = re.sub(r"\D", "", s or "")
    if len(d) == 11 and d[0] == "1":
        d = d[1:]
    return f"({d[:3]}) {d[3:6]}-{d[6:]}" if len(d) == 10 else None


def clean_state(s):
    s = (s or "").strip()
    s = STATES.get(s.lower(), s.upper())
    return s if s in VALID_STATES else None


def clean_money(s):
    s = (s or "").lower().replace("$", "").replace(",", "").strip()
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(mm|m|k)?(?:\.\d+)?$", s)
    if not m:
        return None
    mult = {"mm": 1e6, "m": 1e6, "k": 1e3, None: 1}[m.group(2)]
    return int(float(m.group(1)) * mult)


def clean_int(s):
    s = (s or "").replace(",", "").strip()
    return int(s) if s.isdigit() else None


def clean_bool(s):
    s = (s or "").strip().lower()
    return True if s in YES else False if s in NO else None  # None = unknown


def clean_count(s):
    s = (s or "").strip().lower()
    return WORD_NUM[s] if s in WORD_NUM else clean_int(s)


def clean_date(s):
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime((s or "").strip(), fmt).date().isoformat()
        except ValueError:
            pass
    return None


def clean_row(r):
    return {
        "submission_id": r["Submission ID"].strip(),
        "received": clean_date(r["Received"]),
        "broker": " ".join(r["Broker"].split()).title().replace("Ins. Grp", "Insurance Group"),
        "insured": clean_name(r["Insured Name"]),
        "key": name_key(r["Insured Name"]),
        "email": clean_email(r["Contact Email"]),
        "phone": clean_phone(r["Phone"]),
        "state": clean_state(r["State"]),
        "industry": r["Industry"].strip().title(),
        "revenue": clean_money(r["Annual Revenue"]),
        "employees": clean_int(r["Employees"]),
        "records": clean_int(r["Records Count"]),
        "mfa": clean_bool(r["MFA"]), "edr": clean_bool(r["EDR"]), "backups": clean_bool(r["Backups"]),
        "incidents_3yr": clean_count(r["Prior Incidents (3yr)"]),
        "limit": clean_money(r["Limit Requested"]),
        "effective": clean_date(r["Effective Date"]),
        "notes": r["Notes"].strip(),
    }


COLMAP = {"insured": "Insured Name", "email": "Contact Email", "phone": "Phone", "state": "State", "industry": "Industry",
          "revenue": "Annual Revenue", "employees": "Employees", "records": "Records Count", "mfa": "MFA", "edr": "EDR",
          "backups": "Backups", "incidents_3yr": "Prior Incidents (3yr)", "limit": "Limit Requested", "received": "Received",
          "effective": "Effective Date", "broker": "Broker"}


def log_cleaning(log, raw, cleaned):
    """Audit every field whose cleaned value differs from what the broker sent."""
    for rr, cr in zip(raw, cleaned):
        for field, col in COLMAP.items():
            before, after = rr[col], cr[field]
            if str(after) == before or (after is None and not before.strip()):
                continue
            log.record(cr["submission_id"], "clean", field, before, after,
                       "could not parse, left blank" if after is None else "standardized format")


# ---------- dedupe ----------
def dedupe(rows, log=None):
    """Group by normalized insured name + state. Newest submission wins; its blanks are filled from older ones."""
    groups = {}
    for r in rows:
        groups.setdefault((r["key"], r["state"]), []).append(r)
    merged, removed = [], []
    for grp in groups.values():
        grp.sort(key=lambda r: r["received"] or "", reverse=True)
        keep = dict(grp[0])
        keep["merged_from"] = [keep["submission_id"]]
        for older in grp[1:]:
            for k, v in older.items():
                if keep.get(k) in (None, "") and v not in (None, ""):
                    keep[k] = v
                    if log:
                        log.record(keep["submission_id"], "fill", k, None, v,
                                   f"blank filled from older duplicate {older['submission_id']}")
            keep["merged_from"].append(older["submission_id"])
            removed.append((older["submission_id"], keep["submission_id"]))
            if log:
                log.record(older["submission_id"], "merge_removed", "submission", older["submission_id"], keep["submission_id"],
                           "same insured name + state; newest submission kept")
        merged.append(keep)
    return merged, removed


# ---------- triage ----------
def triage(r):
    """Return (score 0-100 where higher = riskier, route, reasons)."""
    reasons, score = [], 0
    if (r["industry"] or "").lower() in PROHIBITED:
        return 100, "DECLINE", [f"out of appetite: {r['industry']}"]
    for ctl in ("mfa", "edr", "backups"):
        if r[ctl] is False:
            score += 20 if ctl == "mfa" else 12
            reasons.append(f"no {ctl.upper()}")
    inc = r["incidents_3yr"] or 0
    if inc:
        score += 15 * min(inc, 3)
        reasons.append(f"{inc} prior incident(s)")
    if "non-renewed" in r["notes"].lower():
        score += 10
        reasons.append("prior carrier non-renewed")
    if (r["records"] or 0) >= 100_000:
        score += 10
        reasons.append("100k+ records held")
    if (r["industry"] or "").lower() in {"healthcare", "financial services"}:
        score += 8
        reasons.append("regulated industry")
    score = min(score, 99)

    missing = [k for k in ("revenue", "mfa", "backups", "state") if r[k] is None]
    if inc >= 2 and r["mfa"] is False:
        return score, "DECLINE", reasons + ["2+ incidents without MFA"]
    if (r["revenue"] or 0) > 50_000_000 or (r["limit"] or 0) > 5_000_000:
        return score, "REFER_UNDERWRITER", reasons + ["large account / high limit"]
    if missing:
        return score, "NEEDS_INFO", reasons + [f"missing: {', '.join(missing)}"]
    if r["mfa"] and r["edr"] and r["backups"] and inc == 0 and (r["revenue"] or 0) <= 25_000_000:
        return score, "FAST_TRACK", ["all core controls, clean history"]
    return score, "STANDARD_REVIEW", reasons


# ---------- CRM (mock, SQLite). Swap this class for a HubSpot/Salesforce adapter later. ----------
class SqliteCrm:
    FIELDS = ["insured", "email", "phone", "state", "industry", "revenue", "route", "risk_score", "broker"]

    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute(f"CREATE TABLE IF NOT EXISTS accounts (key TEXT PRIMARY KEY, {', '.join(f + ' TEXT' for f in self.FIELDS)})")

    def get(self, key):
        row = self.db.execute("SELECT * FROM accounts WHERE key=?", (key,)).fetchone()
        return dict(zip(["key"] + self.FIELDS, row)) if row else None

    def upsert(self, key, rec):
        cols = ["key"] + self.FIELDS
        self.db.execute(f"INSERT OR REPLACE INTO accounts ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                        [key] + [None if rec[f] is None else str(rec[f]) for f in self.FIELDS])

    def commit(self):
        self.db.commit()


def sync(rows, crm, apply, audit=None):
    stats, log = Counter(), []
    note = "" if apply else " (dry run: NOT written)"
    for r in rows:
        key = f"{r['key']}|{r['state']}"
        existing = crm.get(key)
        if not existing:
            action, diff = "CREATE", {}
            if audit:
                audit.record(key, "crm_create", "account", None, r["insured"], "no matching account in CRM" + note)
        else:
            diff = {f: (existing[f], str(r[f])) for f in crm.FIELDS
                    if r[f] is not None and existing[f] != str(r[f])}
            action = "UPDATE" if diff else "SKIP_UNCHANGED"
            if audit:
                for f, (old, new) in diff.items():
                    audit.record(key, "crm_update", f, old, new, "value differs from CRM" + note)
                if not diff:
                    audit.record(key, "crm_skip", "account", None, None, "identical to CRM, nothing to write")
        stats[action] += 1
        if apply and action != "SKIP_UNCHANGED":
            crm.upsert(key, r)
        log.append({"crm_key": key, "action": action, "changed_fields": ";".join(diff), "applied": apply and action != "SKIP_UNCHANGED"})
    if apply:
        crm.commit()
    return stats, log


# ---------- output ----------
def write_csv(path, rows):
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="write to the CRM (default is dry run)")
    ap.add_argument("--input", default=str(RAW))
    ap.add_argument("--crm", choices=["sqlite", "hubspot"], default="sqlite")
    ap.add_argument("--minutes-per-submission", type=float, default=12.0,
                    help="ASSUMPTION: manual minutes to read/key/triage one submission. Replace with a measured number.")
    ap.add_argument("--hourly-rate", type=float, default=45.0,
                    help="ASSUMPTION: loaded hourly cost of the person doing it manually.")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)

    with open(args.input, newline="", encoding="utf-8") as f:
        raw = list(csv.DictReader(f))
    audit = AuditLog(OUT / "audit_log.jsonl", "broker-submission-triage", args.input,
                     {"apply": args.apply, "crm": args.crm, "input": args.input})
    cleaned = [clean_row(r) for r in raw]
    log_cleaning(audit, raw, cleaned)

    # rows we can't use at all
    skipped, usable = [], []
    for r in cleaned:
        why = [m for m, bad in (("no insured name", not r["key"]), ("bad/missing state", r["state"] is None)) if bad]
        if why:
            skipped.append({"submission_id": r["submission_id"], "insured": r["insured"], "reason": "; ".join(why)})
            audit.record(r["submission_id"], "skip", "submission", r["submission_id"], None, "; ".join(why))
        else:
            usable.append(r)

    deduped, removed = dedupe(usable, audit)
    for r in deduped:
        r["risk_score"], r["route"], r["reasons"] = triage(r)
        r["reasons"] = "; ".join(r["reasons"])
        audit.record(r["submission_id"], "route", "route", None, r["route"], f"risk score {r['risk_score']}: {r['reasons']}")
        r["merged_from"] = ",".join(r["merged_from"])
    deduped.sort(key=lambda r: ({"FAST_TRACK": 0, "STANDARD_REVIEW": 1, "NEEDS_INFO": 2, "REFER_UNDERWRITER": 3, "DECLINE": 4}[r["route"]], r["risk_score"]))

    if args.crm == "hubspot":
        from hubspot_adapter import HubSpotCrm
        crm = HubSpotCrm(SqliteCrm.FIELDS)
    else:
        crm = SqliteCrm(OUT / "mock_crm.db")
    stats, log = sync(deduped, crm, args.apply, audit)

    write_csv(OUT / "triage_queue.csv", deduped)
    write_csv(OUT / "removed_duplicates.csv", [{"removed": a, "kept": b} for a, b in removed])
    write_csv(OUT / "skipped_rows.csv", skipped)
    write_csv(OUT / "crm_sync_log.csv", log)

    routes = Counter(r["route"] for r in deduped)
    blanks = Counter(k for r in cleaned for k in ("email", "phone", "revenue", "mfa", "edr", "backups", "received") if r[k] is None)
    lines = [
        "# Triage & CRM Sync Report", "",
        f"Run: {datetime.now():%Y-%m-%d %H:%M} | Mode: **{'APPLY' if args.apply else 'DRY RUN (CRM untouched)'}**", "",
        "## Row counts", f"- Raw rows in: {len(raw)}", f"- Skipped (unusable): {len(skipped)}",
        f"- Duplicates merged away: {len(removed)}", f"- Unique submissions out: {len(deduped)}", "",
        "## Triage routes", *[f"- {k}: {v}" for k, v in sorted(routes.items())], "",
        "## CRM sync", *[f"- {k}: {v}" for k, v in sorted(stats.items())], "",
        "## Cleaning: values that could not be parsed (set blank, flagged)", *[f"- {k}: {v}" for k, v in sorted(blanks.items())], "",
        "## Estimated time and dollars saved (this run)",
        f"- Manual effort: {len(raw)} submissions x {args.minutes_per_submission:g} min = {len(raw) * args.minutes_per_submission / 60:.1f} hours",
        f"- Pipeline run time: under 1 minute; human review only on NEEDS_INFO ({routes['NEEDS_INFO']}) and REFER ({routes['REFER_UNDERWRITER']}) "
        f"at {args.minutes_per_submission:g} min each = {(routes['NEEDS_INFO'] + routes['REFER_UNDERWRITER']) * args.minutes_per_submission / 60:.1f} hours",
        f"- Estimated hours saved: {(len(raw) - routes['NEEDS_INFO'] - routes['REFER_UNDERWRITER']) * args.minutes_per_submission / 60:.1f} "
        f"= about ${(len(raw) - routes['NEEDS_INFO'] - routes['REFER_UNDERWRITER']) * args.minutes_per_submission / 60 * args.hourly_rate:,.0f} at ${args.hourly_rate:g}/hr",
        f"- **These are assumptions ({args.minutes_per_submission:g} min/submission, ${args.hourly_rate:g}/hr), not measurements. "
        "Replace them with timings from watching a real team.**", "",
        "## Audit log", f"- {audit.n} entries so far: every field changed (before and after), every merge, skip, route and CRM action.",
        "- output/audit_log.jsonl (tamper-evident hash chain) and audit_log.csv (readable). Check it with: `python audit.py verify output/audit_log.jsonl`", "",
        "## Files", "- output/triage_queue.csv, removed_duplicates.csv, skipped_rows.csv, crm_sync_log.csv, audit_log.jsonl, audit_log.csv", ""]
    if skipped:
        lines += ["## Skipped rows", *[f"- {s['submission_id']}: {s['reason']}" for s in skipped], ""]
    (OUT / "report.md").write_text("\n".join(lines), encoding="utf-8")
    final = audit.close([OUT / n for n in ("triage_queue.csv", "removed_duplicates.csv", "skipped_rows.csv", "crm_sync_log.csv", "report.md")],
                        {"raw_rows": len(raw), "skipped": len(skipped), "merged_away": len(removed), "unique_out": len(deduped), "applied": args.apply})
    print("\n".join(lines))
    print(f"\nAudit log final hash: {final}")


if __name__ == "__main__":
    main()
