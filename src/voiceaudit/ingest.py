"""Strict parsing.

Call-level damage (bad JSON, no call_id, no events list) raises InvalidCall and the pipeline
fails closed. Event-level damage (unknown type, bad field) is recorded as a problem on the
call and the event is skipped or repaired, so the remaining events are still checked: one odd
event must not hide a rule failure elsewhere in the call. Problems become INVALID_INPUT
findings, so a damaged call can never PASS.
"""
from __future__ import annotations

import hashlib
import json

from .models import Call, Event

MAX_EVENTS = 2000
MAX_TEXT = 5000
_SCALARS = (str, int, float, bool)


class InvalidCall(ValueError):
    pass


def digest(raw: str) -> str:
    return hashlib.sha256(raw.strip().encode("utf-8", "surrogatepass")).hexdigest()


def _require(cond: bool, why: str) -> None:
    if not cond:
        raise InvalidCall(why)


def _event(e, problems: list[tuple[int, str]], last: int):
    """Parse one event. Returns an Event or None (skipped); appends (seq, reason) problems.

    Reasons are fixed strings: raw field values never reach findings, so no PII can leak.
    """
    if not isinstance(e, dict):
        problems.append((-1, "event is not an object; skipped"))
        return None
    seq = e.get("seq")
    if type(seq) is not int:
        problems.append((-1, "event without integer seq; skipped"))
        return None
    if seq <= last:
        problems.append((seq, "seq not strictly increasing; event skipped"))
        return None
    kind = e.get("type")
    if kind == "utterance":
        text = e.get("text")
        if e.get("speaker") not in ("agent", "customer"):
            problems.append((seq, "unknown speaker; utterance skipped"))
            return None
        if not isinstance(text, str) or len(text) > MAX_TEXT:
            problems.append((seq, "utterance text missing or too long; skipped"))
            return None
        return Event(seq, "utterance", speaker=e["speaker"], text=text)
    if kind == "tool":
        name, status, args = e.get("name"), e.get("status"), e.get("args", {})
        if not isinstance(name, str) or not name:
            problems.append((seq, "tool event without a name; skipped"))
            return None
        if status not in ("ok", "error"):
            # Unknown outcome: keep the event (rules still see the attempt) but never as success.
            problems.append((seq, "tool status not ok/error; treated as error"))
            status = "error"
        if not isinstance(args, dict):
            problems.append((seq, "tool args not an object; args dropped"))
            args = {}
        bad = [k for k, v in args.items() if not isinstance(v, _SCALARS)]
        if bad:
            problems.append((seq, f"{len(bad)} non-scalar tool arg(s) dropped"))
            args = {k: v for k, v in args.items() if k not in bad}
        return Event(seq, "tool", name=name, status=status, args=tuple(sorted(args.items())))
    problems.append((seq, "unknown event type; skipped"))
    return None


def parse_call(raw: str) -> Call:
    try:
        doc = json.loads(raw)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise InvalidCall("not valid JSON") from exc
    _require(isinstance(doc, dict), "call must be an object")
    cid = doc.get("call_id")
    _require(isinstance(cid, str) and 0 < len(cid) <= 128 and cid.isprintable(), "bad call_id")
    items = doc.get("events")
    _require(isinstance(items, list) and 0 < len(items) <= MAX_EVENTS, "bad events list")
    events, problems, last = [], [], -1
    for e in items:
        ev = _event(e, problems, last)
        if ev is not None:
            events.append(ev)
            last = ev.seq
    return Call(cid, tuple(events), tuple(problems))
