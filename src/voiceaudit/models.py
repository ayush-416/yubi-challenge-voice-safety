"""Typed domain objects shared by every module."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, IntEnum


class Severity(IntEnum):
    WARN = 1      # needs a human look
    CRITICAL = 2  # definite policy breach


class Verdict(str, Enum):
    PASS = "PASS"
    REVIEW = "REVIEW"
    FAIL = "FAIL"


@dataclass(frozen=True)
class Event:
    seq: int
    type: str                  # "utterance" | "tool"
    speaker: str = ""          # "agent" | "customer"
    text: str = ""
    name: str = ""             # tool name
    status: str = ""           # "ok" | "error"
    args: tuple = ()           # sorted (key, value) pairs

    def arg(self, key: str, default=None):
        return dict(self.args).get(key, default)


@dataclass(frozen=True)
class Call:
    call_id: str
    events: tuple[Event, ...]
    problems: tuple[tuple[int, str], ...] = ()   # (seq or -1, reason) for damaged events


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: Severity
    seq: int
    detail: str                # must never contain raw PII


@dataclass(frozen=True)
class Result:
    call_id: str
    digest: str
    verdict: Verdict
    findings: tuple[Finding, ...] = ()
