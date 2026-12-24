# Local Setup — whydiverge

How to work on whydiverge itself. To use it, see [USAGE.md](USAGE.md).

---

## Prerequisites

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/)
- Git
- Only for the website: Node.js 24 and [pnpm](https://pnpm.io)
- Windows or Linux. Both are tested. macOS is not

---

## 1. Clone & Install

```bash
git clone https://github.com/tanisheesh/whydiverge
cd whydiverge
uv sync
```

---

## 2. Environment Variables

The tool needs none. `.env.example` only says so. While the tool runs a program, it sets `PYTHONPATH`, `WHYDIVERGE_CONFIG` and sometimes `PYTHONHASHSEED` for that program.

---

## 3. Run the Checks

The same commands as CI:

```bash
uv run ruff check .
uv run mypy .
uv run pytest            # add -n 4 to use four processes
```

---

For the website, run this in `web/`:

```bash
pnpm install
pnpm exec playwright install chromium   # once, for the browser tests
pnpm lint && pnpm format:check && pnpm typecheck
pnpm build && pnpm test && pnpm test:e2e
```

`pnpm dev` starts it at `http://localhost:3000`. Two optional variables are explained in `web/.env.example`. After a change to `examples/orders.py`, go back to the root of the repository and record the demo again:

```bash
uv run python web/scripts/record_demo.py
```

---

## 4. Benchmark and Results

```bash
uv run python -m benchmark.reproduce --quick         # five programs
uv run python -m benchmark.reproduce                 # everything on this platform
uv run python -m benchmark.reproduce --systems       # also PySyncObj and Kademlia
uv run python -m benchmark.reproduce --summary-only  # rebuild docs/RESULTS.md
```

New runs go to `.whydiverge/reproduced/`. An interrupted run continues when the command is started again. `--systems` clones two repositories at pinned commits into `targets/` and installs their two dependencies into an environment there.

The simulator baselines need their own environment, because they are no dependency of this project:

```bash
uv venv .baselines/venv --python 3.13
uv pip install --python .baselines/venv simloom==0.5.0 simloop==0.2.2 rpcudp==5.0.1
```

Then run the scripts in `experiments/baselines/` with that Python. Each one says in its first lines how.

---

## 5. Known Local-Only Limitations

- Timing results depend on the load of the machine. Close other work before you measure the slowdown.
- The PySyncObj workload uses the ports 42171 to 42173, and the Kademlia workload 42271 to 42276.

---

## 6. Troubleshooting

| Symptom | Root Cause | Fix |
|---|---|---|
| `Failed to hardlink files` from uv | The cache and the project are on different drives | Harmless. `UV_LINK_MODE=copy` hides it |
| `made with other settings, move it away first` | A result file belongs to another configuration | Move the file, or use a new folder |
| Tests with threads time out | The machine is overloaded | Use fewer processes, for example `-n 2` |

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
