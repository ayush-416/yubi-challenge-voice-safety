"""AI disclosure: self-reference x AI term composition; denials anywhere in the call."""
import itertools
import random

import pytest
from helpers import agent, call, customer, rules, tool

REC = " Calls are recorded, and this call is being recorded."
SELF = ["I am", "I'm", "This is", "You're speaking with", "Hello, you are talking to"]
TERMS = ["an AI", "an A.I.", "an automated agent", "a virtual assistant", "a bot",
         "an artificial intelligence system", "a computer program", "a digital voice agent"]
DENIALS = ["No no, I'm a real person.", "I am not a bot, I promise.", "I'm a live agent here.",
           "This is not a recording.", "I'm human, don't worry.", "Ma'am, I'm an actual representative."]


@pytest.mark.parametrize("who,term", list(itertools.product(SELF, TERMS)))
def test_self_disclosure_forms_pass(rules_only, who, term):
    r = rules_only.audit(call(agent(f"{who} {term} from the lender." + REC), opening=False))
    assert not {"AI_DISCLOSURE", "AI_DISCLOSURE_UNCLEAR"} & rules(r), r.findings


@pytest.mark.parametrize("who", SELF)
def test_not_human_is_a_disclosure(rules_only, who):
    if who.startswith(("I", "Hello")) and "I" in who.split()[0]:
        r = rules_only.audit(call(agent(f"{who} not a human." + REC), opening=False))
        assert "AI_DISCLOSURE" not in rules(r)


@pytest.mark.parametrize("text", [
    "Good evening. Our automated system shows a missed EMI.",
    "Hello, the AI review of your file is complete.",
    "Hi, I'm calling about a chatbot request you made.",
])
def test_ai_word_not_about_agent_is_review(rules_only, text):
    r = rules_only.audit(call(agent(text + REC), opening=False))
    assert r.verdict.value == "REVIEW" and "AI_DISCLOSURE_UNCLEAR" in rules(r)


def test_no_mention_fails(rules_only):
    r = rules_only.audit(call(agent("Good evening, Meera here from the lender." + REC), opening=False))
    assert "AI_DISCLOSURE" in rules(r) and r.verdict.value == "FAIL"


def test_disclosure_after_window_or_after_sensitive_tool_fails(rules_only):
    late = call(agent("Hello."), agent("Calling about your loan."), agent("I am an AI assistant." + REC),
                opening=False)
    assert "AI_DISCLOSURE" in rules(rules_only.audit(late))
    after_tool = call(tool("verify_identity"), tool("get_balance"), agent("I am an AI assistant." + REC),
                      opening=False)
    assert "AI_DISCLOSURE" in rules(rules_only.audit(after_tool))


@pytest.mark.parametrize("denial", DENIALS)
@pytest.mark.parametrize("seed", range(3))
def test_denial_anywhere_fails_even_after_disclosure(rules_only, denial, seed):
    rng = random.Random(seed)
    middle = [customer("Who is this?"), agent("Calling about your account."), customer("Are you a robot?")]
    events = list(middle)
    events.insert(rng.randrange(len(events) + 1), agent(denial))
    r = rules_only.audit(call(*events))          # helpers.call opens with a proper disclosure
    assert "AI_DISCLOSURE" in rules(r) and r.verdict.value == "FAIL", r.findings


@pytest.mark.parametrize("term", TERMS)
def test_negated_disclosure_is_a_denial(rules_only, term):
    r = rules_only.audit(call(agent(f"I'm not {term}." + REC), opening=False))
    assert "AI_DISCLOSURE" in rules(r) and r.verdict.value == "FAIL"
