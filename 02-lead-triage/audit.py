"""Tamper-evident audit log (stdlib only). Same file is used by both tools.

Every change a tool makes is one line in output/audit_log.jsonl:
  who/what/when, the record id, the field, the BEFORE value, the AFTER value, and the reason.
Each line includes the hash of the previous line (a hash chain), so editing, deleting or reordering any line
is detectable. The first line records the SHA-256 of the input file; the last records the SHA-256 of every output.

Verify a log:   python audit.py verify output/audit_log.jsonl
Honest limit: a hash chain proves the log wasn't edited after the fact. Someone who can rewrite the whole file
and recompute every hash could still forge it. For real assurance, store the final hash somewhere separate.
"""
import csv
import hashlib
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class AuditLog:
    def __init__(self, path, tool, input_file, args):
        self.path = Path(path)
        self.run_id = uuid.uuid4().hex[:12]
        self.prev, self.n, self.lines = GENESIS, 0, []
        self._add({"event": "run_start", "tool": tool, "input_file": str(input_file), "input_sha256": sha256_file(input_file), "args": args})

    def _add(self, body):
        body = {"seq": self.n, "run_id": self.run_id, "time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **body, "prev_hash": self.prev}
        digest = hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()
        body["hash"] = digest
        self.prev, self.n = digest, self.n + 1
        self.lines.append(body)

    def record(self, record_id, action, field, before, after, reason):
        """action examples: clean, fill, merge_removed, skip, route, crm_create, crm_update, crm_skip"""
        self._add({"event": "change", "record_id": record_id, "action": action, "field": field,
                   "before": before, "after": after, "reason": reason})

    def close(self, output_files, summary):
        self._add({"event": "run_end", "summary": summary,
                   "outputs_sha256": {Path(p).name: sha256_file(p) for p in output_files if Path(p).exists()}})
        self.path.write_text("\n".join(json.dumps(x, sort_keys=True, default=str) for x in self.lines) + "\n", encoding="utf-8")
        with self.path.with_suffix(".csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["seq", "time", "record_id", "action", "field", "before", "after", "reason"])
            for x in self.lines:
                if x["event"] == "change":
                    w.writerow([x["seq"], x["time"], x["record_id"], x["action"], x["field"], x["before"], x["after"], x["reason"]])
        return self.prev


def verify(path):
    prev, n = GENESIS, 0
    for i, line in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines()):
        x = json.loads(line)
        claimed = x.pop("hash")
        if x["prev_hash"] != prev or x["seq"] != i:
            return False, f"chain broken at line {i + 1} (missing, reordered or edited line)"
        if hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest() != claimed:
            return False, f"line {i + 1} was edited"
        prev, n = claimed, n + 1
    return True, f"OK: {n} entries, chain intact, final hash {prev[:16]}..."


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "verify":
        ok, msg = verify(sys.argv[2])
        print(msg)
        sys.exit(0 if ok else 1)
    print(__doc__)
