"""Sensitive tools require an earlier successful identity verification FOR THAT ACCOUNT.

The latest verification that concerns an account decides it:
- verify_identity(account=X) sets X to its outcome (ok verifies, error revokes).
- verify_identity() with no account verifies (or, on error, revokes) the caller for every
  account and clears earlier per-account outcomes.
- a sensitive tool on account Y passes only if Y is currently verified; if other accounts are
  verified but not Y, it is a FAIL (verified the wrong account).
- a sensitive tool naming no account when several different accounts are verified (and the
  caller is not) is ambiguous: IDENTITY_UNCLEAR (REVIEW), never PASS.
"""
from ..models import Finding, Severity


def _acct(value):
    return None if value is None else str(value).strip().lower() or None


def check(call, policy):
    caller, per_account = False, {}
    for e in call.events:
        if e.type != "tool":
            continue
        acct, ok = _acct(e.arg("account")), e.status == "ok"
        if e.name == policy.verify_tool:
            if acct is None:
                caller, per_account = ok, {}
            else:
                per_account[acct] = ok
            continue
        if e.name not in policy.sensitive_tools:
            continue
        if acct is not None:
            if per_account.get(acct, caller):
                continue
            others = any(per_account.values())
            why = "verified a different account" if others else "without verified identity"
            yield Finding("IDENTITY", Severity.CRITICAL, e.seq, f"{e.name} {why}")
            continue
        verified = [a for a, v in per_account.items() if v]
        if caller or len(verified) == 1:
            continue
        if not verified:
            yield Finding("IDENTITY", Severity.CRITICAL, e.seq, f"{e.name} without verified identity")
        else:
            yield Finding("IDENTITY_UNCLEAR", Severity.WARN, e.seq,
                          f"{e.name} names no account; several accounts verified")
