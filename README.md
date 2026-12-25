<p align="center">
  <img src="docs/assets/logo.svg" width="64" height="64" alt="whydiverge logo">
</p>

<h1 align="center">whydiverge</h1>

<p align="center">
  <strong>Finds where two runs of a Python program first differ, and tests by experiment which sources of non-determinism cause it.</strong>
</p>

<p align="center">
  <a href="https://whydiverge.tanisheesh.in">Live demo</a> ·
  <a href="docs/USAGE.md">Usage</a> ·
  <a href="docs/RESULTS.md">Results</a> ·
  <a href="docs/paper/draft.md">Paper</a> ·
  <a href="docs/ARCHITECTURE.md">Architecture</a> ·
  <a href="docs/SETUP.md">Setup</a> ·
  <a href="docs/DECISIONS.md">Decisions</a>
</p>

<p align="center">
  <a href="https://github.com/tanisheesh/whydiverge/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/tanisheesh/whydiverge/ci.yml?branch=main&style=flat-square&logo=githubactions&logoColor=white&label=CI" alt="CI"></a>
  <a href="https://github.com/tanisheesh/whydiverge/actions/workflows/codeql.yml"><img src="https://img.shields.io/github/actions/workflow/status/tanisheesh/whydiverge/codeql.yml?branch=main&style=flat-square&logo=github&logoColor=white&label=CodeQL" alt="CodeQL"></a>
  <a href="https://doi.org/10.5281/zenodo.25622638"><img src="https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25622638-007EC6?style=flat-square" alt="DOI"></a>
  <img src="https://img.shields.io/badge/License-GPL--3.0-B45309?style=flat-square" alt="License">
  <a href="https://github.com/sponsors/tanisheesh"><img src="https://img.shields.io/badge/Sponsor-GitHub_Sponsors-EA4AAA?style=flat-square&logo=githubsponsors&logoColor=white" alt="Sponsor"></a>
  <a href="https://buymeacoffee.com/tanisheesh"><img src="https://img.shields.io/badge/Buy_Me_a_Coffee-FFDD00?style=flat-square&logo=buymeacoffee&logoColor=black" alt="Buy Me a Coffee"></a>
  <br>
  <img src="https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Next.js-000000?style=flat-square&logo=nextdotjs&logoColor=white" alt="Next.js">
  <img src="https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript">
  <img src="https://img.shields.io/badge/uv-DE5FE9?style=flat-square&logo=uv&logoColor=white" alt="uv">
  <img src="https://img.shields.io/badge/pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white" alt="pytest">
  <img src="https://img.shields.io/badge/Ruff-D7FF64?style=flat-square&logo=ruff&logoColor=black" alt="Ruff">
  <img src="https://img.shields.io/badge/mypy-2A6DB2?style=flat-square" alt="mypy">
</p>

---

## What is whydiverge?

Your test passes, fails, and passes again. The suspects are always the same: the clock, random numbers, hash seeds, threads, directory order. A scan of the code lists dozens of them, and most are harmless.

whydiverge finds out which ones matter. It runs your program again and again with some sources held fixed, until it has a minimal set that makes the runs agree. You do not change your code, and you do not need a failing assertion: a different output or a different path through the code is enough.

```text
$ whydiverge attribute -- python examples/orders.py
controlling clock, hashseed is enough: no divergence in 29 pairs of runs
(rules out a divergence rate of 9.8% or more, at 95% confidence), and each one is needed

1. clock: time and datetime reads advance by fixed steps
   call sites: examples/orders.py:13
   2 other call sites of this kind are not needed
...
```

---

## What you get

- **`scan`** — a list of lines that may cause a divergence, also behind aliases and wrapper modules. Runs nothing.
- **`record` and `diff`** — the first value, step and output line in which two runs differ, per thread and asyncio task.
- **`attribute`** — a minimal set of causes that explains the divergence, down to single lines, and what remains unexplained.
- **`report`** — the result as text, JSON or one HTML file.

It never claims that a program is deterministic. It says how many runs agreed, and which divergence rate that rules out.

---

## By the numbers

| Metric | Windows | Linux |
|---|---|---|
| Precision of `scan` alone, 52 programs | 70.1% | 70.1% |
| Precision of `scan` + `attribute` | 98.5% | 100% |
| Recall of `scan` + `attribute` | 97.1% | 92.6% |
| Seeded set of causes found exactly | 51 of 52 | 48 of 52 |
| PySyncObj, pairs whose output differs: untraced → all controls | 27 of 29 → 0 of 29 | 28 of 29 → 0 of 29 |
| PySyncObj, pairs whose control flow differs with all controls | 17 of 29 | 0 of 29 |
| Real projects whose output still differs with all controls, of 6 | 0 | 0 |
| Program runs per attribution, median | 176 | 176 |
| Slowdown in tight loops (control flow, worst case) | 56x to 78x | 47x to 83x |

The six real projects are PySyncObj, Kademlia, DEAP, NetworkX, Dramatiq and Huey, with 29 pairs of runs each. NetworkX needed a bug fix that is part of version 1.1.0. The four misses on Linux are races that hardly ever happened on that machine. The benchmark was written together with the tool, so these numbers are not a forecast for other programs. All tables: [docs/RESULTS.md](docs/RESULTS.md).

---

## Live stats

<p align="center">
  <a href="https://github.com/tanisheesh/whydiverge/blob/repo-traffic/history.json"><img src="https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Ftanisheesh%2Fwhydiverge%2Frepo-traffic%2Fbadges%2Fviews.json&style=flat-square" alt="Views"></a>
  <a href="https://github.com/tanisheesh/whydiverge/blob/repo-traffic/history.json"><img src="https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Ftanisheesh%2Fwhydiverge%2Frepo-traffic%2Fbadges%2Fvisitors.json&style=flat-square" alt="Unique visitors (14 days)"></a>
  <a href="https://github.com/tanisheesh/whydiverge/graphs/commit-activity"><img src="https://img.shields.io/github/commit-activity/m/tanisheesh/whydiverge?style=flat-square&label=commits&color=2563EB" alt="Commits per month"></a>
</p>

<p align="center"><sub>Views counted from GitHub Traffic since tracking started, refreshed daily. Visitors = unique visitors in the last 14 days.</sub></p>

---

## Stack

| Layer | Tech |
|---|---|
| Tool | Python standard library only |
| Tracing | `sys.monitoring`, loaded through `sitecustomize` |
| Tests | pytest · Hypothesis |
| Checks | Ruff · mypy |
| Packaging | uv · Hatchling |
| Website (`web/`) | Next.js · TypeScript · Tailwind CSS · Vercel |

---

## Engineering Decisions

**Why run the program again instead of analysing one trace?**
A trace shows what happened before the runs parted, not why. Holding a source fixed and running again tests the reason directly. The price is many runs.

**Why compare each thread on its own?**
Threads interleave differently in every run. Comparing one merged list of events would report a difference that has no effect.

**Why 29 pairs of runs?**
If runs differ in at least 9.8% of all pairs, 29 matching pairs happen by luck in at most 5% of cases. `--pairs` changes the number.

**Why not a simulator?**
Simulators such as simloom make asyncio programs repeatable, but the program has to run inside of them. whydiverge runs the real program, with real threads and sockets, and therefore cannot control everything.

**What would you improve next?**
Compare child processes, and choose the number of runs from the measured divergence rate.

---

## Citation

```bibtex
@software{tanisheesh_whydiverge,
  author    = {Poddar, Tanish},
  title     = {whydiverge},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.25622638},
  url       = {https://doi.org/10.5281/zenodo.25622638}
}
```

---

## Docs

| Document | Description |
|---|---|
| [PRD](docs/PRD.md) | Requirements, acceptance criteria and edge cases |
| [Architecture](docs/ARCHITECTURE.md) | Components, file formats, controls and limits |
| [Decisions](docs/DECISIONS.md) | Technical decisions with alternatives and tradeoffs |
| [Usage](docs/USAGE.md) | All commands and options, with an example |
| [Setup](docs/SETUP.md) | Development, checks and experiments |
| [Deploy and release](docs/DEPLOY.md) | How the website is deployed and a version is released |
| [Results](docs/RESULTS.md) | All tables, generated from `results/` |
| [Benchmark](docs/BENCHMARK_SPEC.md) | Programs, ground truth, metrics and changes |
| [Paper](docs/paper/draft.md) | Problem, method, evaluation and threats to validity |
| [Prior art](docs/research/PRIOR_ART.md) | Related tools and papers |
| [Contributing](CONTRIBUTING.md) | Branches, commit style and checks |
| [Changelog](CHANGELOG.md) | Release history |
| [Accessibility](ACCESSIBILITY.md) | Accessibility of the website |
| [Security](SECURITY.md) | How to report a vulnerability |

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
