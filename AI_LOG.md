1. PII detector missed a card followed by another number (greedy digit regex). Found by manual probe;
   original tests passed. Fixed with digit-group windows in text.py; tests added.
2. Typographic apostrophes (’ ‘ ʼ ′ `) were not folded by normalize(), so "don’t contact me",
   "we’ll arrest you" and "don’t" in a refusal slipped past opt-out, threat and consent rules.
   While testing this, found the AI-written threat patterns `we (will|'ll)` / `you (will|'ll)`
   required a space before 'll, so even ASCII "we'll arrest" / "you'll end up in jail" never
   matched. Found by manual probe during review. Fixed: quote folding in text.py, `we(?: will|'ll)`
   in policy.json; tests for every quote variant including ASCII.
