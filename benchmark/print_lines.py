"""Runs a script and notes which source line wrote each line of output.

This is the baseline for finding a divergence: compare the outputs, then look
up the statement that printed the first line that differs.
"""

import io
import json
import runpy
import sys
from pathlib import Path
from types import FrameType


class _Recorder(io.TextIOBase):
    def __init__(self, folder: str) -> None:
        self._folder = folder
        self.text = ""
        self.places: list[str] = []

    def write(self, text: str) -> int:
        frame: FrameType | None = sys._getframe(1)
        while frame is not None and not frame.f_code.co_filename.startswith(self._folder):
            frame = frame.f_back
        place = f"{Path(frame.f_code.co_filename).name}:{frame.f_lineno}" if frame else ""
        missing = self.text.count("\n") + 1 - len(self.places)
        self.places += [place] * (missing + text.rstrip("\n").count("\n"))
        self.text += text
        return len(text)


def main() -> None:
    script, target = sys.argv[1], sys.argv[2]
    folder = str(Path(script).resolve().parent)
    recorder = _Recorder(folder)
    sys.stdout = recorder
    sys.argv = [script]
    sys.path[0] = folder
    try:
        runpy.run_path(str(Path(folder) / Path(script).name), run_name="__main__")
    finally:
        sys.stdout = sys.__stdout__
        payload = {"lines": recorder.text.splitlines(), "places": recorder.places}
        Path(target).write_text(json.dumps(payload), encoding="utf-8")


if __name__ == "__main__":
    main()
