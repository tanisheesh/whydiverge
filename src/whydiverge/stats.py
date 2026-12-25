"""How much a number of matching runs is worth."""

import math


def _check_probability(value: float, name: str) -> None:
    if not 0 < value < 1:
        raise ValueError(f"{name} must be between 0 and 1, got {value}")


def pairs_needed(rate: float, confidence: float = 0.95) -> int:
    """Pairs to run so that a divergence rate of ``rate`` is seen with this confidence."""
    _check_probability(rate, "rate")
    _check_probability(confidence, "confidence")
    return math.ceil(math.log(1 - confidence) / math.log(1 - rate))


def ruled_out_rate(pairs: int, confidence: float = 0.95) -> float:
    """Smallest divergence rate that ``pairs`` matching pairs rule out.

    The tool makes ``2 * pairs`` runs and compares all of them with the first
    instead of forming separate pairs. That is at least as strong: if outcomes have
    probabilities ``q_i`` and a pair differs with probability
    ``p = 1 - sum(q_i**2)``, then ``N`` runs all agree with probability
    ``sum(q_i**N) <= (1 - p)**(N / 2)``.
    """
    if pairs < 1:
        raise ValueError("at least one pair is needed")
    _check_probability(confidence, "confidence")
    return 1 - math.exp(math.log(1 - confidence) / pairs)


def wilson_interval(hits: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a rate."""
    if total < 1 or not 0 <= hits <= total:
        raise ValueError(f"invalid counts: {hits} of {total}")
    share = hits / total
    scale = 1 + z * z / total
    centre = (share + z * z / (2 * total)) / scale
    margin = z * math.sqrt(share * (1 - share) / total + z * z / (4 * total * total)) / scale
    return max(0.0, centre - margin), min(1.0, centre + margin)
