# WorkFlow Pro QA Automation Case Study

A production-minded Python automation framework for a multi-tenant B2B SaaS product. It answers all three sections of Bynry's QA Automation Engineering case study with runnable Playwright, pytest, API, BrowserStack, and GitHub Actions components.

> Scope note: WorkFlow Pro endpoints and UI contracts were not provided. The test code is intentionally executable against a configured non-production environment, but it does not fabricate results or embed credentials. Assumptions and the needed application contracts are explicit in [the case-study response](docs/case-study-submission.md).

## Highlights

- Page Object Model with a stable `data-testid` selector contract.
- API-first test data creation, unique parallel-safe names, and guaranteed cleanup.
- MFA-aware login support without committing passwords or TOTP secrets.
- Tenant isolation asserted at both API and UI layers.
- Local Playwright plus a direct BrowserStack Playwright/CDP path for desktop and real mobile-device profiles.
- CI quality gate, a manually-dispatched cost-controlled remote matrix, JUnit/HTML reporting, and artifacts on failure.

## Quick start

```bash
git clone <your-repository-url>
cd workflowpro-qa-automation
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
playwright install
copy .env.example .env  # macOS/Linux: cp .env.example .env
```

Populate `.env` with dedicated **staging** identities and tokens. Do not point this suite at production until a specific production-testing policy, data classification review, and approval exist.

## Running tests

Run fast tests that require no application credentials:

```bash
pytest tests/unit
```

Run the local Chromium login smoke test:

```bash
pytest tests/e2e/test_login_resilient.py -m smoke --browser chromium --headed
```

Run the API-to-UI integration journey locally:

```bash
pytest tests/integration -m integration --browser chromium \
  --html=reports/local-report.html --self-contained-html
```

Run the same business journey on BrowserStack Android or iOS:

```bash
pytest tests/integration -m integration \
  --execution-target=browserstack --bs-profile=android_chrome

pytest tests/integration -m integration \
  --execution-target=browserstack --bs-profile=ios_safari
```

For a short-lived retry during an investigation only, use `--reruns 1`. Retries are intentionally not enabled globally: a test that passes only on retry is a signal to investigate, not a green quality result.

## Environment variables

| Variable | Purpose | Required for |
| --- | --- | --- |
| `WORKFLOWPRO_API_BASE_URL` | Staging API origin | API/integration |
| `WORKFLOWPRO_UI_URL_TEMPLATE` | Tenant URL pattern containing `{tenant}` | UI/integration |
| `WORKFLOWPRO_API_TOKEN` | Least-privilege API token | API/integration |
| `WORKFLOWPRO_COMPANY1_ADMIN_EMAIL/PASSWORD` | Owner test identity | Login/integration |
| `WORKFLOWPRO_COMPANY2_EMPLOYEE_EMAIL/PASSWORD` | Isolated-tenant identity | Tenant isolation |
| `*_TOTP_SECRET` | Test-only TOTP secret, when MFA applies | MFA-protected users |
| `BROWSERSTACK_USERNAME/ACCESS_KEY` | BrowserStack account credentials | Remote execution |
| `BROWSERSTACK_BUILD` | Dashboard build grouping | Remote execution |

The `.env.example` file is the authoritative template. In CI, provide values through GitHub environment secrets, not repository variables or committed files.

## Project structure

```text
api/                 Domain-oriented HTTP clients and typed API models
browserstack/        Remote device profiles, connection/session reporting, SDK sample YAML
config/              Typed settings and tenant definitions
data/                Versioned, non-secret data contracts
fixtures/            Identity model and reusable pytest fixtures
pages/               Page Object Model and deterministic readiness checks
tests/e2e/           Part 1 resilient UI tests
tests/integration/   Part 3 API -> UI -> tenant-boundary journey
tests/unit/          Fast framework contract tests
utils/               Logging and parallel-safe test-data naming
docs/                Case-study response, architecture, interview preparation
.github/workflows/   Quality gate and BrowserStack matrix
```

## Design

Tests state business intent; page objects own selectors and user interactions; API clients own HTTP behavior; fixtures own lifecycle and environment wiring. This separation avoids a common failure mode where UI test bodies contain raw selectors, credential handling, test data creation, and assertions all at once.

```mermaid
flowchart LR
  T[pytest test] --> F[fixtures: config, identity, lifecycle]
  T --> A[ProjectsClient]
  T --> P[Page objects]
  A --> API[WorkFlow Pro API]
  P --> R{execution target}
  R --> L[Local Playwright]
  R --> B[BrowserStack Playwright]
  L --> UI[Web UI]
  B --> UI
  F --> O[Logs, screenshots, reports]
```

The detailed rationale, trade-offs, threat model, requirements questions, and future roadmap are in [docs/case-study-submission.md](docs/case-study-submission.md).

## BrowserStack setup

1. Create restricted BrowserStack credentials and save them in the CI environment's secrets.
2. Set `BROWSERSTACK_USERNAME` and `BROWSERSTACK_ACCESS_KEY` locally only when needed.
3. Start with `chrome_win11`; use the full matrix for a release candidate or scheduled run.
4. Select current supported device/browser pairs in `browserstack/profiles.py` before each release; provider support changes over time.

The direct connection adds a unique session name, build name, console/network diagnostics, and final pass/fail status. `browserstack/browserstack.yml` is included as an optional SDK configuration reference, while the executable default uses direct Playwright/CDP so the runtime behavior stays visible in the repository.

## GitHub Actions

Every pull request runs compilation and isolated unit tests. BrowserStack integration is intentionally manual and has a two-session concurrency cap. That gives rapid, inexpensive PR feedback while preserving a clearly auditable release matrix.

Configure the `qa-staging` GitHub Environment with the variables listed above, require appropriate reviewers, and retain BrowserStack/video artifacts according to the organization's data-retention policy.

## Reporting and failure evidence

- `reports/logs/test-run.log` records structured, secret-safe framework logs.
- A full-page screenshot is captured before teardown when a UI test fails.
- HTML and JUnit reports can be generated with `pytest-html` and `--junitxml`.
- BrowserStack sessions add video, console, network, and command-level debugging for remote failures.

No sample screenshot is committed because the application URL and data were not supplied. The framework generates evidence only from the configured environment, avoiding accidental PII or tenant-data disclosure in the repository.

## Code quality rules

- No `time.sleep()` in tests; waits bind to a business-visible readiness signal.
- No hard-coded tenants, credentials, or real data in test bodies.
- No broad `except Exception: pass` or globally hidden retries.
- Mutating API calls have an idempotency key; cleanup is in a `finally` path.
- Selector changes are treated as an application contract change and reviewed with the feature.

## Future improvements

- Add contract tests generated from OpenAPI and consumer-driven API schema validation.
- Provision isolated tenants/users through a test-data service rather than shared accounts.
- Create authenticated `storage_state` through a supported test-session API for non-auth tests.
- Add visual-regression baselines and accessibility scans after defining an accessibility standard.
- Publish Allure trends and quarantine analytics with owner/SLA metadata.
- Add ephemeral-environment discovery and BrowserStack Local only when the application is not internet-reachable.

## Submission companion files

- [Case study response](docs/case-study-submission.md)
- [Architecture and operational design](docs/architecture.md)
- [Interview preparation guide](docs/interview-preparation.md)
- [Professional submission-form copy](docs/submission-form-copy.md)
