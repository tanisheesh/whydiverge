# whydiverge — Architecture

---

## 1. Stack & Runtime

| Layer | Technology | Notes |
|---|---|---|
| Language | Python 3.12+ | `sys.monitoring` was added in 3.12 |
| Runtime dependencies | None | The runtime is imported by the program under test |
| Tracing | `sys.monitoring` | Code outside of the scope is switched off after its first event |
| Static scan | `ast` | No import of the scanned code |
| Tests | pytest, Hypothesis | Windows and Linux |
| Checks | Ruff, mypy in strict mode | Same commands locally and in CI |
| Website | Next.js, TypeScript, Tailwind CSS | In `web/`, separate from the tool, hosted on Vercel |

---

## 2. System Topology & Components

```mermaid
flowchart LR
  User[User] --> CLI[cli]
  CLI --> Scan[scan]
  CLI --> Attr[attribute]
  Attr --> Lab[lab: repeats runs, journal]
  Lab --> Runner[runner: one run]
  Runner -->|config, PYTHONPATH| Prog[Program under test + _runtime]
  Prog -->|trace file| Trace[trace]
  Trace --> Compare[compare: first difference]
  Compare --> Lab
  Scan --> Judge[findings: joins both]
  Attr --> Judge
  Judge --> Report[report: text, JSON, HTML]
```

```text
src/whydiverge/
  cli.py            commands and exit status
  scan/             static scan: names, wrapper modules, sets
  runner.py         starts one run, enforces the timeout
  trace.py          reads trace files
  compare.py        first different value, step, output and exit status
  lab.py            repeats a setup until there is a verdict, keeps a journal
  ddmin.py          delta debugging
  stats.py          how much a number of matching runs is worth
  attribute.py      baseline, all controls, evidence for each cause
  search.py         minimal set of controls and call sites, number of runs
  attribution.py    the result
  findings.py       labels static findings with the result
  report/           terminal and HTML output
  _runtime/         loaded into the program under test
    sitecustomize.py
    whydiverge_rt/  tracers, writer, streams, processes, virtual clock, scheduler, controls
benchmark/          seeded programs, reach programs, experiments, summary tables
experiments/        real systems and other tools
results/            saved results, one folder per platform
web/                website: landing page, health endpoint, search files
```

### Runtime
Reads the config file, patches the sources, starts the tracer and hands over to the program. It logs each source read with the line that asked for it, and answers it with either the real or a controlled value.

### Lab
Turns one setup, that is a set of controls and optionally of call sites, into a verdict: `match`, `diverge`, `hang` or `broken`. It stops at the first difference, so a wrong setup costs about two runs. Every verdict is written to `journal.jsonl` at once.

### Attributor
Asks the lab one question after the other. It never looks at traces itself.

### Website
A Next.js app of static pages. It has no database, no login and one dynamic endpoint, `/api/health`. The demo on the page replays runs that `web/scripts/record_demo.py` recorded. It never runs Python on the server or in the browser. `/api/openapi.json` and `/api-docs` describe the endpoint.

---

## 3. End-to-End Flow of `attribute`

```mermaid
sequenceDiagram
  autonumber
  participant A as attribute
  participant L as lab
  participant P as program
  A->>L: no controls, 10 pairs
  L->>P: 20 runs
  L-->>A: divergence rate
  A->>L: all controls, 29 pairs
  L-->>A: match, or places that still differ
  loop until the result holds, with more pairs each time
    A->>L: delta debugging over the controls, 8 pairs per step
    L-->>A: match / diverge / hang / broken
    A->>L: minimal set without each control, 29 pairs
    A->>L: same search over the call sites of each control
    A->>L: the result, 60 pairs of fresh runs
  end
  A->>L: one detailed pair for each cause
```

1. **Baseline:** If 10 pairs agree, 60 more are tried. If they agree too, the result is "no divergence".
2. **All controls:** Controls whose sources were never read are left out. If runs still differ, those places become the residual, and the search goes on for the rest.
3. **Search:** `ddmin` with few runs, and a final check with 60 pairs. If a difference shows up only after `k` runs of that check, the search is repeated with about `3k` runs, which miss such a difference in about 5% of the cases. If it is there with every control on, or stays too rare for the largest number of runs, it joins the residual. A cause that did not show at once is tested once more on its own: with only this control off, the runs have to differ. If they do not, 180 more pairs decide whether the set only held by luck.
4. **Evidence:** For each cause, all other controls stay on, so that the first difference belongs to that cause.

---

## 4. Files

| File | Format | Content |
|---|---|---|
| `config.txt` | `key<TAB>value` lines | What the runtime should trace and control |
| `trace-<n>.jsonl.gz` | gzip, one JSON object per line | Name of the process, code objects, streams, events, source reads, checksums. One file per process |
| `journal.jsonl` | JSON lines | One verdict per question, for resuming |
| `attribution.json` | JSON | The result and the labelled findings |

An event is one integer: `stream << 44 | code << 23 | kind << 20 | line`. Kinds are line, call, return, yield, resume and unwind. While a program has one stream, a step inside the same function is written as the bare line number. In detailed runs, an event can carry the variables that the last line changed.

---

## 5. Streams and Comparison

- **Stream:** a thread or an asyncio task. Its name is built from the parent stream, the line that created it and a counter.
- **Process:** named like a stream, after the parent, the line that started it and a counter, for example `main/process@main.py:3#0`. The name is passed on in an environment variable or by `fork`.
- **Control flow:** two runs agree if every stream of every process has the same events. The order between streams, and between processes, is not compared.
- **Output:** compared byte by byte, except for memory addresses in the default `repr`.
- **Detail limit:** after 2,000,000 events, only a checksum for every 4096 events is kept. Later differences are still found, but without a line.

---

## 6. Controls

| Control | Patched | Not reached |
|---|---|---|
| `clock` | `time`, `datetime.now`, `date.today`, and the clock functions of the system library when `ctypes` calls them | Clock reads in C code and `cffi`, and `ctypes` functions made from a prototype |
| `rng` | Shared generator of `random`, also as `random._inst`, unseeded `Random()`, the shared generator of NumPy, and unseeded NumPy generators | Other extension modules |
| `entropy` | `os.urandom`, `os.getrandom`, `uuid.uuid1` | Extension modules, `ssl` |
| `hashseed` | `PYTHONHASHSEED` | Nothing known |
| `dirorder` | `os.listdir`, `os.scandir`, and what is built on them | Listings by child processes |
| `threads` | Locks, `join`, `sleep`, queues, `select`, blocking sockets | Threads started by C code, and which process runs first |
| `identity` | `id()`, and address randomisation on Linux | Sets of objects on Windows |

`secrets`, `uuid4` and `glob` need no patch of their own, because they call the functions above.

---

## 7. Security Controls

- Commands are lists of arguments. No shell is involved.
- The tool runs only the command that the user passes. `scan` runs nothing.
- The HTML report escapes all text from the program, has no scripts and loads nothing.
- `record` refuses a folder that already has files in it.

---

## 8. Error Handling & Reliability

| Failure Mode | Behavior |
|---|---|
| Program hits the timeout | The process and its children are killed, the outcome is `hang` |
| Deadlock with serialised threads | Found at once by the scheduler, the outcome is `hang` |
| A control makes the program fail | New exit status, the outcome is `broken` |
| Trace cut off by a kill | Read up to the cut |
| The tool is interrupted | The journal keeps all finished verdicts |
| File that cannot be parsed | Listed as skipped, the scan goes on |

---

## 9. Limits & Scale Ceilings

| Parameter | Value | What happens beyond it |
|---|---|---|
| Timeout per run | 10 times the median run, at least 10 s | `hang` |
| Events with full detail | 2,000,000 per run | Checksums only |
| Code objects per run | 2,097,152 | Not supported |
| Lines per file | 1,048,576 | Not supported |

Measured slowdowns are in [RESULTS.md](RESULTS.md).

---

## 10. Explicit Scope Cuts

- **Simulation** — no simulated network, no fault injection and no event loop of our own.
- **The order of child processes** — they are controlled and compared, but nothing decides which one runs first.
- **Rewriting programs** — the source under test is never changed.

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
