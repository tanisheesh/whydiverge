"""Runs the user's command once, with the recorder and the chosen controls."""

import ctypes
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path

from whydiverge.trace import CodeTable, Trace, TraceError, load_all

RUNTIME_DIR = Path(__file__).parent / "_runtime"
DEADLOCK_EXIT = 97
_ADDRESS = re.compile(rb"\bat 0x[0-9A-Fa-f]+")
_NO_ASLR = 0x0040000


@dataclass(frozen=True)
class RunSpec:
    """What to run and how."""

    command: tuple[str, ...]
    cwd: Path
    controls: tuple[str, ...] = ()
    sites: tuple[tuple[str, tuple[str, ...]], ...] = ()
    trace: str = "control"
    include: tuple[str, ...] = ()
    perturb: bool = True
    timeout: float = 60.0
    max_events: int = 2_000_000

    def with_controls(
        self, controls: Sequence[str], sites: dict[str, tuple[str, ...]] | None = None
    ) -> "RunSpec":
        """Copy with other controls. ``sites`` limits a control to some call sites."""
        chosen = tuple(sorted((sites or {}).items()))
        return replace(self, controls=tuple(controls), sites=chosen)

    def roots(self) -> list[Path]:
        """Folders whose files count as the program under test."""
        roots = [self.cwd]
        for argument in self.command[1:]:
            script = self.cwd / argument
            if argument.endswith(".py") and script.is_file():
                roots.append(script.resolve().parent)
                break
        return roots


@dataclass
class RunResult:
    """What one run did."""

    exit_code: int | None
    stdout: bytes
    stderr: bytes
    seconds: float
    trace: Trace | None = None
    children: dict[str, Trace] = field(default_factory=dict)
    """Traces of child processes that ran Python, by logical name."""

    @property
    def traces(self) -> list[Trace]:
        """Of all processes, the first one in front."""
        return [self.trace, *self.children.values()] if self.trace is not None else []

    @property
    def hung(self) -> bool:
        """Did it hit the timeout, or deadlock while threads were serialised?"""
        return self.exit_code is None or self.exit_code == DEADLOCK_EXIT


def normalise(output: bytes) -> bytes:
    """Remove differences that no program logic can cause by itself."""
    return _ADDRESS.sub(b"at 0x?", output.replace(b"\r\n", b"\n"))


def _config_text(spec: RunSpec, run_dir: Path) -> str:
    """One ``key<TAB>value`` pair per line, which the runtime can read without imports."""
    pairs = [
        ("run_dir", str(run_dir)),
        *(("root", str(root)) for root in spec.roots()),
        *(("control", name) for name in spec.controls),
        *(("limited", name) for name, _ in spec.sites),
        *(("site", f"{name} {site}") for name, sites in spec.sites for site in sites),
        *(("include", name) for name in spec.include),
        ("trace", spec.trace),
        ("perturb", "1" if spec.perturb else "0"),
        ("max_events", str(spec.max_events)),
    ]
    return "".join(f"{key}\t{value}\n" for key, value in pairs)


def _environment(spec: RunSpec, config_path: Path) -> dict[str, str]:
    env = dict(os.environ)
    inherited = env.get("PYTHONPATH")
    env["PYTHONPATH"] = os.pathsep.join([str(RUNTIME_DIR), *([inherited] if inherited else [])])
    env["WHYDIVERGE_CONFIG"] = str(config_path)
    if "hashseed" in spec.controls:
        env["PYTHONHASHSEED"] = "0"
    return env


@contextmanager
def _without_aslr(active: bool) -> Iterator[None]:
    """Turn address randomisation off for processes started by this thread."""
    if not active:
        yield
        return
    libc = ctypes.CDLL(None, use_errno=True)
    before = libc.personality(ctypes.c_ulong(0xFFFFFFFF))
    libc.personality(ctypes.c_ulong(before | _NO_ASLR))
    try:
        yield
    finally:
        libc.personality(ctypes.c_ulong(before))


def _kill_tree(process: subprocess.Popen[bytes]) -> None:
    """Stop the command and its children. Only processes this module started."""
    if sys.platform == "win32":
        taskkill = shutil.which("taskkill") or "taskkill"
        subprocess.run(  # noqa: S603 - fixed arguments and our own child's pid
            [taskkill, "/PID", str(process.pid), "/T", "/F"], capture_output=True, check=False
        )
        process.kill()
    else:
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def execute(spec: RunSpec, run_dir: Path, table: CodeTable | None = None) -> RunResult:
    """Run the command. ``trace="none"`` adds nothing to it.

    ``run_dir`` can be reused: files of an earlier run are replaced.
    """
    run_dir = run_dir.resolve()
    run_dir.mkdir(parents=True, exist_ok=True)
    for stale in [*run_dir.glob("trace-*.jsonl.gz"), *run_dir.glob("process-*")]:
        stale.unlink()
    config_path = run_dir / "config.txt"
    config_path.write_text(_config_text(spec, run_dir), encoding="utf-8")
    traced = spec.trace != "none"
    env = _environment(spec, config_path) if traced else dict(os.environ)
    fixed_addresses = traced and "identity" in spec.controls and sys.platform == "linux"
    executable = shutil.which(spec.command[0])
    if executable is None:
        raise FileNotFoundError(f"command not found: {spec.command[0]}")

    out_path, err_path = run_dir / "stdout.txt", run_dir / "stderr.txt"
    started = time.perf_counter()
    with out_path.open("wb") as out, err_path.open("wb") as err:
        with _without_aslr(fixed_addresses):
            process = subprocess.Popen(  # noqa: S603 - running the user's command is the purpose
                [executable, *spec.command[1:]],
                cwd=spec.cwd,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=err,
                start_new_session=sys.platform != "win32",
            )
        exit_code: int | None
        try:
            exit_code = process.wait(spec.timeout)
        except subprocess.TimeoutExpired:
            _kill_tree(process)
            exit_code = None
        except BaseException:
            _kill_tree(process)
            raise
    seconds = time.perf_counter() - started
    trace: Trace | None = None
    children: dict[str, Trace] = {}
    if traced:
        try:
            trace, children = load_all(run_dir, table or CodeTable())
        except TraceError as error:
            if exit_code is not None:
                detail = err_path.read_bytes()[-2000:].decode("utf-8", "replace").strip()
                raise TraceError(f"{error}\n\nThe command printed:\n{detail}") from error
    output = out_path.read_bytes(), err_path.read_bytes()
    return RunResult(exit_code, *output, seconds, trace, children)
