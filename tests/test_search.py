"""The search on simulated programs, where thousands of runs take no time."""

import random
from typing import cast

import pytest

from benchmark.search_simulation import FREQUENT, SimulatedLab, search_once, simulate
from whydiverge import controls
from whydiverge.attribution import Settings
from whydiverge.lab import DIVERGE, Lab, Setup, Verdict
from whydiverge.search import Search, follow_rate


def test_runs_follow_the_measured_rate() -> None:
    def seen_after(compared: int) -> Verdict:
        return Verdict(DIVERGE, compared + 1, compared, 1, 0.0)

    assert follow_rate(8, seen_after(3), 60) == 16
    assert follow_rate(8, seen_after(30), 60) == 45
    assert follow_rate(8, seen_after(100), 60) == 60


def test_frequent_causes_are_always_found_with_few_runs() -> None:
    result = simulate(0.5, searches=100)
    assert result["answers"] == {"exact": 100}
    assert result["mean_runs"] < 300


@pytest.mark.parametrize(("rate", "least_exact"), [(0.05, 190), (0.03, 170)])
def test_rare_causes_are_found_and_nothing_else_is_blamed(rate: float, least_exact: int) -> None:
    answers = simulate(rate, searches=200)["answers"]
    assert answers.get("wrong cause", 0) == 0
    assert answers["exact"] >= least_exact


def test_a_cause_that_is_too_rare_hardly_ever_leads_to_a_wrong_one() -> None:
    """Version 1.2 first blamed ``identity`` for a race that showed in 1 of 60 runs."""
    answers = simulate(0.01, searches=300)["answers"]
    assert answers.get("wrong cause", 0) <= 6


def test_a_rare_difference_that_nothing_controls_becomes_a_residual() -> None:
    for seed in range(50):
        lab = SimulatedLab({**FREQUENT, "wild": 0.04}, random.Random(seed))
        search = Search(cast(Lab, lab), Settings(), frozenset(), lambda _: None)
        found = search.minimise(controls.NAMES)
        assert found is not None
        assert set(found.controls) == set(FREQUENT)
        assert search.tolerated == {"wild"}
        assert search.notes


class CalmLab(SimulatedLab):
    """The race of ``threads`` never shows while all the other controls are on.

    This is what Huey did on Linux: each control changes the timing a little.
    """

    def judge(self, setup: Setup, pairs: int, **options: object) -> Verdict:
        everything_else = set(controls.NAMES) - {"threads"} <= set(setup.controls)
        causes, self.causes = self.causes, {} if everything_else else self.causes
        try:
            return super().judge(setup, pairs, **options)  # type: ignore[arg-type]
        finally:
            self.causes = causes


def test_a_right_cause_is_kept_when_the_other_controls_together_also_help() -> None:
    kept = 0
    for seed in range(100):
        lab = CalmLab({"entropy": 1.0, "threads": 0.05}, random.Random(seed))
        search = Search(cast(Lab, lab), Settings(), frozenset(), lambda _: None)
        found = search.minimise(controls.NAMES)
        kept += found is not None and set(found.controls) == {"entropy", "threads"}
    assert kept >= 95


def test_programs_without_a_cause_need_no_control() -> None:
    assert search_once({}, "quiet")[0] == "exact"
