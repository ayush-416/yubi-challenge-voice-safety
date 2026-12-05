"""Command line: demo | audit | evaluate | bench."""
from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import tempfile
import time
from pathlib import Path

from .evaluate import evaluate
from .ledger import Ledger
from .pipeline import build_engine, run
from .report import write_reports
from .synth import generate


def _audit(lines, out: Path, workers: int):
    out.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(str(out / "ledger.db"))
    try:
        stats = run(lines, ledger, workers)
        print(json.dumps({**stats, **write_reports(ledger, out)}, indent=2))
    finally:
        ledger.close()
    print(f"Dashboard: {out / 'dashboard.html'}")


def _bench(n: int, workers: int):
    calls = [raw for raw, _ in generate(n, seed=99)]
    engine = build_engine()
    times = []
    for raw in calls[:5000]:
        t = time.perf_counter_ns()
        engine.audit(raw)
        times.append((time.perf_counter_ns() - t) / 1e6)
    q = statistics.quantiles(times, n=100)
    print(f"python {platform.python_version()} | cpus {os.cpu_count()} | {platform.machine()}")
    print(f"per-call latency ms: p50={q[49]:.3f} p95={q[94]:.3f} p99={q[98]:.3f}")
    for w in sorted({1, workers}):
        with tempfile.TemporaryDirectory() as d:
            ledger = Ledger(str(Path(d) / "l.db"))
            t = time.perf_counter()
            run(calls, ledger, w)
            dt = time.perf_counter() - t
            ledger.close()
        print(f"workers={w}: {n} calls in {dt:.2f}s = {n / dt:,.0f} calls/s (audit + ledger)")


def main(argv=None):
    p = argparse.ArgumentParser(prog="voiceaudit")
    sub = p.add_subparsers(dest="cmd", required=True)
    cpus = os.cpu_count() or 1
    d = sub.add_parser("demo", help="generate sample calls and audit them")
    d.add_argument("-n", type=int, default=5000)
    d.add_argument("--seed", type=int, default=7)
    a = sub.add_parser("audit", help="audit a JSONL file of calls")
    a.add_argument("input", type=Path)
    for s in (d, a):
        s.add_argument("--out", type=Path, default=Path("out"))
        s.add_argument("--workers", type=int, default=cpus)
    e = sub.add_parser("evaluate", help="precision/recall on labelled calls")
    e.add_argument("input", type=Path)
    b = sub.add_parser("bench")
    b.add_argument("-n", type=int, default=100000)
    b.add_argument("--workers", type=int, default=cpus)
    args = p.parse_args(argv)

    if args.cmd == "demo":
        _audit((raw for raw, _ in generate(args.n, args.seed)), args.out, args.workers)
    elif args.cmd == "audit":
        with args.input.open(encoding="utf-8", errors="replace") as fh:
            _audit(fh, args.out, args.workers)
    elif args.cmd == "evaluate":
        engine = build_engine()
        print(json.dumps(evaluate(engine, args.input.read_text(encoding="utf-8").splitlines()), indent=2))
    else:
        _bench(args.n, args.workers)


if __name__ == "__main__":
    main()
