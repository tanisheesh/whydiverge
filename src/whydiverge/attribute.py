"""Finds a minimal set of controls that makes runs match, by experiment."""

import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from whydiverge import controls
from whydiverge.attribution import (
    EXPLAINED,
    NO_DIVERGENCE,
    PARTIAL,
    TOO_RARE,
    UNEXPLAINED,
    Attribution,
    Cause,
    Settings,
)
from whydiverge.compare import Comparison
from whydiverge.lab import DIVERGE, HANG, MATCH, Lab, Setup, Verdict
from whydiverge.runner import RunSpec
from whydiverge.search import Found, Search
from whydiverge.stats import ruled_out_rate, wilson_interval


class Attributor:
    """One attribution. Call :meth:`run` once."""

    def __init__(
        self, spec: RunSpec, folder: Path, settings: Settings, oracle: str = "behaviour",
        say: Callable[[str], None] = lambda _: None,
    ) -> None:  # fmt: skip
        if settings.timeout is not None:
            spec = replace(spec, timeout=settings.timeout)
        self._lab = Lab(spec, folder, oracle, jobs=settings.jobs, say=say)
        self._settings = settings
        self._say = say
        self._exit_codes: frozenset[int | None] = frozenset()

    def run(self) -> Attribution:
        """Baseline, all controls, delta debugging, call sites, confirmation."""
        lab, settings = self._lab, self._settings
        self._say("running without controls")
        baseline = lab.rate(Setup(()), settings.baseline_pairs)
        result = self._start_report(baseline)
        if baseline.outcome == HANG:
            result.status = UNEXPLAINED
            result.notes.append("the program hits the timeout without any control")
            return self._finish(result)
        if baseline.outcome == MATCH:
            baseline = lab.judge(Setup(()), settings.most_pairs)
            if baseline.outcome == MATCH:
                result.ruled_out = ruled_out_rate(settings.most_pairs)
                return self._finish(result)
            result.notes.append("diverges rarely: not seen in the first pairs, only in more runs")
        self._exit_codes = frozenset(baseline.exit_codes) | frozenset(result.baseline["exit_codes"])
        if settings.timeout is None:
            lab.spec = replace(lab.spec, timeout=max(10.0, 10 * baseline.seconds))
        self._attribute(result)
        return self._finish(result)

    def _start_report(self, baseline: Verdict) -> Attribution:
        settings = self._settings
        return Attribution(
            status=NO_DIVERGENCE,
            command=list(self._lab.spec.command),
            baseline=baseline.to_dict(),
            baseline_rate=baseline.diverged / baseline.compared,
            baseline_interval=wilson_interval(baseline.diverged, baseline.compared),
            settings={
                **vars(settings),
                "oracle": self._lab.oracle,
                "python": sys.version.split()[0],
                "platform": sys.platform,
            },
        )

    def _attribute(self, result: Attribution) -> None:
        settings = self._settings
        candidates = self._candidates(result)
        self._say(f"running with all controls: {', '.join(candidates)}")
        full = self._lab.judge(Setup(candidates), settings.pairs, exit_codes=self._exit_codes)
        if full.outcome not in (MATCH, DIVERGE):
            blamed = self._drop_harmful(candidates, result)
            if blamed is None:
                result.full, result.status = full.to_dict(), UNEXPLAINED
                result.notes.append(f"with all controls on, the outcome is '{full.outcome}'")
                return
            candidates, full = blamed
        if full.outcome == DIVERGE:
            full = self._lab.judge(
                Setup(candidates), settings.pairs, exit_codes=self._exit_codes, full=True
            )
        search = Search(
            self._lab, settings, self._exit_codes, self._say, frozenset(full.signatures)
        )
        found = search.minimise(candidates)
        result.full = (search.full or full).to_dict()
        result.residual = sorted(search.tolerated)
        result.notes += search.notes
        self._note_processes(result)
        if found is None:
            result.status = UNEXPLAINED
            return
        result.causes = self._explain(candidates, found, search)
        result.confirmed = found.confirmed.to_dict()
        result.status = PARTIAL if result.residual else EXPLAINED
        if not result.causes and result.residual:
            result.status = UNEXPLAINED
            result.notes.append("no control changes where the runs diverge")
        elif not result.causes:
            result.status = TOO_RARE
            result.notes.append("when checked again, the runs also agreed without any control")
        if not result.residual:
            result.ruled_out = ruled_out_rate(settings.most_pairs)

    @staticmethod
    def _note_processes(result: Attribution) -> None:
        example = (result.full or {}).get("example") or {}
        if result.residual and str(example.get("stream", "")).startswith("["):
            result.notes.append(
                "a child process still differs. No control decides which process runs first"
            )

    def _candidates(self, result: Attribution) -> tuple[str, ...]:
        """Leave out controls whose sources were never read. They cannot matter."""
        chosen = []
        for name in self._settings.candidates:
            untouched = name not in self._lab.observed_sites
            if controls.BY_NAME[name].per_site and untouched and name != "identity":
                result.excluded[name] = "no source of this kind was read in any run"
            else:
                chosen.append(name)
        return tuple(chosen)

    def _drop_harmful(
        self, candidates: tuple[str, ...], result: Attribution
    ) -> tuple[tuple[str, ...], Verdict] | None:
        """If all controls together break the program, try without each one in turn."""
        for name in candidates:
            rest = tuple(other for other in candidates if other != name)
            verdict = self._lab.judge(
                Setup(rest), self._settings.pairs, exit_codes=self._exit_codes
            )
            if verdict.outcome in (MATCH, DIVERGE):
                result.excluded[name] = "switching it on makes the program hang or fail"
                return rest, verdict
        return None

    def _explain(self, candidates: tuple[str, ...], found: Found, search: Search) -> list[Cause]:
        causes = []
        for name in found.controls:
            everything = search.site_keys(name)
            chosen = found.sites.get(name, everything)
            per_site = controls.BY_NAME[name].per_site
            without = found.without[name].to_dict()
            cause = Cause(name, list(chosen) if per_site else [], list(everything), without)
            self._say(f"collecting evidence for {name}")
            seen = self._witness(candidates, found, everything, name)
            if seen is not None:
                comparison, cause.streams = seen
                cause.evidence = comparison.to_dict()
            causes.append(cause)
        return causes

    def _witness(
        self, candidates: tuple[str, ...], found: Found, keys: tuple[str, ...], name: str
    ) -> tuple[Comparison, list[str]] | None:
        """Free only this cause, so that the first difference seen belongs to it."""
        attempts = max(self._settings.witness_attempts, 3 * found.without[name].compared)
        if name in found.sites:
            harmless = tuple(key for key in keys if key not in found.sites[name])
            seen = self._lab.witness(Setup.of(candidates, {name: harmless}), attempts)
        else:
            rest = tuple(other for other in candidates if other != name)
            seen = self._lab.witness(Setup(rest), attempts)
        if seen is None:
            others = tuple(other for other in found.controls if other != name)
            seen = self._lab.witness(Setup.of(others, found.sites), attempts)
        return seen

    def _finish(self, result: Attribution) -> Attribution:
        lab = self._lab
        result.runs = lab.runs
        result.uncovered = sorted(lab.uncovered)
        result.executed = sorted(lab.executed)
        result.observed_sites = {k: sorted(v) for k, v in sorted(lab.observed_sites.items())}
        return result
