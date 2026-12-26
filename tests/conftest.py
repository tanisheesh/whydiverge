"""Shared helpers: small programs that are run through the tool."""

import sys
from collections.abc import Callable
from pathlib import Path
from textwrap import dedent

import pytest

from whydiverge.runner import RunResult, RunSpec, execute
from whydiverge.trace import CodeTable

Runner = Callable[..., RunResult]


@pytest.fixture
def project(tmp_path: Path) -> Callable[..., Path]:
    """Write files into a fresh project folder and return it."""

    def write(**files: str) -> Path:
        folder = tmp_path / "project"
        for name, text in files.items():
            path = folder / f"{name.replace('__', '/')}.py"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(dedent(text), encoding="utf-8")
        return folder

    return write


@pytest.fixture
def run(tmp_path: Path, project: Callable[..., Path]) -> Runner:
    """Run source text as ``main.py`` and return the result."""
    table = CodeTable()
    count = 0

    def start(source: str | None = None, *controls: str, **options: object) -> RunResult:
        nonlocal count
        count += 1
        folder = tmp_path / "project" if source is None else project(main=source)
        sites = dict(options.pop("sites", {}))  # type: ignore[call-overload]
        settings = {"trace": "values", "timeout": 30.0, **options}
        spec = RunSpec((sys.executable, "main.py"), folder, **settings)  # type: ignore[arg-type]
        return execute(spec.with_controls(controls, sites), tmp_path / f"run{count}", table)

    return start


def text(result: RunResult) -> str:
    """Standard output, after checking that the program did not fail."""
    assert result.exit_code == 0, result.stderr.decode()
    return result.stdout.decode().replace("\r\n", "\n").strip()
