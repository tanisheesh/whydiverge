"""Repeats runs under one configuration and turns them into a verdict."""

import hashlib
import json
import shutil
import statistics
import sys
import threading
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any

from whydiverge import __version__
from whydiverge.compare import Comparison, Divergence, compare
from whydiverge.runner import RunResult, RunSpec, execute
from whydiverge.scan.project import python_files
from whydiverge.trace import MAIN, CodeTable

Sites = dict[str, tuple[str, ...]]
MATCH, DIVERGE, HANG, BROKEN = "match", "diverge", "hang", "broken"


@dataclass(frozen=True)
class Setup:
    """Which controls are on, and for which call sites (missing means all)."""

    controls: tuple[str, ...]
    sites: tuple[tuple[str, tuple[str, ...]], ...] = ()

    @staticmethod
    def of(controls: Iterable[str], sites: Sites | None = None) -> "Setup":
        """Build a setup. Sites of controls that are off are dropped."""
        chosen = tuple(controls)
        kept = {name: value for name, value in (sites or {}).items() if name in chosen}
        return Setup(chosen, tuple(sorted(kept.items())))


@dataclass
class Verdict:
    """Outcome of repeating one setup."""

    outcome: str
    runs: int
    compared: int
    diverged: int
    seconds: float
    exit_codes: list[int | None] = field(default_factory=list)
    signatures: list[str] = field(default_factory=list)
    example: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Plain data for JSON."""
        return asdict(self)


def signature(divergence: Divergence) -> str:
    """Names the place of a divergence, so that repeats can be recognised."""
    return f"{divergence.kind}@{divergence.where}"


class Lab:
    """Runs the command and remembers every verdict in a journal file.

    When the tool is started again with the same command and settings, finished
    verdicts are read back instead of being measured again.
    """

    def __init__(
        self,
        spec: RunSpec,
        folder: Path,
        oracle: str,
        *,
        jobs: int = 1,
        say: Callable[[str], None] = lambda _: None,
    ) -> None:
        self._jobs = jobs
        self._lock = threading.Lock()
        self.spec = spec
        self.oracle = oracle
        self.runs = 0
        self.observed_sites: dict[str, set[str]] = {}
        self.executed: set[str] = set()
        self.uncovered: set[str] = set()
        self._say = say
        self._table = CodeTable()
        self._scratch = folder / "runs"
        self._journal_path = folder / "journal.jsonl"
        self._journal: dict[str, dict[str, Any]] = {}
        self._sequence: dict[str, int] = {}
        folder.mkdir(parents=True, exist_ok=True)
        self._identity = self._describe_experiment()
        self._load_journal()

    def _describe_experiment(self) -> str:
        """Changing the command, its files, the settings or Python starts a new experiment."""
        digest = hashlib.sha256()
        for root in self.spec.roots():
            for file in python_files(root):
                digest.update(file.read_bytes())
        parts = [
            __version__, self.spec.command, str(self.spec.cwd), self.oracle, self.spec.include,
            self.spec.perturb, sys.version, digest.hexdigest(),
        ]  # fmt: skip
        return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:16]

    def _load_journal(self) -> None:
        if not self._journal_path.exists():
            return
        for line in self._journal_path.read_text(encoding="utf-8").splitlines():
            try:
                record = json.loads(line)
            except json.JSONDecodeError:  # the last line of an interrupted run
                continue
            if record.get("experiment") == self._identity:
                self._journal[record["key"]] = record

    def _key(self, *parts: Any) -> str:
        """Repeating the same question gets a new key, so repeats are fresh runs."""
        text = json.dumps(parts)
        number = self._sequence[text] = self._sequence.get(text, 0) + 1
        return hashlib.sha256(f"{text}#{number}".encode()).hexdigest()[:20]

    def run(self, setup: Setup, trace: str = "control", slot: int = 0) -> RunResult:
        """One run. Scratch folders are reused, so paths stay the same between runs."""
        scratch = self._scratch / str(slot)
        shutil.rmtree(scratch, ignore_errors=True)
        spec = replace(self.spec.with_controls(setup.controls, dict(setup.sites)), trace=trace)
        result = execute(spec, scratch, self._table)
        with self._lock:
            self.runs += 1
            for trace_of_process in result.traces:
                for control, _, site in trace_of_process.counts:
                    self.observed_sites.setdefault(control, set()).add(site)
                self.uncovered.update(trace_of_process.uncovered)
        return result

    def run_many(self, setup: Setup, count: int) -> list[RunResult]:
        """Several independent runs, ``jobs`` at a time."""
        if self._jobs == 1 or count == 1:
            return [self.run(setup) for _ in range(count)]
        with ThreadPoolExecutor(self._jobs) as pool:
            return list(pool.map(lambda slot: self.run(setup, slot=slot), range(count)))

    def note_executed(self, result: RunResult) -> None:
        """Remember which lines ran. Slow for long traces, so call it once or twice."""
        for trace in result.traces:
            for stream in trace.streams.values():
                self.executed.update(trace.place(event) for event in set(stream.events))

    def judge(
        self,
        setup: Setup,
        pairs: int,
        *,
        tolerated: frozenset[str] = frozenset(),
        exit_codes: frozenset[int | None] | None = None,
        full: bool = False,
    ) -> Verdict:
        """Run ``2 * pairs`` times and compare every run with the first.

        Stops at the first difference that is not tolerated, unless ``full``.
        ``exit_codes`` are the statuses seen without controls. A new one means
        the controls broke the program, which must not count as a match.
        """
        expected = None if exit_codes is None else sorted(map(str, exit_codes))
        key = self._key(setup.controls, setup.sites, pairs, sorted(tolerated), expected, full)
        saved = self._journal.get(key)
        if saved is not None:
            self._restore(saved)
            return Verdict(**saved["verdict"])
        before = self.runs
        verdict = self._measure(setup, pairs, tolerated, exit_codes, full)
        self._store(key, verdict, self.runs - before)
        names = ",".join(setup.controls) or "none"
        limited = f" ({sum(len(s) for _, s in setup.sites)} sites)" if setup.sites else ""
        self._say(f"  controls {names}{limited}: {verdict.outcome} after {verdict.runs} runs")
        return verdict

    def _measure(
        self,
        setup: Setup,
        pairs: int,
        tolerated: frozenset[str],
        exit_codes: frozenset[int | None] | None,
        full: bool,
    ) -> Verdict:
        verdict = Verdict(MATCH, 0, 0, 0, 0.0)
        times: list[float] = []
        reference: RunResult | None = None
        remaining = 2 * pairs
        while remaining and not self._settled(verdict, full):
            batch = self.run_many(setup, min(self._jobs, remaining))
            remaining -= len(batch)
            for current in batch:
                if self._settled(verdict, full):
                    break
                times.append(current.seconds)
                verdict.runs += 1
                verdict.exit_codes.append(current.exit_code)
                if reference is None:
                    reference = current
                else:
                    self._count(verdict, compare(reference, current), tolerated)
                if current.hung and verdict.outcome != DIVERGE:
                    verdict.outcome = HANG
                elif exit_codes is not None and current.exit_code not in exit_codes:
                    verdict.outcome = BROKEN
        verdict.seconds = statistics.median(times)
        return verdict

    @staticmethod
    def _settled(verdict: Verdict, full: bool) -> bool:
        return verdict.outcome in (HANG, BROKEN) or (verdict.outcome == DIVERGE and not full)

    def _count(self, verdict: Verdict, comparison: Comparison, tolerated: frozenset[str]) -> None:
        verdict.compared += 1
        found = comparison.under(self.oracle)
        if found is None:
            return
        verdict.diverged += 1
        verdict.example = verdict.example or found.to_dict()
        place = signature(found)
        if place not in verdict.signatures:
            verdict.signatures.append(place)
        if place not in tolerated:
            verdict.outcome = DIVERGE

    def rate(self, setup: Setup, pairs: int) -> Verdict:
        """Divergence rate over independent pairs of runs."""
        key = self._key("rate", setup.controls, setup.sites, pairs)
        saved = self._journal.get(key)
        if saved is not None:
            self._restore(saved)
            return Verdict(**saved["verdict"])
        before = self.runs
        verdict = Verdict(MATCH, 0, 0, 0, 0.0)
        times: list[float] = []
        while verdict.compared < pairs:
            # In small batches, since traces of large programs fill the memory.
            batch = min(self._jobs, pairs - verdict.compared)
            results = self.run_many(setup, 2 * batch)
            if not times:
                self.note_executed(results[0])
            times += [result.seconds for result in results]
            verdict.exit_codes += [result.exit_code for result in results]
            for left, right in zip(results[::2], results[1::2], strict=True):
                self._count(verdict, compare(left, right), frozenset())
        verdict.runs, verdict.seconds = len(times), statistics.median(times)
        if None in verdict.exit_codes:
            verdict.outcome = HANG
        self._store(key, verdict, self.runs - before)
        return verdict

    def witness(self, setup: Setup, attempts: int) -> tuple[Comparison, list[str]] | None:
        """Look for one detailed pair that shows how the runs differ under ``setup``.

        Also returns the streams that differ. Not kept in the journal.
        """
        reference = self.run(setup, trace="values")
        for _ in range(attempts):
            other = self.run(setup, trace="values")
            found = compare(reference, other)
            if found.under(self.oracle) is not None:
                return found, _differing_streams(reference, other)
        return None

    def _store(self, key: str, verdict: Verdict, runs: int) -> None:
        record = {
            "experiment": self._identity,
            "key": key,
            "runs": runs,
            "verdict": verdict.to_dict(),
            "sites": {name: sorted(sites) for name, sites in self.observed_sites.items()},
            "executed": sorted(self.executed),
            "uncovered": sorted(self.uncovered),
        }
        with self._journal_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")

    def _restore(self, record: dict[str, Any]) -> None:
        self.runs += record["runs"]
        for name, sites in record["sites"].items():
            self.observed_sites.setdefault(name, set()).update(sites)
        self.executed.update(record["executed"])
        self.uncovered.update(record["uncovered"])


def _differing_streams(a: RunResult, b: RunResult) -> list[str]:
    names = []
    others = {trace.process: trace.streams for trace in b.traces}
    for trace in a.traces:
        prefix = "" if trace.process == MAIN else f"[{trace.process}] "
        for name, left in trace.streams.items():
            right = others.get(trace.process, {}).get(name)
            if right is None or left.events != right.events or left.payloads != right.payloads:
                names.append(prefix + name)
    return names
