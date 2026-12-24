"""The result of an attribution, and how it is saved."""

from dataclasses import asdict, dataclass, field
from typing import Any

from whydiverge import controls

NO_DIVERGENCE = "no-divergence"
EXPLAINED = "explained"
PARTIAL = "partial"
UNEXPLAINED = "unexplained"
TOO_RARE = "too-rare"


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

    def to_dict(self) -> dict[str, Any]:
        """Plain data for JSON."""
        return asdict(self)

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "Attribution":
        """Read back what :meth:`to_dict` wrote."""
        known = {**data, "causes": [Cause(**cause) for cause in data["causes"]]}
        known["baseline_interval"] = tuple(data["baseline_interval"])
        return Attribution(**known)
