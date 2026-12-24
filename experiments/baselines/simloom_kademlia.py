"""Run the Kademlia workload under simloom, for a comparison on the same program.

    python experiments/baselines/simloom_kademlia.py results/baselines/simloom_kademlia.json

Needs an environment with ``simloom`` and ``rpcudp``, and the clone made by
``experiments/systems/run.py --fetch``. Each run is a new process, because the
hash seed and the memory layout are fixed when a process starts.
"""

import contextlib
import io
import json
import platform
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RUNS = 20
PATCHED = {"virtual_time": True, "seed_randomness": True}


def one_run(patched: bool) -> dict[str, Any]:
    """In a child process: run the workload once with seed 1."""
    sys.path[:0] = [str(ROOT / "targets" / "kademlia"), str(ROOT / "experiments" / "systems")]
    import kademlia_network
    import simloom

    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            result = simloom.run(kademlia_network.main, seed=1, **(PATCHED if patched else {}))
        outcome = {"outcome": str(result.outcome), "error": str(getattr(result, "error", ""))[:300]}
    except BaseException as error:  # noqa: BLE001 - the error is the result here
        outcome = {"outcome": type(error).__name__, "error": str(error)[:300]}
    return {**outcome, "stdout": out.getvalue()}


def main() -> None:
    if sys.argv[1] == "--child":
        print(json.dumps(one_run(sys.argv[2] == "patched")))
        return
    cases = {}
    for name in ("default", "patched"):
        runs = []
        for _ in range(RUNS):
            command = [sys.executable, __file__, "--child", name]
            done = subprocess.run(command, capture_output=True, text=True, timeout=120, check=False)
            last = (done.stdout.strip().splitlines() or ["{}"])[-1]
            runs.append(json.loads(last) if done.returncode == 0 else {"error": done.stderr[-300:]})
        outcomes = sorted({str(run.get("outcome")) for run in runs})
        errors = sorted({str(run.get("error")) for run in runs})
        cases[f"simloom, {name}"] = {
            "status": ", ".join(outcomes),
            "distinct_outputs": len({run.get("stdout") for run in runs}),
            "detail": errors[0].replace("\n", " ")[:200] or "no error",
            "runs": runs,
        }
    payload = {
        "simloom": version("simloom"),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "runs": RUNS,
        "cases": cases,
    }
    Path(sys.argv[1]).write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
