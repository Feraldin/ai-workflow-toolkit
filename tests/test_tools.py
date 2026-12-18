"""Unit tests for the cleaning, triage and audit code (standard library only).

    python -m unittest discover -s tests -v
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "01-broker-submission-triage"))
sys.path.insert(0, str(ROOT / "02-lead-triage"))
sys.path.insert(0, str(ROOT / "03-extraction-eval"))

import audit  # noqa: E402
import pipeline as p  # noqa: E402
import lead_triage as lt  # noqa: E402
from extractors import rules_extract  # noqa: E402
from evaluate import mcnemar_exact, field_ok  # noqa: E402


class BrokerCleaning(unittest.TestCase):
    def test_money_formats(self):
        for raw, want in [("$4.2M", 4_200_000), ("4.2 mm", 4_200_000), ("500k", 500_000), ("$1,200,000", 1_200_000), ("2,000,000", 2_000_000)]:
            self.assertEqual(p.clean_money(raw), want, raw)
        self.assertIsNone(p.clean_money(""))
        self.assertIsNone(p.clean_money("a lot"))

    def test_booleans_unknown_is_none_not_false(self):
        self.assertIs(p.clean_bool("Yes"), True)
        self.assertIs(p.clean_bool("no"), False)
        for unknown in ("", "unknown", "N/A", "?"):
            self.assertIsNone(p.clean_bool(unknown))

    def test_phone_state_date_email(self):
        self.assertEqual(p.clean_phone("1-214-555-0142"), "(214) 555-0142")
        self.assertIsNone(p.clean_phone("555-0142"))
        self.assertEqual(p.clean_state("texas"), "TX")
        self.assertIsNone(p.clean_state("Narnia"))
        self.assertEqual(p.clean_date("Dec 15, 2026"), "2026-12-15")
        self.assertEqual(p.clean_email("  A@B.COM "), "a@b.com")
        self.assertIsNone(p.clean_email("not an email"))

    def test_name_normalization_matches_variants(self):
        self.assertEqual(p.name_key("Lone Star Dental Group LLC"), p.name_key("  LONE STAR DENTAL GROUP L.L.C. "))


class BrokerTriage(unittest.TestCase):
    base = {"industry": "Retail", "revenue": 4_000_000, "limit": 1_000_000, "state": "TX", "mfa": True, "edr": True,
            "backups": True, "incidents_3yr": 0, "records": 1000, "notes": ""}

    def route(self, **kw):
        return p.triage({**self.base, **kw})[1]

    def test_routes(self):
        self.assertEqual(self.route(), "FAST_TRACK")
        self.assertEqual(self.route(industry="Cryptocurrency"), "DECLINE")
        self.assertEqual(self.route(mfa=False, incidents_3yr=2), "DECLINE")
        self.assertEqual(self.route(revenue=75_000_000), "REFER_UNDERWRITER")
        self.assertEqual(self.route(limit=10_000_000), "REFER_UNDERWRITER")
        self.assertEqual(self.route(mfa=None), "NEEDS_INFO")
        self.assertEqual(self.route(edr=False), "STANDARD_REVIEW")

    def test_dedupe_newest_wins_and_fills_blanks(self):
        a = {"submission_id": "A", "key": "x", "state": "TX", "received": "2026-01-01", "email": "old@x.com", "phone": None}
        b = {"submission_id": "B", "key": "x", "state": "TX", "received": "2026-02-01", "email": None, "phone": "(214) 555-0142"}
        out, removed = p.dedupe([a, b])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["submission_id"], "B")
        self.assertEqual(out[0]["email"], "old@x.com")
        self.assertEqual(removed, [("A", "B")])


class LeadTriage(unittest.TestCase):
    def test_junk_detection(self):
        row = {"message": "Boost your SEO rankings today", "name": "Sam Spam", "email": "a@b.com"}
        self.assertTrue(lt.is_junk(row))
        self.assertIsNone(lt.is_junk({"message": "Need a quote", "name": "Ana Lopez", "email": "ana@x.com"}))

    def test_name_flip_and_case(self):
        self.assertEqual(lt.clean_name("Fairbanks, Riley"), "Riley Fairbanks")
        self.assertEqual(lt.clean_name("  AVERY ELLERY "), "Avery Ellery")

    def test_decision_maker_with_buying_signal_outranks_intern(self):
        hot = {"title": "CEO", "employees": 50, "industry": "Healthcare", "source": "Referral", "message": "Need pricing ASAP, policy expires",
               "demo": True, "email": "a@co.com", "phone": "(214) 555-0142"}
        cold = {"title": "Intern", "employees": 3, "industry": "Retail", "source": "Cold List", "message": "", "demo": False,
                "email": "a@gmail.com", "phone": None}
        self.assertGreater(lt.score(hot)[0], lt.score(cold)[0])
        self.assertEqual(lt.tier(hot, lt.score(hot)[0]), "CALL_TODAY")


class Extraction(unittest.TestCase):
    def test_rules_extractor_basics(self):
        t = ("Submission for Lone Star Software. They are based in Texas. Annual revenue is $4.2M. They have about 35 employees. "
             "We do not have MFA yet. EDR is deployed on every endpoint. History: one ransomware incident in 2024.")
        out = rules_extract(t)
        self.assertEqual((out["insured"], out["state"], out["revenue"], out["employees"]), ("Lone Star Software", "TX", 4_200_000, 35))
        self.assertIs(out["mfa"], False)
        self.assertIs(out["edr"], True)
        self.assertEqual(out["incidents"], 1)

    def test_known_weakness_is_documented(self):
        # The rules read this as a negative. The evaluation report lists this failure honestly.
        self.assertIs(rules_extract("We have no gaps in our MFA coverage.")["mfa"], False)

    def test_mcnemar_and_field_scoring(self):
        b, c, pv = mcnemar_exact([1, 1, 1, 0, 0, 0, 0, 0], [0, 0, 0, 1, 1, 1, 1, 1])
        self.assertEqual((b, c), (3, 5))
        self.assertAlmostEqual(pv, 0.7266, places=3)
        self.assertEqual(mcnemar_exact([1, 0], [1, 0])[2], 1.0)
        self.assertTrue(field_ok("revenue", 4_190_000, 4_200_000))
        self.assertFalse(field_ok("revenue", 3_000_000, 4_200_000))
        self.assertTrue(field_ok("state", "tx", "TX"))
        self.assertFalse(field_ok("mfa", None, True))


class AuditLog(unittest.TestCase):
    def make(self, d):
        src = Path(d) / "in.csv"
        src.write_text("a,b\n1,2\n", encoding="utf-8")
        log = audit.AuditLog(Path(d) / "log.jsonl", "test", src, {})
        log.record("R1", "clean", "phone", "2145550142", "(214) 555-0142", "standardized format")
        log.record("R2", "merge_removed", "lead", "R2", "R1", "duplicate")
        log.close([src], {"n": 2})
        return Path(d) / "log.jsonl"

    def test_intact_log_verifies(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(audit.verify(self.make(d))[0])

    def test_edited_line_detected(self):
        with tempfile.TemporaryDirectory() as d:
            path = self.make(d)
            path.write_text(path.read_text(encoding="utf-8").replace("(214) 555-0142", "(999) 999-9999"), encoding="utf-8")
            self.assertFalse(audit.verify(path)[0])

    def test_deleted_line_detected(self):
        with tempfile.TemporaryDirectory() as d:
            path = self.make(d)
            lines = path.read_text(encoding="utf-8").splitlines()
            path.write_text("\n".join(lines[:2] + lines[3:]) + "\n", encoding="utf-8")
            self.assertFalse(audit.verify(path)[0])

    def test_input_hash_is_recorded(self):
        with tempfile.TemporaryDirectory() as d:
            first = json.loads(self.make(d).read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(len(first["input_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
