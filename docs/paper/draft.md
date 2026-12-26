# Which source of non-determinism made these two runs differ?

**Tanish Poddar** · Preprint. Every number comes from the files in `results/`, and `python -m benchmark.reproduce --systems` measures them again.

---

**Abstract.** Two runs of the same program can differ because of the clock, random numbers, hash seeds, thread scheduling and other sources. A static scan lists candidates, and a trace shows where runs part, but neither shows which source is responsible. We present whydiverge, a tool that tests this for Python programs by experiment. It holds sources fixed, runs the program again, and uses delta debugging to find a minimal set of controls that makes the runs agree. Each result states the divergence rate that it rules out. The parts of the method are known, and we contribute their combination and its evaluation. On 52 small programs with known causes, the tool finds exactly the right set for 51 on Windows and all 52 on Linux, and raises the precision of a static scan from 70% to 99%. Earlier versions did worse, and the tool was corrected on the same programs. On six real projects, no output differed in 29 pairs of runs with all controls on. In PySyncObj on Windows, the control flow still differs. In NetworkX, a fixed seed is not enough, because one algorithm also depends on string hashing. Rare causes are the main limit: in simulated searches, a cause that shows in 5% of the runs is almost always found, one that shows in 1% usually is not. An answer takes hundreds of program runs, and tight loops run 16 to 39 times slower.

---

## 1. Introduction

Two runs of the same Python program with the same input can differ. The sources are well known: the clock, random generators, operating system entropy, string hashing, directory order, thread scheduling, and object addresses. This breaks regression tests, replays, caches and the comparison of experiments.

Take a program that calls `maximal_independent_set(graph, seed=1)` from NetworkX. The seed is fixed, and still the result changes from run to run. The random numbers are the same each time, but they pick from a list that was made from a set of strings, and the order of that set depends on a hash seed that Python draws at every start. Neither the call nor the documentation of the seed points there. We return to this case in Section 5.3.

A developer who faces such a program has two questions: *where* do the runs begin to differ, and *which* source is responsible? A static scan answers neither. It lists every read of the clock, although most of them feed log lines or timers that change nothing. A log diff shows the first different line of output, which can be far away from the source.

The second question is causal. That a source was read before the runs parted does not make it the reason. We therefore answer it by experiment: hold one or more sources fixed, run the program again, and see whether the runs still differ.

We ask:

- **RQ1:** Which fraction of statically reported sources actually causes a divergence in a given workload?
- **RQ2:** How often does the first difference in a trace point at the right line, compared with a plain diff of the output?
- **RQ3:** How small is the set of controls that is needed, and what divergence remains?
- **RQ4:** What does this cost in slowdown and in program runs?

**Contributions.** The parts of the method are known from earlier work, see Section 2. We contribute their combination for ordinary Python programs and its evaluation:

- A search over seven controls and their call sites that treats runs as samples: every answer comes with the divergence rate that it rules out, the number of runs follows how rare a difference is, and causes that nothing controls are reported as a residual (Section 3).
- A measurement of what this adds to a static scan and to trace comparison, on 52 programs with known causes and on six real projects, with expectations written down in advance for four of them (Sections 5.1 to 5.3).
- A measurement of where it fails: rare races, which we also simulate, wrong answers of earlier versions, and the effect of tracing on how often races occur (Sections 5.3 and 5.5).
- The tool, the programs, the workloads and all results, including discarded ones (see Code and data).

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

Events are kept per *logical stream*, that is per thread or asyncio task. A stream is named after its parent, the line that created it and a counter. Child processes that run Python are traced as well and named in the same way. The order of events between two streams or two processes is not compared, so a different but harmless interleaving is not a divergence.

### 3.2 When do two runs match?

Two runs match if they have the same exit status, the same output, and the same control flow in every stream. Memory addresses in the default text form of objects are normalised. Values are recorded and shown but do not count: a timer that nobody uses is different in every run, and nearly every program would diverge otherwise. A weaker criterion that ignores control flow is available and is used on the real systems as well.

### 3.3 Controls

**Table 1.** The seven controls and what each one does while it is on.

| Control | Effect |
|---|---|
| `clock` | Reads of `time` and `datetime`, and of system clocks through `ctypes`, advance by fixed steps, and by the full length of each sleep. Sleeps stay real |
| `rng` | Unseeded generators of `random` and NumPy get a fixed seed |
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
4. **Call sites.** Repeat the search over the call sites of each needed control, where a control can be limited to call sites.
5. **Confirmation.** Check the final set and call sites with 60 pairs of fresh runs. If a difference shows up only after $k$ runs, it is too rare for the search so far. The search is then repeated with about $3k$ runs per test, at most 120. If it occurs once in $k$ runs on average, $3k$ runs miss it with a probability of about $e^{-3}$, or 5%. A rare difference that is also there with every control on joins the residual. For a rare cause, the final check uses up to 180 pairs. A set can also hold only by luck. A cause that does not show within three comparisons is therefore tested on its own as well, with every other control on. If the runs then agree, the set is checked with 180 more pairs, and the control is dropped if they fail.
6. **Evidence.** For each cause, make two detailed runs in which only that cause is free, and report the first difference.

### 3.5 How much is a match worth?

If two runs differ with probability $p$, then $n$ independent pairs all agree with probability $(1-p)^n$. With $n = 60$, a rate of 4.9% or more is ruled out at 95% confidence. We use the same number of runs, 120, but compare 119 of them with the first one instead of forming 60 separate pairs. If the possible behaviours have probabilities $q_1, q_2, \dots$, then a pair matches with probability $1 - p = \sum_i q_i^2$. All 120 runs are equal with probability $\sum_i q_i^{120}$, and 60 separate pairs all match with probability $\left(\sum_i q_i^2\right)^{60}$. The first is never larger than the second, since $\sum_i x_i^{60} \le \left(\sum_i x_i\right)^{60}$ for non-negative $x_i = q_i^2$. The statement therefore holds for our scheme as well. It holds for agreement only. If some runs differ, their number depends on which behaviour the first run happened to show, so we give rates of divergence from separate pairs.

The tool never says that a program is deterministic. It says how many runs agreed and which rate this rules out.

## 4. Evaluation setup

**Seeded benchmark.** 52 small programs: 28 with one cause, 10 with two, 6 with three, and 8 that contain only harmless sources. The causes and the harmless decoys are marked in the source, 94 lines in total. The definitions, metrics and settings were committed to the repository before the first code of the tool, see [BENCHMARK_SPEC.md](../BENCHMARK_SPEC.md), which also lists every later change.

**Baseline for RQ2.** The line that printed the first different line of output. This is what a developer gets from comparing two logs, plus the knowledge of which `print` wrote the line. It is measured on 29 pairs of its own, without tracing, so the two methods do not see the same runs.

**Real systems.** PySyncObj [11], a Raft library: a cluster of three nodes in one process, connected over loopback, with threads that tick on their own. The workload elects a leader and replicates six operations. Kademlia [12], a distributed hash table on asyncio: six nodes over loopback UDP that store and read four keys. Both are used at a fixed commit and are not modified. raftos was planned as the asyncio system, but it uses an argument of `asyncio.Queue` that Python 3.10 removed, so it does not start.

After version 1.0.0 of the tool we added four projects: DEAP [14], where a genetic algorithm solves OneMax, NetworkX [15], with two randomised algorithms on a graph with string nodes, Dramatiq [16], a task queue with four worker threads and retries after a random delay, and Huey [17], a task queue with three worker threads. The rules for choosing them, the workloads and the causes we expected from reading the code were committed before the tool was run on any of them, see [BENCHMARK_SPEC.md](../BENCHMARK_SPEC.md). A project was to stay in the results whatever the outcome.

**New sources.** Version 1.2 of the tool, which is used for all results here unless stated otherwise, added controls for NumPy and for clocks read through `ctypes`, traces of child processes, and a number of runs that follows the measured rate. Eight more programs test these additions, one or two for each. They were written together with the code, so they are kept apart from the 52 programs. We ran them with version 1.1.0 as well. The answers we expected from both versions were committed before the measurement.

**Simulated searches.** To see how often the search errs when a cause is rare, we replaced the program by random draws with known probabilities and ran the unchanged search 1000 times per setting.

**Repeated measurements.** All experiments were run with versions 1.0.0 or 1.1.0 first, and again with 1.2.0. During the second round, the first run on Linux named a wrong cause for one program. We corrected the search and ran every attribution again on both platforms, see Section 5.3. The earlier results are kept in `results/before-1.2/` and `results/development-1.2/`.

**Machine and settings.** One laptop, with Windows 11 and Python 3.14, and with Ubuntu under WSL 2 and Python 3.12. Versions and hardware are stored with every result. The tool ran with its default settings, which were fixed before the measurements: 10 pairs for the baseline, 8 pairs in the search, 29 pairs with all controls, and 60 pairs for the final check. Intervals are 95% Wilson intervals for shares. The attributions with version 1.2.0 took about 38,000 program runs, and all of its measurements about three hours, with both platforms partly at the same time.

## 5. Results

The full tables, with intervals and all exceptions, are in [RESULTS.md](../RESULTS.md).

### 5.1 RQ1: which static findings are causes?

On the benchmark, the scan reports all 94 seeded lines. 68 of them are causes. Table 2 pools all 52 programs.

**Table 2.** Precision and recall for lines that cause a divergence, on the 52 programs.

| Reporter | Precision, Windows | Recall, Windows | Precision, Linux | Recall, Linux |
|---|---|---|---|---|
| Scan, all findings | 70.1% | 100% | 70.1% | 100% |
| Scan, high confidence only | 76.1% | 98.5% | 76.1% | 98.5% |
| Scan + attribution | 98.5% | 97.1% | 98.5% | 98.5% |

The counts are small. With 95% intervals, precision after attribution is 92 to 100% on both platforms (66 of 67 lines on Windows, 67 of 68 on Linux), and recall is 90 to 99% (66 of 68) and 92 to 100% (67 of 68). These intervals treat lines as independent, which lines of one program are not.

Three lines are judged wrongly. In `s_clock_deadline`, on both platforms, two lines read the clock to compute and to check a deadline, and controlling either one is enough, so only one is reported. In `s_thread_pool`, also on both platforms, a harmless line that belongs to the thread category is reported, because thread scheduling can only be controlled for the whole process. `s_identity_set` depends on object addresses, which cannot be fixed on Windows. This was marked in the benchmark in advance.

The precision of the scan depends on how many decoys we put into the benchmark, so 70% says little by itself. Real systems are more telling. In Kademlia on Linux, the scan reports 26 lines. 14 of them did not run, 11 ran and were not needed, and one is the cause. In PySyncObj on Linux, compared by behaviour, 144 lines are reported. 115 did not run, 22 were not needed, 3 cannot be controlled, and 4 are causes. Compared by output, 2 are. In the four projects that were added later, 86 to 98% of the reported lines did not run at all, because a workload uses a small part of a library.

### 5.2 RQ2: does the first difference point at the right line?

**Table 3.** Pairs of runs whose first difference is on a right line, among the pairs that differ.

| Programs | whydiverge, Windows | Output diff, Windows | whydiverge, Linux | Output diff, Linux |
|---|---|---|---|---|
| One cause (28) | 782 of 783 (99.9%) | 113 of 619 (18.3%) | 752 of 752 (100%) | 83 of 577 (14.4%) |
| Two causes (10) | 203 of 290 (70.0%) | 173 of 282 (61.3%) | 204 of 290 (70.3%) | 174 of 283 (61.5%) |
| Three causes (6) | 116 of 174 (66.7%) | 116 of 173 (67.1%) | 116 of 174 (66.7%) | 117 of 174 (67.2%) |

With a single cause, the first difference was on a right line in all but one of the pairs that differ. The exception is one pair of `s_thread_pool` on Windows, two lines away. For this program the result also depends on a marker that was corrected after we had seen the output of the tool (see Section 6). In programs with several causes the first difference is often wrong, and with three causes a trace comparison is **no better than a plain diff of the output**. All other wrong answers come from the same five programs on both platforms: `d_clock_hash`, `d_identity_hash`, `d_rng_hash`, `t_identity_entropy_dir` and `t_threads_clock_hash`. In each of them, the first different value belongs to a decoy that runs before the first cause, such as a timer or an unused random number. Trace comparison cannot tell it from a cause, which is what the interventions are for.

In these small programs, the output diff is rarely far off: on average it is less than two lines away from a right line. In larger programs the distance between a cause and the output can be expected to grow, but we did not measure this.

On the 8 programs that contain only decoys, no pair differed in behaviour (232 pairs on each platform). Values did differ in five of them, which is expected, since values are recorded but do not count.

### 5.3 RQ3: how small is the control set, and what remains?

**Table 4.** Programs whose reported control set is exactly the seeded one.

| Programs | Exact set, Windows | Exact set, Linux |
|---|---|---|
| One cause (28) | 27 | 28 |
| Two causes (10) | 10 | 10 |
| Three causes (6) | 6 | 6 |
| Decoys only (8) | 8 | 8 |

The only miss is `s_identity_set` on Windows, described above. No control was reported that is not a seeded cause.

**These numbers are from the last of three measurements, and the earlier ones were worse.** Version 1.0.0 missed thread scheduling in four programs on Linux, because the race hardly ever happened there. In `s_thread_append`, for example, none of the first 39 pairs differed, while 14 of 29 pairs had differed a few minutes earlier in the experiment for RQ2. Version 1.2 uses more runs when a difference is rare. Its first run on Linux found all four races, but for `t_threads_clock_hash` it named a **wrong cause**, `identity` instead of `threads`, and called the result explained. The race showed in about one of 60 runs, and the search had tested a set without `threads` that passed 120 runs by luck. We added the check in step 5 of Section 3.4 and repeated all attributions. Two things follow. The search was adjusted on this benchmark, so the table says little about other programs. And races on this machine happened more often during the last measurement than during the first, so not all of the gain comes from the tool.

**Rare causes.** Table 5 shows how often the search errs in simulation, where the truth is known and a search can be repeated 1000 times. Two causes show in most runs, a third one with the given probability.

**Table 5.** Answers of 1000 simulated searches per row, in percent.

| Rare cause shows in | Exact | Incomplete, says so | Incomplete | No answer | Wrong cause | Mean runs |
|---|---|---|---|---|---|---|
| 50% | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% | 245 |
| 10% | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% | 417 |
| 5% | 99.6% | 0.4% | 0.0% | 0.0% | 0.0% | 757 |
| 3% | 93.5% | 4.3% | 2.1% | 0.0% | 0.1% | 1075 |
| 2% | 67.6% | 21.8% | 10.3% | 0.0% | 0.3% | 1243 |
| 1% | 17.5% | 37.0% | 44.8% | 0.0% | 0.7% | 1066 |
| 0.5% | 1.7% | 16.2% | 80.6% | 0.0% | 1.5% | 634 |

A cause that shows in 5% of the runs or more is found in at least 99% of the searches. Below 3% this drops quickly. At 1%, 45% of the searches return an incomplete set without a warning beyond the rate that the runs rule out, and 0.7% name a wrong cause. The simulation assumes that every run is independent and that a control does not change how often another cause shows. Real programs violate both, see Huey below.

**New sources.** Table 6 shows the eight programs for the additions of version 1.2.

**Table 6.** Answers of two versions of the tool on the programs for the new sources.

| Program | Right answer | Windows, 1.1.0 | Windows, 1.2.0 | Linux, 1.1.0 | Linux, 1.2.0 |
|---|---|---|---|---|---|
| `s_numpy_global` | rng | wrong | right | wrong | right |
| `d_numpy_generator` | clock, rng | wrong | right | wrong | right |
| `s_ctypes_clock` | clock | wrong | right | wrong | right |
| `s_child_random` | rng | wrong | right | wrong | right |
| `s_child_pool` | entropy | right | right | wrong | right |
| `s_child_order` | no control | right | right | right | right |
| `s_rare_branch` | rng | right | right | right | right |
| `d_rare_branch` | entropy, rng | right | right | right | right |

Version 1.2.0 is right on all eight, and the old version on four of them on Windows and three on Linux. This shows that the additions work, not how often they are needed. We had expected the old version to miss `rng` in `d_rare_branch`, but it found both causes on both platforms. We had also expected it to be right on `s_child_pool`, which it was on Windows only. For `s_child_order`, "right" means that no control is blamed: which of two child processes prints first is not controlled. On Linux, the tool reports this place as unexplained. On Windows, the order never changed in the 140 runs of the last measurement, so it reports no divergence.

**Real systems.** Without controls, the output of nearly every pair of runs differs. With all controls, no output differed.

**Table 7.** Pairs of runs that differ, without the tool and with all controls on.

| System | Platform | Untraced, output differs | All controls, output differs | All controls, behaviour differs |
|---|---|---|---|---|
| PySyncObj | Linux | 27 of 29 | 0 of 29 | 0 of 29 |
| PySyncObj | Windows | 26 of 29 | 0 of 29 | 14 of 29 |
| Kademlia | Linux | 29 of 29 | 0 of 29 | 0 of 29 |
| Kademlia | Windows | 29 of 29 | 0 of 29 | 0 of 29 |
| DEAP | Linux | 29 of 29 | 0 of 29 | 0 of 29 |
| DEAP | Windows | 29 of 29 | 0 of 29 | 0 of 29 |
| NetworkX | Linux | 29 of 29 | 0 of 29 | 0 of 29 |
| NetworkX | Windows | 29 of 29 | 0 of 29 | 0 of 29 |
| Dramatiq | Linux | 28 of 29 | 0 of 29 | 0 of 29 |
| Dramatiq | Windows | 27 of 29 | 0 of 29 | 0 of 29 |
| Huey | Linux | 29 of 29 | 0 of 29 | 0 of 29 |
| Huey | Windows | 29 of 29 | 0 of 29 | 0 of 29 |

*PySyncObj, output.* On both platforms, two controls are needed: `rng` and `threads`. Of the two lines that draw random numbers, only `syncobj.py:1111` matters. It draws the election timeout of Raft, which decides who becomes leader. The program prints the leader.

*PySyncObj, control flow.* On both platforms, the same four controls are needed: `clock`, `rng`, `hashseed` and `threads`. On Linux, nothing remains: 57 runs with all controls took the same path as the first one. On Windows, 14 of 29 pairs still differ with all controls on. Version 1.0.0 had named two places. One was the module `monotonic.py`, which reads the clock through `ctypes`. Version 1.2 controls this read, names its line as a cause, and the place is no longer part of the residual. The number of pairs that differ hardly changed, from 17 to 14 of 29, with 95% intervals of 41 to 74% and 31 to 66%. The other place stays. It is `node.py:51`, which reads the identifier of a node. After this line the runs part in the loop in `transport.py` that looks up which node a connection belongs to. Reading the code suggests why: on Windows, PySyncObj polls sockets with `select` and iterates over a `set` of socket handles. These numbers come from the kernel, so the order in which connections are handled can change from run to run. We did not test this explanation by experiment.

*Kademlia.* On both platforms, one line explains everything, `network.py:41`, where each node draws its random identifier. That the network and the event loop are real does not matter for this workload.

**Expected and found.** For the four projects that were added later, we had written down which causes we expected before the tool was run on any of them.

**Table 8.** Expected causes, and those that version 1.2.0 found.

| Project | Compared by | Expected | Found, Windows | Found, Linux |
|---|---|---|---|---|
| DEAP | output | `rng` | `rng` | `rng` |
| DEAP | behaviour | `rng` | `rng` | `rng` |
| NetworkX | output | `rng`, `hashseed` | `rng`, `hashseed` | `rng`, `hashseed` |
| NetworkX | behaviour | `rng`, `hashseed` | `rng`, `hashseed` | `rng`, `hashseed` |
| Dramatiq | output | `rng`, `entropy`, `threads` | `clock`, `rng`, `threads` | `clock`, `rng`, `threads` |
| Dramatiq | behaviour | `rng`, `threads` | `clock`, `rng`, `hashseed`, `threads` | `clock`, `rng`, `hashseed`, `threads` |
| Huey | output | `entropy`, `threads` | `entropy`, `threads` | `entropy` |
| Huey | behaviour | `clock`, `threads` | `entropy`, `threads` | `entropy`, `threads` |

The expectation was right in 9 of 16 cases. It is not a ground truth, so we looked at each difference.

*NetworkX: the tool was wrong first.* Version 1.0.0 could not explain it. All 29 pairs still differed with all controls on, and the report said that no random numbers were read. NetworkX draws from `random._inst`, the hidden generator behind the functions of `random`, and the tool only watched those functions. We corrected the tool, which became version 1.1.0. The first results are kept in `results/`. After the correction, the tool finds that fixed random numbers are not enough: `maximal_independent_set` draws from a list that it makes from a set of nodes, and the order of a set of strings changes with the hash seed. We checked this without the tool. With `seed=1`, the function returned 58 different sets in 58 runs, on both platforms. With `PYTHONHASHSEED=0` as well, all 58 were equal.

*Dramatiq: the expectation was wrong.* The error log shows the name and the arguments of a job and not its random id, so `entropy` does not matter. A retry is due at a time that is computed from the clock (`common.py:77`), which we had overlooked. The tool names this line on both platforms. Version 1.0.0 had named two other lines on Windows, which only compute timeouts. The control flow also depends on the hash seed, because the names of the queues are kept in a set.

*Huey: a rare race.* The expectation overlooked that a comparison by behaviour includes the output, where the error log shows random task ids. For the threads the expectation was right. In 58 runs without the tool, the tasks finished in 11 different orders on Windows. On Linux there were 2, and 55 of the 58 runs had the same one. Version 1.0.0 missed this race on Linux. Version 1.2.0 finds it when it compares the behaviour, after 1923 runs, and still misses it when it compares only the output. That report is correct in what it states, since 120 runs agreed, but it does not mention `threads`. The race also showed a second flaw of the search. At first, 1.2.0 found the right set and then dropped `threads` again, because the runs also agreed when everything else was controlled. Together, the other controls seem to change the timing enough to hide the race. We corrected the check in step 5 so that it tests the set again before it drops a control. Replaying all saved searches showed that no other result depends on this change.

*DEAP.* All seven lines that draw random numbers are needed. The static scan had missed one of them, `init.py:23`, which calls the generator through a function that the user registers.

**Comparison with a simulator.** We ran the same Kademlia program under simloom, 20 times with one seed, on Windows with Python 3.13. With its default settings, all 20 outputs were different and the result was `ok`. With virtual time and seeded randomness switched on, all 20 were equal. For this program, simloom with the right settings is the simpler way to repeatable runs. It does not say which source was responsible. It does not apply to PySyncObj, which uses threads and is not an asyncio program. In turn, whydiverge does not explore other schedules or inject faults.

### 5.4 RQ4: what does it cost?

An attribution of a benchmark program with causes takes a median of 238 program runs on Windows (216 to 395) and 239 on Linux (222 to 566). About half of them are the final check. The real systems took 254 to 1923 runs. Runs can be made in parallel if the program does not use fixed ports or files.

**Table 9.** Slowdown on Windows, as a multiple of the untraced time, median of 7 runs.

| Workload | Untraced | Controls only | Control flow | Control flow and values |
|---|---|---|---|---|
| startup | 58 ms | 1.55x | 1.6x | 2.0x |
| calls | 10 ms | 1.22x | 39.2x | 373.8x |
| lines | 14 ms | 1.00x | 17.4x | 477.3x |
| library | 130 ms | 1.01x | 1.1x | 1.2x |

**Table 10.** Slowdown on Linux.

| Workload | Untraced | Controls only | Control flow | Control flow and values |
|---|---|---|---|---|
| startup | 24 ms | 2.36x | 2.9x | 3.0x |
| calls | 9 ms | 0.96x | 35.0x | 349.3x |
| lines | 15 ms | 1.00x | 16.1x | 477.2x |
| library | 318 ms | 2.41x | 2.8x | 2.8x |

`calls` and `lines` are the worst case: tight loops and recursion where all code is in scope. A program that spends its time in such code is slowed down by a factor of 16 to 39, and by 350 to 480 if values are recorded. Attribution uses the cheaper mode without values and records values only for the final evidence. `library` spends its time in the standard library, which is not traced.

Version 1.2 was meant to be faster, so we measured version 1.1.0 right after it, on the same machine.

**Table 11.** Slowdown when only the control flow is recorded, with two versions of the tool.

| Workload | Windows, 1.1.0 | Windows, 1.2.0 | Linux, 1.1.0 | Linux, 1.2.0 |
|---|---|---|---|---|
| startup | 1.6x | 1.6x | 2.2x | 2.9x |
| calls | 56.5x | 39.2x | 68.0x | 35.0x |
| lines | 55.1x | 17.4x | 54.9x | 16.1x |
| library | 1.1x | 1.1x | 3.0x | 2.8x |

Loops are about three times faster to trace than before, and calls 1.4 to 1.9 times. Recording values did not get faster, and for `calls` it became slower (259.4x to 373.8x on Windows). Starting a program on Linux also takes longer than with the old version.

The factor of 2.4 for `library` on Linux exists even without tracing. The `json` module of Python 3.12 calls `id()` for every container when it writes indented text, and the runtime logs each of these calls. We checked this by hand with `check_circular=False`, which avoids the calls: the slowdown was gone. On Windows, with Python 3.14, it does not occur. Each read of a source has a price, which matters for programs that read one very often.

### 5.5 Does tracing change what is measured?

**Table 12.** Share of 60 pairs whose *output* differs, on Windows.

| Program | Untraced | Controls only | Control flow | Control flow and values |
|---|---|---|---|---|
| `s_clock_direct` | 83% | 92% | 83% | 85% |
| `s_hash_loop` | 95% | 95% | 98% | 95% |
| `s_identity_branch` | 57% | 65% | 75% | 65% |
| `s_rng_module` | 88% | 88% | 87% | 87% |
| `s_thread_append` | 97% | 97% | 95% | 80% |
| `s_thread_lost_update` | 28% | 17% | 48% | 52% |
| `s_thread_pool` | 80% | 85% | 83% | 73% |
| `s_thread_queue` | 82% | 90% | 82% | 80% |

On Linux:

**Table 13.** The same on Linux.

| Program | Untraced | Controls only | Control flow | Control flow and values |
|---|---|---|---|---|
| `s_clock_direct` | 87% | 80% | 85% | 88% |
| `s_hash_loop` | 93% | 90% | 93% | 93% |
| `s_identity_branch` | 72% | 67% | 78% | 70% |
| `s_rng_module` | 98% | 93% | 92% | 85% |
| `s_thread_append` | 40% | 28% | 42% | 27% |
| `s_thread_lost_update` | 48% | 40% | 68% | 63% |
| `s_thread_pool` | 7% | 17% | 15% | 17% |
| `s_thread_queue` | 45% | 45% | 7% | 5% |

Yes, for races. The clearest case is `s_thread_queue` on Linux. Its output differed in 45% of the untraced pairs, and in 7% with control flow recorded, which is the mode of the search. The 95% intervals are 33 to 58% and 3 to 16%. The search therefore needed 566 runs for this program, the most of all 52. On Windows, recording values lowered the rate of `s_thread_append` from 97% to 80%, again with intervals that do not overlap. In the other direction, the rate of `s_thread_lost_update` rose on both platforms when the control flow was recorded, but there the intervals overlap. With 24 comparisons with untraced runs on each platform, a few large differences are also expected by chance.

The rates also differ between days. In the measurement with version 1.0.0, the untraced rate of `s_thread_pool` on Linux was 58%, now it is 7%. For `s_thread_lost_update` on Windows it was 85%, now it is 28%. The programs and the machine are the same, so the load of the machine or its power settings may play a role. We did not look into this.

A race can therefore look more or less frequent under the tool than in reality. The rate that a report rules out is a rate *under tracing, at that time*. For the real systems we also compare the output of untraced runs.

## 6. Threats to validity

**The benchmark is a development set.** The same author wrote the programs and the tool, and pilot runs on the benchmark were used to find bugs in the tool. One ground-truth marker (`s_thread_pool`) was added after the tool had reported that line. High scores show that the tool does what it was built for. They do not predict the result on other programs. The six real projects are the only code here that was not written for this work, and we wrote the workloads that drive them. The first of them that used random numbers in an unusual way made the tool fail, so other projects can be expected to show more such gaps.

**The baseline for RQ2 is weak.** We compare with a plain diff of the output and not with another trace-based tool, because we found none for Python that we could run.

**The programs are small.** Each has at most three causes and a few lines between cause and effect. In a large program, the search needs more steps and each run takes longer.

**Tracing changes timing.** It can change how often a race shows up. Section 5.5 measures this for eight programs, and in one of them the race became six times rarer. For rates that tracing lowers, the tool may miss a cause.

**Rare causes.** The default settings can miss a cause that makes fewer than about one run in twenty differ, and in rare cases they name a wrong one (Table 5). The report states the rate that was ruled out.

**The tool was changed during the evaluation.** Wrong answers for one benchmark program and for two real projects led to changes of the search or of the controls, after which the affected measurements were repeated. We list each of these changes, but the final numbers are those of a tool that was tuned on the same programs.

**Independence of runs.** The statistics assume independent runs. Load, temperature and file system caches make neighbouring runs similar. We do not correct for this.

**The control of threads is an intervention on the program.** Serialised threads take one particular schedule, which may be rare in reality. The conclusion "the runs agree if threads are serialised" is valid, "this schedule is what normally happens" is not.

**Uncovered sources.** Clock reads inside C extensions, kernel-chosen handles and ports, the order of processes, and the network are not controlled. The tool lists the ones it can recognise.

**One machine.** All results come from one computer. Rates of races depend strongly on the hardware and its load. Other programs were running on the machine during parts of the experiments, and most measurements on Windows and Linux ran at the same time. In one case this spoiled a result: both platforms used the same network ports for PySyncObj. We noticed because runs without any control began to hang, discarded both measurements and repeated them one after the other.

## 7. Conclusion

Fixing sources and running again answers a question that neither a static scan nor a trace comparison can answer, which is whether a source matters. For our four questions:

- **RQ1:** In the real projects, most of the reported lines did not even run. On the benchmark, 29 of 97 were harmless, and testing them by experiment removed all but one of these.
- **RQ2:** With one cause, the first difference in a trace is a reliable pointer. With three, it is no better than a diff of the output.
- **RQ3:** One to four controls were enough for every benchmark program and project, apart from object addresses on Windows and the order of connections in PySyncObj on Windows.
- **RQ4:** The price is hundreds of program runs and a slowdown that matters for tight loops.

The answers are statistical. A cause that shows in fewer than about one run in twenty can be missed, and two versions of our own search gave a wrong answer when a race was rare. On a real system, the most useful output may well be the residual, because it names what is still uncontrolled.

## Broader impact

The tool runs a program many times and changes what it sees of the clock, of random numbers and of entropy. Two misuses are possible. A program that sends mail, moves money or deletes data would do so in every run, and the documentation warns about this. With the `entropy` control on, keys and tokens are predictable, so a controlled run must never create real secrets. Recordings can contain values from the program, they stay on the machine, and they should be checked before they are shared.

## Use of AI

An AI coding assistant (Claude Code) wrote most of the software, ran the experiments and drafted this paper under the direction of the author. The author is responsible for the content.

## Code and data

Code, benchmark programs, workloads and all results: <https://github.com/tanisheesh/whydiverge>, archived at <https://doi.org/10.5281/zenodo.25622638>. The code is under GPL-3.0, this text under CC BY 4.0. The six projects are fetched at fixed commits under their own open-source licences and are not redistributed.

`python -m benchmark.reproduce --systems` repeats every measurement. `python -m benchmark.reproduce --summary-only` builds the tables from the files in `results/`. A test in the repository compares the tables of this paper with them. Because the subject is random behaviour, a new measurement gives similar and not identical numbers.

## References

1. Reproducible Builds project. *reprotest*, version 0.7.33, option `--auto-build`. Software. <https://salsa.debian.org/reproducible-builds/reprotest>
2. A. Fariha, S. Nath, A. Meliou. *Causality-Guided Adaptive Interventional Debugging.* SIGMOD, 2020. <https://arxiv.org/abs/2003.09539>
3. J.-D. Choi, A. Zeller. *Isolating Failure-Inducing Thread Schedules.* ISSTA, 2002. <https://doi.org/10.1145/566172.566211>
4. C. Ziftci, D. Cavalcanti. *De-Flake Your Tests: Automatically Locating Root Causes of Flaky Tests in Code At Google.* ICSME, 2020. <https://doi.org/10.1109/ICSME46990.2020.00083>
5. W. Lam, P. Godefroid, S. Nath, A. Santhiar, S. Thummalapenta. *Root Causing Flaky Tests in a Large-Scale Industrial Setting.* ISSTA, 2019. <https://doi.org/10.1145/3293882.3330570>
6. M. Gruber, G. Fraser. *Debugging Flaky Tests using Spectrum-based Fault Localization.* arXiv, 2023. <https://arxiv.org/abs/2305.04735>
7. A. Gyori, B. Lambeth, A. Shi, O. Legunsen, D. Marinov. *NonDex: A Tool for Detecting and Debugging Wrong Assumptions on Java API Specifications.* FSE, 2016. <https://doi.org/10.1145/2950290.2983932>. We read the README of the tool and not the paper.
8. M. Adhikari. *simloom*, version 0.5.0. Software, 2026. <https://github.com/mandipadk/simloom>
9. D. K. Singh. *simloop*, version 0.2.2. Software, 2026. <https://github.com/dhruvl/simloop>
10. A. Zeller, R. Hildebrandt. *Simplifying and Isolating Failure-Inducing Input.* IEEE Transactions on Software Engineering 28, 2002. <https://doi.org/10.1109/32.988498>
11. F. Ozinov and contributors. *PySyncObj*, version 0.3.17. Software, 2026. <https://github.com/bakwc/PySyncObj>
12. B. Muller and contributors. *Kademlia*, version 2.2.3. Software, 2025. <https://github.com/bmuller/kademlia>
13. R. Lourenço, J. Freire, D. Shasha. *BugDoc: Algorithms to Debug Computational Processes.* SIGMOD, 2020. <https://doi.org/10.1145/3318464.3389763>
14. F.-A. Fortin, F.-M. De Rainville, M.-A. Gardner, M. Parizeau, C. Gagné. *DEAP: Evolutionary Algorithms Made Easy.* Journal of Machine Learning Research 13, 2012. We used version 1.4.1. <https://github.com/DEAP/deap>
15. A. A. Hagberg, D. A. Schult, P. J. Swart. *Exploring Network Structure, Dynamics, and Function using NetworkX.* Python in Science Conference, 2008. We used version 3.7. <https://doi.org/10.25080/TCWV9851>
16. B. Popa and contributors. *Dramatiq*, version 2.2.1. Software, 2026. <https://github.com/Bogdanp/dramatiq>
17. C. Leifer and contributors. *Huey*, version 3.5.5. Software, 2026. <https://github.com/coleifer/huey>

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
