"""Strict parsing. Anything malformed raises, and the pipeline fails closed."""
from __future__ import annotations

import hashlib
import json

from .models import Call, Event

MAX_EVENTS = 2000
MAX_TEXT = 5000


class InvalidCall(ValueError):
    pass


def digest(raw: str) -> str:
    return hashlib.sha256(raw.strip().encode("utf-8", "surrogatepass")).hexdigest()


def _require(cond: bool, why: str) -> None:
    if not cond:
        raise InvalidCall(why)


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
    events, last = [], -1
    for e in items:
        _require(isinstance(e, dict), "event must be an object")
        seq = e.get("seq")
        _require(type(seq) is int and seq > last, "seq must strictly increase")
        last = seq
        if e.get("type") == "utterance":
            text = e.get("text")
            _require(e.get("speaker") in ("agent", "customer"), "unknown speaker")
            _require(isinstance(text, str) and len(text) <= MAX_TEXT, "bad text")
            events.append(Event(seq, "utterance", speaker=e["speaker"], text=text))
        elif e.get("type") == "tool":
            args = e.get("args", {})
            _require(isinstance(e.get("name"), str) and bool(e["name"]), "tool needs a name")
            _require(e.get("status") in ("ok", "error"), "tool status must be ok or error")
            _require(isinstance(args, dict) and all(
                isinstance(v, (str, int, float, bool)) for v in args.values()), "args must be scalars")
            events.append(Event(seq, "tool", name=e["name"], status=e["status"],
                                args=tuple(sorted(args.items()))))
        else:
            raise InvalidCall("unknown event type")
    return Call(cid, tuple(events))
