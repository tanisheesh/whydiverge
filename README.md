<p align="center">
  <img src="docs/assets/logo.svg" width="64" height="64" alt="whydiverge logo">
</p>

<h1 align="center">whydiverge</h1>

<p align="center">
  <strong>Finds where two runs of a Python program first differ, and tests by experiment which sources of non-determinism cause it.</strong>
</p>

<p align="center">
  <a href="https://whydiverge.tanisheesh.in"><strong>Live Demo</strong></a> ·
  <a href="https://whydiverge.tanisheesh.in/api-docs">API Docs</a> ·
  <a href="docs/USAGE.md">Usage</a> ·
  <a href="docs/RESULTS.md">Results</a> ·
  <a href="https://whydiverge.tanisheesh.in/paper">Paper</a> ·
  <a href="docs/ARCHITECTURE.md">Architecture</a> ·
  <a href="docs/SETUP.md">Setup</a> ·
  <a href="docs/DECISIONS.md">Decisions</a>
</p>

<p align="center">
  <a href="https://github.com/tanisheesh/whydiverge/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/tanisheesh/whydiverge/ci.yml?branch=main&style=flat-square&logo=githubactions&logoColor=white&label=CI" alt="CI"></a>
  <a href="https://github.com/tanisheesh/whydiverge/actions/workflows/codeql.yml"><img src="https://img.shields.io/github/actions/workflow/status/tanisheesh/whydiverge/codeql.yml?branch=main&style=flat-square&logo=github&logoColor=white&label=CodeQL" alt="CodeQL"></a>
  <img src="https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Next.js-000000?style=flat-square&logo=nextdotjs&logoColor=white" alt="Next.js">
  <img src="https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript">
  <img src="https://img.shields.io/badge/uv-DE5FE9?style=flat-square&logo=uv&logoColor=white" alt="uv">
  <img src="https://img.shields.io/badge/pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white" alt="pytest">
  <img src="https://img.shields.io/badge/Ruff-D7FF64?style=flat-square&logo=ruff&logoColor=black" alt="Ruff">
  <img src="https://img.shields.io/badge/mypy-2A6DB2?style=flat-square" alt="mypy">
  <a href="https://doi.org/10.5281/zenodo.25622638"><img src="https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25622638-007EC6?style=flat-square" alt="DOI"></a>
  <a href="https://doi.org/10.5281/zenodo.25671232"><img src="https://img.shields.io/badge/Preprint-10.5281%2Fzenodo.25671232-1F6FEB?style=flat-square" alt="Preprint DOI"></a>
  <img src="https://img.shields.io/badge/License-GPL--3.0-B45309?style=flat-square" alt="License">
  <a href="https://github.com/sponsors/tanisheesh"><img src="https://img.shields.io/badge/Sponsor-GitHub_Sponsors-EA4AAA?style=flat-square&logo=githubsponsors&logoColor=white" alt="Sponsor"></a>
  <a href="https://buymeacoffee.com/tanisheesh"><img src="https://img.shields.io/badge/Buy_Me_a_Coffee-FFDD00?style=flat-square&logo=buymeacoffee&logoColor=black" alt="Buy Me a Coffee"></a>
  <img src="https://komarev.com/ghpvc/?username=tanisheesh-whydiverge&style=flat-square&color=06b6d4&label=views&base=45" alt="Views">
</p>

---

## What is whydiverge?

Your test passes, fails, and passes again. The suspects are always the same: the clock, random numbers, hash seeds, threads, directory order. A scan of the code lists dozens of them, and most are harmless.

whydiverge finds out which ones matter. It runs your program again and again with some sources held fixed, until it has a minimal set that makes the runs agree. You do not change your code, and you do not need a failing assertion: a different output or a different path through the code is enough.

```text
$ whydiverge attribute -- python examples/orders.py
controlling clock, hashseed is enough: no divergence in 60 pairs of runs
(rules out a divergence rate of 4.9% or more, at 95% confidence), and each one is needed

1. clock: time and datetime reads advance by fixed steps
   call sites: examples/orders.py:13
   2 other call sites of this kind are not needed
...
```

Install it once, then put the command of your program after `--`:

```bash
uv tool install git+https://github.com/tanisheesh/whydiverge
whydiverge attribute -- python your_program.py
```

You need Python 3.12 or newer and [uv](https://docs.astral.sh/uv/). More in the [usage guide](docs/USAGE.md).

---

## Demo

<p align="center">
  <a href="https://whydiverge.tanisheesh.in/#video"><img src="web/public/whydiverge-demo.jpg" width="680" alt="A frame of the demo video: two runs of the same program print different lines. Click to watch it on the website."></a>
</p>

<p align="center"><a href="https://whydiverge.tanisheesh.in/#video">Watch the 23-second video</a></p>

---

## Posts about this project

Find the blog post and the other posts about whydiverge here:

<p align="center">
  <a href="https://dev.to/tanisheesh/i-set-seed1-the-function-gave-58-different-answers-in-58-runs-105k"><img src="https://img.shields.io/badge/DEV-0A0A0A?style=flat-square&logo=devdotto&logoColor=white" alt="DEV"></a>
  <a href="https://www.linkedin.com/feed/update/urn:li:share:7542820221154349056"><img src="https://img.shields.io/badge/LinkedIn-0A66C2?style=flat-square" alt="LinkedIn"></a>
  <a href="https://x.com/tanisheeshh/status/2137057633580523881"><img src="https://img.shields.io/badge/X-000000?style=flat-square&logo=x&logoColor=white" alt="X"></a>
  <a href="https://www.threads.com/@tanisheesh/post/DhcJ6KVCIPC"><img src="https://img.shields.io/badge/Threads-000000?style=flat-square&logo=threads&logoColor=white" alt="Threads"></a>
  <a href="https://bsky.app/profile/tanisheesh.bsky.social/post/3n5mukgdd3z2h"><img src="https://img.shields.io/badge/Bluesky-0285FF?style=flat-square&logo=bluesky&logoColor=white" alt="Bluesky"></a>
  <a href="https://mastodon.social/@tanisheesh/117856564416449414"><img src="https://img.shields.io/badge/Mastodon-6364FF?style=flat-square&logo=mastodon&logoColor=white" alt="Mastodon"></a>
  <a href="https://www.reddit.com/user/tanisheesh/comments/1yuk7je"><img src="https://img.shields.io/badge/Reddit-FF4500?style=flat-square&logo=reddit&logoColor=white" alt="Reddit"></a>
</p>

---

## What you get

- **`scan`** — a list of lines that may cause a divergence, also behind aliases and wrapper modules. Runs nothing.
- **`record` and `diff`** — the first value, step and output line in which two runs differ, per process, thread and asyncio task.
- **`attribute`** — a minimal set of causes that explains the divergence, down to single lines, and what remains unexplained.
- **`report`** — the result as text, JSON or one HTML file.

It never claims that a program is deterministic. It says how many runs agreed, and which divergence rate that rules out.

---

## By the numbers

| Metric | Windows | Linux |
|---|---|---|
| Precision of `scan` alone, 52 programs | 70.1% | 70.1% |
| Precision of `scan` + `attribute` | 98.5% | 98.5% |
| Recall of `scan` + `attribute` | 97.1% | 98.5% |
| Seeded set of causes found exactly | 51 of 52 | 52 of 52 |
| PySyncObj, pairs whose output differs: untraced → all controls | 26 of 29 → 0 of 29 | 27 of 29 → 0 of 29 |
| PySyncObj, pairs whose control flow differs with all controls | 14 of 29 | 0 of 29 |
| Real projects whose output still differs with all controls, of 6 | 0 | 0 |
| Program runs per attribution, median | 238 | 239 |
| Slowdown in tight loops (control flow, worst case) | 17x to 39x | 16x to 35x |

The six real projects are PySyncObj, Kademlia, DEAP, NetworkX, Dramatiq and Huey, with 29 pairs of runs each. The tool was corrected during the evaluation: version 1.0.0 failed on NetworkX and missed four rare races on Linux, and a first version of 1.2 named one wrong cause. The benchmark was written together with the tool, so these numbers are not a forecast for other programs. A cause that shows in fewer than about 5% of the runs can still be missed. All tables: [docs/RESULTS.md](docs/RESULTS.md).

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

**Why 60 pairs of runs?**
If runs differ in at least 4.9% of all pairs, 60 matching pairs happen by luck in at most 5% of cases. The search itself uses fewer, and more only when a difference turns out to be rare. `--max-pairs` changes the number.

**Why not a simulator?**
Simulators such as simloom make asyncio programs repeatable, but the program has to run inside of them. whydiverge runs the real program, with real threads and sockets, and therefore cannot control everything.

**What would you improve next?**
Faster tracing of tight loops, which needs a tracer in C or Rust with a build for each platform.

---

## Citation

The software:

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

The paper, which is a preprint:

```bibtex
@misc{tanisheesh_whydiverge_paper,
  author    = {Poddar, Tanish},
  title     = {Which source of non-determinism made these two runs differ?},
  year      = {2026},
  publisher = {Zenodo},
  doi       = {10.5281/zenodo.25671232},
  url       = {https://doi.org/10.5281/zenodo.25671232},
  note      = {Preprint}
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
| [Paper](https://whydiverge.tanisheesh.in/paper) ([source](docs/paper/draft.md)) | Preprint: problem, method, evaluation and threats to validity |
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
