# Problem 4 – AI Voice Agent Safety & Invariant Verification
Candidate Name: Ayush Achin
Institution & Roll Identifier: VIT Chennai | 23BAI1055
GitHub Repository Link: https://github.com/ayush-416/yubi-challenge-voice-safety
Target Commit Hash: [SHA]

## 1. Problem Definition
At 100,000 calls a day (about 1.2/s on average, with higher peaks), manual review cannot cover every call. Each call must be checked for breaches, with evidence, without losing, double-counting or silently passing any.

## 2. Solution Approach with Use Case
1. A compliance reviewer supplies call logs (transcript and tool events) as JSONL.
2. Each call is validated and checked.
3. It receives PASS, REVIEW or FAIL with rule, event number and reason.
4. The reviewer works the dashboard, failures first.

Decision: deterministic rules decide failures because they are explainable and testable. A small classifier only escalates to REVIEW. I traded paraphrase coverage for reproducibility and no external API.

## 3. User Interface
A static HTML dashboard: verdict counts, findings by rule, flagged calls. JSON outputs support automation.

## 4. System Architecture & Technical Approach
A call is an ordered event sequence. Invariants are predicates over it, for example: every sensitive tool event has an earlier successful verification; each payment has fresh affirmative consent naming its amount.

Pipeline: strict ingest → pure check functions → verdict → SQLite ledger → reports. Checks are linear passes with small state. PII uses Luhn (cards) and Verhoeff (Aadhaar) checksums plus a PAN pattern. Multinomial Naive Bayes on unigrams and bigrams is fast and inspectable. Python standard library only at runtime. Multiprocessing parallelises auditing; one process writes the database.

## 5. Invariants, Concurrency & Edge Conditions
- Exactly once: (call_id, content digest) is the primary key; replays are ignored.
- Fail closed: malformed input or a crashing check never yields PASS; a damaged event cannot hide a rule failure.
- Uncertain cases (mixed consent reply, several amounts, unlabelled checksum-valid number, vague AI mention) are REVIEW, never PASS.
- Matched PII values are never written to the ledger or reports.
- The classifier cannot downgrade a rule failure.
- Serial and parallel runs give identical results.
- The same call_id with different content cannot remain PASS.

Tests cover replay, fuzzed input, zero-width and typographic characters, spoken digits, numbers split across turns, revoked and wrong-account verification, refusals, amounts in words, duplicate payments and HTML injection. Property tests compose conversations from parts (reply form × filler × amount phrasing), generate card, Aadhaar and phone numbers, and check identity against an independent oracle.

## 6. Empirical Benchmarks
Environment: GitHub Actions ubuntu-24.04, 4 vCPU Intel Xeon 6975P-C, Python 3.12.8, synthetic calls, seed 99 (CI run 4, commit 2613d21).
- `make run` (Docker build, tests, holdout, 5,000-call audit and reports): 13 s wall.
- Per-call audit latency (5,000 calls): p50 0.198 ms, p95 0.249 ms, p99 0.268 ms.
- 100,000 calls, audit plus ledger: 20.5 s with 1 worker (4,869/s); 8.7 s with 4 (11,478/s). Excludes report and data generation.

Detection on a 22-call hand-written holdout (12 violating): TP 9, FP 2, FN 3, TN 8; precision 0.82, recall 0.75. The sample is far too small for confidence, and was written by the same AI assistant that wrote the rules, so it is not independent. Misses: an indirect employer threat, an unlisted opt-out phrasing and a Hinglish threat. False positives: two benign sentences flagged for REVIEW or worse. Synthetic-generator tests pass, but share assumptions with the rules and are regression evidence only.

## 7. Trade-offs & Scalability Limits
- Regex and Naive Bayes: fast and explainable, weak on meaning and negation.
- SQLite: zero operations, single writer.
- Post-call audit: simple, but cannot prevent harm in progress.

At 10× (1M calls/day, about 12/s average) compute headroom remains on this synthetic workload, but long real transcripts will cost more. Likely limits are the single writer, local disk and rebuilding reports over the full ledger. Remedy: a partitioned queue by call_id, stateless workers, PostgreSQL with the same unique key, and incremental aggregates. For safety, move identity and consent checks into an inline tool gateway.

## 8. AI Assistance Audit Log
Tools: Claude (claude.ai cloud session) generated the initial design, code, tests, data and this draft.

Flaw: the AI-written PII regex treated adjacent digit groups as one number. "4111 1111 1111 1111" was detected, but adding " 500 rupees" after it returned nothing, because the merged string failed validation. The original tests passed.
Diagnosis: a greedy match tested only the whole run. Fix: validate every contiguous window of digit groups; regression tests added. Cost: more chance of false positives on long numeric sequences.
