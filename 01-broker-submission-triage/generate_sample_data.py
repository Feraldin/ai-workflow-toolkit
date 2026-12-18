"""Generate a realistic, MESSY, fully fake cyber-insurance submission export.

All companies, emails and phone numbers are invented (example.com / 555-01xx).
Seeded so results are reproducible.
"""
import csv
import datetime as dt
import random
from pathlib import Path

random.seed(42)
OUT = Path(__file__).parent / "data" / "submissions_raw.csv"

STEMS = ["Lone Star", "Bluebonnet", "Mesa", "Cedar Ridge", "Summit", "Harbor", "Ironwood", "Prairie",
         "Northgate", "Riverbend", "Falcon", "Sagebrush", "Keystone", "Pinecrest", "Redline", "Cobalt",
         "Evergreen", "Granite", "Beacon", "Orchard", "Willow Creek", "Atlas", "Copperhead", "Meridian"]
KINDS = [("Dental Group", "Healthcare"), ("Logistics", "Transportation"), ("Law Firm", "Professional Services"),
         ("Manufacturing", "Manufacturing"), ("Software", "Technology"), ("Realty", "Real Estate"),
         ("Credit Union", "Financial Services"), ("Construction", "Construction"),
         ("Staffing", "Professional Services"), ("Retail", "Retail"), ("Clinic", "Healthcare"),
         ("Crypto Exchange", "Cryptocurrency"), ("Online Casino", "Gambling"), ("Accounting", "Professional Services")]
SUFFIXES = ["LLC", "Inc", "Inc.", "L.L.C.", "Corp", "Co.", "LLP", ""]
BROKERS = ["Acme Risk Partners", "acme risk partners", "Brightline Brokers", "Delta Insurance Group", "Delta Ins. Grp"]
STATES = [("TX", "Texas"), ("CA", "California"), ("FL", "Florida"), ("NY", "New York"), ("OH", "Ohio"), ("WA", "Washington")]
YES = ["Yes", "Y", "yes", "TRUE", "true", "1", "Enabled"]
NO = ["No", "N", "no", "FALSE", "false", "0", "None"]


def money(n):
    return random.choice([f"${n:,.0f}", f"{n:,.0f}", f"${n/1e6:.1f}M", f"{n/1e6:.1f} mm", f"{n/1e3:.0f}k", f"${n:,.0f}.00"])


MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
TODAY = dt.date(2026, 12, 18)  # nothing is "received" in the future


def fmt_date(x):
    """Same date, written one of four messy ways."""
    return random.choice([f"{x.month}/{x.day}/{x.year}", f"{x.year}-{x.month:02d}-{x.day:02d}", f"{x.month:02d}-{x.day:02d}-{x.year}",
                          f"{MONTHS[x.month - 1]} {x.day}, {x.year}"])


def received_date():
    return TODAY - dt.timedelta(days=random.randint(0, 78))  # between Oct 1 and Dec 18, 2026


def phone():
    a, b = random.randint(200, 989), random.randint(100, 199)
    return random.choice([f"({a}) 555-01{b % 100:02d}", f"{a}-555-01{b % 100:02d}", f"{a}.555.01{b % 100:02d}", f"1{a}55501{b % 100:02d}", ""])


def yn(p_yes, p_blank=0.08):
    r = random.random()
    if r < p_blank:
        return random.choice(["", "unknown", "N/A", "?"])
    return random.choice(YES) if random.random() < p_yes else random.choice(NO)


rows = []
for i in range(1, 91):
    stem, (kind, industry) = random.choice(STEMS), random.choice(KINDS)
    st_abbr, st_full = random.choice(STATES)
    name = f"{stem} {kind}"
    suffix = random.choice(SUFFIXES)
    domain = (stem + kind).lower().replace(" ", "")[:18] + ".example.com"
    revenue = int(random.choice([8e5, 2e6, 4.5e6, 9e6, 18e6, 32e6, 75e6, 140e6]) * random.uniform(0.7, 1.3))
    rec = received_date()
    rows.append({
        "Submission ID": f"SUB-{1000 + i}",
        "Received": fmt_date(rec),
        "Broker": random.choice(BROKERS),
        "Insured Name": random.choice([name, name.upper(), name.lower(), f"  {name}  "]) + (" " + suffix if suffix else ""),
        "Contact Email": random.choice([f"it@{domain}", f"IT@{domain.upper()}", f" it@{domain} ", f"ops@{domain}", "not an email", ""]),
        "Phone": phone(),
        "State": random.choice([st_abbr, st_full, st_abbr.lower()]),
        "Industry": random.choice([industry, industry.lower(), industry.upper()]),
        "Annual Revenue": random.choice([money(revenue)] * 9 + [""]),
        "Employees": random.choice([str(max(3, revenue // 140000)), f"{max(3, revenue // 140000):,}", "", "approx 50"]),
        "Records Count": random.choice([str(random.choice([500, 5000, 25000, 120000, 800000])), "", "unknown"]),
        "MFA": yn(0.75), "EDR": yn(0.6), "Backups": yn(0.8),
        "Prior Incidents (3yr)": random.choice(["0"] * 6 + ["1", "2", "3", "none", "one", ""]),
        "Limit Requested": random.choice(["$1,000,000", "1M", "$2M", "2,000,000", "5M", "$10M", "500k", ""]),
        "Effective Date": fmt_date(rec + dt.timedelta(days=random.randint(15, 150))),  # always after it was received
        "Notes": random.choice(["", "", "renewal", "NEW - rush", "prior carrier non-renewed", "ransomware 2024, remediated"]),
    })

# Inject duplicates: same insured resubmitted by another broker / re-sent with fixes
for src in random.sample(rows, 12):
    dup = dict(src)
    dup["Submission ID"] = f"SUB-{1000 + len(rows) + 1}"
    dup["Broker"] = random.choice(BROKERS)
    dup["Insured Name"] = random.choice([src["Insured Name"].strip().rstrip("."), src["Insured Name"].replace("LLC", "L.L.C.")])
    if random.random() < 0.5:
        dup["MFA"] = "Yes"  # updated answer
    rows.append(dup)

random.shuffle(rows)
OUT.parent.mkdir(exist_ok=True)
with OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print(f"Wrote {len(rows)} fake rows -> {OUT}")
