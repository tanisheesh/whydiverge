# whydiverge — Agent Development Guidelines

Follow these rules on every file you create or modify in **whydiverge**.

---

## 1. File Organization & Architecture

- **File naming:** `snake_case` for modules, functions and variables, `PascalCase` for classes.
- **File size limit:** Keep files focused and **under 300 lines**. Split before you get there.
- **Two halves that never import each other:**
  - `src/whydiverge/` runs in the tool's own process: scan, runner, compare, lab, attribute, reports, CLI.
  - `src/whydiverge/_runtime/` runs inside the user's program. They share only the config file, the trace file and the names of the controls.
- **Layers of the tool:** `runner` starts one run, `trace` reads it, `compare` compares two, `lab` repeats runs and keeps the journal, `attribute` decides what to run. A layer only calls the ones before it.
- **Website:** `web/` is a Next.js app. It shares no code with the tool, and the tool never depends on it.
- **Reusability (Rule of Two):** Extract any helper that is needed twice.
- **No simulator:** no simulated network, no fault injection, no custom event loop. Controls are thin patches on what the program already calls.

---

## 2. Code Style & Strictness

- **No dead code or debug clutter:** no unused imports, commented-out blocks or stray `print`.
- **Types everywhere:** `mypy --strict` has to pass. A `type: ignore` needs a code, and a `noqa` needs a rule, plus a reason if it is not obvious.
- **Control flow:** Prefer early returns. Comments say why, not what.
- **Error handling:** Raise with a message that tells the user what to do. Catch at the CLI. Never leave an empty `except`.
- **Plain English** in code, docs and messages.

---

## 3. Rules for the Runtime

- Only the standard library. Import nothing heavy at module level: `typing`, `json`, `re` and `dataclasses` make every run slower.
- Save the original of everything you patch in `originals.py`, and use it inside the runtime.
- Never call code of the traced program: no `repr`, `hash` or `==` on objects of unknown types.
- A replaced built-in has to be wrapped in `BuiltinLike`, or it turns into a method when a class stores it.
- With all controls off, the program must behave as if the tool were not there. The only exception is the documented permutation of directory listings.

---

## 4. Wording and Honesty

- Never print or write that a program is "deterministic". Write "no divergence in n runs", with the rate that this rules out.
- Every number in the docs comes from a file in `results/` that a command in this repository can create again.
- Report failures, timeouts and results that look bad. Do not drop a benchmark program because it fails.
- Changes to `benchmark/programs/` or to its ground truth are listed in `docs/BENCHMARK_SPEC.md`.

---

## 5. Website Rules (`web/`)

- Use **pnpm**, never npm, yarn or bun. Pin exact versions.
- App Router only. Server components by default, `"use client"` only for state or browser APIs. Files are `kebab-case`, exports are named, except where Next.js needs a default export.
- No `any` and no `@ts-ignore`.
- **Colours** come from the variables in `web/src/app/globals.css`: neutral surfaces and one accent. No gradients, glows, glass effects or decorative cards.
- **Facts** on the page live in `web/src/data/content.ts`, and a test compares them with `docs/RESULTS.md` and `docs/USAGE.md`. The demo replays `web/src/data/demo-runs.json`, which `web/scripts/record_demo.py` writes from real runs. Never edit that file by hand.
- Every page needs one `h1`, its own title (under 60 characters), a description (150 to 160) and a canonical address. A new page also goes into `sitemap.ts` and `llms.txt`.
- Works at 375 px and 1280 px, in light and dark mode, with the keyboard, and with no accessibility violations.

---

## 6. Security

- Commands are lists of arguments. Never use `shell=True` and never run anything that the user did not pass.
- Text from a traced program is escaped in the HTML report. The report has no scripts and loads nothing.
- Never commit `.env*` files, except `.env.example`.

---

## 7. Testing & Verification

- **No work is complete without tests:** normal use and at least two failure or edge cases. A bug fix starts with a test that shows the bug.
- Tests that start programs belong in `test_tracing.py`, `test_controls.py`, `test_attribute.py` or `test_cli.py`, and use few runs.
- **Never bypass checks:** do not delete, skip or weaken a test to get a pass.

### Verification Commands (Run Before Finishing)

```bash
uv run ruff check .
uv run mypy .
uv run python -m compileall -q src
uv run pytest -n 4
```

For changes in `web/`, run these in that folder:

```bash
pnpm lint && pnpm format:check && pnpm typecheck && pnpm build && pnpm test && pnpm test:e2e
```

---

## 8. Git & Commit Rules

- **Atomic commits:** `<emoji> [#issue] [scope:] <present tense lowercase message>` (see `CONTRIBUTING.md`).
- **PRs:** The title follows the commit format, because squash merges use it as the commit on `main`. Docs and tests belong in the same PR.
- **Safety:** Never force-push or run `git reset --hard` on `main`.

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
