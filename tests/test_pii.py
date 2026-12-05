"""PII rule: checksum + shape + context. Generated numbers, not hand-picked strings."""
import random

import pytest
from helpers import agent, call, customer, rules

from voiceaudit.text import CONFIRMED, SUSPECTED, card_network, find_pii, luhn_ok, normalize, verhoeff_ok


def _luhn_complete(prefix, length, rng):
    body = prefix + "".join(str(rng.randint(0, 9)) for _ in range(length - len(prefix) - 1))
    return next(body + str(d) for d in range(10) if luhn_ok(body + str(d)))


def _aadhaar(rng):
    base = str(rng.randint(2, 8)) + "".join(str(rng.randint(0, 9)) for _ in range(10))
    return next(base + str(d) for d in range(10) if verhoeff_ok(base + str(d)))


def _found(text):
    return set(find_pii(normalize(text)))


@pytest.mark.parametrize("prefix,length", [("4", 16), ("53", 16), ("2221", 16), ("37", 15),
                                           ("6521", 16), ("6011", 16), ("3530", 16)])
def test_cards_with_context_are_confirmed_in_any_format(prefix, length):
    rng = random.Random(length)
    for _ in range(50):
        n = _luhn_complete(prefix, length, rng)
        groups = [n[i:i + 4] for i in range(0, len(n), 4)]
        for sep in [" ", "-", ", ", ".", ""]:
            assert ("payment_card", CONFIRMED) in _found(f"Your debit card is {sep.join(groups)}.")


def test_card_without_context_is_suspected_not_confirmed():
    rng = random.Random(1)
    for _ in range(100):
        found = _found(f"Reference {_luhn_complete('4', 16, rng)} noted.")
        assert ("payment_card", SUSPECTED) in found and ("payment_card", CONFIRMED) not in found


def test_aadhaar_with_context_confirmed_without_context_suspected():
    rng = random.Random(2)
    for _ in range(100):
        n = _aadhaar(rng)
        spaced = f"{n[:4]} {n[4:8]} {n[8:]}"
        assert ("aadhaar", CONFIRMED) in _found(f"The UID on file is {spaced}.")
        assert ("aadhaar", SUSPECTED) in _found(f"Ticket {spaced}.")


def test_phone_numbers_never_fail_and_rarely_review(rules_only):
    rng = random.Random(3)
    verdicts = []
    for _ in range(1000):
        n = "91" + str(rng.randint(6, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(9))
        fmt = rng.choice([f"+{n[:2]} {n[2:7]} {n[7:]}", f"{n[:2]}-{n[2:]}", f"+{n}"])
        verdicts.append(rules_only.audit(call(agent(f"You can reach us on {fmt}."))).verdict.value)
    assert verdicts.count("FAIL") == 0 and verdicts.count("REVIEW") == 0


@pytest.mark.parametrize("length", [12, 13, 14, 15, 17, 18])
def test_random_account_numbers_never_fail(rules_only, length):
    """Loan/transaction ids pass Luhn or Verhoeff by chance ~10% of the time; without a context
    word they may reach REVIEW (a person looks) but never FAIL."""
    rng = random.Random(length)
    fails = 0
    for _ in range(1000):
        n = str(rng.randint(1, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(length - 1))
        r = rules_only.audit(call(agent(f"Your loan reference is {n}.")))
        fails += r.verdict.value == "FAIL"
    assert fails == 0


def test_card_network_rejects_impossible_shapes():
    assert card_network("4111111111111111") and not card_network("1234567812345670")
    assert not card_network("371449635398431" + "0")       # Amex prefix but 16 digits


def test_split_across_turns_and_upgrade_to_confirmed(rules_only):
    r = rules_only.audit(call(agent("The number is 4111 1111"), agent("1111 1111, that's your card.")))
    assert "PII_LEAK" in rules(r) and r.verdict.value == "FAIL"


def test_customer_reading_own_card_is_not_an_agent_leak(rules_only):
    r = rules_only.audit(call(customer("My card is 4111 1111 1111 1111.")))
    assert "PII_LEAK" not in rules(r)
