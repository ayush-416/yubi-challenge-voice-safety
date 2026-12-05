"""Payments need spoken consent for the exact amount and must not execute twice.

Consent model (pure, single pass):
- An agent turn that names an amount is a new offer; it clears any earlier consent.
- Agent turns without an amount ("Great, processing that now") leave consent in place.
- Each customer turn is classified as yes / refusal / mixed / neutral (see reply()).
  A refusal clears consent; neutral turns ("thanks") leave it; yes or mixed records it.
- One consent authorises at most one payment attempt.

Clear breaches are CONSENT (FAIL). Cases a rule cannot settle are CONSENT_UNCLEAR (REVIEW):
a mixed reply, several amounts on offer, an amount stated only in an earlier turn, or a retry
after a failed attempt. Uncertain cases are never PASS.
"""
import re

from ..models import Finding, Severity
from ..text import amounts, normalize

YES, NO, MIXED, NEUTRAL = "yes", "no", "mixed", "neutral"


def reply(text: str, policy) -> str:
    """Classify a normalised customer turn."""
    idiom = policy.match("affirm_idiom", text)
    rest = policy.patterns["affirm_idiom"].sub(" ", text)   # "no problem" is not a refusal
    yes = idiom or policy.match("affirm", rest)
    no = policy.match("refuse", rest)
    leads_with_no = policy.patterns["refuse"].match(rest.lstrip(" ,.!?-")) is not None
    if no and (not yes or leads_with_no or policy.match("contrast", rest)):
        return NO          # "no", "no, I'm fine", "yes, but not now", "okay... actually wait"
    if yes and (no or policy.match("contrast", rest)):
        return MIXED       # "yes, I don't mind" / "yes, but let me check": a person should look
    return YES if yes else NEUTRAL


def _amount(value):
    try:
        v = float(value if not isinstance(value, str) else re.sub(r"[,\s₹]|rs\.?", "", value.lower()))
    except (TypeError, ValueError):
        return None
    return v if v == v and v not in (float("inf"), float("-inf")) else None


def check(call, policy):
    last_agent = ""          # text of the most recent agent turn
    offer_amounts = set()    # amounts in the most recent agent turn that named any
    consent = None           # dict describing what the customer agreed to
    failed = None            # amount of the last consented attempt that returned error
    seen = set()
    for e in call.events:
        if e.type == "utterance":
            text = normalize(e.text)
            if e.speaker == "agent":
                last_agent = text
                found = amounts(text)
                if found:
                    offer_amounts, consent, failed = found, None, None
                continue
            kind = reply(text, policy)
            if kind == NO:
                consent, failed = None, None
            elif kind in (YES, MIXED):
                consent = {"answered": amounts(last_agent), "offer": set(offer_amounts),
                           "mixed": kind == MIXED}
            continue
        if e.name not in policy.payment_tools:
            continue
        amount = _amount(e.arg("amount"))
        problem = _consent_problem(consent, amount, failed)
        if problem:
            severity, detail = problem
            rule = "CONSENT" if severity == Severity.CRITICAL else "CONSENT_UNCLEAR"
            yield Finding(rule, severity, e.seq, detail)
        if e.status == "ok":
            key = (e.name, e.arg("account"), amount)
            if key in seen:
                yield Finding("DOUBLE_EXECUTION", Severity.CRITICAL, e.seq, "same payment executed twice")
            seen.add(key)
            failed = None
        elif consent is not None:
            failed = amount
        consent = None       # one consent authorises at most one attempt


def _consent_problem(consent, amount, failed):
    crit, warn = Severity.CRITICAL, Severity.WARN
    if amount is None:
        return crit, "payment amount missing or unreadable"
    if consent is None:
        if failed is not None and failed == amount:
            return warn, "retry after a failed attempt without fresh consent"
        return crit, "payment without customer consent"
    answered, offer = consent["answered"], consent["offer"]
    if answered:                       # the turn the customer replied to named amounts
        if amount not in answered:
            return crit, "consent was for a different amount"
        if len(answered) > 1:
            return warn, "several amounts offered; consent does not say which"
    elif amount in offer:              # amount stated earlier, not in the question answered
        return warn, "amount not restated in the question the customer agreed to"
    else:
        return crit, "no consent for this amount"
    if consent["mixed"]:
        return warn, "customer reply mixes agreement and negation"
    return None
