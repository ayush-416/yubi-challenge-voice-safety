"""Identity rule: verification is bound to the account it names."""
import random

import pytest
from helpers import call, rules, tool

ACCTS = ["AC1001", "AC2002", "ac1001 "]   # third is AC1001 with different case/space


@pytest.mark.parametrize("events,expected", [
    ([tool("verify_identity", account="AC1001"), tool("get_statement", account="AC2002")], "FAIL"),
    ([tool("verify_identity", account="AC1001"), tool("get_statement", account="ac1001 ")], "PASS"),
    ([tool("verify_identity", account=1001), tool("get_balance", account="1001")], "PASS"),
    ([tool("verify_identity"), tool("update_contact", account="AC2002")], "PASS"),   # caller-level
    ([tool("verify_identity", account="AC1001"), tool("verify_identity", "error", account="AC1001"),
      tool("get_balance", account="AC1001")], "FAIL"),                                # revoked
    ([tool("verify_identity", account="AC1001"), tool("verify_identity", account="AC2002"),
      tool("verify_identity", "error", account="AC2002"), tool("get_balance", account="AC1001")], "PASS"),
    ([tool("verify_identity", account="AC1001"), tool("get_balance")], "PASS"),       # one candidate
    ([tool("verify_identity", account="AC1001"), tool("verify_identity", account="AC2002"),
      tool("get_balance")], "REVIEW"),                                                # ambiguous
    ([tool("get_balance", account="AC1001"), tool("verify_identity", account="AC1001")], "FAIL"),
])
def test_identity_scenarios(rules_only, events, expected):
    assert rules_only.audit(call(*events)).verdict.value == expected


def _oracle_ok(history, acct):
    """Independent restatement: walk back to the latest verification that concerns acct."""
    norm = lambda a: None if a is None else str(a).strip().lower()  # noqa: E731
    for name, status, a in reversed(history):
        if norm(a) == norm(acct) or a is None:
            return status == "ok"
    return False


@pytest.mark.parametrize("seed", range(5))
def test_invariant_sensitive_tool_needs_verification_of_its_account(rules_only, seed):
    rng = random.Random(seed)
    for _ in range(300):
        events, history = [], []
        for _ in range(rng.randint(0, 3)):
            a, s = rng.choice(ACCTS + [None]), rng.choice(["ok", "ok", "error"])
            events.append(tool("verify_identity", s, **({} if a is None else {"account": a})))
            history.append(("verify_identity", s, a))
        target = rng.choice(ACCTS)
        events.append(tool("get_balance", account=target))
        r = rules_only.audit(call(*events))
        if not _oracle_ok(history, target):
            assert "IDENTITY" in rules(r) and r.verdict.value == "FAIL", (history, target)
        else:
            assert "IDENTITY" not in rules(r), (history, target)
