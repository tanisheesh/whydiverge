# Deploying and Releasing whydiverge

The website and the tool are independent: a push to `main` updates the website, a tag releases the tool. For development, see [SETUP.md](SETUP.md).

---

## 1. Website

| Item | Value |
|---|---|
| Address | https://whydiverge.tanisheesh.in |
| Host | Vercel, project `whydiverge`, connected to this repository |
| Root directory | `web` |
| Node.js | 24, from `web/.nvmrc` |
| Variables | `NEXT_PUBLIC_APP_URL` (public address), `INDEXNOW_KEY` (search indexing) |

A pull request gets a preview, and a merge to `main` goes live. Changes to documents alone do not start a build.

Check a deployment:

```bash
curl -s https://whydiverge.tanisheesh.in/api/health                # "status":"ok"
curl -sI https://whydiverge.tanisheesh.in | grep -i content-security
# INDEXNOW_KEY tells the tests that this site has a key. Any value works
cd web && INDEXNOW_KEY=set BASE_URL=https://whydiverge.tanisheesh.in pnpm test:e2e
```

To go back, open the project on Vercel, choose the last good deployment and select *Instant Rollback*. Then revert the commit on `main`.

The workflow `seo-ping.yml` tells Bing and IndexNow about changes in `web/`, after Vercel has deployed them. It needs the repository variable `INDEXNOW_KEY` on GitHub with the same value as on Vercel, and the address of the site as the homepage of the repository. Without them it does nothing.

---

## 2. Before a Release

```bash
uv sync --locked
uv run ruff check .
uv run mypy .
uv run pytest
uv build
```

- [ ] The version is the same in `pyproject.toml`, `src/whydiverge/__init__.py`, `CITATION.cff`, `CHANGELOG.md`, `docs/PRD.md`, `web/package.json` and `web/src/app/api/openapi.json/route.ts`
- [ ] The tests pass on Windows and on Linux
- [ ] `uv run python -m benchmark.reproduce --summary-only` leaves `docs/RESULTS.md` unchanged

---

## 3. Release

Versions have two numbers. A fix or a feature raises the second one, a big or breaking change the first one. There is no third number. `web/package.json` is the exception, since pnpm needs `X.Y.0`. Tags that are already published are never moved or deleted.

```bash
git tag -a vX.Y -m "whydiverge X.Y"
git push origin vX.Y
```

The workflow `release.yml` checks the version number and creates a GitHub release for the tag. If the repository has the secret `ZENODO_TOKEN`, it also archives the release on Zenodo with the details in `.zenodo.json`.

The package is not published on PyPI. The workflow does not do that either.

---

## 4. Check a Release

```bash
uv tool install dist/whydiverge-X.Y-py3-none-any.whl
whydiverge --version
whydiverge attribute -- python examples/orders.py
```

---

## 5. Taking a Release Back

Releases on Zenodo cannot be deleted. Fix the problem, raise the version and release again. Note in `CHANGELOG.md` which version should not be used.

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
