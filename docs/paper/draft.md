# Which source of non-determinism made these two runs differ?

Tanish Poddar, [ORCID 0009-0008-3809-4192](https://orcid.org/0009-0008-3809-4192), December 2026

**Not peer reviewed.** The numbers in the tables come from the files in `results/`. `python -m benchmark.reproduce --systems` measures them again. Because the subject is random behaviour, a new measurement gives similar and not identical numbers. Code, benchmark and results: <https://github.com/tanisheesh/whydiverge>, GPL-3.0, archived at <https://doi.org/10.5281/zenodo.25622638>.

---

## Abstract

Two runs of the same program can differ for many reasons: the clock, random numbers, hash seeds, thread scheduling and others. Static analysis lists the candidates, and trace comparison shows where runs part. Neither shows which source is responsible. We present whydiverge, a tool that answers this question for Python programs by experiment. It holds sources fixed, runs the program again, and uses delta debugging to find a minimal set of controls that makes the runs agree. Every result comes with the divergence rate that the runs rule out. The parts of this method are known. The combination and its evaluation on ordinary Python programs are what we contribute.

On 52 small programs with known causes, attribution raises the precision of a static scan from 70% to 99% on Windows and 100% on Linux, while recall falls from 100% to 97% and 93%. On these programs it never names a control that is not a cause. It misses races that hardly ever occur on the machine at hand, which happened in four programs on Linux. We also run it on six real projects: PySyncObj, Kademlia, DEAP, NetworkX, Dramatiq and Huey. With all controls on, no output differed in 29 pairs of runs. For NetworkX this needed a bug fix in the tool, which had missed its random numbers. In PySyncObj on Windows, differences in the control flow remain. In NetworkX, the tool shows that a random seed is not enough, because one algorithm also depends on string hashing. An attribution takes a few hundred program runs, in one case over a thousand. Tight loops run about 50 to 80 times slower under tracing, and tracing changes how often some races occur.

---

## 1. Problem

Two runs of the same Python program with the same input can differ. The sources are well known: the clock, random generators, operating system entropy, string hashing, directory order, thread scheduling, and object addresses. This breaks regression tests, replays, caches and the comparison of experiments.

A developer who faces such a program has two questions: *where* do the runs begin to differ, and *which* source is responsible? A static scan answers neither. It lists every read of the clock, although most of them feed log lines or timers that change nothing. A log diff shows the first different line of output, which can be far away from the source.

The second question is causal. That a source was read before the runs parted does not make it the reason. We therefore answer it by experiment: hold one or more sources fixed, run the program again, and see whether the runs still differ.

We ask:

- **RQ1:** Which fraction of statically reported sources actually causes a divergence in a given workload?
- **RQ2:** How often does the first difference in a trace point at the right line, compared with a plain diff of the output?
- **RQ3:** How small is the set of controls that is needed, and what divergence remains?
- **RQ4:** What does this cost in slowdown and in program runs?

## 2. Related work

The idea of finding a cause by intervention is not new, and neither are most of the parts used here. This section lists what we build on. A longer comparison, with notes on what was read, is in [PRIOR_ART.md](../research/PRIOR_ART.md).

**Interventions on the environment.** `reprotest --auto-build` [1] builds a package with a fixed environment, then varies one factor at a time and reports the factors that change the artifact. This is the closest relative. It works on build artifacts and on factors outside of the program, and it uses one build per factor, so it can miss a factor that matters only sometimes.

**Interventions on program state.** AID [2] finds the root cause of intermittent failures by changing runtime predicates, guided by an approximate causal graph and group testing. It needs a failing assertion and assumes one root cause. Choi and Zeller [3] apply delta debugging to the difference between a passing and a failing thread schedule. We use the same algorithm on a set of controls. BugDoc [13] runs a data pipeline with new combinations of parameters and reports minimal combinations that make it fail. Its question has the same shape as our RQ3, but its authors state that their definition does not capture intermittent failures, which are our subject.

**Divergence between traces.** De-Flake Your Tests [4] reports the first point where the control flow of failing and passing runs parts, for tests at Google. RootFinder [5] logs non-deterministic calls and compares predicates between passing and failing runs. Both compare what was observed and do not intervene.

**Statistical localisation.** SFFL [6] ranks statements of Python programs by how well they separate passing from failing runs of a flaky test. The paper also discusses FlakyPy, which brings the approach of [4] to Python. We found no release of FlakyPy that we could run, so our baseline for RQ2 is a plain diff of the output.

**Exposing hidden assumptions.** NonDex [7] permutes orders that Java specifications leave open. We use this idea for directory listings only.

**Simulation.** simloom [8] and simloop [9] run asyncio programs on a simulated event loop with a seeded schedule, and report the first difference between two runs. They make a program repeatable instead of explaining why it was not.

We did not find a tool that combines interventions on in-process sources of ordinary Python programs, a comparison that needs no failing assertion, a stated confidence, and results per call site. Our search was a general web search and not a systematic review. We describe the tool as a combination and adaptation of known ideas.

## 3. Method

### 3.1 Tracing

The tool loads a small runtime into the program through `sitecustomize`. It records the control flow of the code in the project with `sys.monitoring` and logs each read of a source with the line that asked for it. In detailed runs it also records the local variables that each line changed.

Events are kept per *logical stream*, that is per thread or asyncio task. A stream is named after its parent, the line that created it and a counter. The order of events between two streams is not compared, so a different but harmless interleaving is not a divergence.

### 3.2 When do two runs match?

Two runs match if they have the same exit status, the same output, and the same control flow in every stream. Memory addresses in the default text form of objects are normalised. Values are recorded and shown but do not count: a timer that nobody uses is different in every run, and nearly every program would diverge otherwise. A weaker criterion that ignores control flow is available and is used on the real systems as well.

### 3.3 Controls

| Control | Effect |
|---|---|
| `clock` | Reads of `time` and `datetime` advance by fixed steps, and by the full length of each sleep. Sleeps stay real |
| `rng` | Unseeded generators of `random` get a fixed seed |
| `entropy` | `os.urandom` and what is built on it returns repeatable bytes |
| `hashseed` | `PYTHONHASHSEED=0` |
| `dirorder` | Directory listings are sorted |
| `threads` | One thread runs at a time, and switches happen only at blocking calls |
| `identity` | `id()` returns sequence numbers, and on Linux address randomisation is off |

The controls are patches on functions that the program already calls. There is no simulated network and no replacement of the event loop. Directory order hardly changes between runs on one machine, so it is permuted when it is not controlled. This is the only source that the tool makes noisier than it is.

### 3.4 Search

A set of controls gets one of four outcomes: `match`, `diverge`, `hang`, or `broken`, which means an exit status that never occurred without controls. Only `match` counts as success. A control that turns the program into one that always crashes is therefore not accepted, although its runs agree.

1. **Baseline.** Run the program without controls and estimate how often two runs differ.
2. **All controls.** Run with everything controlled. If runs still differ, the places are the *residual*, and the search goes on for the part that can be controlled.
3. **Minimal set.** Reduce the set with `ddmin` [10], using 8 pairs per test. Then remove each remaining control once more, now with 29 pairs.
4. **Confirmation.** Check the final set with fresh runs that were not used in the search.
5. **Call sites.** Repeat the search over the call sites of each needed control, where a control can be limited to call sites.
6. **Evidence.** For each cause, make two detailed runs in which only that cause is free, and report the first difference.

### 3.5 How much is a match worth?

If two runs differ with probability $p$, then $n$ independent pairs all agree with probability $(1-p)^n$. With $n = 29$, a rate of 9.8% or more is ruled out at 95% confidence. We use the same number of runs, 58, but compare 57 of them with the first one instead of forming 29 separate pairs. If the possible behaviours have probabilities $q_1, q_2, \dots$, then a pair matches with probability $1 - p = \sum_i q_i^2$. All 58 runs are equal with probability $\sum_i q_i^{58}$, and 29 separate pairs all match with probability $\left(\sum_i q_i^2\right)^{29}$. The first is never larger than the second, since $\sum_i x_i^{29} \le \left(\sum_i x_i\right)^{29}$ for non-negative $x_i = q_i^2$. The statement therefore holds for our scheme as well. It holds for agreement only. If some runs differ, their number depends on which behaviour the first run happened to show, so we give rates of divergence from separate pairs.

The tool never says that a program is deterministic. It says how many runs agreed and which rate this rules out.

## 4. Evaluation setup

**Seeded benchmark.** 52 small programs: 28 with one cause, 10 with two, 6 with three, and 8 that contain only harmless sources. The causes and the harmless decoys are marked in the source, 94 lines in total. The definitions, metrics and settings were committed to the repository before the first code of the tool, see [BENCHMARK_SPEC.md](../BENCHMARK_SPEC.md), which also lists every later change.

**Baseline for RQ2.** The line that printed the first different line of output. This is what a developer gets from comparing two logs, plus the knowledge of which `print` wrote the line. It is measured on 29 pairs of its own, without tracing, so the two methods do not see the same runs.

**Real systems.** PySyncObj [11], a Raft library: a cluster of three nodes in one process, connected over loopback, with threads that tick on their own. The workload elects a leader and replicates six operations. Kademlia [12], a distributed hash table on asyncio: six nodes over loopback UDP that store and read four keys. Both are used at a fixed commit and are not modified. raftos was planned as the asyncio system, but it uses an argument of `asyncio.Queue` that Python 3.10 removed, so it does not start.

After version 1.0.0 of the tool we added four projects: DEAP [14], where a genetic algorithm solves OneMax, NetworkX [15], with two randomised algorithms on a graph with string nodes, Dramatiq [16], a task queue with four worker threads and retries after a random delay, and Huey [17], a task queue with three worker threads. The rules for choosing them, the workloads and the causes we expected from reading the code were committed before the tool was run on any of them, see [BENCHMARK_SPEC.md](../BENCHMARK_SPEC.md). A project was to stay in the results whatever the outcome.

**Machines.** One laptop, with Windows 11 and Python 3.14, and with Ubuntu under WSL 2 and Python 3.12. Versions and hardware are stored with every result.

## 5. Results

The full tables, with intervals and all exceptions, are in [RESULTS.md](../RESULTS.md).

### 5.1 RQ1: which static findings are causes?

On the benchmark, the scan reports all 94 seeded lines. 68 of them are causes. Pooled over all 52 programs:

| Reporter | Precision, Windows | Recall, Windows | Precision, Linux | Recall, Linux |
|---|---|---|---|---|
| Scan, all findings | 70.1% | 100% | 70.1% | 100% |
| Scan, high confidence only | 76.1% | 98.5% | 76.1% | 98.5% |
| Scan + attribution | 98.5% | 97.1% | 100% | 92.6% |

The counts are small. With 95% intervals, precision after attribution is 92 to 100% on Windows (66 of 67 lines) and 94 to 100% on Linux (63 of 63), and recall is 90 to 99% (66 of 68) and 84 to 97% (63 of 68). These intervals treat lines as independent, which lines of one program are not.

The precision of the scan depends on how many decoys we put into the benchmark, so 70% says little by itself. Real systems are more telling. In Kademlia on Linux, the scan reports 23 lines. 12 of them did not run, 10 ran and were not needed, and one is the cause. In PySyncObj on Linux, 141 lines are reported. 112 did not run, 22 were not needed, 3 cannot be controlled, and 4 are causes of the changed control flow. Two of these four also explain the output. On Windows, where the control flow is explained only in part (see 5.3), 15 lines are labelled as causes. We do not read these labels as precise. In the four projects that were added later, 86 to 98% of the reported lines did not run at all, because a workload uses a small part of a library.

On Windows, attribution makes three mistakes on single lines. In `s_clock_deadline`, on both platforms, two lines read the clock to compute and to check a deadline, and controlling either one is enough, so only one is reported. In `s_thread_pool`, a harmless line that also belongs to the thread category is reported, because thread scheduling can only be controlled for the whole process. `s_identity_set` depends on object addresses, which cannot be fixed on Windows. This was marked in the benchmark in advance. On Linux, the other four missed lines start threads, see 5.3.

### 5.2 RQ2: does the first difference point at the right line?

| Programs | whydiverge, Windows | Output diff, Windows | whydiverge, Linux | Output diff, Linux |
|---|---|---|---|---|
| One cause (28) | 789 of 789 (100%) | 136 of 654 (20.8%) | 767 of 767 (100%) | 94 of 604 (15.6%) |
| Two causes (10) | 203 of 290 (70.0%) | 174 of 282 (61.7%) | 205 of 290 (70.7%) | 174 of 281 (61.9%) |
| Three causes (6) | 116 of 174 (66.7%) | 116 of 174 (66.7%) | 116 of 174 (66.7%) | 117 of 174 (67.2%) |

With a single cause, whenever two runs differ, the first difference is on a right line. For `s_thread_pool` this holds only because its marker was corrected after we had seen the output of the tool (see 6). In programs with several causes the first difference is often wrong, and with three causes a trace comparison is **no better than a plain diff of the output**. All wrong answers come from the same five programs on both platforms: `d_clock_hash`, `d_identity_hash`, `d_rng_hash`, `t_identity_entropy_dir` and `t_threads_clock_hash`. In each of them, the first different value belongs to a decoy that runs before the first cause, such as a timer or an unused random number. Trace comparison cannot tell it from a cause, which is what the interventions are for.

In these small programs, the output diff is rarely far off: on average it is less than two lines away from a right line. In larger programs the distance between a cause and the output can be expected to grow, but we did not measure this.

On the 8 programs that contain only decoys, no pair differed in behaviour (232 pairs on each platform). Values did differ in five of them, which is expected, since values are recorded but do not count.

### 5.3 RQ3: how small is the control set, and what remains?

| Programs | Exact set, Windows | Exact set, Linux |
|---|---|---|
| One cause (28) | 27 | 26 |
| Two causes (10) | 10 | 10 |
| Three causes (6) | 6 | 4 |
| Decoys only (8) | 8 | 8 |

No control was ever reported that is not a seeded cause. All errors are missing controls. On Windows it is `s_identity_set`, described above.

**On Linux, thread scheduling was missed in four programs, because the race hardly ever happened there.** In `s_thread_append`, the runs without controls agreed in all 10 baseline pairs and in all 29 further pairs. A few minutes earlier, during the experiment for RQ2, 14 of 29 pairs of the same program had differed. That experiment records values as well, which slows the program down, and the load of the machine was different. We cannot separate the two effects here (see also 5.5). In `t_threads_clock_hash` and `t_threads_rng_entropy`, the other two causes were found, and the race was too rare to be noticed next to them. In `s_thread_pool`, the runs agreed until the 55th, which is below the rate that 29 pairs can detect reliably. For this program the report was also misleading: it said "unexplained" and that no control changes the result, although the runs with all controls agreed. We changed the tool, which now says that such a divergence is too rare to attribute, and did not repeat the experiment. For the other three programs the report is correct as far as it goes, since it states a limit of 9.8%. Still, a user who reads "no divergence" for a program with a race may draw the wrong conclusion. The result of an attribution is valid for the conditions under which it was run.

**Real systems.** Without controls, the output of nearly every pair of runs differs:

| System | Platform | Untraced, output differs | All controls, output differs | All controls, behaviour differs |
|---|---|---|---|---|
| PySyncObj | Linux | 28 of 29 | 0 of 29 | 0 of 29 |
| PySyncObj | Windows | 27 of 29 | 0 of 29 | 17 of 29 |
| Kademlia | Linux | 29 of 29 | 0 of 29 | 0 of 29 |
| Kademlia | Windows | 29 of 29 | 0 of 29 | 0 of 29 |
| DEAP | Linux | 29 of 29 | 0 of 29 | 0 of 29 |
| DEAP | Windows | 29 of 29 | 0 of 29 | 0 of 29 |
| NetworkX | Linux | 29 of 29 | 0 of 29 | 0 of 29 |
| NetworkX | Windows | 29 of 29 | 0 of 29 | 0 of 29 |
| Dramatiq | Linux | 25 of 29 | 0 of 29 | 0 of 29 |
| Dramatiq | Windows | 29 of 29 | 0 of 29 | 0 of 29 |
| Huey | Linux | 29 of 29 | 0 of 29 | 0 of 29 |
| Huey | Windows | 29 of 29 | 0 of 29 | 0 of 29 |

The rows for NetworkX were measured with a corrected version of the tool. Version 1.0.0 failed on it, see below.

*PySyncObj, output.* On both platforms, two controls are needed: `rng` and `threads`. Of the two lines that draw random numbers, only `syncobj.py:1111` matters. It draws the election timeout of Raft, which decides who becomes leader. The program prints the leader.

*PySyncObj, control flow.* On Linux, four controls are needed (`clock`, `rng`, `hashseed`, `threads`), and nothing remains: 57 runs with all controls took the same path as the first one. One of the five lines that read the clock is needed. On Windows, the control flow is explained only in part. `hashseed` and `threads` are needed, but 17 of 29 pairs still differ with all controls on. The tool names two places. One is the module `monotonic.py`, which reads the clock through `ctypes`. When we replace this module by `time.monotonic`, this place disappears. Fewer pairs then differ, 10 instead of 17 of 29, but the 95% intervals overlap (20 to 53% and 41 to 74%), so the size of the effect is uncertain. The other place stays. It is `node.py:51`, which reads the identifier of a node. After this line the runs part in the loop in `transport.py` that looks up which node a connection belongs to. Reading the code suggests why: on Windows, PySyncObj polls sockets with `select` and iterates over a `set` of socket handles. These numbers come from the kernel, so the order in which connections are handled can change from run to run. We did not test this explanation by experiment.

*Kademlia.* On both platforms, one line explains everything, `network.py:41`, where each node draws its random identifier. That the network and the event loop are real does not matter for this workload.

**Expected and found.** For the four projects that were added later, we had written down which causes we expected:

| Project | Compared by | Expected | Found, Windows | Found, Linux |
|---|---|---|---|---|
| DEAP | output | `rng` | `rng` | `rng` |
| DEAP | behaviour | `rng` | `rng` | `rng` |
| NetworkX | output | `rng`, `hashseed` | `rng`, `hashseed` | `rng`, `hashseed` |
| NetworkX | behaviour | `rng`, `hashseed` | `rng`, `hashseed` | `rng`, `hashseed` |
| Dramatiq | output | `rng`, `entropy`, `threads` | `clock`, `rng`, `threads` | `clock`, `rng`, `threads` |
| Dramatiq | behaviour | `rng`, `threads` | `clock`, `rng`, `hashseed`, `threads` | `clock`, `rng`, `hashseed`, `threads` |
| Huey | output | `entropy`, `threads` | `entropy`, `threads` | `entropy` |
| Huey | behaviour | `clock`, `threads` | `entropy`, `threads` | `entropy` |

The expectation was right in 9 of 16 cases. It is not a ground truth, so we looked at each difference.

*NetworkX: the tool was wrong first.* Version 1.0.0 could not explain it. All 29 pairs still differed with all controls on, and the report said that no random numbers were read. NetworkX draws from `random._inst`, the hidden generator behind the functions of `random`, and the tool only watched those functions. We corrected the tool, which became version 1.1.0, and measured NetworkX again. The other projects were measured before the correction. The first results are kept in `results/`. After the correction, the tool finds that fixed random numbers are not enough: `maximal_independent_set` draws from a list that it makes from a set of nodes, and the order of a set of strings changes with the hash seed. We checked this without the tool. With `seed=1`, the function returned 58 different sets in 58 runs, on both platforms. With `PYTHONHASHSEED=0` as well, all 58 were equal.

*Dramatiq: the expectation was wrong.* The error log shows the name and the arguments of a job and not its random id, so `entropy` does not matter. A retry is due at a time that is computed from the clock (`common.py:77`), which we had overlooked. The control flow also depends on the hash seed, because the names of the queues are kept in a set. The tool is less reliable about single lines here. On Linux it names `common.py:77` for the output. On Windows it names two other clock reads in `stub.py`, which only compute timeouts. We cannot explain why controlling these two was enough in 58 runs.

*Huey: the tool missed a cause on Linux.* The expectation overlooked that a comparison by behaviour includes the output, where the error log shows random task ids. For the threads the expectation was right. In 58 runs without the tool, the tasks finished in 9 different orders on Windows. On Linux there were 3, but 56 of the 58 runs had the same one. This race is too rare for the default settings, as in the four benchmark programs above.

*DEAP.* All seven lines that draw random numbers are needed. The static scan had missed one of them, `init.py:23`, which calls the generator through a function that the user registers.

**Comparison with a simulator.** We ran the same Kademlia program under simloom, 20 times with one seed, on Windows with Python 3.13. With its default settings, all 20 outputs were different and the result was `ok`. With virtual time and seeded randomness switched on, all 20 were equal. For this program, simloom with the right settings is the simpler way to repeatable runs. It does not say which source was responsible. It does not apply to PySyncObj, which uses threads and is not an asyncio program. In turn, whydiverge does not explore other schedules or inject faults.

### 5.4 RQ4: what does it cost?

An attribution of a benchmark program with causes takes a median of 176 program runs (154 to 321 on Windows, 78 to 362 on Linux). The real systems took 192 to 1132 runs. Runs can be made in parallel if the program does not use fixed ports or files.

Slowdown on Windows, median of 7 runs:

| Workload | Untraced | Controls only | Control flow | Control flow and values |
|---|---|---|---|---|
| startup | 82 ms | 1.33x | 1.4x | 1.8x |
| calls | 18 ms | 0.91x | 55.5x | 311.9x |
| lines | 18 ms | 1.02x | 77.5x | 574.9x |
| library | 184 ms | 0.94x | 1.0x | 0.9x |

Slowdown on Linux:

| Workload | Untraced | Controls only | Control flow | Control flow and values |
|---|---|---|---|---|
| startup | 39 ms | 2.18x | 1.8x | 2.4x |
| calls | 13 ms | 1.09x | 83.5x | 406.4x |
| lines | 28 ms | 1.20x | 46.7x | 428.8x |
| library | 571 ms | 2.48x | 2.8x | 3.0x |

`calls` and `lines` are the worst case: tight loops and recursion where all code is in scope. A program that spends its time in such code is slowed down by a factor of about 50 to 80, and by several hundred if values are recorded. Attribution uses the cheaper mode without values and records values only for the final evidence. `library` spends its time in the standard library, which is not traced.

The factor of 2.5 for `library` on Linux exists even without tracing. The `json` module of Python 3.12 calls `id()` for every container when it writes indented text, and the runtime logs each of these calls. We checked this by hand with `check_circular=False`, which avoids the calls: the slowdown was gone. On Windows, with Python 3.14, it does not occur. Each read of a source has a price, which matters for programs that read one very often.

Starting a run takes 27 to 68 ms longer.

### 5.5 Does tracing change what is measured?

Share of 60 pairs whose *output* differs, on Windows:

| Program | Untraced | Controls only | Control flow | Control flow and values |
|---|---|---|---|---|
| `s_clock_direct` | 68% | 92% | 88% | 92% |
| `s_hash_loop` | 93% | 95% | 93% | 97% |
| `s_identity_branch` | 63% | 60% | 68% | 73% |
| `s_rng_module` | 92% | 88% | 97% | 95% |
| `s_thread_append` | 95% | 100% | 88% | 90% |
| `s_thread_lost_update` | 85% | 80% | 88% | 80% |
| `s_thread_pool` | 92% | 87% | 85% | 83% |
| `s_thread_queue` | 93% | 100% | 93% | 82% |

On Linux:

| Program | Untraced | Controls only | Control flow | Control flow and values |
|---|---|---|---|---|
| `s_clock_direct` | 93% | 80% | 90% | 85% |
| `s_hash_loop` | 97% | 93% | 95% | 95% |
| `s_identity_branch` | 65% | 62% | 73% | 78% |
| `s_rng_module` | 93% | 95% | 90% | 92% |
| `s_thread_append` | 18% | 22% | 37% | 55% |
| `s_thread_lost_update` | 88% | 85% | 88% | 87% |
| `s_thread_pool` | 58% | 50% | 57% | 45% |
| `s_thread_queue` | 80% | 83% | 70% | 42% |

Yes, for races, and in both directions. On Linux, recording values raised the rate of `s_thread_append` from 18% to 55% and lowered that of `s_thread_queue` from 80% to 42%. In both cases the 95% intervals do not overlap. With control flow only, which is the mode used in the search, the intervals overlap for all four thread programs. This does not show that there is no effect: `s_thread_append` went from 18% to 37%.

Programs without threads change less. The largest difference is `s_clock_direct` on Windows, 68% untraced and 88 to 92% with the runtime loaded. The program computes the time modulo 7, so its rate should not depend on the timing at all, and on Linux the untraced rate was 93%. We have no explanation. With 24 comparisons with untraced runs on each platform, a few large differences are also expected by chance.

A race can therefore look more or less frequent under the tool than in reality. The rate that a report rules out is therefore a rate *under tracing*. For the real systems we also compare the output of untraced runs.

## 6. Threats to validity

**The benchmark is a development set.** The same author wrote the programs and the tool, and pilot runs on the benchmark were used to find bugs in the tool. One ground-truth marker (`s_thread_pool`) was added after the tool had reported that line. High scores show that the tool does what it was built for. They do not predict the result on other programs. The six real projects are the only code here that was not written for this work, and we wrote the workloads that drive them. The first of them that used random numbers in an unusual way made the tool fail, so other projects can be expected to show more such gaps.

**The baseline for RQ2 is weak.** We compare with a plain diff of the output and not with another trace-based tool, because we found none for Python that we could run.

**The programs are small.** Each has at most three causes and a few lines between cause and effect. In a large program, the search needs more steps and each run takes longer.

**Tracing changes timing.** It can change how often a race shows up. Section 5.5 measures this for eight programs. For rates that tracing lowers, the tool may miss a cause.

**Rare causes.** The default settings can miss a cause that makes fewer than about one pair in ten differ. The report states this limit.

**Independence of runs.** The statistics assume independent runs. Load, temperature and file system caches make neighbouring runs similar. We do not correct for this.

**The control of threads is an intervention on the program.** Serialised threads take one particular schedule, which may be rare in reality. The conclusion "the runs agree if threads are serialised" is valid, "this schedule is what normally happens" is not.

**Uncovered sources.** Clock reads in C code, kernel-chosen handles and ports, and the network are not controlled. The tool lists the ones it can recognise.

**One machine.** All results come from one computer. Rates of races depend strongly on the hardware and its load. Other programs were running on the machine during parts of the experiments.

## 7. Conclusion

Fixing sources and running again answers a question that neither a static scan nor a trace comparison can answer, which is whether a source matters. The price is many program runs, and an answer that is statistical. The method is limited by what can be controlled from within Python. On a real system, the most useful output may well be the residual, because it names what is still uncontrolled.

## Use of AI

The software, the experiments and this paper were made with the help of an AI coding assistant (Claude Code). The author is responsible for the content.

## References

1. Reproducible Builds project. *reprotest* 0.7.33, option `--auto-build`. <https://salsa.debian.org/reproducible-builds/reprotest>
2. Fariha, Nath, Meliou. *Causality-Guided Adaptive Interventional Debugging.* SIGMOD 2020. <https://arxiv.org/abs/2003.09539>
3. Choi, Zeller. *Isolating Failure-Inducing Thread Schedules.* ISSTA 2002. <https://doi.org/10.1145/566172.566211>
4. Ziftci, Cavalcanti. *De-Flake Your Tests: Automatically Locating Root Causes of Flaky Tests in Code at Google.* ICSME 2020. <https://doi.org/10.1109/ICSME46990.2020.00083>
5. Lam, Godefroid, Nath, Santhiar, Thummalapenta. *Root Causing Flaky Tests in a Large-Scale Industrial Setting.* ISSTA 2019. <https://doi.org/10.1145/3293882.3330570>
6. Gruber, Fraser. *Debugging Flaky Tests using Spectrum-based Fault Localization.* 2023. <https://arxiv.org/abs/2305.04735>
7. *NonDex.* <https://github.com/TestingResearchIllinois/NonDex>
8. *simloom* 0.5.0. <https://github.com/mandipadk/simloom>
9. *simloop* 0.2.2. <https://github.com/dhruvl/simloop>
10. Zeller, Hildebrandt. *Simplifying and Isolating Failure-Inducing Input.* IEEE Transactions on Software Engineering, 2002. <https://doi.org/10.1109/32.988498>
11. *PySyncObj.* <https://github.com/bakwc/PySyncObj>
12. *Kademlia.* <https://github.com/bmuller/kademlia>
13. Lourenço, Freire, Shasha. *BugDoc: Algorithms to Debug Computational Processes.* SIGMOD 2020. <https://doi.org/10.1145/3318464.3389763>
14. *DEAP.* <https://github.com/DEAP/deap>
15. *NetworkX.* <https://github.com/networkx/networkx>
16. *Dramatiq.* <https://github.com/Bogdanp/dramatiq>
17. *Huey.* <https://github.com/coleifer/huey>

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
