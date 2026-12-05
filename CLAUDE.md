# Project: Yubi challenge, Problem 4 (voice agent safety auditor)
Deadline: Sunday 6 Dec 2026, 5:00 PM IST. No commits to the submitted branch afterwards.

## Requirements
README.md, SUBMISSION.md (max 800 words, template headings), Dockerfile, src/, tests/.
One command runs end to end in under 3 minutes. All dependencies pinned. Invariant tests required.
No hardcoded or lookup-table behaviour; evaluated on unseen data.

## Commands
make test | make local | make run | make bench

## Rules for changes
- Never write matched PII to outputs. Never let an error produce PASS.
- Add a test with every rule change.
- Do not tune rules against data/holdout.jsonl; use new examples.
- Only report numbers actually measured.
- Log AI mistakes in AI_LOG.md.
- Read PROGRESS.md first and update it last.
