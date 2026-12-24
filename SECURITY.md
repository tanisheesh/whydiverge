# Security Policy

> [!IMPORTANT]
> **Never open a public GitHub issue, discussion, or pull request for a suspected security vulnerability.** Always report vulnerabilities privately through GitHub Security Advisories or email below.

---

## Supported Versions

Only the latest code on `main` receives security updates.

| Branch / Release | Security Updates |
|---|---|
| Latest (`main`) | ✅ Supported |
| Older commits / tags | ❌ Not supported — upgrade to latest |

---

## Reporting a Vulnerability

Report suspected vulnerabilities through either private channel:

1. **GitHub Security Advisories (preferred):** [Security → Report a vulnerability](../../security/advisories/new)
2. **Email:** [hi@tanisheesh.in](mailto:hi@tanisheesh.in) with subject `Security: whydiverge`

Include enough detail to reproduce and verify the issue quickly:

- Affected command or file path
- Clear step-by-step reproduction instructions or minimal proof of concept
- Assessed impact (for example, a command that runs although the user did not pass it)
- Suggested remediation or patch, if you have one (optional)

---

## Response SLAs by Severity

| Severity | Examples | Initial Acknowledgement | Triage & Severity Confirmation | Target Remediation |
|---|---|---|---|---|
| **Critical** | Running a command that the user did not pass | Within **24 hours** | Within **48 hours** | Expedited patch release |
| **High** | Script injection through a value in the HTML report | Within **72 hours** | Within **5 days** | Priority patch release |
| **Medium** | Writing outside of the output folder | Within **72 hours** | Within **7 days** | Scheduled fix release |
| **Low** | Hardening improvements | Within **7 days** | Within **14 days** | Included in next routine update |

---

## Automated Security Controls

This repository runs continuous automated checks to reduce attack surface before code ships:

| Layer | Control |
|---|---|
| **Static Analysis (SAST)** | GitHub CodeQL scans on pull requests, pushes to `main`, and weekly schedule |
| **Secret Prevention** | Gitleaks workflow + GitHub Secret Scanning & Push Protection |
| **Supply Chain** | Dependency Review PR gate (blocking high/critical CVEs & incompatible licenses) + automated Renovate security updates |
| **Runtime Hardening** | Commands run as argument lists without a shell, values are escaped in the HTML report, and the report has no scripts and loads nothing |
| **Website** | Security headers with a content policy that only allows own files. The API Docs page also allows one CDN script, pinned by version and hash |

---

## Scope

### In Scope

- Source code and build/workflow configuration in this repository
- The files that whydiverge writes: traces, journals and reports
- The website at [whydiverge.tanisheesh.in](https://whydiverge.tanisheesh.in)

### Out of Scope

- Vulnerabilities solely in upstream third-party infrastructure (for example GitHub, Vercel or PyPI) — report those directly to the vendor
- What the traced program itself does. `record` and `attribute` run the command you give them, with your permissions
- Traces hold values of local variables, which can include secrets. Treat a recording like a log file
- Social engineering, phishing, or physical attacks
- Unverified scanner output without a concrete, demonstrated exploit or impact

---

## Coordinated Disclosure & Safe Harbor

- **Coordinated Disclosure:** Once a report is confirmed, we coordinate a fix in a private GitHub Security Advisory branch before public disclosure (targeting disclosure within **90 days** or upon patch release, whichever comes first). Reporters are credited in the advisory and release notes unless they prefer anonymity.
- **Safe Harbor:** Security research conducted in good faith under this policy — avoiding access to, modification of, or destruction of other users' data and avoiding service degradation — is considered authorized. We will not pursue legal action against researchers who follow these guidelines.

---

<div align="center">

<h3>Tanish Poddar</h3>

<a href="https://tanisheesh.in"><img src="https://img.shields.io/badge/Website-tanisheesh.in-111111?style=flat-square&logo=googlechrome&logoColor=white" alt="Website"></a>
<a href="https://linkedin.com/in/tanisheesh"><img src="https://img.shields.io/badge/LinkedIn-tanisheesh-0A66C2?style=flat-square" alt="LinkedIn"></a>
<a href="https://github.com/tanisheesh"><img src="https://img.shields.io/badge/GitHub-tanisheesh-181717?style=flat-square&logo=github&logoColor=white" alt="GitHub"></a>
<a href="mailto:hi@tanisheesh.in"><img src="https://img.shields.io/badge/Email-hi%40tanisheesh.in-EA4335?style=flat-square&logo=gmail&logoColor=white" alt="Email"></a>

</div>
