# whydiverge: Research and Build Plan

**One line:** Run a Python program twice, find where the two runs first differ, and prove which sources of non-determinism caused it.

| Field | Value |
|---|---|
| Based on | `Making Deterministic Simulation Testing Accessible — Project Explainer.md` |
| Profile (setup-toolkit) | Research / Academic, plus a CLI, so `docs/USAGE.md` applies |
| Package, CLI and repo name | `whydiverge` (free on PyPI, no GitHub repo of that name on 2026-12-24) |
| Researched | 2026-12-24 |

Labels: **[verified]** means I read it at the source. **[abstract]** means I read only the abstract or README. **[design]** is a proposal that has not been tested.

---

## 1. What changed from the explainer

| Explainer says | What I found | What to do |
|---|---|---|
| Making code deterministic has "no tooling and no feedback" | No longer true for Python asyncio. [simloom](https://github.com/mandipadk/simloom) 0.5.0 (July 2026) and [simloop](https://github.com/dhruvl/simloop) 0.2.2 (September 2026) are deterministic simulators, and both report the first difference between two runs **[verified, README]** | Do not claim first-divergence reporting as new. Compare against them |
| S2 hunted the causes by hand | True, but the same post says they solved it: they override libc time and entropy calls and run a CI "meta test" that compares TRACE logs for the same seed ([S2](https://s2.dev/blog/dst)) **[verified]** | Cite the solution as well as the pain |
| Part 2 (divergence localisation) is the new part | Google's DIVERGENCE work (ICSME 2020) compares passing and failing traces, and FlakyPy applies the idea to Python **[found through search, not read in full]** | The new part must be **attribution**, section 2 |
| The academic literature barely covers this | Thin for DST, but flaky-test debugging is a large neighbour. [SFFL](https://arxiv.org/abs/2305.04735) narrows a Python flaky fault to 3.5% of the code base on average **[abstract]** | Position the paper against flaky-test root-cause work |
| etcd: "unsustainable effort and expertise" | Correct quote ([Antithesis, April 2026](https://antithesis.com/blog/2026/keeping-cloud-afloat/)) **[verified]** | Keep |
| FoundationDB spent two years on its simulator first | I did not find a primary source | Find one or drop it |

## 2. The gap that is still open

Existing tools answer *where* two runs split. A developer with an ordinary codebase needs to know **which sources must be controlled to make the runs match**, and which warnings can be ignored.

- simloom and simloop need the code to run inside their asyncio event loop. Both reject real threads and raw sockets by design **[verified]**. Threaded or `select`-based systems are out of reach.
- A static scan of real code produces many hits. A quick text search of PySyncObj gave roughly a hundred lines touching clocks, randomness, threads, sets and polling. Most probably do not matter for a given workload, and nothing says which.

**Contribution [design]: causal attribution by intervention.** Control sources one group at a time (freeze the clock, seed the RNG, fix the hash seed, sort directory listings, serialise threads), rerun, and use delta debugging to find a *minimal set of controls that makes the runs identical*. Each reported source then has experimental evidence behind it. My search found no paper that does this, but it was a short search, so repeat it before claiming novelty.

### Research questions

1. **RQ1:** What fraction of statically reported sources actually cause divergence in a given workload?
2. **RQ2:** How accurately does first-divergence localisation point at a known injected cause, compared with a plain log diff?
3. **RQ3:** How small is the minimal control set on real systems, and what divergence remains?
4. **RQ4:** What does it cost in slowdown and number of reruns?

## 3. How it works

```mermaid
flowchart LR
  A[Target + workload command] --> S[scan: AST rules]
  A --> R[record: two or more runs]
  R --> D[diff: first divergence per stream]
  S --> T[attribute: apply controls, rerun, ddmin]
  D --> T
  T --> O[Report: minimal set, evidence, call sites]
```

### scan
Python `ast` with import and alias resolution. Aliases matter: PySyncObj wraps its clock as `from .monotonic import monotonic as monotonicTime`, so matching on `time.time` alone misses most reads.

Categories: clock, randomness, entropy (`os.urandom`, `uuid4`, `secrets`), hash order, directory order, threads and tasks, network and polling, object identity (`id()`, default `repr`).

### record
`sys.monitoring` (Python 3.12+) emits function and line events. Each thread and asyncio task gets its own logical stream, because comparing one global interleaving would report scheduler noise as the first difference. Store rolling hashes at checkpoints and full detail only in a window around the split, to keep traces small. Normalise memory addresses before hashing.

### diff
Compare streams by logical identity (creation order and creation site, never thread id). Report the first differing event, the last common event, and the values that differ.

### attribute
1. Run with no controls `n` times. If all runs match, stop and say so.
2. Run with all controls. If runs still differ, report the **residual** honestly and continue with partial attribution.
3. `ddmin` over control groups gives a minimal sufficient set.
4. Remove each member once more to confirm it is necessary.

**Statistics.** Divergence is probabilistic. If a configuration diverges with probability `p`, seeing no divergence in `n` pairs has probability `(1-p)^n`. For 95% confidence of catching `p = 0.1`, `n = ln(0.05)/ln(0.9) ≈ 29` pairs. Report `n` and the smallest `p` it can rule out. Never print "deterministic"; print "no divergence in n runs".

**Known weakness.** `ddmin` assumes that adding a control never makes things worse. Freezing a clock can cause a busy-wait or deadlock. Each rerun needs a timeout, and a hang is its own outcome.

## 4. Tech stack

| Part | Choice | Why |
|---|---|---|
| Language | Python 3.12+ (3.14.11 is installed) | `sys.monitoring` needs 3.12 |
| CLI | `argparse` or `typer` | Small surface |
| Runtime dependencies | As close to zero as possible | The tool runs inside other people's programs |
| Trace format | JSONL, zstd or gzip compressed | Inspectable |
| Tests | `pytest`, `hypothesis` | Property tests suit diff and ddmin |
| Quality | `ruff`, `mypy --strict`, `uv` | Matches the toolkit CI |
| Report | Terminal, JSON, one static HTML file | No web app needed |

## 5. Evaluation

**Seeded benchmark.** 40 or more small programs with one, two or three known causes across all categories, plus decoys: sources that exist but cannot affect the result. The decoys are what test RQ1.

**Real targets**

| Target | Why | Watch out for |
|---|---|---|
| [PySyncObj](https://github.com/bakwc/PySyncObj) (MIT, 4,774 lines in `pysyncobj/`, pushed August 2026) | Raft with threads, `select`/`poll`, clocks, RNG and `os.urandom`. simloom and simloop reject real threads and raw sockets, so it should be out of their reach | Kernel socket timing may remain as residual |
| [raftos](https://github.com/zhebrak/raftos) (MIT) | asyncio Raft, allows direct comparison with simloom | Last PyPI release 2017; may not run on modern Python. Try once, then replace |

**Baselines:** plain log diff; simloom's self-check on asyncio targets only; FlakyPy if it still installs.

**Metrics:** precision and recall against seeded causes, distance from reported to true call site, minimal set size, identical-run rate before and after, slowdown, reruns used.

## 6. Phases

| Phase | Output | Exit check |
|---|---|---|
| 0 | Prior-art check, benchmark spec, repo skeleton | Baseline tools tried, written down |
| 1 | `scan` | Finds every seeded source, alias cases included |
| 2 | `record` and `diff` | Correct first divergence on single-cause programs |
| 3 | Controls and `attribute` | Recovers the seeded minimal set |
| 4 | PySyncObj, second target | Before/after table with residuals |
| 5 | Evaluation, docs, paper draft | Every number regenerates from one command |

## 7. Risks

| Risk | Response |
|---|---|
| Drifting into building a simulator | Controls are thin patches. No simulated network, no fault injection |
| Tracing changes timing and hides races | Measure divergence rate with and without tracing |
| C extensions read the clock directly | Python-level patches miss them. Detect and list as uncovered |
| Residual non-determinism on real sockets | A valid result. Report it as residual |
| Another tool ships attribution first | Phase 0 repeats the prior-art search |

## 8. Publishing

ICSE 2027 workshop deadlines have passed. Realistic order: arXiv preprint, tool release with a Zenodo DOI, then a testing venue such as AST, or an ICSME, ISSTA or FSE tool track. Check current calls for papers; I did not verify future deadlines.

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
