"""Attribution on real systems: before, after, and what is left.

    python experiments/systems/run.py [--case NAME] [--fetch]

``--fetch`` clones the targets at pinned commits into ``targets/``. Results go
to ``results/systems/<platform>/<case>.json``. An interrupted run continues.
"""

import argparse
import json
import os
import subprocess
import sys
import venv
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from benchmark.workspace import machine  # noqa: E402
from whydiverge import controls  # noqa: E402
from whydiverge.attribute import Attributor  # noqa: E402
from whydiverge.attribution import Settings  # noqa: E402
from whydiverge.compare import ORACLES, compare  # noqa: E402
from whydiverge.findings import judge, scan_program  # noqa: E402
from whydiverge.lab import signature  # noqa: E402
from whydiverge.runner import RunSpec, execute  # noqa: E402
from whydiverge.stats import wilson_interval  # noqa: E402

TARGETS = ROOT / "targets"
HERE = Path(__file__).resolve().parent
COMMITS = {
    "PySyncObj": (
        "https://github.com/bakwc/PySyncObj",
        "6962777a95c3cf16591a4eab7733e6b0bc558d48",
    ),
    "kademlia": (
        "https://github.com/bmuller/kademlia",
        "34b47f6b95bf599024ee6424f3ccfa1dd556d741",
    ),
    "deap": (
        "https://github.com/DEAP/deap",
        "e4f816a7dfbad0de058bb381b71c3c3818e98a53",
    ),
    "networkx": (
        "https://github.com/networkx/networkx",
        "49ca2290b80c1389eb4d8d8e49dcba73f8fec016",
    ),
    "dramatiq": (
        "https://github.com/Bogdanp/dramatiq",
        "3ccb3562cf4169b7eb6fd64746790c9a88d1cb89",
    ),
    "huey": (
        "https://github.com/coleifer/huey",
        "110e0786524106a7881ee2c3dcae5543e03f2578",
    ),
}
REQUIREMENTS = ["rpcudp==5.0.1", "u-msgpack-python==2.9.0", "numpy==2.5.5"]
PAIRS = 29
RESULTS = ROOT / "results" / "systems" / sys.platform


@dataclass(frozen=True)
class Case:
    """One program under test."""

    target: str
    script: str
    arguments: tuple[str, ...] = ()
    include: tuple[str, ...] = ()


CASES = {
    "pysyncobj": Case("PySyncObj", "pysyncobj_cluster.py"),
    "pysyncobj-python-clock": Case("PySyncObj", "pysyncobj_cluster.py", ("--python-clock",)),
    "kademlia": Case("kademlia", "kademlia_network.py", include=("rpcudp",)),
    "deap": Case("deap", "deap_onemax.py"),
    "networkx": Case("networkx", "networkx_novel.py"),
    "dramatiq": Case("dramatiq", "dramatiq_worker.py"),
    "huey": Case("huey", "huey_consumer.py"),
}


def interpreter() -> Path:
    """Python of the environment that holds the dependencies of the targets."""
    folder = TARGETS / f"venv-{sys.platform}"
    return folder / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def fetch() -> None:
    """Clone the targets at their pinned commits and install what they need."""
    TARGETS.mkdir(exist_ok=True)
    for name, (url, commit) in COMMITS.items():
        folder = TARGETS / name
        if not folder.exists():
            subprocess.run(["git", "clone", "-q", url, str(folder)], check=True)
        subprocess.run(["git", "-C", str(folder), "checkout", "-q", commit], check=True)
    if not interpreter().exists():
        venv.create(TARGETS / f"venv-{sys.platform}", with_pip=True)
    install = [str(interpreter()), "-m", "pip", "install", "-q", *REQUIREMENTS]
    subprocess.run(install, check=True)


def spec_of(case: Case) -> RunSpec:
    return RunSpec(
        (str(interpreter()), str(HERE / case.script), *case.arguments),
        TARGETS / case.target,
        include=case.include,
        timeout=60.0,
    )


def before_and_after(case: Case, folder: Path) -> dict[str, Any]:
    """Divergence rate of independent pairs: untraced, traced and with every control."""
    rows: dict[str, Any] = {}
    setups = {
        "untraced": ("none", ()),
        "traced": ("control", ()),
        "all controls": ("control", controls.NAMES),
    }
    for label, (trace, chosen) in setups.items():
        saved = folder / f"rate-{label.replace(' ', '-')}.json"
        if saved.exists():
            rows[label] = json.loads(saved.read_text(encoding="utf-8"))
            continue
        spec = replace(spec_of(case), trace=trace).with_controls(chosen)
        oracles = ["output"] if trace == "none" else list(ORACLES)
        differing = dict.fromkeys(oracles, 0)
        places: dict[str, int] = {}
        results = []
        for _ in range(PAIRS):
            pair = [execute(spec, folder / "pairs" / side) for side in "ab"]
            results += [(run.exit_code, round(run.seconds, 3)) for run in pair]
            found = compare(*pair)
            for oracle in oracles:
                item = found.under(oracle)
                if item is not None:
                    differing[oracle] += 1
                    place = f"{oracle}: {signature(item)}"
                    places[place] = places.get(place, 0) + 1
        rows[label] = {
            "pairs": PAIRS,
            "differing": differing,
            "intervals": {name: wilson_interval(n, PAIRS) for name, n in differing.items()},
            "first_differences": places,
            "runs": results,
        }
        folder.mkdir(parents=True, exist_ok=True)
        saved.write_text(json.dumps(rows[label]), encoding="utf-8")
        sys.stderr.write(f"{label}: {differing} of {PAIRS}\n")
    return rows


def run_case(name: str, results: Path = RESULTS) -> None:
    """Everything about one case. Existing results are kept."""
    case = CASES[name]
    path = results / f"{name}.json"
    if path.exists():
        return
    os.environ["PYTHONPATH"] = str(TARGETS / case.target)
    folder = ROOT / ".whydiverge" / "systems" / name
    payload: dict[str, Any] = {
        "case": asdict(case),
        "commit": COMMITS[case.target][1],
        "machine": machine(),
        "rates": before_and_after(case, folder),
        "attribution": {},
    }
    for oracle in ORACLES:
        spec = spec_of(case)
        say = lambda text: sys.stderr.write(text + "\n")  # noqa: E731
        result = Attributor(spec, folder / oracle, Settings(), oracle, say).run()
        judged = judge(scan_program(spec), result)
        counts: dict[str, int] = {}
        for item in judged:
            counts[item.status] = counts.get(item.status, 0) + 1
        payload["attribution"][oracle] = {
            "result": result.to_dict(),
            "finding_counts": counts,
            "causes": [i.to_dict() for i in judged if i.status == "cause"],
        }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    sys.stderr.write(f"wrote {path}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CASES, action="append")
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--results", type=Path, default=RESULTS)
    args = parser.parse_args()
    if args.fetch:
        fetch()
    for name in args.case or CASES:
        run_case(name, args.results)


if __name__ == "__main__":
    main()
