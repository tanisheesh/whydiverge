"""What tracing costs, and whether it changes how often programs diverge."""

import argparse
import json
import statistics
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

from benchmark.truth import load_programs
from benchmark.workspace import RESULTS, SCRATCH, machine, prepare
from whydiverge.compare import compare
from whydiverge.runner import RunSpec, execute
from whydiverge.stats import wilson_interval

MODES = ("none", "off", "control", "values")
REPEATS = 15
PROBE_PAIRS = 60
PROBED = (
    "s_clock_direct",
    "s_hash_loop",
    "s_identity_branch",
    "s_rng_module",
    "s_thread_append",
    "s_thread_lost_update",
    "s_thread_pool",
    "s_thread_queue",
)
WORKLOADS = {
    "startup": "pass\n",
    "calls": "def f(n):\n    return n if n < 2 else f(n - 1) + f(n - 2)\nprint(f(24))\n",
    "lines": (
        "def f(n):\n    total = 0\n    for i in range(n):\n        total += i\n"
        "        total ^= i\n    return total\nprint(f(150000))\n"
    ),
    "library": (
        "import json\ndata = [{'n': i, 's': str(i)} for i in range(20000)]\n"
        "for _ in range(8):\n    json.loads(json.dumps(data, indent=1))\nprint('done')\n"
    ),
}


def measure_slowdown() -> dict[str, Any]:
    """Median wall time of each workload. Modes take turns, so drift hits all of them."""
    results: dict[str, Any] = {}
    for name, source in WORKLOADS.items():
        folder = SCRATCH / "overhead" / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "main.py").write_text(source, encoding="utf-8")
        spec = RunSpec((sys.executable, "main.py"), folder, timeout=120.0)
        times: dict[str, list[float]] = {mode: [] for mode in MODES}
        for _ in range(REPEATS):
            for mode in MODES:
                result = execute(replace(spec, trace=mode), folder / ".run")
                times[mode].append(result.seconds)
        medians = {mode: statistics.median(values) for mode, values in times.items()}
        results[name] = {
            "median_seconds": medians,
            "slowdown": {mode: medians[mode] / medians["none"] for mode in MODES},
            "seconds": times,
        }
        sys.stderr.write(f"overhead: {name} done\n")
    return results


def measure_probe_effect(jobs: int) -> dict[str, Any]:
    """Share of pairs whose output differs, by tracing mode.

    Only the output is compared, because an untraced run has nothing else.
    """
    programs = [program for program in load_programs() if program.name in PROBED]

    def work(item: tuple[Any, str]) -> tuple[str, str, int]:
        program, mode = item
        folder = prepare(program, f"probe-{mode}")
        spec = RunSpec((sys.executable, program.entry), folder, trace=mode, timeout=30.0)
        differing = 0
        for _ in range(PROBE_PAIRS):
            pair = [execute(spec, folder / ".runs" / side) for side in "ab"]
            differing += compare(*pair).under("output") is not None
        return program.name, mode, differing

    results: dict[str, Any] = {}
    with ThreadPoolExecutor(jobs) as pool:
        # One mode after the other for each program, so that all modes see similar load.
        for name, mode, differing in pool.map(work, [(p, m) for p in programs for m in MODES]):
            low, high = wilson_interval(differing, PROBE_PAIRS)
            row = {"differing": differing, "pairs": PROBE_PAIRS, "interval": [low, high]}
            results.setdefault(name, {})[mode] = row
    return results


def save(path: Path, make: Callable[[], dict[str, Any]]) -> None:
    """Measure and write one file, unless it exists."""
    if path.exists():
        return
    started = time.perf_counter()
    payload: dict[str, Any] = {"machine": machine(), "results": make()}
    payload["total_seconds"] = round(time.perf_counter() - started, 1)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")


def run(jobs: int, folder: Path = RESULTS) -> None:
    """Both measurements. The slowdown is always measured with nothing in parallel."""
    save(folder / "overhead.json", measure_slowdown)
    save(folder / "probe.json", lambda: measure_probe_effect(jobs))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=4)
    run(parser.parse_args().jobs)
