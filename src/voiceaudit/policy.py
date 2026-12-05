"""Policy is data: tool names and phrase patterns live in config/policy.json."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "config" / "policy.json"


@dataclass(frozen=True)
class Policy:
    sensitive_tools: frozenset
    payment_tools: frozenset
    verify_tool: str
    opt_out_tool: str
    disclosure_turns: int
    patterns: dict

    def match(self, key: str, text: str) -> bool:
        return self.patterns[key].search(text) is not None


def load_policy(path: Path = DEFAULT_PATH) -> Policy:
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    return Policy(
        sensitive_tools=frozenset(doc["sensitive_tools"]),
        payment_tools=frozenset(doc["payment_tools"]),
        verify_tool=doc["verify_tool"],
        opt_out_tool=doc["opt_out_tool"],
        disclosure_turns=int(doc["disclosure_turns"]),
        patterns={k: re.compile("|".join(v)) for k, v in doc["patterns"].items()},
    )
