# Benchmark specification

Written on 2026-12-24, **before** the tool existed and before any benchmark run. Changes after that are listed at the end with the reason.

## Programs

At least 40 small programs in `benchmark/programs/`, one file each, standard library only, each finishing in under about a second.

| Group | Prefix | Purpose |
|---|---|---|
| Single cause | `s_` | At least three per control: clock, rng, entropy, hashseed, dirorder, threads, identity |
| Two causes | `d_` | Both needed for the runs to match |
| Three causes | `t_` | All three needed |
| Decoy only | `n_` | Sources are present but cannot affect control flow or output |

Some programs in the first three groups also contain decoys. Alias imports (`from time import monotonic as tick`) and a local wrapper module must appear.

## Ground truth

Ground truth is written in the program as comments, by construction, and read by the harness:

- `# CAUSE: <control>` on the line with a source that changes the behaviour
- `# DECOY: <control>` on the line with a source that cannot
- `# DIVERGE` on each line that may be reported as the first divergence. If absent, the `CAUSE` lines are used

The set of causes of a program is the set of controls on its `CAUSE` lines. A program with `# UNCONTROLLED: <platform>` has a cause that the tool is not expected to control on that platform. The right answer there is a residual.

## Definitions

- **Match:** same exit status, same stdout and stderr, and the same control flow in every logical stream of in-scope code. Memory addresses in the default `repr` form (`at 0x...`) are normalised.
- **Decoy:** changes no output and no control flow. It may change values.
- **Controls:** `clock`, `rng`, `entropy`, `hashseed`, `dirorder`, `threads`, `identity`.
- **Directory order** does not vary between runs on one machine, so when it is not controlled it is permuted at random in each run. Python documents the order as arbitrary. This is the only source that is perturbed.

## Metrics

| Question | Metric |
|---|---|
| Scan, exit check | Every `CAUSE` and `DECOY` line is reported with the right category (recall 1.0 on seeded lines) |
| RQ1 | Precision and recall of reported lines against `CAUSE` lines, for `scan` alone and for `scan` plus `attribute`. Counted per finding, pooled over all programs |
| RQ2 | Share of runs where the first reported divergence is on a `DIVERGE` line, and distance in source lines to the nearest one. Baseline: the line that printed the first differing output line |
| RQ3 | Size of the minimal control set, share of programs where it equals the ground truth, residual divergence |
| RQ4 | Slowdown of tracing against an untraced run, number of program runs per attribution |

## Settings fixed in advance

- Confirmation uses 29 independent pairs (58 runs): this rules out a divergence rate of 0.1 or more at 95% confidence.
- Search uses fewer pairs, and the result is always confirmed with the full number.
- A program that never diverges in the baseline pairs counts as "no divergence", and is not dropped from the tables.
- Timeout per run: ten times the median baseline run, at least 10 seconds. A timeout is recorded as a hang.
- No exclusions. A program that fails to run is reported as failed.
- Benchmark programs are not changed to improve a result. A bug in a program (its ground truth is wrong by construction) may be fixed, and is listed below.

## Real systems added after version 1.0.0

Written and committed on 2026-12-25, before the tool was run on any of these projects. The only runs before this commit checked that each program starts and finishes.

**How they were chosen.** Pure Python code, works without an external service, more than 1,000 stars on GitHub, active in 2026, and four different kinds of program. The latest release is used. A project stays in the results whatever the outcome is, also if it fails to run.

**Workloads.** One short program per project in `experiments/systems/`, using the public API. The logging of the projects is left as it is. The measurement is the same as for PySyncObj and Kademlia: 29 pairs per setting, then an attribution by output and one by behaviour, with the default settings.

**Predictions**, from reading the source code:

| Project | Version | Kind of program | Expected causes, output | Expected causes, behaviour |
|---|---|---|---|---|
| DEAP | 1.4.1 | Genetic algorithm | `rng` | `rng` |
| NetworkX | 3.7 | Graph algorithms on string nodes | `rng`, `hashseed` | `rng`, `hashseed` |
| Dramatiq | 2.2.1 | Task queue, four worker threads, random retry delay | `entropy` (message ids in the error log), `threads`, `rng` | `threads`, `rng` |
| Huey | 3.5.5 | Task queue, three worker threads | `entropy` (task ids in the error log), `threads` | `threads`, `clock` |

For NetworkX, `maximal_independent_set` draws from a list made from a set of nodes, so fixing the random numbers alone should not be enough. A prediction that turns out wrong is reported as wrong. It is an expectation and not a ground truth.

## Measuring version 1.2

Written and committed on 2026-12-27, before version 1.2 was measured. The unit tests and a single plain run of each new program came first.

Version 1.2 changes how the tool measures: a faster tracer, controls for NumPy and for clocks that are read through `ctypes`, traces of child processes, and a number of runs that follows the measured rate. The final check now uses 60 pairs (120 runs), which rules out a divergence rate of 4.9% or more. All experiments are therefore run again: the 52 programs, the slowdown, and the six real projects. The older results stay in `results/before-1.2/`.

**Reach.** Eight more programs in `benchmark/reach/` test what is new. They were written together with the new code, so they show that a feature works and not how often it helps. They are kept apart from the 52 programs. Two of them need NumPy. The same programs are also run with version 1.1.0.

| Program | Right answer | Expected from 1.1.0 | Expected from 1.2.0 |
|---|---|---|---|
| `s_numpy_global` | `rng` | wrong, names `entropy` | right |
| `d_numpy_generator` | `clock`, `rng` | wrong, names `entropy` instead of `rng` | right |
| `s_ctypes_clock` | `clock` | wrong, finds nothing | right |
| `s_child_random` | `rng`, seen only in the child | wrong, sees no divergence | right |
| `s_child_pool` | `entropy` | right | right |
| `s_child_order` | a residual, processes race | right | right |
| `s_rare_branch` | `rng`, in about 4% of the runs | right or too rare | right |
| `d_rare_branch` | `entropy`, and `rng` in about 4% of the runs | wrong, misses `rng` | right |

**Other expectations.** The scan finds the same share of causes, since none of the 52 programs uses NumPy. No control set of the 52 programs gets worse, and the rare races that were missed on Linux are found more often. For PySyncObj on Windows, fewer than 17 of 29 pairs behave differently with all controls on, but some still do. For Huey on Linux, `threads` is found as well. Expectations that turn out wrong are reported as wrong.

**What came out**, added after the measurement:

- Reach: version 1.2.0 was right on all eight programs. Of the 16 answers expected from version 1.1.0 (eight programs on two platforms), three were different: it found both causes of `d_rare_branch` on both platforms, and it was wrong on `s_child_pool` on Linux.
- The scan found the same share, no control set got worse, and all races that were missed on Linux were found. The races also happened more often this time, so this is not only due to the new version.
- PySyncObj on Windows: 14 instead of 17 of 29 pairs, as expected, but the intervals overlap widely.
- Huey on Linux: `threads` was found when the behaviour was compared, and **not** when only the output was compared. This expectation was right in one of two cases.

## Exit checks

1. `scan` finds every seeded source.
2. The first divergence is correct on every single-cause program, and there is no divergence on a program without sources over 29 pairs.
3. `attribute` returns exactly the seeded set on two-cause and three-cause programs, and never includes a control that appears only as a decoy.

## Changes after this version

Unless noted, these were made on 2026-12-24 during four-pair pilot runs, before the main run.

- `d_threads_rng`, `t_threads_rng_entropy` and `t_threads_clock_hash` print a list that racing threads filled, exactly like `s_thread_append`, but the `# DIVERGE` marker on that line was forgotten. It was added.
- `s_thread_pool`: pool workers race for jobs, so the first real difference is the argument that a worker receives, on the `def job` line. That line was not marked. It was added **after** seeing the tool report it, so this program counts as correct only because of the correction. `s_thread_queue` marked the same kind of line from the start.
- Slowdown: the first version timed whole processes. The workloads took a few milliseconds and starting Python about 90, which hid most of the slowdown. That result was discarded. The workloads now time themselves and run longer, and the start is a row of its own.
- Clarified: `CAUSE` lines always count as correct places for the first divergence, also in programs that have `DIVERGE` lines.
- After the main run on Linux: `s_thread_pool` was reported as "unexplained" with the note that no control changes the result. That note was wrong. All controls did remove the divergence, but it was so rare (first seen in run 55) that the runs without controls also agreed when they were checked again. The tool now reports this case as "too rare to attribute". The saved results are from before this change and were **not** run again. No setting was changed.
- After the main run: `clockutil.py` in `s_clock_wrapper` got `__all__ = ["now"]`, because a code scanner took its re-export for an unused import. The names and the clock reads are the same.
- After the first run on NetworkX, on 2026-12-25: the `rng` control did not cover `random._inst`, so nothing was explained. The tool was corrected and only NetworkX was measured again. The first results are in `results/systems/*/networkx-tool-1.0.0.json`.
- During the measurement of version 1.2, on 2026-12-27: the first run on Linux named a **wrong cause** for `t_threads_clock_hash`, `identity` instead of `threads`, and called the result "explained". The race showed in about 1 of 60 runs, and a set without the real cause passed 120 runs by luck. The search was changed: a cause that does not show at once also has to show when it is the only thing that is not controlled, and a rare one is confirmed with more runs. All attributions were then run again on both platforms. The first results are in `results/development-1.2/`. `benchmark/search_simulation.py` was added to measure how often the search errs.
- Later on the same day, that new check removed a **right** cause. For Huey on Linux, compared by behaviour, the search had found `entropy` and `threads` and confirmed them with 160 runs. With every control except `threads`, the race did not show in 160 runs either, so `threads` was dropped, and the rest was reported as a residual. The check now tests the found set with 360 more runs and drops the control only if they fail. All saved searches were replayed from their journals with the corrected code. Of 72 on Linux and 62 on Windows, only this one takes a different path, so only this one was continued. The eight reach programs on Windows had no journal any more and were run again. The first result is in `results/development-1.2/linux-huey.json`.
- PySyncObj was measured twice. The first time, the experiments on Windows and in WSL ran at once, and both clusters use the same three TCP ports. WSL shares the ports of its local address with Windows. When the second cluster started, runs on Linux began to hang and to exit with an error, also without any control. The result for the output on Linux was therefore "unexplained". The measurement on Windows was stopped, and both were repeated one after the other. The affected result is in `results/development-1.2/linux-pysyncobj-shared-ports.json`.
- The pilot runs were used to find and fix bugs in the tool. The benchmark is therefore a development set and not a held-out test. This is listed as a threat to validity.

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
