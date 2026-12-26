"""The tables of the paper have to agree with the generated results."""

import re
from pathlib import Path

import pytest

DOCS = Path(__file__).parents[1] / "docs"
PAPER = (DOCS / "paper" / "draft.md").read_text(encoding="utf-8")
RESULTS = (DOCS / "RESULTS.md").read_text(encoding="utf-8")
PLATFORMS = {"Windows": "win32", "Linux": "linux"}


def section(text: str, start: str, end: str) -> str:
    """The text between two headings."""
    assert start in text, start
    return text.split(start, 1)[1].split(end, 1)[0]


def rows(text: str) -> dict[str, list[str]]:
    """Table rows by their first cell, without Markdown code marks."""
    cells = [
        [cell.strip().replace("`", "") for cell in line.strip("|").split("|")]
        for line in text.splitlines()
        if line.startswith("|")
    ]
    return {row[0]: row[1:] for row in cells}


OLDER = "### The same measurement with version 1.1.0"


def measured(platform: str) -> dict[str, list[str]]:
    """Results of the current version. The older slowdown uses the same row names."""
    text = section(RESULTS, f"## Benchmark on `{PLATFORMS[platform]}`", "\n## ")
    before, older = text.split(OLDER)
    return rows(before + "### Does" + older.split("### Does", 1)[1])


def measured_before(platform: str) -> dict[str, list[str]]:
    text = section(RESULTS, f"## Benchmark on `{PLATFORMS[platform]}`", "\n## ")
    return rows(section(text, OLDER, "### Does"))


def shares(cells: list[str]) -> list[float]:
    """The leading number of each cell."""
    return [float(match[0]) for cell in cells if (match := re.match(r"[\d.]+", cell))]


@pytest.mark.parametrize(("column", "platform"), [(0, "Windows"), (2, "Linux")])
def test_static_findings(column: int, platform: str) -> None:
    paper = rows(section(PAPER, "### 5.1", "### 5.2"))
    names = {
        "Scan, all findings": "scan, all findings",
        "Scan, high confidence only": "scan, high confidence only",
        "Scan + attribution": "scan + attribute",
    }
    for name, source in names.items():
        assert shares(paper[name][column : column + 2]) == shares(measured(platform)[source][1:])


@pytest.mark.parametrize(("column", "platform"), [(0, "Windows"), (2, "Linux")])
def test_first_difference(column: int, platform: str) -> None:
    paper = rows(section(PAPER, "### 5.2", "### 5.3"))
    for name, count in {"One cause": 28, "Two causes": 10, "Three causes": 6}.items():
        for offset, method in enumerate(["whydiverge", "output diff"]):
            source = measured(platform)[f"{name.lower()} / {method} ({count})"][1]
            cell = paper[f"{name} ({count})"][column + offset]
            assert re.findall(r"[\d.]+", cell)[:2] == re.findall(r"[\d.]+", source)[:2]
            assert abs(float(cell.split("(")[1][:-2]) - float(source.split("(")[1][:-2])) < 0.05001


@pytest.mark.parametrize("platform", PLATFORMS)
def test_slowdown(platform: str) -> None:
    start, end = {
        "Windows": ("Slowdown on Windows", "Slowdown on Linux"),
        "Linux": ("Slowdown on Linux", "Version 1.2 was meant"),
    }[platform]
    paper = rows(section(PAPER, start, end))
    for name in ("startup", "calls", "lines", "library"):
        assert shares(paper[name]) == pytest.approx(shares(measured(platform)[name]), abs=0.0501)


def test_slowdown_of_two_versions() -> None:
    paper = rows(section(PAPER, "Slowdown when only the control flow", "### 5.5"))
    for name in ("startup", "calls", "lines", "library"):
        both = [
            source(platform)[name][2]
            for platform in PLATFORMS
            for source in (measured_before, measured)
        ]
        assert shares(paper[name]) == pytest.approx(shares(both), abs=0.0501)


def test_exact_sets() -> None:
    paper = rows(section(PAPER, "### 5.3", "**Real systems.**"))
    names = {"One cause": 28, "Two causes": 10, "Three causes": 6, "Decoys only": 8}
    for name, count in names.items():
        for platform, cell in zip(PLATFORMS, paper[f"{name} ({count})"], strict=True):
            assert measured(platform)[name.lower()][0].startswith(f"{cell} of {count} ")


def test_reach() -> None:
    paper = rows(section(PAPER, "**New sources.** Table", "**Real systems.**"))
    names = [name for name in paper if name.startswith(("s_", "d_"))]
    assert len(names) == 8
    for name in names:
        source = [
            cell.split(":")[0]
            for platform in PLATFORMS.values()
            for cell in rows(section(RESULTS, f"### Reach on `{platform}`", "\n##"))[name][1:]
        ]
        assert paper[name][1:] == source


def test_simulated_searches() -> None:
    paper = rows(section(PAPER, "**Rare causes.** Table", "**New sources.** Table"))
    source = rows(section(RESULTS, "## Simulated searches", "\n## "))
    rates = [name for name in source if name.endswith("%")]
    assert len(rates) == 7
    for rate in rates:
        *answers, runs = source[rate]
        expected = [float(cell.split("(")[1].rstrip("%)")) for cell in answers]
        assert shares(paper[rate]) == [*expected, float(runs)]


@pytest.mark.parametrize("platform", PLATFORMS)
def test_effect_of_tracing(platform: str) -> None:
    start, end = {"Windows": ("### 5.5", "On Linux:"), "Linux": ("On Linux:", "## 6")}[platform]
    paper = rows(section(section(PAPER, "### 5.4", "## 7"), start, end))
    programs = [name for name in paper if name.startswith("s_")]
    assert len(programs) == 8
    for name in programs:
        assert shares(paper[name]) == shares(measured(platform)[name])


def test_real_systems() -> None:
    lines = [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in section(PAPER, "**Real systems.** Without", "*PySyncObj, output.*").splitlines()
        if "| Linux |" in line or "| Windows |" in line
    ]
    assert len(lines) == 12
    for system, platform, untraced, output, behaviour in lines:
        start = f"### {system.lower()} on `{PLATFORMS[platform]}`"
        source = rows(section(RESULTS, start, "\n### "))
        assert source["untraced"][0].startswith(f"{untraced} ")
        assert source["all controls"][0].startswith(f"{output} ")
        assert source["all controls"][1].startswith(f"{behaviour} ")


def test_expected_and_found_causes() -> None:
    lines = [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in section(PAPER, "**Expected and found.**", "*NetworkX: the tool").splitlines()
        if "| output |" in line or "| behaviour |" in line
    ]
    assert len(lines) == 8
    right = 0
    for system, oracle, expected, *found in lines:
        for platform, controls in zip(("win32", "linux"), found, strict=True):
            start = f"### {system.lower()} on `{platform}`"
            needed = rows(section(RESULTS, start, "| Static findings"))[oracle][1]
            needed = re.sub(r" \([^)]*\)", "", needed)
            assert controls.replace("`", "") == needed
            right += controls == expected
    assert f"right in {right} of 16 cases" in PAPER
