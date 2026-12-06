# Problem 4 – AI Voice Agent Safety & Invariant Verification
Candidate Name: Ayush Achin
Institution & Roll Identifier: VIT Chennai | 23BAI1055
GitHub Repository Link: https://github.com/ayush-416/yubi-challenge-voice-safety
Target Commit Hash: af8f0884a5b7fe195d0367d94b587c0a3c8c6304 (next commit only records it)

## 1. Problem Definition
At 100,000 calls a day (about 1.2/s, with peaks), manual review cannot cover every call. Each call needs checking for breaches, with evidence, never lost, double-counted or silently passed.

## 2. Solution Approach with Use Case
1. A compliance reviewer supplies call logs (transcript and tool events) as JSONL.
2. Each call is validated and checked.
3. It receives PASS, REVIEW or FAIL with rule, event number and reason.
4. The reviewer works the dashboard, failures first.

Decision: deterministic rules decide failures because they are explainable and testable; a small classifier only escalates to REVIEW. Trade-off: paraphrase coverage for reproducibility, no external API.

## 3. User Interface
A static HTML dashboard (verdict counts, findings by rule, flagged calls) plus JSON for automation.

## 4. System Architecture & Technical Approach
A call is an ordered event sequence. Invariants are predicates over it, for example: every sensitive tool event has an earlier successful verification of its account; each payment has affirmative consent naming its amount.

Pipeline: strict ingest, pure check functions, verdict, SQLite ledger, reports. PII FAIL needs a Luhn (card) or Verhoeff (Aadhaar) checksum, a valid card-network or Aadhaar shape and a context word; checksum alone is REVIEW. Naive Bayes on unigrams and bigrams is inspectable. Runtime uses only the standard library. Worker processes audit in parallel; one writes the database.

## 5. Invariants, Concurrency & Edge Conditions
- Exactly once: (call_id, content digest) is the primary key; replays are ignored.
- Fail closed: malformed input or a crashing check never yields PASS; a damaged event cannot hide a rule failure.
- Cases the rules recognise as uncertain (mixed reply, several amounts, unlabelled checksum-valid number, vague AI mention) are REVIEW, never PASS. Unrecognised hedges can still pass (assisted test 8).
- Matched PII values are never written to the ledger or reports.
- The classifier cannot downgrade a rule failure.
- Serial and parallel runs give identical results.
- The same call_id with different content cannot remain PASS.

Tests cover replay, fuzzing, invisible and typographic characters, spoken digits, split numbers, wrong accounts, refusals, amounts in words, duplicates and HTML injection. Property tests compose conversations from parts, generate card, Aadhaar and phone numbers, and check identity against an independent oracle.

## 6. Empirical Benchmarks
Environment: GitHub Actions ubuntu-24.04, 4 vCPU Intel Xeon 6975P-C, Python 3.12.8, synthetic calls, seed 99 (CI run 4, commit 2613d21).
- `make run` (Docker build, tests, holdout, 5,000-call audit and reports): 13 s wall.
- Per-call audit latency (5,000 calls): p50 0.198 ms, p95 0.249 ms, p99 0.268 ms.
- 100,000 calls, audit plus ledger: 20.5 s with 1 worker (4,869/s); 8.7 s with 4 (11,478/s). Excludes report and data generation.

22-call holdout (12 violating), written by the AI that wrote the rules, so not independent: TP 9, FP 2, FN 3, TN 8; precision 0.82, recall 0.75.

AI-assisted test set; labels revised with AI help before the first run (38 calls, `data/holdout_assisted.jsonl`), run once on commit 33eb0b2 before any code change:

| Expected \ Actual | PASS | REVIEW | FAIL |
|---|---|---|---|
| PASS (19) | 16 | 2 | 1 |
| REVIEW (3) | 2 | 0 | 1 |
| FAIL (16) | 4 | 0 | 12 |

Exact agreement 28/38; flagged (REVIEW/FAIL) vs PASS: precision 0.81, recall 0.68. Missed: Hinglish threat and opt-out, success claimed after failed tools, hedged consent ("haan shayad"), an unlisted injection phrase. False alarms: Hinglish consent, a two-amount offer, a negated reassurance. Synthetic tests share the rules' assumptions: regression evidence only.

## 7. Trade-offs & Scalability Limits
- Regex and Naive Bayes: fast and explainable, weak on meaning and negation.
- SQLite: zero operations, single writer.
- Post-call audit: simple, but cannot prevent harm in progress.

At 10× (1M calls/day, about 12/s) compute headroom remains on synthetic data; long real transcripts cost more. Limits: the single writer, local disk and full-ledger report rebuilds. Remedy: a queue partitioned by call_id, stateless workers, PostgreSQL with the same unique key, incremental aggregates. Safety: move identity and consent checks into an inline tool gateway.

## 8. AI Assistance Audit Log
Tools: Claude (claude.ai cloud session) generated the initial design, code, tests, data and draft. Claude Code (Claude Opus 5.5) reviewed it and made the AI_LOG.md rule fixes, their tests, CI and edits.

Flaw: the AI-written PII regex merged adjacent digit groups, so "4111 1111 1111 1111 500 rupees" failed validation and went undetected. The original tests passed.
Diagnosis: a greedy match tested only the whole run. Fix: validate every contiguous window of digit groups, with regression tests.
