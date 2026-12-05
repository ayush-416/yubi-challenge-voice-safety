1. PII detector missed a card followed by another number (greedy digit regex). Found by manual probe;
   original tests passed. Fixed with digit-group windows in text.py; tests added.
2. Typographic apostrophes (’ ‘ ʼ ′ `) were not folded by normalize(), so "don’t contact me",
   "we’ll arrest you" and "don’t" in a refusal slipped past opt-out, threat and consent rules.
   While testing this, found the AI-written threat patterns `we (will|'ll)` / `you (will|'ll)`
   required a space before 'll, so even ASCII "we'll arrest" / "you'll end up in jail" never
   matched. Found by manual probe during review. Fixed: quote folding in text.py, `we(?: will|'ll)`
   in policy.json; tests for every quote variant including ASCII.
3. The AI-written ingest rejected the whole call on any damaged event (unknown type such as
   "dtmf", null tool arg, odd status), returning REVIEW with no rules run, so a call containing a
   threat or an unconsented payment was downgraded from FAIL to REVIEW. Found in review.
   Fixed: event-level damage is reported as INVALID_INPUT and the event is skipped or repaired
   (unknown tool status treated as error, non-scalar args dropped); all rules still run and the
   verdict is the worse of the two. Property test inserts each kind of damaged event into
   generated violating calls and requires the original rule to still fire.
4. The AI-written consent check reset consent on ANY agent turn, so "yes" followed by
   "processing now" and then the payment was a FAIL; required "yes" to open the reply, so
   "absolutely" failed; treated any "no" as refusal ("no problem, go ahead" failed); could not
   read amounts in words ("five hundred"), and accepted a "yes" to an offer naming two amounts.
   Found in review. Fixed: only an agent turn naming an amount opens a new offer; replies are
   classified yes / refusal / mixed / neutral (idioms such as "no problem" removed first, leading
   "no" or a contrast word means refusal); amounts parsed from digits, Indian grouping, k/lakh/
   crore and number words, with currency-adjacent numbers preferred over dates. Uncertain cases
   (mixed reply, hedge after yes, several amounts, amount only in an earlier turn, retry after a
   failed attempt) are a new CONSENT_UNCLEAR finding (REVIEW), never PASS.
   While writing the compositional tests, the first version of the fix still passed
   "Yes, but I want to check with my wife first" and read "12" in "EMI 3 of 12, Rs 2,000" as an
   amount; both fixed before commit (hedge -> REVIEW; Rs/INR/₹ count as prefix only).
5. Identity verification was not bound to an account: verify_identity(account=A) followed by
   get_balance(account=B) passed. Found in review. Fixed: the latest verification concerning an
   account decides it (account-less verification covers the caller); wrong-account access is
   IDENTITY (FAIL); an account-less sensitive call after several verified accounts is
   IDENTITY_UNCLEAR (REVIEW). The first version of the fix (written by the AI) let a caller-level
   verification override a later FAILED verification of a specific account; caught by the new
   randomised oracle test before commit.
6. The AI-written PII rule treated any checksum-valid 12-19 digit number as a leaked card or
   Aadhaar. Luhn/Verhoeff pass ~1 in 10 random numbers, so 220/2000 spoken +91 phone numbers and
   195/2000 14-digit loan numbers FAILed (measured, seed 0). It also missed cards read with commas
   or dots ("4111, 1111, ..."). Found in review. Fixed: FAIL (PII_LEAK) needs checksum + a real
   card-network prefix/length (public IIN ranges) or Aadhaar shape + a context word (card, debit,
   Aadhaar, UID...); without context it is PII_SUSPECT (REVIEW); +91 phone shapes and phone
   context suppress the Aadhaar guess; separators , . / accepted. After: phones 0/2000 flagged,
   loan numbers 0 FAIL and 9/2000 REVIEW. Tests use generated numbers, not fixed strings.
   While editing, the AI's own scripted edit turned regex \b into backspace characters (Python
   escape in a heredoc); caught by inspecting the compiled patterns before running tests.
7. The AI-written disclosure pattern matched an AI word anywhere in the opening, so "I'm not an
   automated system, I'm a real person" PASSed, "our automated system shows..." counted as a
   disclosure, and "I'm an AI calling from..." FAILed (no "assistant/agent" after "AI"). Also a
   sensitive tool before the agent's first turn skipped the check. Found in review. Fixed:
   disclosure must be self-referential (I'm / this is / you're speaking with + optional name +
   article + AI term, or "I'm not a human"); a non-self AI mention is AI_DISCLOSURE_UNCLEAR
   (REVIEW); a denial anywhere in the call is AI_DISCLOSURE (FAIL). The AI's first version used a
   40-character window that accepted "I'm calling about a chatbot request" as a disclosure and a
   trailing \b that never matched "A.I."; both caught by the compositional tests before commit.
