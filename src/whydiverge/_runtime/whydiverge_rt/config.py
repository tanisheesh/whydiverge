"""Run configuration, passed from the parent process as a JSON file."""

CONTROLS = ("clock", "rng", "entropy", "hashseed", "dirorder", "threads", "identity")


class Config:
    """What to record and which sources to control in this process.

    A plain class: importing ``dataclasses`` would slow down every traced run.
    """

    def __init__(
        self,
        *,
        run_dir: str,
        roots: list[str],
        controls: frozenset[str] = frozenset(),
        sites: dict[str, frozenset[str]] | None = None,
        include: list[str] | None = None,
        trace: str = "control",
        perturb: bool = True,
        max_events: int = 2_000_000,
    ) -> None:
        self.run_dir = run_dir
        self.roots = roots
        self.controls = controls
        self.sites = sites or {}
        self.include = include or []
        self.trace = trace
        self.perturb = perturb
        self.max_events = max_events


def load(path: str) -> Config:
    """Read the configuration file. Unknown control names are an error.

    The format is one ``key<TAB>value`` pair per line. Keys may repeat.
    """
    values: dict[str, list[str]] = {}
    with open(path, encoding="utf-8") as handle:
        for line in handle.read().split("\n"):
            key, separator, value = line.partition("\t")
            if separator:
                values.setdefault(key, []).append(value)
    controls = frozenset(values.get("control", []))
    sites: dict[str, set[str]] = {name: set() for name in values.get("limited", [])}
    for entry in values.get("site", []):
        name, _, site = entry.partition(" ")
        sites[name].add(site)
    unknown = (controls | set(sites)) - set(CONTROLS)
    if unknown:
        raise ValueError(f"unknown controls: {sorted(unknown)}")
    return Config(
        run_dir=values["run_dir"][0],
        roots=values["root"],
        controls=controls,
        sites={name: frozenset(chosen) for name, chosen in sites.items()},
        include=values.get("include", []),
        trace=values["trace"][0],
        perturb=values["perturb"] == ["1"],
        max_events=int(values["max_events"][0]),
    )
