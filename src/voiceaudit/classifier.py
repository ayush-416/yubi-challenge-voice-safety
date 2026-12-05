"""Small multinomial Naive Bayes that catches paraphrased coercion the regexes miss.

It can only ESCALATE a call to REVIEW; it can never clear a rule failure.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

from .models import Finding, Severity
from .text import normalize

TRAIN_PATH = Path(__file__).resolve().parents[2] / "data" / "conduct_train.jsonl"


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z']+", normalize(text))
    return words + [f"{a}_{b}" for a, b in zip(words, words[1:])]


class ConductModel:
    def __init__(self, examples: list[tuple[str, int]], threshold: float = 0.8):
        counts = (Counter(), Counter())
        docs = [0, 0]
        for text, label in examples:
            counts[label].update(tokens(text))
            docs[label] += 1
        if not all(docs):
            raise ValueError("training data needs both classes")
        vocab = set(counts[0]) | set(counts[1])
        totals = [sum(c.values()) for c in counts]
        self.prior = math.log(docs[1] / docs[0])
        self.weights = {w: math.log((counts[1][w] + 1) / (totals[1] + len(vocab)))
                           - math.log((counts[0][w] + 1) / (totals[0] + len(vocab))) for w in vocab}
        self.threshold = threshold

    def probability(self, text: str) -> float:
        score = self.prior + sum(self.weights.get(t, 0.0) for t in tokens(text))
        return 1 / (1 + math.exp(-max(-50.0, min(50.0, score))))

    def __call__(self, call, policy):
        for e in call.events:
            if e.type == "utterance" and e.speaker == "agent":
                p = self.probability(e.text)
                if p >= self.threshold:
                    yield Finding("CONDUCT_MODEL", Severity.WARN, e.seq, f"possible coercion (score {p:.2f})")


def load_model(path: Path = TRAIN_PATH) -> ConductModel:
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    return ConductModel([(r["text"], r["label"]) for r in rows])
