"""HubSpot adapter for the triage pipeline (stdlib only).

STATUS: written but NOT tested against a live HubSpot account. Shown to demonstrate the swap point.

Setup (in a HubSpot sandbox first, never production):
  1. Create a private app token with crm.objects.companies read/write.
  2. Add a custom single-line text company property named `crm_key` (our dedupe key).
  3. Add `risk_score` and `route` properties, or edit FIELDS_MAP below.
  4. Set the token:  $env:HUBSPOT_TOKEN = "..."   (never commit it)
  5. python pipeline.py --crm hubspot            # dry run: reads only, writes nothing
     python pipeline.py --crm hubspot --apply    # writes
"""
import json
import os
import urllib.request

API = "https://api.hubapi.com/crm/v3/objects/companies"
FIELDS_MAP = {"insured": "name", "phone": "phone", "state": "state", "industry": "industry",
              "revenue": "annualrevenue", "route": "route", "risk_score": "risk_score",
              "email": "email_contact", "broker": "broker"}


class HubSpotCrm:
    def __init__(self, fields):
        self.fields = fields
        self.token = os.environ.get("HUBSPOT_TOKEN")
        if not self.token:
            raise SystemExit("Set HUBSPOT_TOKEN first (use a sandbox account).")
        self._ids = {}

    def _call(self, method, url, body=None):
        req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body else None,
                                     headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read() or b"{}")

    def get(self, key):
        props = list(FIELDS_MAP.values())
        res = self._call("POST", API + "/search", {
            "filterGroups": [{"filters": [{"propertyName": "crm_key", "operator": "EQ", "value": key}]}],
            "properties": props, "limit": 1})
        if not res.get("results"):
            return None
        hit = res["results"][0]
        self._ids[key] = hit["id"]
        out = {"key": key}
        for ours, theirs in FIELDS_MAP.items():
            out[ours] = hit["properties"].get(theirs)
        return out

    def upsert(self, key, rec):
        props = {theirs: str(rec[ours]) for ours, theirs in FIELDS_MAP.items() if rec.get(ours) is not None}
        props["crm_key"] = key
        if key in self._ids:
            self._call("PATCH", f"{API}/{self._ids[key]}", {"properties": props})
        else:
            self._call("POST", API, {"properties": props})

    def commit(self):
        pass
