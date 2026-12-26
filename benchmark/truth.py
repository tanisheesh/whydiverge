"""Reads the ground truth that is written in the benchmark programs."""

import re
from dataclasses import dataclass, field
from pathlib import Path

PROGRAMS = Path(__file__).parent / "programs"
_SOURCE = re.compile(r"#\s*(CAUSE|DECOY):\s*(\w+)")
_UNCONTROLLED = re.compile(r"#\s*UNCONTROLLED:\s*(\w+)")


@dataclass
class Program:
    """One benchmark program."""

    name: str
    files: list[Path]
    entry: str
    causes: dict[tuple[str, int], str] = field(default_factory=dict)
    decoys: dict[tuple[str, int], str] = field(default_factory=dict)
    diverge: set[tuple[str, int]] = field(default_factory=set)
    uncontrolled_on: set[str] = field(default_factory=set)

    @property
    def group(self) -> str:
        """``s``, ``d``, ``t`` or ``n``."""
        return self.name[0]

    @property
    def expected(self) -> set[str]:
        """Controls that the program needs."""
        return set(self.causes.values())

    @property
    def first_lines(self) -> set[tuple[str, int]]:
        """Lines that may be reported as the first divergence."""
        return self.diverge | set(self.causes)


def _read(program: Program) -> None:
    for path in program.files:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            place = (path.name, number)
            for kind, control in _SOURCE.findall(line):
                (program.causes if kind == "CAUSE" else program.decoys)[place] = control
            if "# DIVERGE" in line:
                program.diverge.add(place)
            program.uncontrolled_on.update(_UNCONTROLLED.findall(line))


def load_programs(pattern: str = "", folder: Path = PROGRAMS) -> list[Program]:
    """Programs of a folder whose name starts with the regular expression ``pattern``."""
    programs = []
    for path in sorted(folder.iterdir()):
        if path.name.startswith("__") or not re.match(pattern, path.name):
            continue
        if path.is_dir():
            program = Program(path.name, sorted(path.glob("*.py")), "main.py")
        else:
            program = Program(path.stem, [path], path.name)
        _read(program)
        programs.append(program)
    return programs
