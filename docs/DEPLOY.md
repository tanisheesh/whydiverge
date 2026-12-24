# Releasing whydiverge

whydiverge is a command line tool. There is no server to deploy, so this page covers releases only. For development, see [SETUP.md](SETUP.md).

---

## 1. Before a Release

```bash
uv sync --locked
uv run ruff check .
uv run mypy .
uv run pytest
uv build
```

- [ ] The version is the same in `pyproject.toml`, `src/whydiverge/__init__.py`, `CITATION.cff` and `CHANGELOG.md`
- [ ] The tests pass on Windows and on Linux
- [ ] `uv run python -m benchmark.reproduce --summary-only` leaves `docs/RESULTS.md` unchanged

---

## 2. Release

```bash
git tag v1.0.0
git push origin v1.0.0
```

The workflow `release.yml` creates a GitHub release for the tag. If the repository has the secret `ZENODO_TOKEN`, it also archives the release on Zenodo with the details in `.zenodo.json`.

The package is not published on PyPI. The workflow does not do that either.

---

## 3. Check a Release

```bash
uv tool install dist/whydiverge-1.0.0-py3-none-any.whl
whydiverge --version
whydiverge attribute -- python examples/orders.py
```

---

## 4. Taking a Release Back

Releases on Zenodo cannot be deleted. Fix the problem, raise the version and release again. Note in `CHANGELOG.md` which version should not be used.

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
