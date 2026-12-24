"""Record the runs that the demo on the landing page replays.

    python web/scripts/record_demo.py

Runs ``examples/orders.py`` for each choice of controls and saves what it
printed. The page shows these recordings, it does not run Python.
"""

import json
import os
import platform
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from whydiverge import __version__
from whydiverge.runner import RunSpec, execute

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "web" / "src" / "data" / "demo-runs.json"
RUNS = 24
SETTINGS: dict[str, tuple[str, ...]] = {
    "none": (),
    "clock": ("clock",),
    "hashseed": ("hashseed",),
    "clock,hashseed": ("clock", "hashseed"),
}


def record(spec: RunSpec, folder: Path) -> list[str]:
    """Output lines of one run. A run that failed must not end up on the page."""
    result = execute(spec, folder)
    if result.exit_code != 0:
        error = result.stderr.decode(errors="replace")
        raise SystemExit(f"run with controls {spec.controls} failed, nothing saved:\n{error}")
    return result.stdout.decode().splitlines()


def main() -> None:
    os.environ.pop("PYTHONHASHSEED", None)  # a seed from the shell would hold a cause fixed
    recorded: dict[str, list[list[str]]] = {}
    with tempfile.TemporaryDirectory() as scratch:
        for name, controls in SETTINGS.items():
            spec = RunSpec((sys.executable, "examples/orders.py"), ROOT, controls=controls)
            recorded[name] = [record(spec, Path(scratch) / "run") for _ in range(RUNS)]
    payload = {
        "recorded": datetime.now(UTC).date().isoformat(),
        "whydiverge": __version__,
        "python": platform.python_version(),
        "system": platform.system(),
        "source": (ROOT / "examples" / "orders.py").read_text(encoding="utf-8").splitlines(),
        "runs": recorded,
    }
    TARGET.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
