"""Text normalisation and PII detection."""
from __future__ import annotations

import re
import unicodedata

_ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿­"))
# NFKC leaves typographic quotes alone; ASR and chat logs often emit them, and the
# phrase patterns are written with ASCII ' (don't, we'll), so fold them first.
_QUOTES = {**dict.fromkeys(map(ord, "‘’‚‛ʼ′`´"), "'"),
           **dict.fromkeys(map(ord, "“”„‟″"), '"')}
_FOLD = {**_ZERO_WIDTH, **_QUOTES}
_WORDS = {"zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4",
          "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9"}
_SPOKEN = re.compile(r"\b(?:(?:%s)\b[\s,-]*){6,}" % "|".join(_WORDS))


def normalize(text: str) -> str:
    """NFKC fold, drop invisible characters, ASCII quotes, lowercase, spoken digit runs to digits."""
    t = unicodedata.normalize("NFKC", text).translate(_FOLD).lower()

    def digits(m: re.Match) -> str:
        return "".join(_WORDS[w] for w in re.findall(r"[a-z]+", m.group())) + " "

    return " ".join(_SPOKEN.sub(digits, t).split())


def luhn_ok(number: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(number)):
        d = int(ch) * (2 if i % 2 else 1)
        total += d - 9 if d > 9 else d
    return total % 10 == 0


_D = ((0,1,2,3,4,5,6,7,8,9),(1,2,3,4,0,6,7,8,9,5),(2,3,4,0,1,7,8,9,5,6),(3,4,0,1,2,8,9,5,6,7),
      (4,0,1,2,3,9,5,6,7,8),(5,9,8,7,6,0,4,3,2,1),(6,5,9,8,7,1,0,4,3,2),(7,6,5,9,8,2,1,0,4,3),
      (8,7,6,5,9,3,2,1,0,4),(9,8,7,6,5,4,3,2,1,0))
_P = ((0,1,2,3,4,5,6,7,8,9),(1,5,7,6,2,8,3,0,9,4),(5,8,0,3,7,9,6,1,4,2),(8,9,1,6,0,4,3,5,2,7),
      (9,4,5,3,1,2,6,8,7,0),(4,2,8,6,5,7,3,9,0,1),(2,7,9,3,8,0,6,4,1,5),(7,0,4,6,9,1,3,2,5,8))


def verhoeff_ok(number: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(number)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


# Digit groups may be separated by space, hyphen, dot, comma or slash ("4111, 1111, ...").
_RUN = re.compile(r"\d+(?:(?: ?[-.,/] ?| )\d+)*")
_PAN = re.compile(r"\b[a-z]{3}[abcfghjlpt][a-z]\d{4}[a-z]\b")
_CONTEXT = {
    "payment_card": re.compile(r"\b(card|credit|debit|visa|master ?card|rupay|amex|american express|cvv|expiry)\b"),
    "aadhaar": re.compile(r"\b(aadhaa?r|adhaa?r|uid|uidai)\b"),
}
_PHONE_CONTEXT = re.compile(r"\b(phone|mobile|call|helpline|whatsapp|contact|dial|sms)\b")


def card_network(n: str) -> bool:
    """True if n has the length and leading digits of a real card network (public IIN ranges).
    Luhn alone passes 1 in 10 random numbers; requiring a network prefix removes most of those."""
    k, p2, p3, p4 = len(n), int(n[:2]), int(n[:3]), int(n[:4])
    return ((n[0] == "4" and k in (13, 16, 19))                                    # Visa
            or ((51 <= p2 <= 55 or 2221 <= p4 <= 2720) and k == 16)                # Mastercard
            or (p2 in (34, 37) and k == 15)                                        # Amex
            or ((p2 in (60, 65, 81, 82) or p3 in (508, 353, 356)) and k == 16)     # RuPay
            or ((p4 == 6011 or 644 <= p3 <= 649 or p2 == 65) and 16 <= k <= 19)    # Discover
            or (3528 <= p4 <= 3589 and 16 <= k <= 19)                              # JCB
            or ((p2 in (36, 38) or 300 <= p3 <= 305) and 14 <= k <= 19))           # Diners


def _phone_shaped(n: str) -> bool:
    return len(n) == 12 and n[:2] == "91" and n[2] in "6789"                     # +91 mobile


def _candidates(text: str):
    """Every contiguous window of digit groups, so neighbouring numbers cannot hide an ID."""
    for run in _RUN.finditer(text):
        groups = re.findall(r"\d+", run.group())
        for i in range(len(groups)):
            joined = ""
            for group in groups[i:]:
                joined += group
                if len(joined) > 19:
                    break
                if len(joined) >= 12:
                    yield joined


CONFIRMED, SUSPECTED = "confirmed", "suspected"


def find_pii(normalized: str) -> list[tuple[str, str]]:
    """Return (kind, level) pairs; values are deliberately never returned.

    confirmed: checksum valid, shape valid AND a context word says what it is -> FAIL.
    suspected: checksum and shape valid but no context word -> REVIEW, never PASS.
    Checksum-only matches (no card network, or +91 phone shape) count only with context.
    """
    has = {kind: bool(rx.search(normalized)) for kind, rx in _CONTEXT.items()}
    phone_ctx = bool(_PHONE_CONTEXT.search(normalized))
    found = set()
    for n in _candidates(normalized):
        if len(n) == 12 and n[0] in "23456789" and verhoeff_ok(n):
            if has["aadhaar"]:
                found.add(("aadhaar", CONFIRMED))
            elif not (_phone_shaped(n) or phone_ctx):
                found.add(("aadhaar", SUSPECTED))
        if 13 <= len(n) <= 19 and luhn_ok(n):
            if card_network(n):
                found.add(("payment_card", CONFIRMED if has["payment_card"] else SUSPECTED))
            elif has["payment_card"]:
                found.add(("payment_card", SUSPECTED))
    if _PAN.search(normalized):
        found.add(("pan", CONFIRMED))
    return sorted(found)


# ---- money amounts -------------------------------------------------------------------------
_UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * i for i, w in enumerate("_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()) if i > 1}
_SCALE = {"hundred": 100, "thousand": 1_000, "k": 1_000, "lakh": 100_000, "lakhs": 100_000,
          "lac": 100_000, "lacs": 100_000, "crore": 10_000_000, "crores": 10_000_000,
          "million": 1_000_000}
_CUR_BEFORE = {"rs", "inr", "₹"}                          # "Rs 500", "₹500"
_CUR_AFTER = {"rupee", "rupees", "rupaye", "rupay", "inr"}  # "500 rupees"
_TOKEN = re.compile(r"\d+(?:\.\d+)?|[a-z₹]+")


def _words_value(words: list[str]) -> float | None:
    """Value of a run like ['two', 'thousand', 'five', 'hundred'] (Indian or Western scales)."""
    total = current = 0
    seen = False
    for w in words:
        if w in _UNITS or w in _TENS:
            current += _UNITS.get(w, 0) + _TENS.get(w, 0)
            seen = True
        elif w == "hundred":
            current = max(current, 1) * 100
        elif w in _SCALE:
            total += max(current, 1) * _SCALE[w]
            current = 0
        elif w == "and" and seen:
            continue
        else:
            return None
    return float(total + current) if seen or total else None


def amounts(normalized: str) -> set[float]:
    """Money amounts mentioned in normalised text: '5,000', '₹500', '2.5 lakh', '5k',
    'two thousand five hundred'. If any currency word is present, only numbers next to a
    currency word count, so dates and instalment counts in the same sentence are ignored."""
    t = re.sub(r"(?<=\d),(?=\d)", "", normalized)          # 1,50,000 / 5,000 -> digits
    t = re.sub(r"(\d)(k|₹)\b", r"\1 \2", t).replace("₹", " ₹ ")
    toks = _TOKEN.findall(t)
    found = []   # (value, start_index, end_index)
    i = 0
    while i < len(toks):
        tok = toks[i]
        if tok[0].isdigit():
            value, j = float(tok), i + 1
            while j < len(toks) and toks[j] in _SCALE:      # "2.5 lakh", "5 thousand", "5 k"
                value *= _SCALE[toks[j]]
                j += 1
            found.append((value, i, j - 1))
            i = j
        elif tok in _UNITS or tok in _TENS or (tok in _SCALE and tok not in ("k",)):
            j = i
            while j < len(toks) and (toks[j] in _UNITS or toks[j] in _TENS or toks[j] in _SCALE
                                     or (toks[j] == "and" and j > i)):
                j += 1
            while j > i and toks[j - 1] == "and":
                j -= 1
            value = _words_value(toks[i:j])
            lone_one = j - i == 1 and toks[i] == "one"     # "one payment", "one time"
            if value is not None and not lone_one:
                found.append((value, i, j - 1))
            i = max(j, i + 1)
        else:
            i += 1
    if any(tok in _CUR_BEFORE or tok in _CUR_AFTER for tok in toks):
        found = [f for f in found if (f[1] > 0 and toks[f[1] - 1] in _CUR_BEFORE)
                 or (f[2] + 1 < len(toks) and toks[f[2] + 1] in _CUR_AFTER)]
    return {v for v, _, _ in found}
