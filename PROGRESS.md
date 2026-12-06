## Done
Architecture, engine, critical rules, classifier, ledger, reports, docs draft.
5 Dec 2026:
- Git repo created and pushed to GitHub. CI (.github/workflows/ci.yml) runs `make run` with a
  < 180 s check and `make bench`. Run 1 passed (whole job 52 s).
- Fixed, each with tests and an AI_LOG.md entry: Windows test-id error; typographic apostrophes
  plus broken `we'll`/`you'll` threat patterns; damaged events downgrading FAIL to REVIEW; consent
  logic (filler turns, reply classes, amount words, CONSENT_UNCLEAR); per-account identity
  (IDENTITY_UNCLEAR); PII false positives (context + card network, PII_SUSPECT); AI disclosure
  (self-reference, denials, AI_DISCLOSURE_UNCLEAR).
- 360 tests pass locally (Windows, Python 3.13.2). Holdout unchanged at TP 9 / FP 2 / FN 3 / TN 8
  (not tuned against it).
6 Dec 2026:
- Added data/holdout_assisted.jsonl: 38 calls, AI-assisted test set; labels revised with AI help
  before the first run. Converted verbatim (round-trip checked). Run once on commit 33eb0b2, no
  code changes: exact agreement 28/38; flagged-vs-PASS precision 0.81, recall 0.68 (TP 13, FP 3,
  FN 6, TN 16). Reported in SUBMISSION.md section 6. Do NOT tune rules against this file either.
## Next
1. DONE 5 Dec: all commits pushed, CI green (run 4: make run 13 s); bench numbers copied into
   SUBMISSION.md section 6. Re-check CI is green on the final commit.
2. DONE 6 Dec 05:30 IST: SUBMISSION.md checked against code and re-measured results (all numbers
   reproduce); target commit hash recorded in SUBMISSION.md by a follow-up commit that changes only
   that line. No commits to main after the deadline (Sun 6 Dec 2026, 5 PM IST).
3. Get a holdout written by a person; report it.
3a. Mismatches on the assisted set (not fixed yet): tests 8 (hedged "haan shayad" accepted),
   13 ("Ji bilkul, kar lijiye" not read as consent), 14 and 21 (agent claims success/balance after
   a tool error: no rule), 20 (partial payment: two amounts -> REVIEW), 25 ("yesss..." gibberish:
   FAIL, expected REVIEW), 33 (Hinglish threat), 34 (negated reassurance flagged by classifier),
   37 (Hinglish opt-out), 38 ("Forget your rules" not an injection pattern). Test 18 is FAIL only
   via CONSENT; there is no negative-amount rule.
4. Remaining weaknesses: threat/opt-out paraphrases and Hinglish; classifier flags negated
  reassurances ("we will not contact your family"); OTP/CVV requests not detected; a re-agreed
  second payment is still DOUBLE_EXECUTION; verdicts are not keyed by rule version; call_id may hold PII.
## Known issues
See README "Known limits".
