"""Generate MESSY, fully fake inbound leads for a cyber insurance sales team.

All people/companies are invented. Emails use example.com. Seeded for reproducibility.
"""
import csv
import datetime as dt
import random
from pathlib import Path

random.seed(7)
OUT = Path(__file__).parent / "data" / "leads_raw.csv"

FIRST = ["Alex", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Quinn", "Avery", "Rowan", "Skyler", "Devon", "Harper"]
LAST = ["Alder", "Brook", "Castellan", "Dunmore", "Ellery", "Fairbanks", "Gallo", "Hartwell", "Ives", "Jarrow", "Kestrel", "Lowell"]
STEMS = ["Lone Star", "Bluebonnet", "Cedar Ridge", "Summit", "Harbor", "Ironwood", "Prairie", "Northgate", "Falcon", "Keystone",
         "Pinecrest", "Cobalt", "Evergreen", "Granite", "Beacon", "Atlas", "Meridian", "Copperhead"]
KINDS = [("Dental Group", "Healthcare"), ("Logistics", "Transportation"), ("Law Firm", "Professional Services"),
         ("Manufacturing", "Manufacturing"), ("Software", "Technology"), ("Credit Union", "Financial Services"),
         ("Construction", "Construction"), ("Retail", "Retail"), ("Clinic", "Healthcare"), ("Accounting", "Professional Services")]
TITLES = ["Owner", "CEO", "CFO", "President", "Founder", "VP of Operations", "IT Director", "Office Manager",
          "Operations Manager", "Marketing Coordinator", "Intern", "Receptionist", "ciso", "Director of Finance", "Student", ""]
SOURCES = ["Web form", "web form", "Demo request", "Webinar", "Referral", "Broker email", "Cold list", "Trade show"]
MESSAGES = ["", "", "Looking for a quote, our policy renews next month.", "Need pricing for cyber coverage ASAP.",
            "We had a ransomware scare last year and our board wants coverage.", "Client contract requires cyber insurance by end of quarter.",
            "Just browsing.", "Can someone send info?", "Our current policy expires in 2 weeks, deadline is tight.",
            "Interested in your security scanning tools.", "Audit coming up, need proof of coverage."]
FREE = ["gmail.com", "yahoo.com", "outlook.com"]
STATES = ["TX", "CA", "FL", "NY", "OH", "WA", "texas", "Texas", "ca", "Florida"]


def phone():
    a, b = random.randint(200, 989), random.randint(0, 99)
    return random.choice([f"({a}) 555-01{b:02d}", f"{a}-555-01{b:02d}", f"{a}.555.01{b:02d}", ""])


TODAY = dt.date(2026, 12, 18)  # nothing is "received" in the future


def date():
    x = TODAY - dt.timedelta(days=random.randint(0, 78))  # between Oct 1 and Dec 18, 2026
    return random.choice([f"{x.month}/{x.day}/{x.year}", f"{x.year}-{x.month:02d}-{x.day:02d}",
                          f"{['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][x.month - 1]} {x.day}, {x.year}"])


rows = []
for i in range(1, 76):
    f, l = random.choice(FIRST), random.choice(LAST)
    stem, (kind, industry) = random.choice(STEMS), random.choice(KINDS)
    company = f"{stem} {kind}"
    domain = (stem + kind).lower().replace(" ", "")[:16] + ".example.com"
    email = random.choice([f"{f}.{l}@{domain}", f"{f[0]}{l}@{domain}".upper(), f" {f.lower()}@{domain} ",
                           f"{f.lower()}{l.lower()}@{random.choice(FREE)}", "not-an-email", ""])
    rows.append({
        "Lead ID": f"L-{2000 + i}", "Received": date(), "Source": random.choice(SOURCES),
        "Name": random.choice([f"{f} {l}", f"{f.upper()} {l.upper()}", f"{l}, {f}", f"  {f} {l} "]),
        "Title": random.choice(TITLES), "Company": random.choice([company, company.upper(), company + " LLC", company + ", Inc."]),
        "Email": email, "Phone": phone(), "State": random.choice(STATES), "Industry": industry,
        "Employees": random.choice(["5", "12", "40", "85", "250", "600", "1,200", "", "approx 50"]),
        "Message": random.choice(MESSAGES), "Requested Demo": random.choice(["Yes", "No", "Y", "TRUE", "false", ""]),
    })

# duplicates: same person submits twice (different source / newer message)
for src in random.sample(rows, 9):
    d = dict(src)
    d["Lead ID"] = f"L-{2000 + len(rows) + 1}"
    d["Source"] = random.choice(SOURCES)
    d["Message"] = random.choice(MESSAGES)
    rows.append(d)

# junk and vendors pitching us
junk = [("test test", "test@test.com", "asdf"), ("Sam Spam", "buy-seo@seo-deals.example.com", "Boost your SEO rankings today!!!"),
        ("Pat Vendor", "pat@leadgenpros.example.com", "We sell leads. Want to partner?"), ("a", "a@a.a", "x")]
for n, (name, email, msg) in enumerate(junk):
    rows.append({"Lead ID": f"L-{3000 + n}", "Received": date(), "Source": "Web form", "Name": name, "Title": "", "Company": "",
                 "Email": email, "Phone": "", "State": "", "Industry": "", "Employees": "", "Message": msg, "Requested Demo": "No"})

random.shuffle(rows)
OUT.parent.mkdir(exist_ok=True)
with OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print(f"Wrote {len(rows)} fake leads -> {OUT}")
