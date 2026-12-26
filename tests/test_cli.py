"""The commands, as a user calls them."""

import json
import sys
from collections.abc import Callable
from html.parser import HTMLParser
from pathlib import Path

import pytest

from whydiverge.cli import main

SOURCE = """\
import random
value = random.random()
print("<b>&", value)


def never_called():
    return random.random()
"""


@pytest.fixture
def folder(project: Callable[..., Path], monkeypatch: pytest.MonkeyPatch) -> Path:
    path = project(main=SOURCE)
    monkeypatch.chdir(path)
    return path


def test_scan(folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["scan", "."]) == 0
    assert "main.py:2: [rng]" in capsys.readouterr().out
    assert main(["scan", ".", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["category"] == "rng"
    assert main(["scan", ".", "--category", "clock"]) == 0
    assert "0 possible sources" in capsys.readouterr().out


def test_record_and_diff(folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for name in "ab":
        assert main(["record", "-o", name, "--", sys.executable, "main.py"]) == 0
    assert main(["diff", "a", "b"]) == 1
    assert "first divergence at main.py:2" in capsys.readouterr().out
    assert main(["diff", "a", "a", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["value"] is None


def test_controlled_recordings_agree(folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for name in "ab":
        command = ["record", "-o", name, "--controls", "rng", "--", sys.executable, "main.py"]
        assert main(command) == 0
    assert main(["diff", "a", "b"]) == 0
    assert "no divergence in 1 pair" in capsys.readouterr().out


def test_attribute_and_report(folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
    few = [
        "--pairs",
        "4",
        "--max-pairs",
        "4",
        "--search-pairs",
        "2",
        "--baseline-pairs",
        "2",
        "--jobs",
        "3",
    ]
    assert main(["attribute", *few, "--", sys.executable, "main.py"]) == 1
    shown = capsys.readouterr().out
    assert "controlling rng is enough: no divergence in 4 pairs of runs" in shown
    assert "deterministic" not in shown
    assert "code that ran: 1, confirmed as a cause: 1 (1 more in code that did not run)" in shown

    assert main(["report"]) == 0
    assert capsys.readouterr().out == shown
    assert main(["report", "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["findings"][0]["status"] == "cause"
    assert main(["report", "--format", "html", "-o", "r.html"]) == 0
    page = (folder / "r.html").read_text(encoding="utf-8")
    assert "<b>&" not in page
    assert "main.py:7" not in page
    assert "1 more findings are in code that did not run" in page
    assert "&lt;b&gt;&amp;" in page
    assert "http" not in page
    assert "<script" not in page
    HTMLParser().feed(page)


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["record"], "no command given"),
        (["record", "--controls", "magic", "--", "python"], "unknown control 'magic'"),
        (["record", "--", "no-such-command"], "command not found"),
        (["diff", "x", "y"], "is not a recording"),
        (["report", "nowhere"], "no saved attribution"),
        (["scan", "nowhere"], "nowhere"),
        (["attribute", "--pairs", "0", "--", "python"], "--pairs must be at least 1"),
    ],
)
def test_mistakes_get_a_message(
    folder: Path, capsys: pytest.CaptureFixture[str], arguments: list[str], message: str
) -> None:
    assert main(arguments) == 2
    assert message in capsys.readouterr().err


def test_recording_is_never_overwritten(folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (folder / "a").mkdir()
    (folder / "a" / "keep.txt").write_text("mine")
    assert main(["record", "-o", "a", "--", sys.executable, "main.py"]) == 2
    assert "not empty" in capsys.readouterr().err
