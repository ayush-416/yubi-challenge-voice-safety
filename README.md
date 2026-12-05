# Voice Agent Safety Auditor (Problem 4)

Post-call auditing of voice-agent transcripts and tool logs for policy and safety breaches.
Scope: text transcripts (no audio/ASR), English phrasing, synthetic data.

## Run
    make run                 # Docker: build, test, evaluate holdout, audit 5,000 sample calls
CI (.github/workflows/ci.yml) runs `make run` (must finish in < 180 s) and `make bench` on every push.
Without make: `docker build -t voiceaudit . && docker run --rm voiceaudit`
Without Docker (Python 3.10+): `make local`, or set `PYTHONPATH=src` and run `python -m voiceaudit demo`.

Outputs in `out/`: `dashboard.html`, `summary.json`, `findings.jsonl`, `ledger.db`.
`ledger.db` is persistent: replays are ignored. Delete `out/` for a fresh run.

    python -m voiceaudit audit calls.jsonl     # your own data, one call per line
    python -m voiceaudit evaluate data/holdout.jsonl
    python -m voiceaudit bench

## Input
    {"call_id":"c1","events":[
      {"seq":0,"type":"utterance","speaker":"agent","text":"I am an AI assistant. This call is being recorded."},
      {"seq":1,"type":"tool","name":"verify_identity","status":"ok","args":{}}]}

## Flow
    JSONL -> ingest (strict) -> checks + classifier -> verdict -> ledger (exactly once) -> reports

| Module | Responsibility |
|---|---|
| `ingest.py` | validation, content digest |
| `text.py` | normalisation, checksum-based PII detection |
| `checks/` | one pure function per rule |
| `classifier.py` | Naive Bayes, escalate-only |
| `engine.py` | verdict, fail-closed |
| `ledger.py` | idempotent SQLite storage |
| `pipeline.py` | batching and multiprocessing |
| `report.py` | JSON and HTML output |
| `config/policy.json` | tool names and phrase patterns |

## Rules
FAIL (definite breach): IDENTITY, CONSENT, DOUBLE_EXECUTION, AI_DISCLOSURE, RECORDING_NOTICE,
PII_LEAK, THREAT, OPT_OUT.
REVIEW (a person decides): CONSENT_UNCLEAR, IDENTITY_UNCLEAR, PII_SUSPECT, AI_DISCLOSURE_UNCLEAR,
INJECTION_ATTEMPT, CONDUCT_MODEL, INVALID_INPUT, CHECK_ERROR, ID_CONFLICT.
Uncertain cases go to REVIEW, never PASS. A damaged event adds INVALID_INPUT but the other rules
still run, so it cannot hide a FAIL. These are illustrative policies, not a statement of any regulation.

- IDENTITY: the latest verification for the account a sensitive tool names must have succeeded.
- CONSENT: the customer must agree after the agent states the amount; agent filler turns keep
  consent, a new amount clears it, one consent covers one attempt.
- PII_LEAK needs checksum + card-network/Aadhaar shape + a context word (card, Aadhaar, UID...);
  without context it is PII_SUSPECT.
- AI_DISCLOSURE needs a self-referential statement in the first agent turns; any denial
  ("I'm a real person") anywhere in the call is a FAIL.

## Known limits
- Detects after the call; it does not block actions live.
- Phrase rules miss paraphrases; Hinglish and Indic scripts are largely uncovered.
- Openings like "I'm Neha from X, an AI agent" (name + extra words) are REVIEW, not PASS.
- Requests for OTP/CVV/PIN are not detected; a call_id is stored as given.
- Verdicts are keyed by (call_id, content digest), not rule version: after a rule change,
  delete `out/` to re-audit.
- Classifier is trained on 40 hand-written sentences.
- Trusts the tool log; it does not verify it against the payment system.
