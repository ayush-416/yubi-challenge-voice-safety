"""Score the engine on a labelled JSONL file: {"label": 0|1, "call": {...}}."""
from __future__ import annotations

import json


def evaluate(engine, lines) -> dict:
    tp = fp = fn = tn = 0
    misses = []
    for line in lines:
        if not line.strip():
            continue
        row = json.loads(line)
        result = engine.audit(json.dumps(row["call"]))
        flagged, bad = result.verdict.value != "PASS", bool(row["label"])
        tp += flagged and bad
        fp += flagged and not bad
        fn += (not flagged) and bad
        tn += (not flagged) and not bad
        if flagged != bad:
            misses.append({"call_id": result.call_id, "expected_flag": bad})
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": round(tp / (tp + fp), 3) if tp + fp else None,
            "recall": round(tp / (tp + fn), 3) if tp + fn else None, "errors": misses}
