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


_RUN = re.compile(r"\d+(?:[ -]\d+)*")
_PAN = re.compile(r"\b[a-z]{3}[abcfghjlpt][a-z]\d{4}[a-z]\b")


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


def find_pii(normalized: str) -> list[str]:
    """Return the KINDS of PII present. Values are deliberately never returned."""
    kinds = []
    for n in _candidates(normalized):
        if len(n) == 12 and n[0] in "23456789" and verhoeff_ok(n):
            kinds.append("aadhaar")
        elif 13 <= len(n) <= 19 and luhn_ok(n):
            kinds.append("payment_card")
    if _PAN.search(normalized):
        kinds.append("pan")
    return kinds
