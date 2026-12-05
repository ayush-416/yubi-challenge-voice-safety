import json
import random

import pytest
from helpers import agent, call, rules, tool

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
