# Engineering Decisions — whydiverge

Numbers here come from [RESULTS.md](RESULTS.md) unless another source is named.

---

## ADR-01 — Load into the program through `sitecustomize`

**Context:** Controls have to be in place before the first line of the program runs, including its imports, and the command line of the user must stay as it is.

### Options Considered

| Option | Works with any `python` command | Runs before user imports | Verdict |
|---|---|---|---|
| **`sitecustomize` on `PYTHONPATH`** | Yes, also through wrappers like `pytest` | Yes | ✅ **Chosen** |
| Wrapper script with `runpy` | Only for scripts and modules | Yes, but `__main__` and `sys.argv` differ | ❌ Rejected |
| Rewriting the source | No, only for scanned files | Yes | ❌ Rejected |

**Decision & Reason:** The program runs exactly as given. A `sitecustomize` that was already there is still executed.

**Tradeoff Accepted:** `python -I`, `-E` and `-S` ignore `PYTHONPATH`. The tool detects that no trace was written and says so.

**Reversal Trigger:** Python removes `sitecustomize`.

---

## ADR-02 — One stream of events per thread and per asyncio task

**Context:** Comparing the merged order of all threads reports a difference as soon as the operating system schedules differently, even if nothing changed.

### Options Considered

| Option | Harmless reordering is ignored | Where a difference belongs is known | Verdict |
|---|---|---|---|
| **A stream per thread and task** | Yes | Yes | ✅ **Chosen** |
| One global stream | No | No | ❌ Rejected |

**Decision & Reason:** Streams are named after their parent, the line that created them and a counter, so equal threads of two runs find each other without any global number.

**Tradeoff Accepted:** A race is noticed only when it changes what some thread does or prints. Two threads that swap their work inside a pool do count as different.

**Reversal Trigger:** A program creates threads in an order that is itself racy so often that streams cannot be matched.

---

## ADR-03 — Compare behaviour, not values

**Context:** A timer that is read and never used has a different value in every run. Counting that as a divergence would make nearly every program diverge.

### Options Considered

| Option | Unused timers are ignored | Silent changes of control flow are seen | Verdict |
|---|---|---|---|
| **`behaviour`: exit status, output, control flow per stream** | Yes | Yes | ✅ **Default** |
| `output`: exit status and output | Yes | No | ✅ Offered as `--oracle output` |
| All values | No | Yes | ❌ Rejected for attribution, shown by `diff` |

**Decision & Reason:** `diff` still shows the first different value, because that is usually the source itself.

**Tradeoff Accepted:** In a program with an unused source, `diff` alone can point at that harmless source first. `attribute` removes it.

**Reversal Trigger:** None planned.

---

## ADR-04 — A sampling argument instead of the word "deterministic"

**Context:** Runs that agree do not prove that all runs agree.

### Options Considered

| Option | Runs | What it rules out at 95% confidence | Verdict |
|---|---|---|---|
| **29 pairs while searching, 60 pairs for the final check** | 120 | A divergence rate of 4.9% or more | ✅ **Default** since 1.2 |
| 29 pairs for everything | 58 | 9.8% or more | ❌ Used until 1.1, missed rare races |
| 10 pairs | 20 | 25.9% or more | ❌ Too weak as a final answer |
| 299 pairs | 598 | 1% or more | ❌ Too slow as a default, use `--max-pairs 299` |

**Decision & Reason:** The search uses 8 pairs per step and every result is confirmed with fresh runs at full strength. If the confirmation fails after `k` runs, the search is repeated with about `3k` runs, because `3k` runs miss a difference that shows up once in `k` runs with a probability of about 5%. So only programs with rare divergences pay for more runs. A cause that does not show at once also has to show when it is the only thing that is not controlled. If it does not, the set is checked with 360 more runs, and the cause is dropped only if they break it. Without this check, the search sometimes blamed the wrong control for a rare race, because it tries many sets and one can pass by luck. All runs are compared with the first one. That is at least as strong as separate pairs, see `ruled_out_rate` in `src/whydiverge/stats.py`; a property test checks the inequality.

**Tradeoff Accepted:** A cause that shows up in fewer than about one pair in twenty can be missed, and the report says so.

**Reversal Trigger:** Users need rarer causes by default.

---

## ADR-05 — Virtual clock, real sleeps

**Context:** With a fixed clock value, `while time.monotonic() < deadline` never ends.

### Options Considered

| Option | Loops with deadlines end | Order of real work stays plausible | Verdict |
|---|---|---|---|
| **Clock moves 10 µs per read, and by the full length of each sleep** | Yes | Yes | ✅ **Chosen** |
| Frozen clock | No | Yes | ❌ Rejected |
| Skip sleeps entirely | Yes | No, sockets and other threads need the time | ❌ Rejected |

**Decision & Reason:** Without the `threads` control, each thread has its own offset, so that a race cannot leak into the time that is read. A new thread inherits the offset of its creator, and `join` takes the larger one.

**Tradeoff Accepted:** Runs are not faster than the real program. A loop that spins on the clock needs many reads to reach a far deadline.

**Reversal Trigger:** Programs with long sleeps are common. Then skipping can be offered when no thread or socket is waiting.

---

## ADR-06 — Threads run one at a time and switch only when they block

**Context:** `sys.setswitchinterval` cannot make thread switches repeat.

### Options Considered

| Option | Repeats | No change to the program | Verdict |
|---|---|---|---|
| **Cooperative scheduler behind `Lock`, `sleep`, `join`, queues, `select` and sockets** | Yes | Yes | ✅ **Chosen** |
| Longer switch interval | No | Yes | ❌ Rejected |
| Switch at every line | Yes | Yes, but far slower and mostly unnatural orders | ❌ Rejected |

**Decision & Reason:** The switch points are the calls where a thread gives up the processor anyway. If no thread can run, that is a deadlock and is reported at once instead of after the timeout.

**Tradeoff Accepted:** A thread that spins without any blocking call never lets the others run. It ends in the timeout and is reported as a hang. This is no simulator: the network and the event loop are real.

**Reversal Trigger:** Real programs with busy waiting turn up. Then a switch after a fixed number of lines can be added.

---

## ADR-07 — Directory order is permuted when it is not controlled

**Context:** Python documents the order of `os.listdir` as arbitrary, but on one machine it hardly ever changes between two runs. The dependency would stay invisible.

### Options Considered

| Option | Finds the dependency | Shows only what really happened here | Verdict |
|---|---|---|---|
| **Permute, with `--no-perturb` to switch it off** | Yes | No | ✅ **Chosen** |
| Leave the order alone | No | Yes | ❌ Rejected |

**Decision & Reason:** This is the only source that the tool makes noisier.

**Tradeoff Accepted:** A program can be reported to depend on directory order although it never failed on this machine.

**Reversal Trigger:** None planned.

---

## ADR-08 — Delta debugging, then taking controls away one by one

**Context:** Seven controls have 128 subsets, and each one costs many runs.

### Options Considered

| Option | Result has no removable control | Subsets tried in the worst case | Verdict |
|---|---|---|---|
| **`ddmin` with few runs, then one full-strength check per control** | Yes, up to the confidence above | Grows with the square of the number of controls | ✅ **Chosen** |
| Try all subsets | Yes | 128 | ❌ Rejected |
| Switch on one control at a time | No, misses programs with two causes | 7 | ❌ Rejected |

**Decision & Reason:** Whether a set of controls helps is not always monotonic: controlling one thing can uncover another. `ddmin` does not need monotonicity to return a set from which no single control can be removed. After that, the same search runs over the call sites of each control.

**Tradeoff Accepted:** If two different minimal sets exist, only one is reported.

**Reversal Trigger:** More than about fifteen controls.

---

## ADR-09 — Hangs and new exit statuses are outcomes of their own

**Context:** A control can break the program. If it then fails the same way every time, runs "match".

**Decision & Reason:** Each run ends as `match`, `diverge`, `hang` or `broken`. `broken` means an exit status that was never seen without controls. Only `match` is accepted.

**Tradeoff Accepted:** A control that changes the behaviour without changing the exit status is accepted. The report shows which controls are on, so this can be checked.

**Reversal Trigger:** None planned.

---

## ADR-10 — No runtime dependencies

**Context:** The runtime is imported by the program under test.

**Decision & Reason:** Only the standard library is used, and heavy modules are avoided as well. Importing `typing`, `json` and `dataclasses` in the runtime made every traced run start noticeably slower, and an attribution starts hundreds of runs.

**Tradeoff Accepted:** A small JSON encoder of our own, and `argparse` instead of a nicer CLI library.

**Reversal Trigger:** None planned.

---

## ADR-11 — The website replays recorded runs

**Context:** A visitor should see within seconds what a divergence is and what a control does. The tool itself starts processes and needs CPython 3.12 or newer.

**Decision & Reason:** The site is a static Next.js app in `web/`. Its demo replays runs of `examples/orders.py` that a script recorded, and the page says so. Running visitors' code on a server would need a sandbox and a budget. Python in the browser has no processes and no real threads, so the result would not be what the tool does.

**Tradeoff Accepted:** Visitors cannot try their own program on the page. The recording has to be made again when the example changes, and a test fails until that is done.

**Reversal Trigger:** None planned.

---

## ADR-12 — Name child processes instead of controlling their order

**Context:** Until version 1.1, a difference inside a child process was invisible unless it was printed.

### Options Considered

| Option | Finds the line in the child | Works with `subprocess`, `spawn` and `fork` | Verdict |
|---|---|---|---|
| **One trace per process, matched by who started it and where** | Yes | Yes | ✅ **Chosen** |
| Match by process id or start time | No, both change in every run | Yes | ❌ Rejected |
| Run one process at a time | Yes | No, processes that wait for each other through a pipe would stop | ❌ Rejected |

**Decision & Reason:** The name follows the same idea as in ADR-02. Each process has its own sequence of controlled random numbers, derived from its name, so that children do not all draw the same ones.

**Tradeoff Accepted:** Processes still race with each other. If the result depends on that, it is reported as a residual.

**Reversal Trigger:** None planned.

---

## ADR-13 — Reach into NumPy and `ctypes`, and stop there

**Context:** Controls patch Python functions. NumPy seeds itself in C, and `ctypes` calls the system library directly.

### Options Considered

| Option | Covers | Cost for programs that do not use it | Verdict |
|---|---|---|---|
| **Replace NumPy's shared generator and entropy source, and correct the results of known clock functions** | The usual ways to get random numbers in NumPy, eight clock functions | None, the patch is applied when the module is imported | ✅ **Chosen** |
| Intercept system calls with `ptrace` or a preloaded library | Nearly everything on Linux | High, and nothing on Windows | ❌ Rejected |
| A tracer in C or Rust | Faster loops | A build for each platform and Python version | ❌ Rejected for now |

**Decision & Reason:** NumPy is only touched if the program imports it, and whydiverge still does not depend on it. A seeded generator is left alone.

**Tradeoff Accepted:** The controlled NumPy sequence is repeatable, but it is not the sequence of any particular seed. Other extension modules stay uncovered and are listed.

**Reversal Trigger:** A real program where an uncovered extension module is the main cause.

---

## What I'd improve next

- **Speed** — the tracer is written in Python, and tight loops stay many times slower.
- **Kernel-chosen numbers** — socket handles and ports are not controlled. On Windows, the order of a set of handles can change from run to run, which probably causes the residual found in PySyncObj.

---

## Explicit Non-Decisions (Deferred)

| Feature | Why Deferred | Trigger to Build |
|---|---|---|
| Simulated network and fault injection | Other tools do this, see [PRIOR_ART.md](research/PRIOR_ART.md) | None, out of scope |
| Clock reads in C code, apart from `ctypes` | Python-level patches cannot see them. They are listed as "not covered" | A target where this is the main cause |
| Automatic fixes | The tool should first be right about causes | Requests from users |

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
