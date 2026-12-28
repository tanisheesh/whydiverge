"""Plain text reports."""

from typing import Any

from whydiverge import attribution, controls
from whydiverge.attribution import Attribution, Cause
from whydiverge.compare import Comparison
from whydiverge.findings import CAUSE, NOT_RUN, JudgedFinding
from whydiverge.scan.scanner import ScanResult
from whydiverge.stats import ruled_out_rate


def percent(value: float) -> str:
    """``0.0981`` becomes ``9.8%``."""
    return f"{value * 100:.1f}%"


def no_divergence(pairs: int) -> str:
    """The only way this tool says that runs agreed."""
    return (
        f"no divergence in {pairs} pairs of runs "
        f"(rules out a divergence rate of {percent(ruled_out_rate(pairs))} or more, "
        "at 95% confidence)"
    )


def scan_text(result: ScanResult) -> str:
    """One line per finding, most likely first."""
    lines = [
        f"{f.file}:{f.line}: [{f.category}] {f.symbol}: {f.reason} ({f.confidence} confidence)"
        + ("" if f.controlled else " [no control]")
        for f in result.findings
    ]
    lines += [f"{item.file}: skipped, could not be parsed: {item.error}" for item in result.skipped]
    counts: dict[str, int] = {}
    for finding in result.findings:
        counts[finding.category] = counts.get(finding.category, 0) + 1
    summary = ", ".join(f"{name} {count}" for name, count in sorted(counts.items()))
    lines.append(
        f"{len(result.findings)} possible sources in {result.files} files"
        + (f" ({summary})" if summary else "")
    )
    lines.append("A finding is a suspicion. Use `whydiverge attribute` to test it.")
    return "\n".join(lines)


def _difference(title: str, item: dict[str, Any]) -> list[str]:
    return [
        f"{title}: {item['where']}  (stream {item['stream']})",
        f"  last common: {item['last_common']}",
        f"  run A:       {item['left']}",
        f"  run B:       {item['right']}",
    ]


def comparison_text(comparison: Comparison) -> str:
    """First difference of each kind."""
    if comparison.first is None:
        return "no divergence in 1 pair of runs"
    titles = {
        "value": "First different value",
        "control": "First different step",
        "output": "First different output",
        "exit": "Different exit status",
    }
    lines = [f"first divergence at {comparison.first.where} ({comparison.first.kind})", ""]
    for kind, title in titles.items():
        item = comparison.to_dict()[kind]
        lines += [*_difference(title, item), ""] if item else []
    if comparison.control is None and comparison.output is None and comparison.exit is None:
        lines.append("Only values differ. The control flow and the output are the same.")
    return "\n".join(lines).rstrip()


def _cause_lines(number: int, cause: Cause) -> list[str]:
    lines = [f"{number}. {cause.control}: {controls.BY_NAME[cause.control].effect}"]
    if cause.sites:
        named = [site or "(library code)" for site in cause.sites]
        lines.append(f"   call sites: {', '.join(named)}")
        spared = len(cause.all_sites) - len(cause.sites)
        if spared:
            lines.append(f"   {spared} other call sites of this kind are not needed")
    without = cause.without
    lines.append(
        f"   without this control, the outcome is '{without['outcome']}' after "
        f"{without['runs']} runs"
    )
    for kind in ("value", "control", "output", "exit"):
        item = (cause.evidence or {}).get(kind)
        if item:
            lines.append(f"   {kind} differs at {item['where']}: {item['left']} | {item['right']}")
    if cause.evidence is None:
        lines.append("   no detailed pair was captured that shows the difference")
    return lines


def _headline(result: Attribution) -> str:
    if result.status == attribution.NO_DIVERGENCE:
        return no_divergence(result.checked_pairs)
    names = ", ".join(result.controls)
    if result.status == attribution.EXPLAINED:
        return (
            f"controlling {names} is enough: {no_divergence(result.checked_pairs)}, "
            "and each one is needed"
        )
    if result.status == attribution.PARTIAL:
        return f"controlling {names} removes some causes, but a residual divergence remains"
    if result.status == attribution.TOO_RARE:
        return (
            "a divergence was seen, but it is too rare to attribute with "
            f"{result.checked_pairs} pairs of runs. Try a higher --max-pairs"
        )
    return "the divergence could not be attributed to any control"


def attribution_text(result: Attribution, judged: list[JudgedFinding]) -> str:
    """The full result of ``attribute``."""
    base = result.baseline
    low, high = result.baseline_interval
    lines = [
        _headline(result),
        "",
        f"command: {' '.join(result.command)}",
        f"without controls: {base['diverged']} of {base['compared']} pairs diverged "
        f"({percent(result.baseline_rate)}, 95% interval {percent(low)} to {percent(high)})",
        *([f"warning: {result.warning}"] if result.warning else []),
        "",
    ]
    for number, cause in enumerate(result.causes, 1):
        lines += [*_cause_lines(number, cause), ""]
    if result.residual:
        full = result.full or {}
        lines.append(
            f"residual: {full.get('diverged')} of {full.get('compared')} runs still differ from "
            "the first with every control on, first at:"
        )
        lines += [f"  {place}" for place in result.residual]
        lines.append("")
    if judged:
        confirmed = [item for item in judged if item.status == CAUSE]
        ran = sum(item.status != NOT_RUN for item in judged)
        lines.append(
            f"static findings in code that ran: {ran}, confirmed as a cause: {len(confirmed)} "
            f"({len(judged) - ran} more in code that did not run)"
        )
        lines += [f"  {f.finding.file}:{f.finding.line} {f.finding.symbol}" for f in confirmed]
    if result.uncovered:
        lines.append(
            "not covered (extension modules, patches cannot see inside): "
            + ", ".join(result.uncovered)
        )
    lines += [f"not tested: {name}, {reason}" for name, reason in result.excluded.items()]
    lines += [f"note: {note}" for note in result.notes]
    lines.append(f"program runs used: {result.runs}")
    return "\n".join(lines)
