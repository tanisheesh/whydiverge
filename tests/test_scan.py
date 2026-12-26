"""Static scan."""

from collections.abc import Callable
from pathlib import Path
from textwrap import dedent

import pytest

from benchmark.truth import load_programs
from whydiverge.scan import scan

Project = Callable[..., Path]


def categories(tmp_path: Path, source: str) -> list[tuple[int, str]]:
    path = tmp_path / "sample.py"
    path.write_text(dedent(source).lstrip("\n"), encoding="utf-8")
    return sorted({(f.line, f.category) for f in scan(path).findings})


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("import time\ntime.time()", [(2, "clock")]),
        ("from time import monotonic as tick\ntick()", [(2, "clock")]),
        ("import datetime as d\nd.datetime.now()", [(2, "clock")]),
        ("import random as r\nr.shuffle([])", [(2, "rng")]),
        ("from random import Random\nRandom()", [(2, "rng")]),
        ("import uuid\nuuid.uuid4()", [(2, "entropy")]),
        ("import secrets\nsecrets.token_hex()", [(2, "entropy")]),
        ("hash('a')", [(1, "hashseed")]),
        ("for x in {'a', 'b'}:\n    pass", [(1, "hashseed")]),
        ("import os\nos.listdir()", [(2, "dirorder")]),
        ("import threading\nthreading.Thread()", [(2, "threads")]),
        ("id(3)", [(1, "identity")]),
        ("import time\nf = dict(key=time.time)", [(2, "clock")]),
    ],
)
def test_each_kind_of_source(tmp_path: Path, source: str, expected: list[object]) -> None:
    assert categories(tmp_path, source) == expected


@pytest.mark.parametrize(
    "source",
    [
        "from random import Random\nRandom(4)",
        "import time\ntime.localtime(0)",
        "class T:\n    def time(self): ...\nT().time()",
        "def f(id):\n    return id",
        "x = [1]\nfor y in x:\n    pass",
    ],
)
def test_harmless_code_is_not_reported(tmp_path: Path, source: str) -> None:
    assert categories(tmp_path, source) == []


def test_follows_wrapper_modules(project: Project) -> None:
    folder = project(
        clockutil="from time import time as now", main="from clockutil import now as t\nt()"
    )
    assert [(f.file, f.line, f.symbol) for f in scan(folder).findings if f.line == 2] == [
        ("main.py", 2, "time.time")
    ]


def test_sets_of_objects_also_depend_on_addresses(tmp_path: Path) -> None:
    source = "def f(items):\n    chosen = set(items)\n    return list(chosen)"
    assert categories(tmp_path, source) == [(3, "hashseed"), (3, "identity")]


def test_sorting_lowers_the_confidence(tmp_path: Path) -> None:
    path = tmp_path / "sample.py"
    path.write_text("import os\nsorted(os.listdir())\nos.listdir()\n")
    assert {f.line: f.confidence for f in scan(path).findings} == {2: "low", 3: "high"}


def test_broken_file_is_listed_and_the_rest_is_scanned(project: Project) -> None:
    folder = project(bad="def (", good="import time\ntime.time()")
    result = scan(folder)
    assert [item.file for item in result.skipped] == ["bad.py"]
    assert [finding.file for finding in result.findings] == ["good.py"]


def test_missing_path_is_an_error(tmp_path: Path) -> None:
    with pytest.raises((OSError, ValueError)):
        scan(tmp_path / "missing")


@pytest.mark.parametrize("program", load_programs(), ids=lambda program: program.name)
def test_every_seeded_line_is_found(program: object) -> None:
    files, causes, decoys = program.files, program.causes, program.decoys  # type: ignore[attr-defined]
    findings = scan(files[0].parent if len(files) > 1 else files[0]).findings
    for (file, line), control in {**causes, **decoys}.items():
        assert any(
            f.file == file and f.line <= line <= f.end_line and f.category == control
            for f in findings
        ), (file, line, control)


def test_numpy_generators_are_controlled_and_seeded_ones_are_left_out(tmp_path: Path) -> None:
    path = tmp_path / "sample.py"
    path.write_text(
        "import numpy as np\n"
        "from numpy.random import default_rng, poisson\n"
        "np.random.rand(2)\n"
        "default_rng()\n"
        "default_rng(5)\n"
        "poisson(3)\n"
        "np.random.Generator(np.random.PCG64())\n"
        "np.random.Generator(np.random.PCG64(1))\n",
        encoding="utf-8",
    )
    found = scan(path).findings
    assert [(item.line, item.category) for item in found] == [
        (3, "rng"),
        (4, "rng"),
        (6, "rng"),
        (7, "rng"),
    ]
    assert all(item.controlled for item in found)
