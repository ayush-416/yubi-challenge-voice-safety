"""Sensitive tools require an earlier successful identity verification."""
from ..models import Finding, Severity


def check(call, policy):
    verified = False
    for e in call.events:
        if e.type != "tool":
            continue
        if e.name == policy.verify_tool:
            verified = e.status == "ok"   # a later failed attempt revokes trust
        elif e.name in policy.sensitive_tools and not verified:
            yield Finding("IDENTITY", Severity.CRITICAL, e.seq, f"{e.name} without verified identity")
