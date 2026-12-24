"""The script that records the demo of the website."""

import importlib.util
import json
import os
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

SCRIPT = Path(__file__).parents[1] / "web" / "scripts" / "record_demo.py"


@pytest.fixture
def recorder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[ModuleType]:
    spec = importlib.util.spec_from_file_location("record_demo", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "TARGET", tmp_path / "demo.json")
    monkeypatch.setattr(module, "RUNS", 2)
    module.TARGET.write_text("old recording")
    yield module


def finish(module: ModuleType, monkeypatch: pytest.MonkeyPatch, exit_code: int | None) -> None:
    result = SimpleNamespace(exit_code=exit_code, stdout=b"half\n", stderr=b"it broke")
    monkeypatch.setattr(module, "execute", lambda spec, folder: result)


def test_saves_real_runs_and_ignores_a_seed_from_the_shell(
    recorder: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTHONHASHSEED", "0")
    recorder.main()
    assert "PYTHONHASHSEED" not in os.environ
    runs = json.loads(recorder.TARGET.read_text())["runs"]
    assert set(runs) == set(recorder.SETTINGS)
    assert all(len(recorded) == 2 for recorded in runs.values())
    assert runs["clock,hashseed"][0] == runs["clock,hashseed"][1]


@pytest.mark.parametrize("exit_code", [1, None], ids=["error", "timeout"])
def test_a_failed_run_keeps_the_old_recording(
    recorder: ModuleType, monkeypatch: pytest.MonkeyPatch, exit_code: int | None
) -> None:
    finish(recorder, monkeypatch, exit_code)
    with pytest.raises(SystemExit, match="nothing saved"):
        recorder.main()
    assert recorder.TARGET.read_text() == "old recording"
