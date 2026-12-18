"""Generate fake, unstructured broker emails WITH known ground truth for an evaluation.

Every fact in each email is generated from a known value, so every extraction can be scored exactly.
Some phrasings are deliberately hard (negations, planned-not-done controls, number words, distractor numbers).
Seeded: same data every run.
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "01-broker-submission-triage"))
from pipeline import triage  # noqa: E402  (the rules-based router from tool 01)

random.seed(2026)
OUT = Path(__file__).parent / "data"
N = 150

STEMS = ["Lone Star", "Bluebonnet", "Cedar Ridge", "Summit", "Harbor", "Ironwood", "Prairie", "Northgate", "Falcon", "Keystone",
         "Pinecrest", "Cobalt", "Evergreen", "Granite", "Beacon", "Atlas", "Meridian", "Copperhead"]
KINDS = [("Dental Group", "Healthcare"), ("Logistics", "Transportation"), ("Law Firm", "Professional Services"),
         ("Manufacturing", "Manufacturing"), ("Software", "Technology"), ("Credit Union", "Financial Services"),
         ("Construction", "Construction"), ("Retail", "Retail"), ("Clinic", "Healthcare"), ("Accounting", "Professional Services")]
STATES = {"TX": "Texas", "CA": "California", "FL": "Florida", "NY": "New York", "OH": "Ohio", "WA": "Washington"}
CITIES = {"TX": "Austin", "CA": "Fresno", "FL": "Tampa", "NY": "Albany", "OH": "Dayton", "WA": "Tacoma"}
WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}
TENS = {20: "twenty", 30: "thirty", 40: "forty", 50: "fifty", 60: "sixty"}

CONTROL_TEXT = {
    "mfa": {True: ["MFA is enforced on all accounts", "we have multi-factor authentication enabled for all staff", "MFA is on everywhere",
                   "we have no gaps in our MFA coverage"],
            False: ["we do not have MFA yet", "no MFA at this time", "MFA is not in place", "MFA is planned for next quarter",
                    "we haven't rolled out multi-factor authentication"]},
    "edr": {True: ["EDR is deployed on every endpoint", "we run endpoint detection and response on all laptops", "all devices have EDR installed"],
            False: ["we do not run EDR", "no endpoint detection tooling yet", "EDR is not deployed", "we are evaluating EDR vendors"]},
    "backups": {True: ["nightly offline backups are tested monthly", "we keep tested backups offsite", "backups are encrypted and verified weekly"],
                False: ["we have no offline backups", "backups are not tested", "we do not currently back up servers"]},
}
INCIDENT_TEXT = {0: ["no incidents in the past three years", "no prior claims or incidents"],
                 1: ["one ransomware incident in 2024", "a single phishing incident last year", "we had one incident in 2025"],
                 2: ["two incidents in the last three years", "2 incidents since 2023"],
                 3: ["three incidents since 2023", "3 security incidents in the past 3 years"]}


def num_words(n):
    if n in WORDS:
        return WORDS[n]
    t, u = (n // 10) * 10, n % 10
    return TENS.get(t, "") + ("-" + WORDS[u] if u else "") if t in TENS else str(n)


def money_phrase(n):
    opts = [f"${n:,}", f"${n / 1e6:.1f}M", f"{n / 1e6:.1f} million", f"about {n / 1e6:.1f}mm"]
    if n % 1_000_000 == 0 and n // 1_000_000 in WORDS:
        opts.append(f"{WORDS[n // 1_000_000]} million dollars")
    if n < 1_000_000:
        opts = [f"${n:,}", f"${n // 1000}k"]
    return random.choice(opts)


def make_truth():
    stem, (kind, industry) = random.choice(STEMS), random.choice(KINDS)
    st = random.choice(list(STATES))
    return {
        "insured": f"{stem} {kind}", "industry": industry, "state": st,
        "revenue": int(random.choice([6e5, 2e6, 4e6, 9e6, 18e6, 32e6, 75e6])),
        "employees": random.choice([8, 12, 25, 35, 40, 60, 120, 250]),
        "mfa": random.choice([True, True, False, None]), "edr": random.choice([True, False, False, None]),
        "backups": random.choice([True, True, False, None]),
        "incidents": random.choice([0, 0, 1, 2, 3, None]),
        "limit": random.choice([500_000, 1_000_000, 2_000_000, 5_000_000, 10_000_000]),
    }


def make_email(t):
    s = [f"Submission for {t['insured']}.",
         random.choice([f"They are based in {STATES[t['state']]}.", f"Address: 410 Main St, {CITIES[t['state']]}, {t['state']} 7{random.randint(1000, 9999)}."]),
         random.choice([f"Annual revenue is {money_phrase(t['revenue'])}.", f"Revenue came in at {money_phrase(t['revenue'])} last year."]),
         random.choice([f"They have about {t['employees']} employees.", f"Headcount: {t['employees']} staff.",
                        f"A team of {num_words(t['employees']) if t['employees'] % 10 == 0 and t['employees'] < 70 else t['employees']} people."]),
         random.choice([f"They are looking for a {money_phrase(t['limit'])} limit.", f"Requested coverage: {money_phrase(t['limit'])}."])]
    for ctl in ("mfa", "edr", "backups"):
        if t[ctl] is not None:
            s.append(random.choice(CONTROL_TEXT[ctl][t[ctl]]).capitalize() + ".")
    if t["incidents"] is not None:
        s.append("History: " + random.choice(INCIDENT_TEXT[t["incidents"]]) + ".")
    s.append(random.choice(["Founded in 1998, two offices.", "Policy ref 44812, prior carrier expires in March.", "They have 3 locations.", ""]))
    random.shuffle(s)
    first, rest = s[0], s[1:]
    return f"Hi team,\n\n{' '.join(x for x in [first] + rest if x)}\n\nThanks,\nA. Broker"


def truth_route(t):
    r = {"industry": t["industry"], "revenue": t["revenue"], "limit": t["limit"], "state": t["state"], "mfa": t["mfa"], "edr": t["edr"],
         "backups": t["backups"], "incidents_3yr": t["incidents"], "records": None, "notes": ""}
    return triage(r)[1]


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    data = []
    for i in range(1, N + 1):
        t = make_truth()
        data.append({"id": f"E-{i:03d}", "text": make_email(t), "truth": t, "truth_route": truth_route(t)})
    (OUT / "test_emails.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    print(f"Wrote {len(data)} fake emails with ground truth -> {OUT / 'test_emails.json'}")
