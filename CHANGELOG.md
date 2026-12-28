# Changelog

All notable changes to **whydiverge** are documented here.

This format is based on [Keep a Changelog](https://keepachangelog.com), and versions have two numbers, `MAJOR.MINOR`. The first three releases were tagged with a third number.

---

## [Unreleased]

### ✨ Added
- The usage guide shows how to run a flaky `pytest` or `unittest` test, a package, and a program that reads input

### 🐛 Fixed
- A program that imports pandas crashed under the tool, because C code cannot be built on the class that stood in for `datetime`
- A program that was ended by a crash, such as a segmentation fault, stopped the tool with "is not a whydiverge trace"
- With `python -c`, code that libraries generate, for example `dataclasses`, was treated as part of the program

---

## [1.3] — 2026-12-28

### ♻️ Changed
- The usage guide and the website install the tool from GitHub with one command, without a clone

### 🐛 Fixed
- `attribute` warns if the program failed in every run without controls. Before, a program that could not start was reported as "no divergence" without a hint

---

## [1.2.0] — 2026-12-27

### ✨ Added
- The `rng` control covers NumPy: its shared generator and generators made without a seed
- The `clock` control covers eight clock functions of the system library that are called through `ctypes`
- Child processes are traced and compared, and a cause inside a child is reported with its line
- `--max-pairs`: the final result is checked with 60 pairs of runs, and the search uses more runs when a difference is rare
- Eight programs in `benchmark/reach/` for the new features
- `python -m benchmark.search_simulation` measures how often the search errs when a cause is rare

### ♻️ Changed
- Recording the control flow is faster, see `docs/RESULTS.md`
- A cause that does not show at once is checked twice, so that a rare race is not blamed on another control
- Trace files have a new format. Recordings made with older versions can still be read

### 🐛 Fixed
- A forked child process wrote into the trace file of its parent
- A source that only a child process read was reported as "not read in any run"
- On Python 3.12, recording values kept deleted objects alive until the function returned

---

## [1.1.0] — 2026-12-25

### ✨ Added
- Experiments with four more real projects: DEAP, NetworkX, Dramatiq and Huey

### 🐛 Fixed
- The `rng` control missed libraries that draw from `random._inst`, such as NetworkX, and the report said that no random numbers were read

---

## [1.0.0] — 2026-12-25

### ✨ Added
- `scan` lists lines that may make two runs differ, also behind aliases and wrapper modules
- `record` saves a trace of one run, `diff` shows the first difference between two of them
- `attribute` finds a minimal set of controls that makes the runs agree, narrows it down to call sites, and reports what remains
- Controls for the clock, random generators, entropy, the hash seed, directory order, thread scheduling and object identity
- `report` shows a result as text, JSON or one HTML file
- Website with a demo that replays recorded runs, in `web/`
- A benchmark of 52 programs with known causes, and experiments with PySyncObj and Kademlia

---

[Unreleased]: https://github.com/tanisheesh/whydiverge/compare/v1.3...HEAD
[1.3]: https://github.com/tanisheesh/whydiverge/releases/tag/v1.3
[1.2.0]: https://github.com/tanisheesh/whydiverge/releases/tag/v1.2.0
[1.1.0]: https://github.com/tanisheesh/whydiverge/releases/tag/v1.1.0
[1.0.0]: https://github.com/tanisheesh/whydiverge/releases/tag/v1.0.0

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
