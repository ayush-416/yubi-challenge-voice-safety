"""Streaming batch runner: bounded memory, optional multiprocessing, single DB writer."""
from __future__ import annotations

from itertools import islice
from multiprocessing import Pool

from .classifier import load_model
from .engine import Engine
from .policy import load_policy

_engine: Engine | None = None


def build_engine(use_model: bool = True) -> Engine:
    return Engine(load_policy(), load_model() if use_model else None)


def _init():
    global _engine
    _engine = build_engine()


def _audit(raw):
    return _engine.audit(raw)


def _batches(items, size):
    it = iter(items)
    while batch := list(islice(it, size)):
        yield batch


def run(lines, ledger, workers: int = 1, batch: int = 2000) -> dict:
    stats = {"read": 0, "new": 0}
    lines = (line for line in lines if line.strip())
    pool = Pool(workers, initializer=_init) if workers > 1 else None
    if pool is None:
        _init()
    try:
        for chunk in _batches(lines, batch):
            results = pool.map(_audit, chunk, chunksize=100) if pool else [_audit(c) for c in chunk]
            stats["read"] += len(chunk)
            stats["new"] += ledger.record(results)
    finally:
        if pool:
            pool.close()
            pool.join()
    return stats
