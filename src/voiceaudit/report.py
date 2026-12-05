"""JSON summary and a static, dependency-free HTML dashboard."""
from __future__ import annotations

import json
from collections import Counter
from html import escape
from pathlib import Path

SHOWN = 200


def write_reports(ledger, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    verdicts, rules, flagged = Counter(), Counter(), []
    with (out / "findings.jsonl").open("w", encoding="utf-8") as fh:
        for row in ledger.rows():
            verdicts[row["verdict"]] += 1
            rules.update(f["rule"] for f in row["findings"])
            if row["verdict"] != "PASS":
                fh.write(json.dumps(row) + "\n")
                if len(flagged) < SHOWN or row["verdict"] == "FAIL":
                    flagged.append(row)
                    flagged.sort(key=lambda r: (r["verdict"] != "FAIL", r["call_id"]))
                    del flagged[SHOWN:]
    summary = {"calls": sum(verdicts.values()), "verdicts": dict(sorted(verdicts.items())),
               "rules": dict(sorted(rules.items()))}
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (out / "dashboard.html").write_text(_html(summary, flagged), encoding="utf-8")
    return summary


def _table(head, rows):
    cells = "".join("<tr>%s</tr>" % "".join(f"<td>{escape(str(c))}</td>" for c in r) for r in rows)
    return "<table><tr>%s</tr>%s</table>" % ("".join(f"<th>{h}</th>" for h in head), cells)


def _html(summary, flagged):
    cases = [(r["verdict"], r["call_id"], "; ".join(
        f'{f["rule"]} @{f["seq"]}: {f["detail"]}' for f in r["findings"])) for r in flagged]
    return ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            "<title>Voice Audit</title><style>body{font:14px system-ui;margin:24px;max-width:1100px}"
            "table{border-collapse:collapse;margin:12px 0 28px;width:100%}td,th{border-bottom:1px solid #ddd;"
            "padding:6px 10px;text-align:left}</style><h1>Voice Agent Safety Audit</h1>"
            f"<p>{summary['calls']} calls audited</p><h2>Verdicts</h2>"
            + _table(["Verdict", "Calls"], summary["verdicts"].items())
            + "<h2>Findings by rule</h2>" + _table(["Rule", "Count"], summary["rules"].items())
            + f"<h2>Flagged calls (first {SHOWN}, failures first)</h2>"
            + _table(["Verdict", "Call", "Evidence"], cases))
