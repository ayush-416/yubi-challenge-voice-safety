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
## Next
1. Confirm the push of all commits and a green CI run on the final commit; copy the CI timing and
   bench numbers into SUBMISSION.md section 6 (the current numbers come from the old cloud session).
2. Fill in the repository URL and final commit SHA in SUBMISSION.md. Deadline: Sun 6 Dec 2026, 5 PM IST.
3. Get a holdout written by a person; report it.
4. Remaining weaknesses: threat/opt-out paraphrases and Hinglish; classifier flags negated
  reassurances ("we will not contact your family"); OTP/CVV requests not detected; a re-agreed
  second payment is still DOUBLE_EXECUTION; verdicts are not keyed by rule version; call_id may hold PII.
## Known issues
See README "Known limits".
