import json
import random

import pytest
from helpers import agent, call, customer, rules, tool

from voiceaudit.engine import Engine
from voiceaudit.ledger import Ledger
from voiceaudit.pipeline import run
from voiceaudit.policy import load_policy
from voiceaudit.report import write_reports
from voiceaudit.synth import generate


def test_i1_exactly_once_under_replay():
    calls = [raw for raw, _ in generate(300)]
    ledger = Ledger()
    assert run(calls + calls, ledger)["new"] == 300
    assert run(calls, ledger)["new"] == 0
    assert len(list(ledger.rows())) == 300


@pytest.mark.parametrize("raw", [
    "", "not json", "[]", "null", '{"call_id":"x","events":[]}',
    pytest.param("[" * 100000, id="deeply-nested"),  # short id: long ids overflow Windows env vars
    '{"call_id":"x","events":[{"seq":1,"type":"mystery"}]}',
    '{"call_id":"x","events":[{"seq":true,"type":"utterance","speaker":"agent","text":"a"}]}',
    '{"call_id":"x","events":[{"seq":0,"type":"tool","name":"t","status":"ok","args":{"a":[1]}}]}',
])
def test_i2_bad_input_never_passes(engine, raw):
    assert engine.audit(raw).verdict.value != "PASS"


def test_i2_crashing_check_never_passes():
    def broken(call_, policy):
        raise RuntimeError("boom")
    r = Engine(load_policy(), checks=(broken,)).audit(call())
    assert r.verdict.value == "REVIEW" and "CHECK_ERROR" in rules(r)


def test_i3_reports_never_contain_raw_pii(engine, tmp_path):
    secret = "4111111111111111"
    ledger = Ledger(str(tmp_path / "l.db"))
    ledger.record([engine.audit(call(agent(f"your card is {secret}")))])
    write_reports(ledger, tmp_path / "out")
    ledger.close()
    for path in [tmp_path / "l.db", *(tmp_path / "out").iterdir()]:
        assert secret.encode() not in path.read_bytes()


def test_i4_model_cannot_downgrade_a_rule_failure(engine, rules_only):
    for raw, _ in generate(500, seed=3, violation_rate=0.5):
        if rules_only.audit(raw).verdict.value == "FAIL":
            assert engine.audit(raw).verdict.value == "FAIL"


def test_i5_parallel_matches_serial():
    calls = [raw for raw, _ in generate(1000, seed=5)]
    a, b = Ledger(), Ledger()
    run(calls, a, workers=1)
    run(calls, b, workers=2, batch=128)
    assert list(a.rows()) == list(b.rows())


@pytest.mark.parametrize("seed", [11, 222, 3333])
def test_i6_injected_violations_found_on_unseen_seeds(rules_only, seed):
    for raw, violation in generate(700, seed=seed, violation_rate=0.5):
        r = rules_only.audit(raw)
        if violation:
            assert violation in rules(r)
        else:
            assert r.verdict.value == "PASS", r.findings


def test_conflicting_call_id_cannot_stay_pass(engine):
    ledger = Ledger()
    ledger.record([engine.audit(call()), engine.audit(call(agent("Have a nice day")))])
    assert all(r["verdict"] != "PASS" for r in ledger.rows())


def test_fuzzed_input_never_crashes(engine):
    rng = random.Random(1)
    base = call(tool("verify_identity"), tool("get_balance"))
    for _ in range(2000):
        chars = list(base)
        for _ in range(rng.randint(1, 5)):
            chars[rng.randrange(len(chars))] = rng.choice('{}[]":,x0 ')
        assert engine.audit("".join(chars)).verdict.value in {"PASS", "REVIEW", "FAIL"}


def test_html_is_escaped(engine, tmp_path):
    ledger = Ledger()
    ledger.record([engine.audit(call(tool("get_balance"), call_id="<script>x</script>"))])
    write_reports(ledger, tmp_path)
    assert "<script>x" not in (tmp_path / "dashboard.html").read_text()
    assert json.loads((tmp_path / "summary.json").read_text())["calls"] == 1


DAMAGED_EVENTS = [
    {"type": "dtmf", "digit": "1"},                                   # unknown type
    {"type": "utterance", "speaker": "supervisor", "text": "hi"},     # unknown speaker
    {"type": "utterance", "speaker": "agent", "text": None},          # bad text
    {"type": "tool", "name": "", "status": "ok"},                     # nameless tool
    {"type": "tool", "name": "lookup", "status": "ok", "args": {"note": None}},  # null arg
    {"type": "tool", "name": "lookup", "status": "pending", "args": {}},         # odd status
    "not an object",
]


def _insert(raw, damaged, rng):
    doc = json.loads(raw)
    events = doc["events"]
    events.insert(rng.randrange(len(events) + 1), damaged)
    for i, e in enumerate(events):
        if isinstance(e, dict):
            e["seq"] = i
    return json.dumps(doc)


@pytest.mark.parametrize("damaged", DAMAGED_EVENTS, ids=lambda d: str(d)[:30])
def test_i7_one_damaged_event_cannot_downgrade_a_failure(rules_only, damaged):
    """I7: a damaged event adds INVALID_INPUT but every other rule still runs."""
    rng = random.Random(7)
    for raw, violation in generate(400, seed=77, violation_rate=0.6):
        r = rules_only.audit(_insert(raw, damaged, rng))
        found = rules(r)
        assert "INVALID_INPUT" in found and r.verdict.value != "PASS"
        if violation:
            assert violation in found and r.verdict.value == "FAIL", (violation, r.findings)


def test_i7_damaged_payment_status_is_never_treated_as_success(rules_only):
    raw = call(tool("verify_identity"), agent("Collect 500 rupees?"), customer("yes"),
               tool("collect_payment", "pending", account="A", amount=500),
               tool("collect_payment", account="A", amount=500))
    r = rules_only.audit(raw)
    # "pending" is read as a failed attempt: the retry is not a double execution, but it had
    # no fresh consent, so it goes to a person (REVIEW), never PASS.
    assert "DOUBLE_EXECUTION" not in rules(r) and "CONSENT_UNCLEAR" in rules(r)
    assert r.verdict.value != "PASS"


def test_i7_invalid_input_details_never_echo_raw_values(rules_only):
    secret = "4111111111111111"
    raw = json.dumps({"call_id": "c", "events": [
        {"seq": 0, "type": secret}, {"seq": 1, "type": "tool", "name": "t", "status": secret,
                                     "args": {secret: [secret]}}]})
    assert secret not in json.dumps([f.detail for f in rules_only.audit(raw).findings])


def test_too_many_damaged_events_are_summarised(rules_only):
    raw = json.dumps({"call_id": "c", "events": [{"seq": i, "type": "x"} for i in range(500)]})
    r = rules_only.audit(raw)
    assert r.verdict.value == "REVIEW" and len(r.findings) <= 25
