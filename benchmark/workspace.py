"""Shared parts of the experiments: scratch copies, machine details, resumable results."""

import json
import os
import platform
import shutil
import sys
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from benchmark.truth import Program
from whydiverge import __version__

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = ROOT / ".whydiverge" / "benchmark"
RESULTS = ROOT / "results" / "benchmark" / sys.platform


def machine() -> dict[str, Any]:
    """Versions and hardware, saved with every result file."""
    return {
        "whydiverge": __version__,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor() or platform.machine(),
        "cpus": os.cpu_count(),
    }


def prepare(program: Program, experiment: str) -> Path:
    """Copy a program into an empty folder of its own, since some of them create files."""
    folder = SCRATCH / experiment / program.name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for file in program.files:
        shutil.copy(file, folder / file.name)
    return folder


def read_rows(path: Path) -> list[dict[str, Any]]:
    """All finished rows of a result file, without the header."""
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines[1:]]


def run_all(
    path: Path,
    config: dict[str, Any],
    programs: Iterable[Program],
    work: Callable[[Program], dict[str, Any]],
    jobs: int,
) -> list[dict[str, Any]]:
    """Run ``work`` on each program and append each row as soon as it is ready.

    Rows that are already in the file are kept, if they were made with the
    same configuration. A failure is recorded as a row and not hidden.
    """
    header = {"config": config, "machine": machine()}
    if path.is_file():
        first = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
        if first["config"] != config:
            raise SystemExit(f"{path} was made with other settings, move it away first")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(header) + "\n", encoding="utf-8")
    finished = {row["program"] for row in read_rows(path)}
    todo = [program for program in programs if program.name not in finished]

    def guarded(program: Program) -> dict[str, Any]:
        try:
            return {"program": program.name, **work(program)}
        except Exception as error:  # noqa: BLE001 - a failed program is a result
            return {"program": program.name, "error": f"{type(error).__name__}: {error}"}

    with ThreadPoolExecutor(jobs) as pool:
        for future in as_completed([pool.submit(guarded, program) for program in todo]):
            row = future.result()
            with path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row) + "\n")
            sys.stderr.write(f"{path.stem}: {row['program']} {row.get('error', 'done')}\n")
    return read_rows(path)
