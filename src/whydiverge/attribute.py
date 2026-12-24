"""Finds a minimal set of controls that makes runs match, by experiment."""

import sys
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from whydiverge import controls
from whydiverge.compare import Comparison
from whydiverge.ddmin import ddmin
from whydiverge.lab import DIVERGE, HANG, MATCH, Lab, Setup, Sites, Verdict
from whydiverge.runner import RunSpec
from whydiverge.stats import ruled_out_rate, wilson_interval

NO_DIVERGENCE = "no-divergence"
EXPLAINED = "explained"
PARTIAL = "partial"
UNEXPLAINED = "unexplained"


@dataclass(frozen=True)
class Settings:
    """How much evidence to collect."""

    pairs: int = 29
    search_pairs: int = 8
    baseline_pairs: int = 10
    witness_attempts: int = 20
    timeout: float | None = None
    refine_sites: bool = True
    jobs: int = 1
    candidates: tuple[str, ...] = controls.NAMES


@dataclass
class Cause:
    """A control that is needed, and what goes wrong without it."""

    control: str
    sites: list[str]
    """Call sites that have to be controlled. Empty for process-wide controls."""
    all_sites: list[str]
    without: dict[str, Any]
    """Verdict with every other control of the set still on."""
    evidence: dict[str, Any] | None = None
    streams: list[str] = field(default_factory=list)


@dataclass
class Attribution:
    """Result of ``attribute``."""

    status: str
    command: list[str]
    baseline: dict[str, Any]
    baseline_rate: float
    baseline_interval: tuple[float, float]
    settings: dict[str, Any]
    causes: list[Cause] = field(default_factory=list)
    full: dict[str, Any] | None = None
    """Verdict with every control on."""
    confirmed: dict[str, Any] | None = None
    """Verdict of the final set, from runs that were not used to find it."""
    residual: list[str] = field(default_factory=list)
    ruled_out: float | None = None
    """Smallest divergence rate that the matching runs rule out at 95%."""
    uncovered: list[str] = field(default_factory=list)
    executed: list[str] = field(default_factory=list)
    observed_sites: dict[str, list[str]] = field(default_factory=dict)
    excluded: dict[str, str] = field(default_factory=dict)
    """Candidates left out of the search, with the reason."""
    runs: int = 0
    notes: list[str] = field(default_factory=list)

    @property
    def controls(self) -> list[str]:
        """Names of the needed controls."""
        return [cause.control for cause in self.causes]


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
        self._tolerated: frozenset[str] = frozenset()
        self._search_pairs = settings.search_pairs

    def run(self) -> Attribution:
        """Baseline, all controls, delta debugging, confirmation, call sites."""
        lab, settings = self._lab, self._settings
        self._say("running without controls")
        baseline = lab.rate(Setup(()), settings.baseline_pairs)
        result = self._start_report(baseline)
        if baseline.outcome == HANG:
            result.status = UNEXPLAINED
            result.notes.append("the program hits the timeout without any control")
            return self._finish(result)
        if baseline.outcome == MATCH:
            baseline = lab.judge(Setup(()), settings.pairs)
            if baseline.outcome == MATCH:
                result.ruled_out = ruled_out_rate(settings.pairs)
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
            self._tolerated = frozenset(full.signatures)
            result.residual = sorted(self._tolerated)
        result.full = full.to_dict()

        needed = self._minimise(candidates, result)
        if needed is None:
            result.status = UNEXPLAINED
            return
        result.causes, result.confirmed = needed
        result.status = PARTIAL if result.residual else EXPLAINED
        if not result.causes:
            result.status = UNEXPLAINED
            result.notes.append("no control changes where the runs diverge")
        if not result.residual:
            result.ruled_out = ruled_out_rate(settings.pairs)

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

    def _accepts(self, setup: Setup, pairs: int) -> Verdict:
        return self._lab.judge(setup, pairs, tolerated=self._tolerated, exit_codes=self._exit_codes)

    def _holds(self, chosen: tuple[str, ...]) -> bool:
        return self._accepts(Setup(chosen), self._search_pairs).outcome == MATCH

    def _minimise(
        self, candidates: tuple[str, ...], result: Attribution
    ) -> tuple[list[Cause], dict[str, Any]] | None:
        """Search with few runs, confirm with many, search again if that fails."""
        pairs = self._settings.pairs
        while True:
            self._say(f"searching for a minimal set ({self._search_pairs} pairs per step)")
            found, without = self._drop_unneeded(ddmin(candidates, self._holds))
            self._say("confirming the set with fresh runs")
            confirmed = self._accepts(Setup(found), pairs)
            if confirmed.outcome == MATCH:
                break
            if self._search_pairs >= pairs:
                result.notes.append("the minimal set did not hold when it was confirmed")
                return None
            self._search_pairs = min(pairs, self._search_pairs * 2)
            self._say("the set did not hold, searching again with more runs")
        sites: Sites = {}
        if self._settings.refine_sites:
            sites, narrowed = self._confirmed_sites(found, result)
            confirmed = narrowed or confirmed
        return self._explain(candidates, found, sites, without), confirmed.to_dict()

    def _drop_unneeded(self, found: tuple[str, ...]) -> tuple[tuple[str, ...], dict[str, Verdict]]:
        """Take each control away once more, now with the full number of runs."""
        without: dict[str, Verdict] = {}
        for name in found:
            rest = tuple(other for other in found if other != name)
            verdict = self._accepts(Setup(rest), self._settings.pairs)
            if verdict.outcome == MATCH:
                return self._drop_unneeded(rest)
            without[name] = verdict
        return found, without

    def _confirmed_sites(
        self, found: tuple[str, ...], result: Attribution
    ) -> tuple[Sites, Verdict | None]:
        """Narrow to call sites, and check the outcome like the control set itself."""
        pairs = self._search_pairs
        while True:
            sites = self._minimise_sites(found, pairs)
            if not sites:
                return {}, None
            self._say("confirming the call sites with fresh runs")
            verdict = self._accepts(Setup.of(found, sites), self._settings.pairs)
            if verdict.outcome == MATCH:
                return sites, verdict
            if pairs >= self._settings.pairs:
                result.notes.append("call sites could not be narrowed down reliably")
                return {}, None
            pairs = min(self._settings.pairs, pairs * 2)

    def _minimise_sites(self, found: tuple[str, ...], pairs: int) -> Sites:
        """For each control, find the call sites that really need it."""
        sites: Sites = {}
        for name in found:
            keys = self._site_keys(name)
            if not controls.BY_NAME[name].per_site or len(keys) < 2:
                continue
            self._say(f"narrowing {name} down from {len(keys)} call sites")

            def accept(subset: tuple[str, ...], name: str = name) -> bool:
                setup = Setup.of(found, {**sites, name: subset})
                return self._accepts(setup, pairs).outcome == MATCH

            if accept(keys):
                sites[name] = ddmin(keys, accept)
        return sites

    def _site_keys(self, name: str) -> tuple[str, ...]:
        """Known call sites. Library code without a caller in scope is the empty string."""
        known = sorted(self._lab.observed_sites.get(name, ()))
        return tuple(dict.fromkeys("" if site.startswith("<") else site for site in known))

    def _explain(
        self,
        candidates: tuple[str, ...],
        found: tuple[str, ...],
        sites: Sites,
        without: dict[str, Verdict],
    ) -> list[Cause]:
        causes = []
        for name in found:
            everything = self._site_keys(name)
            chosen = sites.get(name, everything)
            per_site = controls.BY_NAME[name].per_site
            cause = Cause(
                name, list(chosen) if per_site else [], list(everything), without[name].to_dict()
            )
            self._say(f"collecting evidence for {name}")
            seen = self._witness(candidates, found, sites, name)
            if seen is not None:
                comparison, cause.streams = seen
                cause.evidence = comparison.to_dict()
            causes.append(cause)
        return causes

    def _witness(
        self, candidates: tuple[str, ...], found: tuple[str, ...], sites: Sites, name: str
    ) -> tuple[Comparison, list[str]] | None:
        """Free only this cause, so that the first difference seen belongs to it."""
        attempts = self._settings.witness_attempts
        rest = tuple(other for other in candidates if other != name)
        harmless = tuple(key for key in self._site_keys(name) if key not in sites.get(name, ()))
        if name in sites:
            seen = self._lab.witness(Setup.of(candidates, {name: harmless}), attempts)
        else:
            seen = self._lab.witness(Setup(rest), attempts)
        if seen is None:
            others = tuple(other for other in found if other != name)
            seen = self._lab.witness(Setup.of(others, sites), attempts)
        return seen

    def _finish(self, result: Attribution) -> Attribution:
        lab = self._lab
        result.runs = lab.runs
        result.uncovered = sorted(lab.uncovered)
        result.executed = sorted(lab.executed)
        result.observed_sites = {k: sorted(v) for k, v in sorted(lab.observed_sites.items())}
        return result
