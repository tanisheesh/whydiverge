"""Checks a static report against an attribution."""

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from whydiverge.attribution import Attribution, Cause
from whydiverge.runner import RunSpec
from whydiverge.scan import Finding, scan

CAUSE = "cause"
NOT_NEEDED = "not needed"
NOT_RUN = "not executed"
NO_CONTROL = "no control"
_CREATED_AT = re.compile(r"@(.+?)#\d+")


@dataclass(frozen=True)
class JudgedFinding:
    """A static finding and what the experiments say about it."""

    finding: Finding
    status: str

    def to_dict(self) -> dict[str, Any]:
        """Plain data for JSON."""
        return {**asdict(self.finding), "status": self.status}


def scan_program(spec: RunSpec) -> list[Finding]:
    """Scan the folders of the program under test, naming files like the traces do."""
    found: dict[Finding, None] = {}
    for root in spec.roots():
        found.update(dict.fromkeys(scan(root).findings))
    return list(found)


def _line_of(place: str) -> tuple[str, int] | None:
    file, _, line = place.rpartition(":")
    return (file, int(line)) if file and line.isdigit() else None


def _covers(finding: Finding, places: set[tuple[str, int]]) -> bool:
    return any(
        finding.file == file and finding.line <= line <= finding.end_line for file, line in places
    )


def _places(texts: list[str]) -> set[tuple[str, int]]:
    return {place for place in map(_line_of, texts) if place is not None}


def _evidence_places(cause: Cause) -> set[tuple[str, int]]:
    evidence = cause.evidence or {}
    return _places([item["where"] for item in evidence.values() if item])


def _thread_places(cause: Cause) -> set[tuple[str, int]]:
    """Creation lines, which are part of the names of the streams that differed."""
    return _places([site for stream in cause.streams for site in _CREATED_AT.findall(stream)])


def judge(findings: list[Finding], result: Attribution) -> list[JudgedFinding]:
    """Label each finding. Only findings backed by an experiment become causes."""
    causes = {cause.control: cause for cause in result.causes}
    # A program that is killed loses the record of its last lines, but not of its reads.
    read = [site for sites in result.observed_sites.values() for site in sites]
    executed = _places([*result.executed, *read])
    judged = []
    for finding in findings:
        cause = causes.get(finding.category)
        if not _covers(finding, executed):
            status = NOT_RUN
        elif not finding.controlled:
            status = NO_CONTROL
        elif cause is None:
            status = NOT_NEEDED
        else:
            status = CAUSE if _is_cause(finding, cause, findings) else NOT_NEEDED
        judged.append(JudgedFinding(finding, status))
    return judged


def _is_cause(finding: Finding, cause: Cause, findings: list[Finding]) -> bool:
    if cause.all_sites:
        return _covers(finding, _places(cause.sites))
    # Process-wide controls name no call site, so use where the runs were seen to differ.
    places = _thread_places(cause) if cause.control == "threads" else _evidence_places(cause)
    same_kind = [other for other in findings if other.category == cause.control]
    if any(_covers(other, places) for other in same_kind):
        return _covers(finding, places)
    # The evidence does not point at any finding: all that ran stay suspects.
    return True


def relative_to_cwd(path: Path) -> str:
    """Short form of a path for messages."""
    try:
        return str(path.resolve().relative_to(Path.cwd()))
    except ValueError:
        return str(path)
