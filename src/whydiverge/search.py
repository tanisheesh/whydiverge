"""Searches for a minimal set of controls and call sites that makes runs match.

The number of runs follows what was measured. The search starts with few runs.
What it finds is then checked with many more, and if a difference shows up only
after ``k`` runs, the next search uses enough runs to see such a rare one.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field

from whydiverge import controls
from whydiverge.attribution import Settings
from whydiverge.ddmin import ddmin
from whydiverge.lab import DIVERGE, MATCH, Lab, Setup, Sites, Verdict

_AT_ONCE = 3
"""Comparisons. A cause that shows within them is frequent, or was seen by rare luck."""


def follow_rate(pairs: int, verdict: Verdict, limit: int) -> int:
    """Pairs for the next search, after ``verdict`` contradicted one with ``pairs``.

    A difference that took ``k`` runs to appear is missed by ``3 * k`` runs with
    a probability of about ``exp(-3)``, which is 5%.
    """
    return min(limit, max(2 * pairs, math.ceil(1.5 * verdict.compared)))


@dataclass
class Found:
    """A set that held in every check."""

    controls: tuple[str, ...]
    sites: Sites
    without: dict[str, Verdict]
    """Verdict with one control of the set taken away."""
    confirmed: Verdict


@dataclass
class Search:
    """One search. ``tolerated`` differences are there with every control on."""

    lab: Lab
    settings: Settings
    exit_codes: frozenset[int | None]
    say: Callable[[str], None]
    tolerated: frozenset[str] = frozenset()
    full: Verdict | None = None
    """Verdict of all controls with the largest number of runs, if it was needed."""
    notes: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._pairs = self.settings.search_pairs
        self._limit = self.settings.most_pairs

    def _accepts(self, setup: Setup, pairs: int) -> Verdict:
        return self.lab.judge(setup, pairs, tolerated=self.tolerated, exit_codes=self.exit_codes)

    def _holds(self, chosen: tuple[str, ...]) -> bool:
        return self._accepts(Setup(chosen), self._pairs).outcome == MATCH

    def minimise(self, candidates: tuple[str, ...]) -> Found | None:
        """Search, check with many runs, and search again with more if that fails."""
        while True:
            self.say(f"searching for a minimal set ({self._pairs} pairs per step)")
            found, without = self._drop_unneeded(ddmin(candidates, self._holds))
            sites, verdict = self._confirm(found, self._pairs_for(without))
            if verdict.outcome == MATCH:
                suspect = self._wrongly_suspected(candidates, found, without)
                if suspect is None:
                    return Found(found, sites, without, verdict)
                self.say(f"the set with {suspect} passed by luck, searching again without it")
                candidates = tuple(name for name in candidates if name != suspect)
            elif not self._widen(candidates, verdict):
                self.notes.append("the minimal set did not hold when it was confirmed")
                return None

    def _is_rare(self, verdict: Verdict) -> bool:
        """Too rare for the first search to see it reliably."""
        return verdict.compared > 2 * self.settings.search_pairs

    def _pairs_for(self, without: dict[str, Verdict]) -> int:
        """Four times the runs that the rarest cause took to show, within limits."""
        rarest = max((verdict.compared for verdict in without.values()), default=0)
        return min(3 * self._limit, max(self._limit, 2 * rarest))

    def _wrongly_suspected(
        self, candidates: tuple[str, ...], found: tuple[str, ...], without: dict[str, Verdict]
    ) -> str | None:
        """A control that only seemed to remove a rare difference.

        The search tries many sets. One without the real cause can pass by luck if
        the difference is rare. So a cause that does not show at once also has to show
        when it is the only thing that is not controlled.

        If it does not, either ``found`` passed by luck, or the other controls together
        happen to hide the difference as well. Many more runs of ``found`` tell which.
        """
        for name, verdict in without.items():
            if verdict.compared <= _AT_ONCE:
                continue
            rest = tuple(other for other in candidates if other != name)
            if self._accepts(Setup(rest), self._pairs_for({name: verdict})).outcome != MATCH:
                continue
            self.say(f"the other controls also work without {name}, checking the set again")
            if self._accepts(Setup(found), 3 * self._limit).outcome != MATCH:
                return name
            self.notes.append(f"all other controls together also work without {name}")
        return None

    def _widen(self, candidates: tuple[str, ...], verdict: Verdict) -> bool:
        """Prepare a search with more runs. False if that cannot help."""
        if verdict.outcome == DIVERGE and self._is_rare(verdict) and self.full is None:
            # Maybe too rare for the first check of all controls, so repeat that one as well.
            self.say("a rare difference appeared, checking all controls with more runs")
            self.notes.append(f"a rare difference appeared only in run {verdict.runs}")
            self.full = self.lab.judge(
                Setup(candidates), self._limit, exit_codes=self.exit_codes, full=True
            )
            self.tolerated |= frozenset(self.full.signatures)
        elif self._pairs >= self._limit:
            # The search accepted this set with many runs, so the difference is rare.
            new = frozenset(verdict.signatures) - self.tolerated
            if verdict.outcome != DIVERGE or not new:
                return False
            self.notes.append(f"too rare to attribute: {', '.join(sorted(new))}")
            self.tolerated |= new
        self._pairs = follow_rate(self._pairs, verdict, self._limit)
        self.say("the set did not hold, searching again with more runs")
        return True

    def _drop_unneeded(self, found: tuple[str, ...]) -> tuple[tuple[str, ...], dict[str, Verdict]]:
        """Take each control away once more, now with at least the usual number of runs."""
        without: dict[str, Verdict] = {}
        for name in found:
            rest = tuple(other for other in found if other != name)
            verdict = self._accepts(Setup(rest), max(self._pairs, self.settings.pairs))
            if verdict.outcome == MATCH:
                return self._drop_unneeded(rest)
            without[name] = verdict
        return found, without

    def _confirm(self, found: tuple[str, ...], final_pairs: int) -> tuple[Sites, Verdict]:
        """Narrow to call sites, then check the result with ``final_pairs``."""
        whole = Setup(found)
        if not self.settings.refine_sites or not self._refinable(found):
            self.say("confirming the set with fresh runs")
            return {}, self._accepts(whole, final_pairs)
        first = self._accepts(whole, self.settings.pairs)
        if first.outcome != MATCH:
            return {}, first
        pairs = self._pairs
        while True:
            sites = self._minimise_sites(found, pairs)
            self.say("confirming the result with fresh runs")
            verdict = self._accepts(Setup.of(found, sites), final_pairs)
            if verdict.outcome == MATCH or not sites:
                return sites, verdict
            verdict_of_set = self._accepts(whole, final_pairs)
            if verdict_of_set.outcome != MATCH:
                return {}, verdict_of_set
            if pairs >= self._limit:
                self.notes.append("call sites could not be narrowed down reliably")
                return {}, verdict_of_set
            pairs = follow_rate(pairs, verdict, self._limit)

    def _refinable(self, found: tuple[str, ...]) -> list[str]:
        return [
            name
            for name in found
            if controls.BY_NAME[name].per_site and len(self.site_keys(name)) > 1
        ]

    def _minimise_sites(self, found: tuple[str, ...], pairs: int) -> Sites:
        """For each control, find the call sites that really need it."""
        sites: Sites = {}
        for name in self._refinable(found):
            keys = self.site_keys(name)
            self.say(f"narrowing {name} down from {len(keys)} call sites")

            def accept(subset: tuple[str, ...], name: str = name) -> bool:
                setup = Setup.of(found, {**sites, name: subset})
                return self._accepts(setup, pairs).outcome == MATCH

            if accept(keys):
                sites[name] = ddmin(keys, accept)
        return sites

    def site_keys(self, name: str) -> tuple[str, ...]:
        """Known call sites. Library code without a caller in scope is the empty string."""
        known = sorted(self.lab.observed_sites.get(name, ()))
        return tuple(dict.fromkeys("" if site.startswith("<") else site for site in known))
