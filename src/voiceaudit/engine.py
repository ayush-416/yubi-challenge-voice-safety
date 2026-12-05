"""Audit one call. Fails closed: any error yields REVIEW or FAIL, never PASS."""
from __future__ import annotations

from .checks import ALL_CHECKS
from .ingest import InvalidCall, digest, parse_call
from .models import Finding, Result, Severity, Verdict


def verdict_for(findings) -> Verdict:
    if any(f.severity == Severity.CRITICAL for f in findings):
        return Verdict.FAIL
    return Verdict.REVIEW if findings else Verdict.PASS


class Engine:
    def __init__(self, policy, model=None, checks=ALL_CHECKS):
        self.policy = policy
        self.checks = tuple(checks) + ((model,) if model else ())

    def audit(self, raw: str) -> Result:
        key = digest(raw)
        try:
            call = parse_call(raw)
        except InvalidCall as exc:
            finding = Finding("INVALID_INPUT", Severity.WARN, -1, str(exc))
            return Result(f"invalid-{key[:16]}", key, Verdict.REVIEW, (finding,))
        findings = []
        for check in self.checks:
            try:
                findings.extend(check(call, self.policy))
            except Exception as exc:  # a broken rule must not silently pass a call
                findings.append(Finding("CHECK_ERROR", Severity.WARN, -1, type(exc).__name__))
        findings.sort(key=lambda f: (f.seq, f.rule, f.detail))
        return Result(call.call_id, key, verdict_for(findings), tuple(findings))
