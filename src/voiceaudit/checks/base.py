"""Check interface. A check is a pure function of (call, policy)."""
from __future__ import annotations

from typing import Iterable, Protocol

from ..models import Call, Finding
from ..policy import Policy


class Check(Protocol):
    def __call__(self, call: Call, policy: Policy) -> Iterable[Finding]: ...
