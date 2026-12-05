# Voice Agent Safety Auditor (Problem 4)

Post-call auditing of voice-agent transcripts and tool logs for policy and safety breaches.
Scope: text transcripts (no audio/ASR), English phrasing, synthetic data.

## Run
    make run                 # Docker: build, test, evaluate holdout, audit 5,000 sample calls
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
IDENTITY, CONSENT, DOUBLE_EXECUTION, AI_DISCLOSURE, RECORDING_NOTICE, PII_LEAK, THREAT, OPT_OUT
(FAIL); INJECTION_ATTEMPT, CONDUCT_MODEL, INVALID_INPUT, CHECK_ERROR, ID_CONFLICT (REVIEW).
These are illustrative policies, not a statement of any regulation.

## Known limits
- Detects after the call; it does not block actions live.
- Phrase rules miss paraphrases; Hinglish and Indic scripts are largely uncovered.
- Classifier is trained on 40 hand-written sentences.
- Trusts the tool log; it does not verify it against the payment system.
