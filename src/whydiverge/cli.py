"""Command line interface."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from whydiverge import __version__, attribution, controls
from whydiverge.attribute import Attributor
from whydiverge.attribution import Attribution, Settings
from whydiverge.compare import ORACLES, compare
from whydiverge.findings import JudgedFinding, judge, relative_to_cwd, scan_program
from whydiverge.report import html, terminal
from whydiverge.runner import RunResult, RunSpec, execute
from whydiverge.scan import Finding, scan
from whydiverge.trace import CodeTable, TraceError, load_all

OK, DIFFERENT, FAILED = 0, 1, 2
_DEFAULT_FOLDER = Path(".whydiverge")


def _say(text: str) -> None:
    sys.stderr.write(text + "\n")
    sys.stderr.flush()


def _print(text: str) -> None:
    sys.stdout.write(text + "\n")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="whydiverge",
        description="Find where two runs of a Python program differ, and test what caused it.",
    )
    parser.add_argument("--version", action="version", version=f"whydiverge {__version__}")
    commands = parser.add_subparsers(dest="action", required=True)

    scanner = commands.add_parser("scan", help="list possible sources without running anything")
    scanner.add_argument("path", type=Path)
    scanner.add_argument("--json", action="store_true", help="print JSON")
    scanner.add_argument("--category", action="append", help="only this category, repeatable")

    recorder = commands.add_parser("record", help="run a command once and save its trace")
    recorder.add_argument("-o", "--output", type=Path, help="folder for the recording")
    recorder.add_argument("--controls", default="none", help="comma-separated, 'all' or 'none'")
    recorder.add_argument("--flow-only", action="store_true", help="do not record values")
    _add_run_options(recorder)

    differ = commands.add_parser("diff", help="compare two recordings")
    differ.add_argument("left", type=Path)
    differ.add_argument("right", type=Path)
    differ.add_argument("--json", action="store_true", help="print JSON")

    attributor = commands.add_parser("attribute", help="find which sources cause the divergence")
    attributor.add_argument("-o", "--output", type=Path, default=_DEFAULT_FOLDER / "attribution")
    defaults = Settings()
    attributor.add_argument("--pairs", type=int, default=defaults.pairs)
    attributor.add_argument(
        "--max-pairs", type=int, default=defaults.max_pairs, help="pairs for the final check"
    )
    attributor.add_argument("--search-pairs", type=int, default=defaults.search_pairs)
    attributor.add_argument("--baseline-pairs", type=int, default=defaults.baseline_pairs)
    attributor.add_argument("--controls", default="all", help="controls to consider")
    attributor.add_argument("--oracle", choices=ORACLES, default=ORACLES[0])
    attributor.add_argument("--jobs", type=int, default=1, help="runs at the same time")
    attributor.add_argument("--no-sites", action="store_true", help="do not narrow to call sites")
    _add_run_options(attributor)

    reporter = commands.add_parser("report", help="show a saved attribution")
    reporter.add_argument("path", type=Path, nargs="?", default=_DEFAULT_FOLDER / "attribution")
    reporter.add_argument("--format", choices=("terminal", "json", "html"), default="terminal")
    reporter.add_argument("-o", "--output", type=Path, help="write to this file")
    return parser


def _add_run_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--timeout", type=float, help="seconds per run")
    parser.add_argument("--include", action="append", default=[], help="also trace this package")
    parser.add_argument(
        "--no-perturb", action="store_true", help="do not permute directory listings"
    )
    parser.add_argument("--max-events", type=int, default=2_000_000, help="detail limit per run")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="-- command to run")


def _spec(args: argparse.Namespace, trace: str) -> RunSpec:
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        raise ValueError("no command given, write it after `--`")
    return RunSpec(
        command=tuple(command),
        cwd=Path.cwd(),
        trace=trace,
        include=tuple(args.include),
        perturb=not args.no_perturb,
        timeout=args.timeout or 60.0,
        max_events=args.max_events,
    )


def _scan(args: argparse.Namespace) -> int:
    result = scan(args.path)
    if args.category:
        kept = [finding for finding in result.findings if finding.category in args.category]
        result = type(result)(kept, result.skipped, result.files)
    if args.json:
        _print(json.dumps([finding.to_dict() for finding in result.findings], indent=2))
    else:
        _print(terminal.scan_text(result))
    return OK


def _next_folder() -> Path:
    base = _DEFAULT_FOLDER / "recordings"
    number = 1
    while (base / str(number)).exists():
        number += 1
    return base / str(number)


def _record(args: argparse.Namespace) -> int:
    folder: Path = args.output or _next_folder()
    if folder.exists() and any(folder.iterdir()):
        raise ValueError(f"{folder} is not empty")
    spec = _spec(args, "control" if args.flow_only else "values")
    result = execute(spec.with_controls(controls.parse(args.controls)), folder)
    meta = {"exit_code": result.exit_code, "seconds": result.seconds, "command": spec.command}
    (folder / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    status = "timed out" if result.exit_code is None else f"exit status {result.exit_code}"
    _print(f"recorded {relative_to_cwd(folder)} ({status}, {result.seconds:.2f} s)")
    return OK


def _load_recording(folder: Path, table: CodeTable) -> RunResult:
    if not (folder / "run.json").is_file():
        raise ValueError(f"{folder} is not a recording")
    meta = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    return RunResult(
        meta["exit_code"],
        (folder / "stdout.txt").read_bytes(),
        (folder / "stderr.txt").read_bytes(),
        meta["seconds"],
        *load_all(folder, table),
    )


def _diff(args: argparse.Namespace) -> int:
    table = CodeTable()
    comparison = compare(_load_recording(args.left, table), _load_recording(args.right, table))
    if args.json:
        _print(json.dumps(comparison.to_dict(), indent=2))
    else:
        _print(terminal.comparison_text(comparison))
    return OK if comparison.first is None else DIFFERENT


def _attribute(args: argparse.Namespace) -> int:
    for name in ("pairs", "max_pairs", "search_pairs", "baseline_pairs", "jobs"):
        if getattr(args, name) < 1:
            raise ValueError(f"--{name.replace('_', '-')} must be at least 1")
    settings = Settings(
        pairs=args.pairs,
        max_pairs=args.max_pairs,
        search_pairs=min(args.search_pairs, args.pairs),
        baseline_pairs=args.baseline_pairs,
        timeout=args.timeout,
        refine_sites=not args.no_sites,
        jobs=args.jobs,
        candidates=controls.parse(args.controls),
    )
    spec = _spec(args, "control")
    result = Attributor(spec, args.output, settings, args.oracle, _say).run()
    judged = judge(scan_program(spec), result)
    payload = {"attribution": result.to_dict(), "findings": [item.to_dict() for item in judged]}
    path = args.output / "attribution.json"
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    _print(terminal.attribution_text(result, judged))
    _say(f"saved {relative_to_cwd(path)}")
    return OK if result.status == attribution.NO_DIVERGENCE else DIFFERENT


def _load_attribution(path: Path) -> tuple[dict[str, Any], Attribution, list[JudgedFinding]]:
    file = path / "attribution.json" if path.is_dir() else path
    if not file.is_file():
        raise ValueError(f"no saved attribution at {path}")
    payload = json.loads(file.read_text(encoding="utf-8"))
    judged = []
    for item in payload["findings"]:
        status = item.pop("status")
        judged.append(JudgedFinding(Finding(**item), status))
    return payload, Attribution.from_dict(payload["attribution"]), judged


def _report(args: argparse.Namespace) -> int:
    payload, result, judged = _load_attribution(args.path)
    if args.format == "html":
        text = html.render(result, judged)
    elif args.format == "json":
        findings = [item.to_dict() for item in judged]
        text = json.dumps({**payload, "findings": findings}, indent=2) + "\n"
    else:
        text = terminal.attribution_text(result, judged) + "\n"
    if args.output is None:
        sys.stdout.write(text)
    else:
        args.output.write_text(text, encoding="utf-8")
        _print(f"wrote {relative_to_cwd(args.output)}")
    return OK


_ACTIONS = {
    "scan": _scan,
    "record": _record,
    "diff": _diff,
    "attribute": _attribute,
    "report": _report,
}


def main(argv: list[str] | None = None) -> int:
    """Entry point. 0: runs agree, 1: a divergence was found, 2: the tool failed."""
    for stream in (sys.stdout, sys.stderr):
        # Recorded values may hold characters that a Windows code page cannot show.
        getattr(stream, "reconfigure", lambda **_: None)(errors="replace")
    args = _parser().parse_args(argv)
    try:
        return _ACTIONS[args.action](args)
    except (OSError, ValueError, TraceError) as error:
        _say(f"whydiverge: {error}")
        return FAILED
    except KeyboardInterrupt:
        _say("whydiverge: interrupted, finished steps are saved")
        return FAILED
