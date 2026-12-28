"""One self-contained HTML file: no scripts, no external requests."""

from html import escape
from typing import Any

from whydiverge import controls
from whydiverge.attribution import Attribution, Cause
from whydiverge.findings import CAUSE, NOT_RUN, JudgedFinding
from whydiverge.report.terminal import _headline, percent

_STYLE = """
:root { color-scheme: light dark; --line: #8884; --mark: #b45309; --quiet: #777; }
@media (prefers-color-scheme: dark) { :root { --mark: #fbbf24; --quiet: #a3a3a3; } }
body { font: 16px/1.5 system-ui, sans-serif; max-width: 60rem; margin: 2rem auto; padding: 0 1rem; }
h1 { font-size: 1.4rem; } h2 { font-size: 1.1rem; margin-top: 2rem; }
code, td.code { font-family: ui-monospace, Consolas, monospace; font-size: .875rem; }
table { border-collapse: collapse; width: 100%; }
th, td { text-align: left; padding: .35rem .6rem .35rem 0; border-bottom: 1px solid var(--line);
  vertical-align: top; }
td code { overflow-wrap: anywhere; } td:has(> code) { min-width: 12rem; }
.scroll { overflow-x: auto; } .cause { color: var(--mark); font-weight: 600; }
.quiet { color: var(--quiet); }
"""


def _table(headers: list[str], rows: list[list[str]]) -> str:
    head = "".join(f'<th scope="col">{escape(name)}</th>' for name in headers)
    body = "".join(f"<tr>{''.join(f'<td>{cell}</td>' for cell in row)}</tr>" for row in rows)
    table = f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"
    return f'<div class="scroll">{table}</div>'


def _facts(rows: list[list[str]]) -> str:
    """Name and value pairs. The name is the header of its row."""
    body = "".join(
        f'<tr><th scope="row">{escape(name)}</th><td>{value}</td></tr>' for name, value in rows
    )
    return f'<div class="scroll"><table>{body}</table></div>'


def _code(text: object) -> str:
    return f"<code>{escape(str(text))}</code>"


def _cause(cause: Cause) -> str:
    sites = ", ".join(_code(site or "library code") for site in cause.sites)
    spared = len(cause.all_sites) - len(cause.sites)
    parts = [
        f"<h3>{escape(cause.control)}</h3>",
        f"<p>{escape(controls.BY_NAME[cause.control].effect)}.",
        f" Call sites that need it: {sites}." if sites else "",
        f" {spared} other call sites do not." if spared and sites else "",
        f" Without it, the outcome is <strong>{escape(cause.without['outcome'])}</strong>"
        f" after {cause.without['runs']} runs.</p>",
    ]
    rows = [
        [escape(kind), _code(item["where"]), _code(item["left"]), _code(item["right"])]
        for kind, item in (cause.evidence or {}).items()
        if item
    ]
    if rows:
        parts.append(_table(["First difference", "Where", "Run A", "Run B"], rows))
    return "".join(parts)


def _findings(judged: list[JudgedFinding]) -> str:
    rows = []
    ran = [item for item in judged if item.status != NOT_RUN]
    for item in sorted(ran, key=lambda item: item.status != CAUSE):
        finding = item.finding
        style = "cause" if item.status == CAUSE else "quiet"
        rows.append(
            [
                _code(f"{finding.file}:{finding.line}"),
                escape(finding.category),
                _code(finding.symbol),
                f'<span class="{style}">{escape(item.status)}</span>',
                escape(finding.reason),
            ]
        )
    table = _table(["Line", "Category", "Source", "Result", "Why it was reported"], rows)
    return f"{table}<p>{len(judged) - len(ran)} more findings are in code that did not run.</p>"


def render(result: Attribution, judged: list[JudgedFinding]) -> str:
    """Build the page."""
    low, high = result.baseline_interval
    base: dict[str, Any] = result.baseline
    facts = [
        ["Command", _code(" ".join(result.command))],
        [
            "Without controls",
            f"{base['diverged']} of {base['compared']} pairs diverged "
            f"({percent(result.baseline_rate)}, 95% interval {percent(low)} to {percent(high)})",
        ],
        ["Program runs used", str(result.runs)],
        ["Python", f"{escape(result.settings['python'])} on {escape(result.settings['platform'])}"],
    ]
    if result.excluded:
        reasons = (f"{name} ({reason})" for name, reason in result.excluded.items())
        facts.append(["Not tested", escape("; ".join(reasons))])
    if result.uncovered:
        facts.append(["Not covered, extension modules", escape(", ".join(result.uncovered))])
    sections = [f"<h1>{escape(_headline(result))}</h1>"]
    if result.warning:
        sections.append(f'<p class="cause">Warning: {escape(result.warning)}.</p>')
    sections.append(_facts(facts))
    if result.causes:
        sections.append("<h2>Causes</h2>" + "".join(map(_cause, result.causes)))
    if result.residual:
        places = "".join(f"<li>{_code(place)}</li>" for place in result.residual)
        sections.append(
            "<h2>Residual</h2><p>With every control on, runs still differ first at:</p>"
            f"<ul>{places}</ul>"
        )
    if judged:
        sections.append("<h2>Static findings</h2>" + _findings(judged))
    if result.notes:
        notes = "".join(f"<li>{escape(note)}</li>" for note in result.notes)
        sections.append(f"<h2>Notes</h2><ul>{notes}</ul>")
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>whydiverge report</title><style>{_STYLE}</style></head>"
        f"<body><main>{''.join(sections)}</main></body></html>\n"
    )
