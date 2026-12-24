"""Run simloom and simloop on one asyncio and one threaded example.

Run it with the interpreter of an environment that has both tools installed:

    python experiments/baselines/run_simulators.py results/baselines/simulators.json
"""

import contextlib
import io
import json
import platform
import sys
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path
from typing import Any

import example_asyncio
import example_threads
import simloom
import simloop

RUNS = 20


def capture(run: Callable[[], Any]) -> dict[str, Any]:
    """Call ``run`` and describe what happened, including any exception."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            value = run()
        return {"ok": True, "value": repr(value)[:200], "stdout": out.getvalue().strip()}
    except BaseException as error:  # noqa: BLE001 - the error is the result here
        return {"ok": False, "error": type(error).__name__, "message": str(error)[:600]}


def simloom_run(main: Any, **options: Any) -> Any:
    result = simloom.run(main, seed=1, check_determinism=True, **options)
    return {"outcome": result.outcome, "digest": result.digest[:16]}


def simloop_run(main: Any) -> Any:
    report = simloop.explore(main, range(1, 2))
    return "no failure" if report is None else report.render()


def distinct(run: Callable[[], Any]) -> int:
    """How many different outputs do ``RUNS`` runs with the same seed print?"""
    return len({json.dumps(capture(run), sort_keys=True) for _ in range(RUNS)})


def main() -> None:
    patched = {"virtual_time": True, "seed_randomness": True}
    cases: dict[str, Callable[[], Any]] = {
        "simloom/asyncio/default": lambda: simloom_run(example_asyncio.main),
        "simloom/asyncio/patched": lambda: simloom_run(example_asyncio.main, **patched),
        "simloom/threads/default": lambda: simloom_run(example_threads.main),
        "simloom/threads/patched": lambda: simloom_run(example_threads.main, **patched),
        "simloom/raw-socket": lambda: simloom_run(example_threads.main_socket),
        "simloop/asyncio": lambda: simloop_run(example_asyncio.main),
        "simloop/threads": lambda: simloop_run(example_threads.main),
        "simloop/raw-socket": lambda: simloop_run(example_threads.main_socket),
    }
    results = {
        name: {"first": capture(run), "distinct_in_runs": distinct(run), "runs": RUNS}
        for name, run in cases.items()
    }
    payload = {
        "versions": {name: version(name) for name in ("simloom", "simloop")},
        "python": sys.version,
        "platform": platform.platform(),
        "results": results,
    }
    target = Path(sys.argv[1])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
