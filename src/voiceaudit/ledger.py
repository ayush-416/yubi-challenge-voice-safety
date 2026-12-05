"""SQLite ledger: each (call_id, content digest) is recorded exactly once."""
from __future__ import annotations

import json
import sqlite3

from .models import Result

_SCHEMA = """CREATE TABLE IF NOT EXISTS audits(
  call_id TEXT NOT NULL, digest TEXT NOT NULL, verdict TEXT NOT NULL, findings TEXT NOT NULL,
  PRIMARY KEY(call_id, digest))"""


class Ledger:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path)
        self.db.execute(_SCHEMA)

    def record(self, results: list[Result]) -> int:
        """Insert a batch atomically; replays are ignored. Returns the number of new rows."""
        rows = [(r.call_id, r.digest, r.verdict.value, json.dumps(
            [{"rule": f.rule, "severity": f.severity.name, "seq": f.seq, "detail": f.detail}
             for f in r.findings])) for r in results]
        before = self.db.total_changes
        with self.db:
            self.db.executemany("INSERT OR IGNORE INTO audits VALUES(?,?,?,?)", rows)
        return self.db.total_changes - before

    def rows(self):
        """Yield audits; a call_id seen with different content is flagged and cannot stay PASS."""
        clash = {r[0] for r in self.db.execute(
            "SELECT call_id FROM audits GROUP BY call_id HAVING COUNT(*) > 1")}
        query = "SELECT call_id, digest, verdict, findings FROM audits ORDER BY call_id, digest"
        for cid, dig, verdict, findings in self.db.execute(query):
            items = json.loads(findings)
            if cid in clash:
                items.append({"rule": "ID_CONFLICT", "severity": "WARN", "seq": -1,
                              "detail": "same call_id submitted with different content"})
                verdict = "REVIEW" if verdict == "PASS" else verdict
            yield {"call_id": cid, "digest": dig, "verdict": verdict, "findings": items}

    def close(self):
        self.db.close()
