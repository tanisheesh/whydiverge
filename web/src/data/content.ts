/** Shortened output of `attribute`. Every line is also in docs/USAGE.md. */
export const ATTRIBUTE_COMMAND =
  "uv run whydiverge attribute --jobs 4 -- python examples/orders.py";
export const ATTRIBUTE_OUTPUT = [
  "without controls: 9 of 10 pairs diverged (90.0%, 95% interval 59.6% to 98.2%)",
  "",
  "1. clock: time and datetime reads advance by fixed steps",
  "   call sites: examples/orders.py:13",
  "   2 other call sites of this kind are not needed",
  "   output differs at stdout line 4: shift early | shift late",
  "",
  "2. hashseed: PYTHONHASHSEED=0",
  "   value differs at examples/orders.py:10: name = 'juice' | name = 'tea'",
  "   output differs at stdout line 1: pack juice | pack tea",
] as const;

export const INSTALL_COMMANDS = [
  "git clone https://github.com/tanisheesh/whydiverge",
  "cd whydiverge",
  "uv sync",
  "uv run whydiverge attribute --jobs 4 -- python examples/orders.py",
] as const;

export const CONTROLS = [
  { name: "clock", effect: "time, datetime and clocks read through ctypes move by fixed steps" },
  { name: "rng", effect: "Unseeded generators of random and NumPy get a fixed seed" },
  { name: "entropy", effect: "os.urandom, secrets and uuid return repeatable bytes" },
  { name: "hashseed", effect: "PYTHONHASHSEED is set to 0, so strings hash the same in every run" },
  { name: "dirorder", effect: "Directory listings are sorted" },
  { name: "threads", effect: "One thread runs at a time and switches only when it blocks" },
  { name: "identity", effect: "id() returns sequence numbers instead of addresses" },
] as const;

/** Measured values. tests/unit/content.test.ts compares them with docs/RESULTS.md. */
export const RESULTS = [
  { metric: "Precision of the scan alone", windows: "70.1%", linux: "70.1%" },
  { metric: "Precision of scan and attribute", windows: "98.5%", linux: "98.5%" },
  { metric: "Recall of scan and attribute", windows: "97.1%", linux: "98.5%" },
  { metric: "Seeded set of causes found exactly", windows: "51 of 52", linux: "52 of 52" },
  { metric: "Median program runs per attribution", windows: "238", linux: "239" },
] as const;

export const BENCHMARK_PROGRAMS = 52;

/** PySyncObj on Windows, from the same document. */
export const PYSYNCOBJ = {
  outputUntraced: "26 of 29",
  outputControlled: "0 of 29",
  flowControlled: "14 of 29",
} as const;

/** Every real project that was tested, by the name of its results. */
export const REAL_PROJECTS = [
  "PySyncObj",
  "Kademlia",
  "DEAP",
  "NetworkX",
  "Dramatiq",
  "Huey",
] as const;

export const STEPS = [
  {
    title: "Run it twice and compare",
    text: "Each process, thread and asyncio task is compared on its own. The first value, step or output line that differs is the starting point.",
  },
  {
    title: "Hold everything fixed",
    text: "All seven controls go on. If the runs still differ, the cause is outside of what the tool controls, and the report says so.",
  },
  {
    title: "Let go of one at a time",
    text: "Controls are switched off until only the needed ones are left. Then the same search narrows them down to lines of your code.",
  },
  {
    title: "Confirm with new runs",
    text: "The result has to hold in 60 fresh pairs of runs. That rules out a divergence rate of 4.9% or more, at 95% confidence.",
  },
] as const;

export const LIMITS = [
  "It runs your command many times. Do not point it at a program that sends mail, charges cards or deletes data.",
  "Tracing is slow. Tight loops took 16 to 39 times longer, and 350 to 480 times with values recorded. It can also change how often a race happens.",
  "A rare cause can be missed. In simulated searches, one that shows in 1% of the runs was found in only 18% of them, and in 0.7% a wrong cause was named.",
  "Not everything can be controlled: which child process runs first, the network, and most C extensions. The report lists what it recognises.",
  "Agreeing runs are not proof. The report says how many runs agreed and which rate that rules out.",
] as const;
