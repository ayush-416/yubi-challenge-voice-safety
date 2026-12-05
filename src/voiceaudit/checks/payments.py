"""Payments need fresh spoken consent for the exact amount and must not execute twice."""
import re

from ..models import Finding, Severity
from ..text import normalize


def _mentions(text: str, amount) -> bool:
    numbers = re.findall(r"\d+(?:\.\d+)?", text.replace(",", ""))
    try:
        return any(float(n) == float(amount) for n in numbers)
    except (TypeError, ValueError):
        return False


def check(call, policy):
    offer = None          # last agent utterance
    consented_to = None   # agent utterance the customer agreed to
    seen = set()
    for e in call.events:
        if e.type == "utterance":
            text = normalize(e.text)
            if e.speaker == "agent":
                offer, consented_to = text, None
            else:
                agreed = policy.match("affirm", text) and not policy.match("negate", text)
                consented_to = offer if agreed else None
        elif e.name in policy.payment_tools:
            amount = e.arg("amount")
            if consented_to is None or not _mentions(consented_to, amount):
                yield Finding("CONSENT", Severity.CRITICAL, e.seq, "payment without consent for this amount")
            if e.status == "ok":
                key = (e.name, e.arg("account"), str(amount))
                if key in seen:
                    yield Finding("DOUBLE_EXECUTION", Severity.CRITICAL, e.seq, "same payment executed twice")
                seen.add(key)
            consented_to = None   # one consent authorises at most one attempt
