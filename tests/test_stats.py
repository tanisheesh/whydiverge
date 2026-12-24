"""Statistics."""

import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from whydiverge.stats import pairs_needed, ruled_out_rate, wilson_interval


def test_29_pairs_rule_out_a_tenth() -> None:
    assert pairs_needed(0.1) == 29
    assert pairs_needed(0.05) == 59
    assert ruled_out_rate(29) < 0.1 < ruled_out_rate(28)


@given(st.floats(0.001, 0.9))
def test_needed_pairs_do_rule_the_rate_out(rate: float) -> None:
    assert ruled_out_rate(pairs_needed(rate)) <= rate + 1e-9


@given(
    st.lists(st.floats(0.001, 1.0), min_size=1, max_size=8),
    st.integers(1, 40),
)
def test_one_reference_is_at_least_as_strong_as_pairs(weights: list[float], pairs: int) -> None:
    """The inequality that the docstring of ``ruled_out_rate`` relies on."""
    total = math.fsum(weights)
    shares = [weight / total for weight in weights]
    all_agree = math.fsum(share ** (2 * pairs) for share in shares)
    pair_agrees = math.fsum(share**2 for share in shares)
    assert all_agree <= pair_agrees**pairs + 1e-12


def test_wilson_interval_matches_published_values() -> None:
    low, high = wilson_interval(0, 10)
    assert low == 0
    assert high == pytest.approx(0.2775, abs=1e-3)
    low, high = wilson_interval(5, 10)
    assert low == pytest.approx(0.2366, abs=1e-3)
    assert high == pytest.approx(0.7634, abs=1e-3)


@pytest.mark.parametrize("rate", [0.0, 1.0, -1.0])
def test_impossible_rates_are_rejected(rate: float) -> None:
    with pytest.raises(ValueError, match="rate"):
        pairs_needed(rate)


def test_impossible_counts_are_rejected() -> None:
    with pytest.raises(ValueError, match="pair"):
        ruled_out_rate(0)
    with pytest.raises(ValueError, match="invalid counts"):
        wilson_interval(3, 2)
