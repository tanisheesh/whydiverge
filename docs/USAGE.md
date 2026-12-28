# Using whydiverge

`whydiverge` runs a Python program several times, finds where the runs first differ, and tests which sources of non-determinism are responsible.

> [!WARNING]
> `record` and `attribute` run your command, and `attribute` runs it many times. Do not point it at a program that sends mail, charges cards or deletes data.

---

## 1. Installation

Python 3.12 or newer is needed, both for the tool and for the program under test. The package is not on PyPI. [uv](https://docs.astral.sh/uv/) installs it from GitHub:

```bash
uv tool install git+https://github.com/tanisheesh/whydiverge
whydiverge --version
```

If the command is not found afterwards, run `uv tool update-shell` and open a new terminal. `uv tool upgrade whydiverge` installs a newer version.

The program under test does not need whydiverge installed. It runs with the `python` of your terminal, so activate its environment first if it needs other packages. Do not use `uvx` for such a program: `uvx` puts its own Python first, which does not have these packages.

No accounts, keys or environment variables are needed.

---

## 2. Quick example

The example is in the repository:

```bash
git clone https://github.com/tanisheesh/whydiverge
cd whydiverge
whydiverge scan examples/orders.py
whydiverge attribute --jobs 4 -- python examples/orders.py
whydiverge report --format html -o report.html
```

`examples/orders.py` reads the clock twice, once harmlessly, and iterates over a set. The output of `attribute`:

```text
controlling clock, hashseed is enough: no divergence in 60 pairs of runs (rules out a divergence rate of 4.9% or more, at 95% confidence), and each one is needed

command: python examples/orders.py
without controls: 9 of 10 pairs diverged (90.0%, 95% interval 59.6% to 98.2%)

1. clock: time and datetime reads advance by fixed steps
   call sites: examples/orders.py:13
   2 other call sites of this kind are not needed
   without this control, the outcome is 'diverge' after 8 runs
   value differs at examples/orders.py:13: time.time_ns = 1798323152807480100 | time.time_ns = 1798323153069993400
   output differs at stdout line 4: shift early | shift late

2. hashseed: PYTHONHASHSEED=0
   without this control, the outcome is 'diverge' after 2 runs
   value differs at examples/orders.py:10: name = 'juice' | name = 'tea'
   output differs at stdout line 1: pack juice | pack tea

static findings in code that ran: 5, confirmed as a cause: 2 (199 more in code that did not run)
  examples/orders.py:10 set iteration
  examples/orders.py:13 time.time_ns
not tested: rng, no source of this kind was read in any run
not tested: entropy, no source of this kind was read in any run
not tested: dirorder, no source of this kind was read in any run
program runs used: 361
```

---

## 3. Commands

| Command | What it does | Runs your program |
|---|---|---|
| `scan <path>` | Lists lines that may cause a divergence | No |
| `record -- <command>` | Runs once and saves a trace | Once |
| `diff <a> <b>` | Shows the first difference between two recordings | No |
| `attribute -- <command>` | Finds a minimal set of controls that makes the runs match | Many times |
| `report [path]` | Shows a saved attribution as text, JSON or HTML | No |

Everything after `--` is run as it is, as a list of arguments and without a shell. The traced code is what lies in the current folder and in the folder of the script. Installed packages are left out unless you name them with `--include`.

### `scan`

| Option | Default | Meaning |
|---|---|---|
| `--json` | off | Print JSON |
| `--category NAME` | all | Only this category, can be repeated |

### `record`

| Option | Default | Meaning |
|---|---|---|
| `-o FOLDER` | `.whydiverge/recordings/<n>` | Where to save. A folder with files in it is refused |
| `--controls LIST` | `none` | Controls to switch on: names with commas, `all` or `none` |
| `--flow-only` | off | Do not record values. Faster |

### `attribute`

| Option | Default | Meaning |
|---|---|---|
| `-o FOLDER` | `.whydiverge/attribution` | Results and the journal. Run the same command again to continue after an interruption |
| `--pairs N` | 29 | Pairs of runs for the check of all controls, and with one control taken away |
| `--max-pairs N` | 60 | Pairs of runs behind the final result, and the most for a step of the search. Checks of a rare cause may use up to three times as many |
| `--search-pairs N` | 8 | Pairs of runs for each step of the search |
| `--baseline-pairs N` | 10 | Pairs of runs that measure the rate without controls |
| `--controls LIST` | `all` | Controls to consider |
| `--oracle` | `behaviour` | `behaviour` also compares the control flow, `output` only the output and the exit status |
| `--jobs N` | 1 | Runs at the same time. Keep 1 if the program uses a fixed port or file |
| `--no-sites` | off | Stop at the controls, do not narrow down to call sites |

### Tests and other kinds of programs

| Program | Command after `--` |
|---|---|
| One flaky `pytest` test | `python -m pytest -qq path/to/test_file.py::test_name` |
| One flaky `unittest` test | `python -m unittest -q package.module.TestCase.test_name` |
| A package | `python -m package` |
| A program that reads input, on Linux | `sh -c "python ask.py < answers.txt"` |
| A program that reads input, on Windows | `cmd /c "python ask.py < answers.txt"` |

- Name one test and not the whole suite. The program runs some hundred times.
- With `-qq`, pytest does not print how long the tests took. Otherwise that line differs between runs, and `clock` is reported as a cause in "(library code)". `unittest` always prints it.
- Leave out `-n` of `pytest-xdist`. Which worker gets which test is not controlled.
- The program gets no input: `input()` raises `EOFError`, unless a file is passed as shown.

### Options of both `record` and `attribute`

| Option | Default | Meaning |
|---|---|---|
| `--timeout SECONDS` | 60, then ten times the median run and at least 10 | Time limit per run |
| `--include PACKAGE` | none | Also trace this installed package, can be repeated |
| `--no-perturb` | off | Do not permute directory listings |
| `--max-events N` | 2,000,000 | Events with full detail per run. After that, only checksums are kept |

---

## 4. Controls

| Control | What it does | Limited to single call sites |
|---|---|---|
| `clock` | `time`, `datetime` and system clocks read through `ctypes` move by fixed steps | Yes |
| `rng` | Unseeded generators of `random` and NumPy get a fixed seed | Yes |
| `entropy` | `os.urandom`, `secrets` and `uuid` return repeatable bytes | Yes |
| `hashseed` | Sets `PYTHONHASHSEED=0` | No |
| `dirorder` | Directory listings are sorted | Yes |
| `threads` | One thread runs at a time and switches only when it blocks | No |
| `identity` | `id()` returns sequence numbers. On Linux, address randomisation is also off | Yes |

---

## 5. Reading the result

| Headline | Meaning |
|---|---|
| `no divergence in 60 pairs of runs (rules out ...)` | The runs agreed. A rarer divergence is still possible, and the line says how rare |
| `controlling clock, hashseed is enough` | These controls make the runs agree, and without any one of them they differ |
| `... a residual divergence remains` | Some causes were removed. The report lists where the runs still differ |
| `... too rare to attribute with 60 pairs of runs` | A few runs differed, but the runs without controls also agreed when they were repeated. Try again with a higher `--max-pairs` |
| `the divergence could not be attributed` | No control changed anything. The cause is outside of what the tool controls |

A line that starts with `warning:` says that the program failed in every run without controls. Runs that fail in the same way count as equal, so "no divergence" then only means that the error is always the same. Fix the command first, unless the failure is what you want to examine.

Each finding of `scan` gets one of these results: `cause`, `not needed`, `not executed`, or `no control` for sources the tool cannot control, such as the network.

---

## 6. Exit status

| Status | Meaning |
|---|---|
| 0 | No divergence was found, or the command does not look for one |
| 1 | A divergence was found |
| 2 | The tool could not do its work. The message says why |

---

## 7. Limits

- Code in extension modules cannot be controlled. Modules of this kind are listed as "not covered". Libraries with random numbers of their own, such as PyTorch, are among them: set their seed in the program and see if the runs still differ. Two cases are handled: NumPy's random numbers, and clock functions of the system library that are called through `ctypes`.
- Network timing, process ids, port numbers and socket handles come from the operating system and are not controlled.
- On Windows, the order of a set of plain objects cannot be controlled, because address randomisation cannot be switched off for a single process.
- With the `threads` control, a loop that waits by spinning, without any blocking call, never ends. It is reported as a hang.
- Tracing is slow for tight loops: 16 to 39 times for the control flow, which `attribute` records in its search, and 350 to 480 times with values, as `record` does by default. Trace less code, for example by running from a smaller folder, or use a smaller input.
- Tracing can make a race more or less frequent. A rare race can be missed.
- Child processes are controlled and compared as well, but no control decides which process runs first. Children that do not run Python, or start it with `-I`, `-E` or `-S`, are not traced.
- `python -I`, `-E` and `-S` ignore `PYTHONPATH`, so they cannot be traced.
- On Python 3.12, `record` with values refreshes a dict that a function got from `locals()`, as every debugger does there.
- If a crash or a kill ends the program at once, the end of its trace is lost. Its output, its exit status and the call sites of its sources are still compared.
- An unused source can be the first different value in `diff`. Use `attribute` to sort it out.

---

## 8. Error messages

| Message | How to fix it |
|---|---|
| `no trace was written` | The command has to start Python 3.12 or newer, without `-I`, `-E` or `-S` |
| `command not found` | Check the first word after `--` |
| `no command given` | Write the command after `--` |
| `... is not empty` | Choose another folder with `-o` |
| `no saved attribution at ...` | Run `whydiverge attribute` first, or give the folder you passed to `-o` |

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
