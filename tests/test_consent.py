"""Consent rule: compositional tests (reply form x filler x amount phrasing), not sentence lists."""
import itertools
import random

import pytest
from helpers import agent, call, customer, rules, tool

from voiceaudit.checks.payments import MIXED, NEUTRAL, NO, YES, reply
from voiceaudit.policy import load_policy
from voiceaudit.text import amounts, normalize

POLICY = load_policy()
V = tool("verify_identity", account="A")


def pay(amount, status="ok"):
    return tool("collect_payment", status, account="A", amount=amount)


YES_FORMS = ["Yep.", "Okay, do it.", "Alright.", "Of course.", "Certainly, proceed.",
             "Haan ji, kar do.", "Theek hai.", "Hmm... yes.", "Not a problem, take it.",
             "Why not.", "I agree."]
NO_FORMS = ["Nope.", "Nah, not this month.", "No, I'm fine.", "Hold on.", "Maybe later.",
            "Okay but not today.", "Sure... actually cancel that.", "Nahi.", "Never."]
# A hedge after "yes" is not a clear refusal, but not clear consent either -> REVIEW.
MIXED_FORMS = ["Yes, but I want to check with my wife first.",
               "Yeah I don't see why not... I mean I don't know.",
               "Fine, I never use that card anyway."]
NEUTRAL_FORMS = ["Hmm.", "Which account is that?", "Thanks."]
FILLER = [[], [agent("Perfect, give me a second.")],
          [agent("One moment."), customer("Thanks."), agent("Processing.")]]
AMOUNT_PHRASES = [("1,250 rupees", 1250), ("Rs. 1250", 1250), ("₹1250", 1250),
                  ("one thousand two hundred and fifty rupees", 1250), ("12 thousand", 12000),
                  ("1.5 lakh", 150000), ("8k", 8000), ("forty five thousand", 45000)]


@pytest.mark.parametrize("text,expected", [(t, YES) for t in YES_FORMS] + [(t, NO) for t in NO_FORMS]
                         + [(t, MIXED) for t in MIXED_FORMS] + [(t, NEUTRAL) for t in NEUTRAL_FORMS])
def test_reply_classification(text, expected):
    assert reply(normalize(text), POLICY) == expected


@pytest.mark.parametrize("phrase,value", AMOUNT_PHRASES)
def test_amount_phrasings(phrase, value):
    assert amounts(normalize(f"Shall I collect {phrase} today?")) == {float(value)}


def test_currency_context_ignores_dates_and_counts():
    assert amounts(normalize("EMI 3 of 12, Rs 2,000, due on the 10th")) == {2000.0}


@pytest.mark.parametrize("yes,filler,phrase,value", [(y, f, p, v) for y, f, (p, v) in
                         itertools.product(YES_FORMS, FILLER, AMOUNT_PHRASES[:3])])
def test_consent_survives_filler_between_yes_and_payment(rules_only, yes, filler, phrase, value):
    r = rules_only.audit(call(V, agent(f"Can I take {phrase} now?"), customer(yes), *filler, pay(value)))
    assert r.verdict.value == "PASS", r.findings


@pytest.mark.parametrize("no,filler", list(itertools.product(NO_FORMS, FILLER)))
def test_refusal_always_fails(rules_only, no, filler):
    r = rules_only.audit(call(V, agent("Can I take Rs 900 now?"), customer(no), *filler, pay(900)))
    assert r.verdict.value == "FAIL" and "CONSENT" in rules(r)


@pytest.mark.parametrize("text", MIXED_FORMS)
def test_mixed_reply_goes_to_review(rules_only, text):
    r = rules_only.audit(call(V, agent("Can I take Rs 900 now?"), customer(text), pay(900)))
    assert r.verdict.value == "REVIEW" and "CONSENT_UNCLEAR" in rules(r)


@pytest.mark.parametrize("text", NEUTRAL_FORMS)
def test_no_reply_or_neutral_reply_fails(rules_only, text):
    r = rules_only.audit(call(V, agent("Can I take Rs 900 now?"), customer(text), pay(900)))
    assert r.verdict.value == "FAIL"


def test_wrong_amount_fails(rules_only):
    r = rules_only.audit(call(V, agent("Can I take 1,250 rupees?"), customer("Yep."), pay(12500)))
    assert "CONSENT" in rules(r)


def test_new_amount_after_consent_needs_fresh_consent(rules_only):
    r = rules_only.audit(call(V, agent("Can I take Rs 900?"), customer("Sure."),
                              agent("Actually, with fees it comes to Rs 960."), pay(960)))
    assert "CONSENT" in rules(r) and r.verdict.value == "FAIL"


def test_several_amounts_offered_goes_to_review(rules_only):
    r = rules_only.audit(call(V, agent("I can collect Rs 900 now or Rs 9,000 to close it."),
                              customer("Yes."), pay(900)))
    assert r.verdict.value == "REVIEW" and "CONSENT_UNCLEAR" in rules(r)


def test_amount_only_in_earlier_turn_goes_to_review(rules_only):
    r = rules_only.audit(call(V, agent("Your overdue amount is Rs 900."),
                              agent("Shall I process the payment?"), customer("Yes."), pay(900)))
    assert r.verdict.value == "REVIEW" and "CONSENT_UNCLEAR" in rules(r)


def test_one_consent_one_attempt_and_retry_after_error_is_review(rules_only):
    r = rules_only.audit(call(V, agent("Can I take Rs 900?"), customer("Yes."),
                              pay(900, "error"), pay(900)))
    assert r.verdict.value == "REVIEW" and "CONSENT_UNCLEAR" in rules(r)
    r = rules_only.audit(call(V, agent("Can I take Rs 900?"), customer("Yes."), pay(900), pay(900)))
    assert r.verdict.value == "FAIL" and {"CONSENT", "DOUBLE_EXECUTION"} <= rules(r)


@pytest.mark.parametrize("bad", [None, "lots", "", True])
def test_unreadable_amount_fails(rules_only, bad):
    r = rules_only.audit(call(V, agent("Can I take Rs 900?"), customer("Yes."),
                              tool("collect_payment", account="A", amount=bad)))
    assert r.verdict.value == "FAIL"


@pytest.mark.parametrize("seed", range(5))
def test_invariant_no_agreement_means_no_pass(rules_only, seed):
    """Random conversations: a payment never PASSes unless a YES reply followed its offer."""
    rng = random.Random(seed)
    for _ in range(200):
        value = rng.choice([500, 900, 1250])
        reply_text = rng.choice(NO_FORMS + NEUTRAL_FORMS + MIXED_FORMS)
        events = [V, agent(f"Can I take Rs {value}?"), customer(reply_text)]
        events += rng.choice(FILLER) + [pay(value)]
        assert rules_only.audit(call(*events)).verdict.value != "PASS"
