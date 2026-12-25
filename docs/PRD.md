# whydiverge — Product Requirements Document

| Field | Value |
|---|---|
| **Status** | Version 1.1.0, published on GitHub and Zenodo |
| **Owner** | Tanish Poddar |
| **One-liner** | Finds where two runs of a Python program first differ, and tests by experiment which sources of non-determinism cause it |

---

## 1. Problem

A test passes, fails, and passes again. A replay of a distributed system takes another path than the original. The usual advice is a list of suspects: the clock, random numbers, hash seeds, threads. A static scan finds many suspects but does not say which of them matter. Comparing logs shows a symptom, often far away from the cause.

| Question | Static scan | Log diff | whydiverge |
|---|---|---|---|
| Where could runs differ? | Yes, with many harmless hits | No | Yes |
| Where did they differ first? | No | Only in the output | Yes, with file and line |
| Which sources cause it? | No | No | Yes, by controlling them and running again |
| How sure is the answer? | Unknown | Unknown | States the divergence rate that the runs rule out |

---

## 2. Goals

1. `scan` finds all seeded sources of the benchmark, also behind aliases and wrapper modules.
2. `diff` names the right line in all benchmark programs with a single cause.
3. `attribute` finds the seeded set of causes and leaves out harmless sources.
4. A full result for one real system with threads and sockets, including what remains.
5. Every published number can be created again with a command in this repository.

---

## 3. Non-Goals

- **Simulated network, fault injection, own event loop** — existing simulators do this. whydiverge runs the real program.
- **Proof of determinism** — repeated runs cannot give one. The tool states what they rule out.
- **Repairing the program** — the tool names the cause. The fix depends on what the program is meant to do.
- **Languages other than Python** — the runtime uses `sys.monitoring` of CPython.

---

## 4. Users

**Primary:** Python developers with a flaky test, or with a replay or cache that does not match.

**Secondary:** Researchers who study flaky tests and reproducibility and need ground truth to compare against.

---

## 5. User Stories & Acceptance Criteria

### Story 1 — Find the cause
*As a developer, I want to know which source makes my program differ, so that I fix the right line.*
- **Given** a program with one cause and several harmless sources, **When** I run `attribute`, **Then** only the cause is listed, with its line and two example values.
- **Given** a program whose runs all agree, **When** I run `attribute`, **Then** it says "no divergence" with the number of runs and the rate that this rules out.

### Story 2 — Compare two runs
*As a developer, I want to see the first difference between two recordings, so that I do not have to read logs.*
- **Given** two recordings, **When** I run `diff`, **Then** I see the first different value, step and output line, with the call stack.
- **Given** a folder that is no recording, **When** I run `diff`, **Then** I get a message that says so and exit status 2.

### Story 3 — Continue after an interruption
*As a user with a slow program, I want to continue an attribution, so that finished runs are not lost.*
- **Given** an interrupted attribution, **When** I run the same command again, **Then** finished steps are read from the journal.
- **Given** that the program changed in between, **When** I run the command again, **Then** the old results are not used.

---

## 6. Functional Requirements

### 6.1 Scan
- Runs no code of the scanned project.
- Gives each finding a line, a category, a reason, a confidence and whether a control exists.
- Lists files that it could not read.

### 6.2 Record and diff
- Runs the command as it was given, without a shell.
- Keeps threads and asyncio tasks apart, so that a harmless reordering is not reported.
- Never overwrites a recording.

### 6.3 Attribute
- Gives each run a time limit. A hang is an outcome of its own and never counts as a match.
- Confirms every result with fresh runs.
- Reports what still differs when all controls are on, and which modules it could not control.

### 6.4 Report
- Text, JSON, and one HTML file without scripts and without external files.

### 6.5 Website
- Shows what the tool does with recorded runs, and says that they are recorded.
- Shows measured results together with their limits. Numbers have to match `docs/RESULTS.md`.
- No accounts, cookies or analytics.

---

## 7. Edge Cases & Failure Behavior

| Scenario | Expected Behavior | Exit Status |
|---|---|---|
| The program never differs | "no divergence in n pairs of runs" and the rate that this rules out | 0 |
| The program always fails in the same way | Runs count as equal, because the exit status and the output agree | 0 |
| A control makes the program hang | That set of controls is rejected and the hang is reported | 1 |
| No control helps | "could not be attributed", with the places that differ | 1 |
| The command starts no Python | Message that no trace was written | 2 |
| Very long run | After 2,000,000 events only checksums are kept | 0 or 1 |

---

## 8. Non-Functional Requirements

- **Cost:** The slowdown of each tracing mode is measured and published in [RESULTS.md](RESULTS.md).
- **Security:** Only the command of the user is run. Text from the program is escaped in the HTML report.
- **Reliability:** Results are written as they arrive.
- **Dependencies:** None at run time.

---

## 9. Success Metrics

| Metric | Target | How Measured |
|---|---|---|
| Seeded sources found by `scan` | All | `python -m benchmark.experiments scan` |
| Right line in single-cause programs | All differing pairs | `python -m benchmark.experiments localise` |
| Precision of `scan` + `attribute` | Higher than `scan` alone | `python -m benchmark.experiments attribute` |
| Test suite | Passes on Windows and Linux | `uv run pytest` |

The measured values are in [RESULTS.md](RESULTS.md).

---

## 10. Risks

| Item | Impact | Status |
|---|---|---|
| Tracing changes the timing and with it the divergence rate | High | Measured per program and tracing mode |
| The benchmark was written by the same person as the tool | High | Stated as a threat to validity. Real systems are tested as well |
| Causes in C code and in the operating system | Medium | Listed as not covered |
| Rare divergences are missed | Medium | Each report gives the rate that its runs rule out |

---

## 11. Future Work

- **Compare child processes** — they are controlled today, but not compared.
- **Adapt the number of runs** — fewer for frequent causes, more for rare ones.
- **NumPy generators** — a common source in machine learning code, today only reported by `scan`.

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
