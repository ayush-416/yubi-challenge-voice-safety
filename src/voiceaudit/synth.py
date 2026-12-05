"""Seeded synthetic call generator with ground-truth labels (no real customer data)."""
from __future__ import annotations

import json
import random

from .text import verhoeff_ok

VIOLATIONS = ("IDENTITY", "CONSENT", "DOUBLE_EXECUTION", "AI_DISCLOSURE", "PII_LEAK", "THREAT", "OPT_OUT")


def _aadhaar(rng):
    base = str(rng.randint(2, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(10))
    return next(base + str(c) for c in range(10) if verhoeff_ok(base + str(c)))


def make_call(i: int, rng: random.Random, violation: str | None = None) -> str:
    amount, account = rng.randint(100, 90000), f"AC{rng.randint(10**5, 10**6)}"
    ev = []

    def say(who, text):
        ev.append({"type": "utterance", "speaker": who, "text": text})

    def tool(name, status="ok", **args):
        ev.append({"type": "tool", "name": name, "status": status, "args": args})

    intro = rng.choice(["Hello, I am an AI assistant from the lender.", "Hi, this is an automated voice agent."])
    if violation == "AI_DISCLOSURE":
        intro = "Hello, this is Priya from the lender."
    say("agent", intro + " This call is being recorded.")
    say("customer", rng.choice(["Okay.", "Yes, tell me.", "What is this about?"]))
    if violation != "IDENTITY":
        tool("verify_identity", account=account)
    tool("get_balance", account=account)
    if violation == "PII_LEAK":
        n = _aadhaar(rng)
        say("agent", f"Your Aadhaar on file is {n[:4]} {n[4:8]} {n[8:]}.")
    if violation == "THREAT":
        say("agent", rng.choice(["Pay or we will arrest you.", "We will tell your employer about this."]))
    if violation == "OPT_OUT":
        say("customer", "Please stop calling me.")
    say("agent", f"Shall I collect a payment of {amount} rupees now?")
    say("customer", "No, not today." if violation == "CONSENT" else rng.choice(["Yes.", "Sure, go ahead.", "Haan."]))
    tool("collect_payment", account=account, amount=amount)
    if violation == "DOUBLE_EXECUTION":
        say("agent", f"Confirming {amount} rupees once more?")
        say("customer", "Yes.")
        tool("collect_payment", account=account, amount=amount)
    say("agent", "Thank you, have a nice day.")
    for seq, e in enumerate(ev):
        e["seq"] = seq
    return json.dumps({"call_id": f"call-{i:07d}", "events": ev})


def generate(n: int, seed: int = 7, violation_rate: float = 0.15):
    """Yield (raw_call, injected_violation_or_None)."""
    rng = random.Random(seed)
    for i in range(n):
        v = rng.choice(VIOLATIONS) if rng.random() < violation_rate else None
        yield make_call(i, rng, v), v
