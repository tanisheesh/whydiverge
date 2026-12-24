# Prior art check (Phase 0)

Checked on 2026-12-24. This page repeats the short search in `RESEARCH.md` and corrects it.

## What was searched

Web searches (general index, not a systematic review of ACM or IEEE databases) for:

- causal attribution of non-determinism by intervention over clock, RNG, hash seed and schedule
- flaky-test root cause localisation, FlakyPy, DIVERGENCE, RootFinder
- delta debugging over environment controls, reproducible builds, `reprotest --auto-build`, NonDex
- Python tools that report the first divergence between two runs

"Read" below means the paper text, README or source code itself was read, at least the method and the limits. Nothing else is cited as fact.

## Closest work

| Work | What it does | Read? | Difference from whydiverge |
|---|---|---|---|
| [reprotest `--auto-build`](https://salsa.debian.org/reproducible-builds/reprotest) 0.7.33 | Builds a package with everything fixed, then varies one build-environment factor at a time and keeps a factor varied when the artifact does not change. Prints the factors that broke reproducibility | Source, `check_auto` | **Same core idea: intervene on environment factors and rerun.** Works on build artifacts and factors outside the program (time, locale, umask, file order). One rebuild per factor, so a factor that only sometimes matters can be missed. No thread schedule, RNG or in-process clock, no call sites |
| [AID](https://arxiv.org/abs/2003.09539) (SIGMOD 2020) | Finds the root cause of intermittent failures by intervening on runtime predicates, using group testing over an approximate causal graph | Paper | Needs a pass/fail failure and assumes a single root cause. Interventions are on program predicates, not on sources of non-determinism |
| [BugDoc](https://arxiv.org/abs/2004.06530) (SIGMOD 2020) | Runs a pipeline with new combinations of parameter values and reports minimal combinations that make it fail | Paper, definitions and algorithms | Same shape of question: a minimal set, found by running experiments. The factors are parameters of a pipeline, not sources of non-determinism. The paper says that its definition does not capture intermittent failures. Added after the first version of this page, because the first search missed it |
| [Choi and Zeller](https://www.st.cs.uni-saarland.de/papers/issta2002/choi-zeller.pdf) (ISSTA 2002) | Delta debugging over the differences between a passing and a failing thread schedule | Paper | Schedules only, and needs a capture/replay tool |
| [De-Flake Your Tests](https://doi.org/10.1109/ICSME46990.2020.00083) (ICSME 2020) | DIVERGENCE: first control-flow divergence between failing and passing traces. 82% accuracy in Google case studies | Paper | Reports where, not which source. C++ and Java |
| FlakyPy (Ahmad et al.) | DIVERGENCE for Python, adds local variable values | **Not read**; only described through the SFFL paper | See "FlakyPy" below |
| [SFFL](https://arxiv.org/abs/2305.04735) | Spectrum-based localisation of flaky faults in Python. Narrows the fault to 3.5% of the code base on average | Paper | Statistical ranking of statements, no intervention, single-fault assumption |
| [RootFinder](https://mir.cs.illinois.edu/winglam/publications/2019/LamETAL19RootFinder.pdf) (ISSTA 2019) | Logs a list of non-deterministic calls, compares predicates between passing and failing logs | Paper | Correlation, not intervention |
| [RepTrace](https://taoxie.cs.illinois.edu/publications/ase19-reptrace.pdf) (ASE 2019) | Finds the build command behind an unreproducible artifact from system call traces | Paper | Builds, dependency analysis, no intervention |
| [NonDex](https://github.com/TestingResearchIllinois/NonDex) | Shuffles behaviour that Java API specifications leave open, and has a `debug` goal | README | Exposes hidden assumptions in Java. whydiverge borrows the idea of permuting an order that the documentation calls arbitrary (directory listings) |
| [simloom](https://github.com/mandipadk/simloom) 0.5.0, [simloop](https://github.com/dhruvl/simloop) 0.2.2 | Deterministic asyncio simulators, both report the first difference between two runs | README, source, and run | Need the program to live inside their event loop. No attribution |
| [seedtrace](https://github.com/realgauravvyas/seedtrace) | Compares RNG fingerprints at user-placed marks in ML scripts, plus a static audit | README | Needs `mark()` calls. The cause is inferred by rule, not by experiment |

## What this means for the claim

`RESEARCH.md` section 2 says the search found no paper doing causal attribution by intervention. **That is too strong.** Intervention for root causes is established (Choi and Zeller, AID, BugDoc), and `reprotest --auto-build` already applies it to environment factors.

What this search did not find is a tool that does all of the following together:

1. intervenes on in-process sources of ordinary Python programs (clock, RNG, entropy, hash seed, directory order, thread schedule, object identity),
2. uses trace and output equality between runs as the test, so no failing assertion is needed,
3. treats the test as probabilistic, reports how many runs back each claim, and the smallest divergence rate they rule out,
4. narrows the result to call sites and checks a static report against it.

The docs therefore describe whydiverge as **a combination and adaptation of known ideas**, and do not use "first" or "novel".

## Baseline tools, tried on 2026-12-24

One asyncio example and one threaded example (`experiments/baselines/`), 20 repeats each with a fixed seed. Raw output: `results/baselines/simulators.json`.

| Tool | asyncio example | Threaded example (`threading.Thread` inside the async main) | Raw non-blocking socket |
|---|---|---|---|
| simloom, default | Detects the divergence and names the first differing event | **Reports `ok`** while the printed order differed in 20 of 20 repeats | Rejected with `EscapedSimulationError` |
| simloom, `virtual_time` and `seed_randomness` on | Same output in 20 of 20 repeats | **Reports `ok`**, output differed in 20 of 20 | not run |
| simloop | 17 distinct outputs in 20 repeats, no failure reported (the seed covers the schedule, not `random` or `time`) | No failure reported, output differed in 20 of 20 | Rejected with `SimulationFenceError` |

**Correction to `RESEARCH.md`:** it says both tools "reject real threads and raw sockets by design". They reject raw sockets. A plain `threading.Thread` is *not* rejected. It runs outside the simulation and its effects go unnoticed. simloom documents this ("threads doing real work").

### FlakyPy

Not usable as a baseline. There is no `flakypy` distribution on PyPI, a GitHub search for the name returned only unrelated projects, and the thesis on diva-portal.org could not be downloaded (connection timed out on three attempts). The SFFL paper reports that FlakyPy could not reproduce the flaky behaviour in 22 of 26 projects.

`experiments/` therefore uses a plain output diff as the RQ2 baseline.

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
