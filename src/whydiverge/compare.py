"""Finds the first point where two runs differ."""

from dataclasses import asdict, dataclass, replace
from operator import itemgetter
from typing import Any

from whydiverge.runner import RunResult, normalise
from whydiverge.trace import KIND_SHIFT, LOW_MASK, MAIN, SourceRead, Stream, Trace

ORACLES = ("behaviour", "output")
# Reads made by these modules on their own behalf. They differ in every run,
# and if one of them matters it shows up later as a control-flow difference.
_PLUMBING = (
    "asyncio.",
    "concurrent.",
    "importlib.",
    "multiprocessing.",
    "queue.",
    "selectors.",
    "socket.",
    "tempfile.",
    "threading.",
)


@dataclass(frozen=True)
class Divergence:
    """The first difference of one kind."""

    kind: str
    """``control``, ``value``, ``output`` or ``exit``."""
    where: str
    """``file:line`` responsible for it, or the name of the output."""
    stream: str
    index: int
    last_common: str
    left: str
    right: str

    def to_dict(self) -> dict[str, Any]:
        """Plain data for JSON."""
        return asdict(self)


Ranked = tuple[int, Divergence]
LAST = 10**15


@dataclass(frozen=True)
class Comparison:
    """First differences of each kind, or None where the runs agree."""

    value: Divergence | None
    control: Divergence | None
    output: Divergence | None
    exit: Divergence | None

    @property
    def first(self) -> Divergence | None:
        """The earliest difference: values are read before they change the flow."""
        return self.value or self.control or self.output or self.exit

    def under(self, oracle: str) -> Divergence | None:
        """The difference that makes the runs count as different, if any."""
        visible = self.exit or self.output
        return visible if oracle == "output" else self.control or visible

    def to_dict(self) -> dict[str, Any]:
        """Plain data for JSON."""
        kinds = ("value", "control", "output", "exit")
        found = {kind: getattr(self, kind) for kind in kinds}
        return {kind: item.to_dict() if item else None for kind, item in found.items()}


def _split_point(a: Stream, b: Stream) -> int | None:
    """Index of the first differing event, or None when the streams agree."""
    if a.events == b.events:
        return None
    shared = min(len(a.events), len(b.events))
    for index in range(shared):
        if a.events[index] != b.events[index]:
            return index
    shorter = a if len(a.events) == shared else b
    # A daemon thread or abandoned task stops wherever the process ended.
    return shared if shorter.complete else None


def _decision(trace: Trace, stream: Stream, index: int) -> int | None:
    """The last line that both runs executed before they split."""
    for event in reversed(stream.events[:index]):
        if (event & LOW_MASK) >> KIND_SHIFT == 0:
            return event
    return stream.events[0] if index else None


def _control(a: Trace, b: Trace) -> tuple[Ranked | None, dict[str, int]]:
    """The first split in the observed order, and where each stream splits."""
    limits: dict[str, int] = {}
    best: Ranked | None = None
    for name in dict.fromkeys([*a.streams, *b.streams]):
        left, right = a.streams.get(name), b.streams.get(name)
        if left is None or right is None:
            present = left or right
            if present is None or not present.events:
                continue
            missing_from = a if left is None else b
            if missing_from.process != MAIN and not missing_from.finished:
                continue  # that process was killed, and its last events are lost
            index = 0
            left, right = left or Stream(name), right or Stream(name)
        else:
            split = _split_point(left, right)
            if split is None:
                split = _checkpoint_split(left, right)
            if split is None:
                continue
            index = split
        limits[name] = index
        found = _describe_split(a, b, left, right, index)
        rank = min((s.order[index] for s in (left, right) if index < len(s.order)), default=LAST)
        if best is None or rank < best[0]:
            best = (rank, found)
    return best, limits


def _checkpoint_split(a: Stream, b: Stream) -> int | None:
    """Past the detail limit only block hashes are left, so the index is a block."""
    for left, right in zip(a.checkpoints, b.checkpoints, strict=False):
        if left != right:
            return len(a.events)
    if len(a.checkpoints) != len(b.checkpoints) and a.complete and b.complete:
        return len(a.events)
    return None


def _describe_split(a: Trace, b: Trace, left: Stream, right: Stream, index: int) -> Divergence:
    def at(trace: Trace, stream: Stream) -> str:
        if index < len(stream.events):
            return trace.describe(stream.events[index])
        if stream.checkpoints:
            return "past the detail limit, raise --max-events"
        return "end of stream" if stream.events else "stream never ran"

    trace, source = (a, left) if left.events else (b, right)
    decision = _decision(trace, source, index)
    if decision is None:
        event = source.events[0] if source.events else None
        where = trace.place(event) if event is not None else left.name
    else:
        where = trace.place(decision)
    common = trace.describe(source.events[index - 1]) if index else "start of stream"
    return Divergence("control", where, left.name, index, common, at(a, left), at(b, right))


def _is_plumbing(read: SourceRead) -> bool:
    if not read.via:
        return False
    # A library that reads the clock while it is imported says nothing about this line.
    imported = read.via.endswith(".<module>")
    return read.control == "identity" or imported or read.via.startswith(_PLUMBING)


def _visible_reads(stream: Stream, limit: int) -> list[SourceRead]:
    return [
        read
        for read in stream.reads
        if read.site and read.position <= limit and not _is_plumbing(read)
    ]


def _first_value(
    a: Trace, left: Stream, right: Stream, limit: int
) -> tuple[int, int, Divergence] | None:
    """First differing source read or local variable, up to the control split."""
    candidates: list[tuple[int, int, Divergence]] = []
    pairs = zip(_visible_reads(left, limit), _visible_reads(right, limit), strict=False)
    for one, two in pairs:
        if one != two:
            index = min(one.position, two.position)
            common = a.describe(left.events[index - 1]) if index else "start of stream"
            texts = [f"{read.name} = {read.value}" for read in (one, two)]
            found = Divergence("value", one.site, left.name, index, common, texts[0], texts[1])
            candidates.append((index, 0, found))
            break
    for index in sorted(left.payloads.keys() | right.payloads.keys()):
        if index > limit or index >= min(len(left.events), len(right.events)):
            break
        one_payload, two_payload = left.payloads.get(index), right.payloads.get(index)
        if one_payload == two_payload:
            continue
        payload = one_payload or two_payload or {}
        file = a.place(left.events[index]).rsplit(":", 1)[0]
        texts = [_changed(one_payload, two_payload), _changed(two_payload, one_payload)]
        common = a.describe(left.events[index - 1]) if index else "start of stream"
        where = f"{file}:{payload['l']}"
        found = Divergence("value", where, left.name, index, common, texts[0], texts[1])
        candidates.append((index, 1, found))
        break
    return min(candidates, key=lambda item: item[:2], default=None)


def _changed(mine: dict[str, Any] | None, other: dict[str, Any] | None) -> str:
    values = (mine or {}).get("d", {})
    others = (other or {}).get("d", {})
    differing = {name: text for name, text in values.items() if others.get(name) != text}
    return ", ".join(f"{name} = {text}" for name, text in differing.items()) or "(unchanged)"


def _value(a: Trace, b: Trace, limits: dict[str, int]) -> Ranked | None:
    best: Ranked | None = None
    for name, left in a.streams.items():
        right = b.streams.get(name)
        if right is None:
            continue
        found = _first_value(a, left, right, limits.get(name, LAST))
        if found is None:
            continue
        index = found[0]
        rank = left.order[index - 1] if 0 < index <= len(left.order) else 0
        if best is None or rank < best[0]:
            best = (rank, found[2])
    return best


def _processes(a: RunResult, b: RunResult) -> tuple[Divergence | None, Divergence | None]:
    """First value and control difference over all processes that both runs traced.

    The order of events in different processes is unknown. A difference in a child
    counts from the moment when it was started, so it comes before everything that
    its parent did later.
    """
    if a.trace is None or b.trace is None:
        return None, None
    values: list[Ranked] = []
    controls: list[Ranked] = []
    pairs = [(MAIN, a.trace, b.trace)]
    pairs += [
        (name, a.children[name], b.children[name]) for name in a.children if name in b.children
    ]
    for name, left, right in pairs:
        split, limits = _control(left, right)
        started = a.trace.started.get(name.split(" > ", 1)[0], LAST)
        for found, into in ((_value(left, right, limits), values), (split, controls)):
            if found is None:
                continue
            rank, divergence = found
            if name != MAIN:
                stream = f"[{name}] {divergence.stream}"
                rank, divergence = started, replace(divergence, stream=stream)
            into.append((rank, divergence))
    value, control = (min(found, key=itemgetter(0), default=None) for found in (values, controls))
    if value and control and value[0] > control[0]:
        value = None  # it only follows from the split
    return value[1] if value else None, control[1] if control else None


def _output(a: RunResult, b: RunResult) -> Divergence | None:
    for name in ("stdout", "stderr"):
        left = normalise(getattr(a, name)).decode("utf-8", "replace").split("\n")
        right = normalise(getattr(b, name)).decode("utf-8", "replace").split("\n")
        if left == right:
            continue
        shared = min(len(left), len(right))
        index = next((i for i in range(shared) if left[i] != right[i]), shared)
        texts = [
            lines[index][:200] if index < len(lines) else "(no line)" for lines in (left, right)
        ]
        common = left[index - 1][:200] if index else "start of output"
        where = f"{name} line {index + 1}"
        return Divergence("output", where, name, index, common, texts[0], texts[1])
    return None


def compare(a: RunResult, b: RunResult) -> Comparison:
    """Compare two runs of the same command."""
    value, control = _processes(a, b)
    ended = None
    if a.exit_code != b.exit_code:
        texts = ["timed out" if run.exit_code is None else str(run.exit_code) for run in (a, b)]
        ended = Divergence("exit", "exit status", "main", 0, "", texts[0], texts[1])
    return Comparison(value, control, _output(a, b), ended)
