"""Reads the event log that the runtime writes."""

import gzip
import json
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

STREAM_SHIFT = 44
CODE_SHIFT = 23
KIND_SHIFT = 20
LINE_MASK = (1 << KIND_SHIFT) - 1
LOW_MASK = (1 << CODE_SHIFT) - 1
EVENT_MASK = (1 << STREAM_SHIFT) - 1
MAIN = "main"
KINDS = ("line", "call", "return", "yield", "resume", "unwind")


class TraceError(Exception):
    """The run left no usable trace."""


@dataclass(frozen=True)
class SourceRead:
    """One read of a non-deterministic source."""

    position: int
    control: str
    name: str
    site: str
    via: str
    value: str


@dataclass
class Stream:
    """Events of one logical thread or task, in order."""

    name: str
    events: list[int] = field(default_factory=list)
    order: list[int] = field(default_factory=list)
    payloads: dict[int, dict[str, Any]] = field(default_factory=dict)
    reads: list[SourceRead] = field(default_factory=list)
    checkpoints: list[tuple[int, int]] = field(default_factory=list)
    complete: bool = True


@dataclass
class Trace:
    """Everything one process recorded."""

    header: dict[str, Any]
    streams: dict[str, Stream]
    codes: dict[int, tuple[str, str]]
    counts: dict[tuple[str, str, str], int]
    uncovered: list[str]
    threads: int
    finished: bool
    process: str = MAIN
    started: dict[str, int] = field(default_factory=dict)
    """Child processes, and the position in the order of events where each was started."""

    def place(self, event: int) -> str:
        """``file:line`` of an event."""
        return f"{self.codes[event >> CODE_SHIFT][0]}:{event & LINE_MASK}"

    def describe(self, event: int) -> str:
        """Readable form of an event."""
        name = self.codes[event >> CODE_SHIFT][1]
        kind = KINDS[(event & LOW_MASK) >> KIND_SHIFT]
        return f"{kind} {self.place(event)} in {name}"


class CodeTable:
    """Gives equal code objects of different runs the same number."""

    def __init__(self) -> None:
        self._indexes: dict[tuple[str, str, int], int] = {}
        self._lock = threading.Lock()

    def index(self, file: str, name: str, first_line: int) -> int:
        """Number for this code object."""
        with self._lock:
            return self._indexes.setdefault((file, name, first_line), len(self._indexes))


def load(path: Path, table: CodeTable) -> Trace:
    """Load a trace. A log that was cut off by a kill is read up to the cut."""
    if not path.exists():
        raise TraceError(
            "no trace was written. The command must start a Python 3.12+ interpreter that reads "
            "PYTHONPATH (not `python -I`, `-E` or `-S`)"
        )
    records = _records(path)
    header = next(records, None)
    if header is None or header.get("t") != "head":
        raise TraceError(f"{path} is not a whydiverge trace")
    reader = _Reader(header, table)
    for record in records:
        reader.read(record)
    return reader.finish()


def load_all(folder: Path, table: CodeTable) -> tuple[Trace, dict[str, Trace]]:
    """The trace of the first process, and those of its child processes by name."""
    main = load(folder / "trace-0.jsonl.gz", table)
    children = {}
    for path in sorted(folder.glob("trace-*.jsonl.gz")):
        if path.name == "trace-0.jsonl.gz":
            continue
        try:
            child = load(path, table)
        except TraceError:  # killed before it wrote anything
            continue
        children[child.process] = child
    return main, children


def _records(path: Path) -> Any:
    try:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                yield json.loads(line)
    except (EOFError, gzip.BadGzipFile, json.JSONDecodeError):
        return


class _Reader:
    def __init__(self, header: dict[str, Any], table: CodeTable) -> None:
        self._header = header
        self._table = table
        self._remap: dict[int, int] = {}
        self._codes: dict[int, tuple[str, str]] = {}
        self._by_index: dict[int, Stream] = {}
        self._end: dict[str, Any] | None = None
        self._position = 0
        self._short_events = header.get("version", 1) >= 2
        self._process = MAIN
        self._started: dict[str, int] = {}
        self._seen: dict[tuple[str, str, str], int] = {}

    def read(self, record: dict[str, Any]) -> None:
        kind = record["t"]
        if kind == "ev":
            self._chunk(record["e"])
        elif kind == "code":
            index, file, name, first_line = record["c"]
            shared = self._table.index(file, name, first_line)
            self._remap[index] = shared << CODE_SHIFT
            self._codes[shared] = (file, name)
        elif kind == "stream":
            index, name = record["s"]
            self._by_index[index] = Stream(name)
        elif kind == "process":
            self._process = record["n"]
        elif kind == "read":
            control, name, site = record["c"]
            self._seen[control, name, site] = 1  # the real count is in the last record
        elif kind == "cp":
            self._by_index[record["s"]].checkpoints.append((record["n"], record["h"]))
        elif kind == "end":
            self._end = record

    def _chunk(self, items: list[Any]) -> None:
        """Unpack events. A short one takes all but its line from the one before it."""
        position, short = self._position, self._short_events
        add_event = add_order = None
        base = 0
        for item in items:
            payload = None
            if type(item) is list:
                if type(item[0]) is str:
                    self._position = position
                    self._note(item)
                    continue
                item, payload = item  # noqa: PLW2901
            if short and add_event is not None and item <= LINE_MASK:  # never the first one
                add_event(base | item)
            else:
                stream = self._by_index[item >> STREAM_SHIFT]
                add_event, add_order = stream.events.append, stream.order.append
                low = item & EVENT_MASK
                base = self._remap[low >> CODE_SHIFT]
                if payload is not None:
                    stream.payloads[len(stream.events)] = payload
                add_event(base | (low & LOW_MASK))
            add_order(position)  # type: ignore[misc]
            position += 1
        self._position = position

    def _note(self, item: list[Any]) -> None:
        kind, index, *rest = item
        if kind == "src":
            stream = self._by_index[index]
            stream.reads.append(SourceRead(len(stream.events), *rest))
        else:
            self._started.setdefault(rest[0], self._position)

    def finish(self) -> Trace:
        end = self._end or {}
        for index in end.get("open", list(self._by_index)):
            self._by_index[index].complete = False
        return Trace(
            header=self._header,
            streams={stream.name: stream for stream in self._by_index.values()},
            codes=self._codes,
            counts=self._seen
            | {(c, name, site): count for c, name, site, count in end.get("counts", [])},
            uncovered=end.get("uncovered", []),
            threads=end.get("threads", 0),
            finished=self._end is not None,
            process=self._process,
            started=self._started,
        )
