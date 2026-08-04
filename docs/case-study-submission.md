# QA Automation Engineering Case Study Response

## Executive summary

This submission treats WorkFlow Pro as a security-sensitive, multi-tenant SaaS product rather than a collection of independent web pages. The implementation makes tests deterministic by waiting on observable application state, creates data through the API for speed and control, and proves authorization at both API and UI layers. It is designed to be run locally during development and on BrowserStack in a cost-managed CI matrix.

## Assumptions and constraints

| Area | Assumption | Why it is reasonable / impact |
| --- | --- | --- |
| Environment | Tests run against an isolated staging environment, never an uncontrolled production tenant. | API creation, screenshots, and MFA need safe non-production data. |
| UI contract | Product teams expose stable `data-testid` attributes for test-critical controls. | Text/CSS selectors are implementation details and cause avoidable flakiness. |
| API contract | `POST /projects` supports an `Idempotency-Key`; read access to another tenant returns 403 or 404. | Prevents duplicate project creation and defines a fail-closed authorization assertion. |
| Identity | Dedicated least-privileged users exist per tenant/role; their secrets live in a secret manager. | Avoids shared human accounts, lockouts, and committed credentials. |
| MFA | A test account may use a controlled TOTP secret or a supported non-production test authentication mechanism. | The framework will not bypass MFA or scrape real email/SMS inboxes. |
| Consistency | Dashboard updates can be asynchronous but become visible within the stated UI timeout/SLO. | The test waits for relevant UI state rather than hiding an unbounded delay. |
| Mobile | BrowserStack's supported current Android/iOS device set is the source of truth at execution time. | Device names and support availability change; profile review is a release activity. |

---

# Part 1 - Debugging flaky Playwright tests

## Flakiness audit

| Original pattern | Why it flakes | Production correction |
| --- | --- | --- |
| Manually creating `sync_playwright`, browser and page inside every test | Duplicates lifecycle policy, lacks configured artifacts, and can leak resources after an exception. | Use pytest/pytest-playwright fixtures with a single lifecycle and failure hooks. |
| `page.goto()` with no readiness contract | `goto` only proves a navigation milestone; JavaScript may still be hydrating or redirecting. | Navigate with `domcontentloaded`, then wait for page-specific user-visible signals. |
| CSS/ID selectors such as `#login-btn` and `.welcome-message` | Easily broken by styling/refactors; may match a hidden duplicate. | Agree a semantic `data-testid` selector contract with development. |
| Click and immediately assert `page.url == ...` | The redirect and client-side route have not necessarily completed. Exact URL also breaks on trailing slash, locale, or query parameters. | Use `expect(page).to_have_url(regex)` then verify the ready dashboard. |
| `is_visible()` used as a one-off Boolean assertion | It does not retry as a web-first assertion and captures no useful timing intent. | Use Playwright `expect(locator).to_be_visible(timeout=...)`. |
| No 2FA branch | MFA-enabled accounts stop at a challenge, making results account-dependent. | Detect an explicit MFA challenge and use a test-only TOTP/session mechanism; fail clearly if it is not configured. |
| Listing `.project-card` immediately after login | The cards may not have arrived from an API/cache, and an empty list causes a false pass. | Wait for dashboard readiness, require at least one card, then assert the tenant ID of every card. |
| Checking display text for `Company2` | Tenant data could be renamed, localized, or have text collisions. It tests presentation, not isolation. | Assert canonical `data-tenant-id` values and independently enforce API 403/404 in Part 3. |
| Hard-coded credential and tenant values | Unsafe, non-rotatable, can be locked out, and cannot safely run across environments. | Environment/secrets-backed dedicated identities. |
| No viewport/browser policy | Responsive layouts, WebKit/Firefox behavior, and headless resources differ in CI. | Use explicit local viewport defaults and a BrowserStack desktop/mobile matrix. |
| No diagnostics | A CI failure cannot be triaged from an assertion alone. | Capture screenshot, test-run log, JUnit/HTML results, and BrowserStack remote diagnostics. |
| No cleanup / `finally` protection | Browser closure and later test isolation can be affected by an intermediate failure. | Fixtures own teardown; data cleanup sits in a `finally` path. |

## Why CI/CD fails while local passes

CI changes both timing and state. Shared runners have lower or variable CPU/network capacity, run headless, execute in parallel, and start without a developer's cached cookies/service-worker data. The original test races the asynchronous redirect and dashboard fetch; a fast local machine can make that race appear stable.

CI also exposes differences that a laptop may hide: viewport-driven DOM variants, browser-engine differences, DNS/proxy latency, rate limits, clock skew around MFA codes, shared mutable tenant data, and missing environment secrets. The correct response is not to add a long `sleep` or a global retry. It is to make the expected state observable, remove shared state, normalize the execution configuration, and preserve diagnostics when a genuine defect remains.

## Corrected implementation

The runnable replacement is [`tests/e2e/test_login_resilient.py`](../tests/e2e/test_login_resilient.py). Its important behaviors are:

1. `LoginPage.open_for()` waits for the visible login form, not merely a loaded document.
2. `LoginPage.login()` handles an explicit MFA challenge only when the application presents it; it never silently attempts to bypass MFA.
3. `expect(page).to_have_url()` waits through the redirect without asserting a brittle exact string.
4. `DashboardPage.wait_until_ready()` requires the dashboard heading, loading indicator to be hidden, and project list to be visible. These are application-specific readiness signals.
5. Tenant coverage fails if the list is empty, then checks the canonical `data-tenant-id` value on all visible cards.

### Reliability policy

The suite may use a single targeted rerun during diagnosis, but it does not make reruns part of the normal pass condition. A retry can reduce transient infrastructure noise; it cannot establish product correctness. Any retry-pass result should be tagged, triaged, and either fixed, quarantined with an owner/expiry, or removed from a deployment gate.

---

# Part 2 - Scalable automation framework design

## Architecture

```mermaid
flowchart TB
  C[Typed Settings + secrets] --> X[pytest fixtures]
  X --> T[Tests: intent and assertions]
  T --> AP[API client layer]
  T --> PO[Page Object layer]
  AP --> API[REST services]
  PO --> EX{Execution adapter}
  EX --> L[Local Playwright]
  EX --> BS[BrowserStack CDP]
  L --> UI[Web application]
  BS --> UI
  X --> EV[Logs, screenshots, JUnit/HTML]
  BS --> BE[BrowserStack video, console, network logs]
```

This is a deliberately small hexagonal boundary: tests are not coupled to whether a browser is local or remote, and application operations are not coupled to raw HTTP or selectors.

## Folder structure and responsibility

| Location | Responsibility |
| --- | --- |
| `config/` | Immutable typed settings, tenant map, and environment validation. |
| `fixtures/` | Test-user model plus pytest lifecycle/configuration fixtures. |
| `pages/` | Reusable UI actions, locator ownership, and page readiness rules. |
| `api/` | Domain-oriented clients and typed response models; no raw `requests` in tests. |
| `browserstack/` | Profiles, direct Playwright connection and remote session status reporting. |
| `tests/e2e/` | Authentication/UI behavior, including Part 1. |
| `tests/integration/` | Full API-to-UI journeys including Part 3. |
| `tests/unit/` | Fast tests of framework contracts with no browser/application dependency. |
| `utils/` | Cross-cutting non-business helpers such as safe logging and unique names. |
| `data/` | Versioned non-secret schemas and sample data contracts. |
| `.github/workflows/` | Quality and remote execution policy as code. |

## Configuration management

`Settings.from_env()` is the only entry point for environment wiring. It loads local `.env` values without overriding CI values, validates the target, requires `{tenant}` in the UI template, and supplies timeouts/artifact locations. Test code receives `settings` through a fixture rather than calling `os.getenv` itself.

The tenant map is explicit (`company1`, `company2`) and is passed to every API request as `X-Tenant-ID`. User identities derive their variable name from `(tenant, role)` and skip with a precise explanation if not configured. This is safer than a plausible default password.

For local execution, pytest-playwright selects Chromium, Firefox, or WebKit. For remote execution, the `target_page` fixture switches to a BrowserStack CDP browser session. The test body is unchanged. Mobile behavior is evaluated by rerunning the same integration journey with `android_chrome` and `ios_safari`, avoiding two independent implementations of one business rule.

## Design choices and trade-offs

| Decision | Why | Trade-off / mitigation |
| --- | --- | --- |
| API creates data, UI verifies it | Faster, less brittle setup and stronger API/UI integration signal. | Requires a safe test API and cleanup; `api_created_project` owns both. |
| Page objects do actions/readiness, tests assert business rules | Central selector maintenance while preserving readable tests. | Do not hide all assertions in pages; test assertions remain visible. |
| `data-testid` selectors | Stable across visual/localization changes. | Requires a developer contract and selector review. |
| Direct BrowserStack connection | Framework behavior is explicit and no hidden SDK abstraction is required. | Need profile upkeep; `browserstack.yml` is provided as an optional SDK path. |
| Small PR matrix; broad manual/nightly matrix | Controls cloud device spend and feedback time. | A missed edge browser is possible; schedule release/nightly matrix and inspect defect history. |
| Explicit product readiness | Eliminates timing races without wasteful sleeps. | Each critical page needs a maintained readiness contract. |
| MFA supported, not disabled | Tests the authentic flow and avoids a security exception. | TOTP secret has sensitive handling requirements; prefer a supported test-session API for most non-auth coverage. |
| No blanket retry | Prevents masking defects and false greens. | Teams must triage transient failures; reporting provides the evidence. |

## Missing requirements to resolve before production rollout

1. What are the environment topology, tenant provisioning/deprovisioning APIs, data retention rules, and who owns reset failures?
2. What is the authoritative OpenAPI schema, rate limit, idempotency contract, eventual-consistency SLO, and authorization response contract (403 versus 404)?
3. Which browsers, versions, devices, locales, time zones, screen readers, and accessibility conformance level are actually supported?
4. Which roles/permissions and feature flags form the minimal risk-based matrix? Are permissions additive or restrictive?
5. Is there a supported non-production authentication/session bootstrap API? Which MFA providers and recovery flows must be covered?
6. May tests access third-party integrations, and is there a sandbox/mocking strategy for each (email, billing, webhooks, SSO)?
7. What test tiers gate PRs, deployments, releases, and incident recovery? What duration, flake rate, and pass-rate SLOs apply?
8. What are the PII/tenant-data classification, screenshot/video retention, secret rotation, and audit requirements?
9. What concurrency does BrowserStack provide, what budget applies, and should local tunnel use be allowed?
10. Where should results, traces, logs, quarantines, ownership, and trend metrics be surfaced?

## SOLID application

- **Single responsibility:** `ProjectsClient` handles project HTTP operations; `LoginPage` handles login interactions; fixtures manage lifecycle.
- **Open/closed:** add a tenant, role, page, endpoint, or BrowserStack profile without rewriting existing tests.
- **Liskov/interface discipline:** `target_page` exposes the same Playwright `Page` behavior for local and remote drivers.
- **Interface segregation:** test code asks for the focused `api_client`, `owner_user`, or `target_page` fixture, not a god-object context.
- **Dependency inversion:** tests depend on domain abstractions and fixture-provided configuration, not hard-coded infrastructure details.

---

# Part 3 - API + UI integration test

## Implementation

The executable answer is [`tests/integration/test_project_creation_flow.py`](../tests/integration/test_project_creation_flow.py). It implements the requested sequence:

1. `ProjectsClient.create_project()` sends `Authorization`, `X-Tenant-ID`, correlation ID, and idempotency key, then validates the typed response.
2. The owner signs in to the owner tenant and the dashboard waits until ready before asserting project ID, name, and status.
3. CI reruns exactly the same business journey on BrowserStack Android and iOS profiles. Mobile runs additionally require the mobile project list to be visible.
4. The project read is attempted in company2. Only HTTP 403/404 is an acceptable result.
5. A fresh browser context signs in as company2 and asserts the exact project card is absent. Fresh context matters: it prevents cookies/cache from the owner session producing a false isolation signal.
6. Fixture teardown deletes the created project even if any UI/security assertion fails.

## Test-data management

Project names include UTC time and a UUID suffix (`qa-project-...`) to avoid collisions under xdist or cloud parallelism and make cleanup/searchable logs straightforward. The test creates the minimum object through the API, never reuses a shared named project, and records the project ID in logs/reports indirectly through test output only when organizational data policy allows it.

The next maturity step is an API-backed test-data service that provisions a disposable tenant, identities, and role grants per worker. Shared staging tenants can still leak feature flags, rate limits, and leftover data even when individual projects are unique.

## Authentication and secrets

Secrets are read from the environment and are absent from assertions, logging, and source control. MFA is deliberately handled as an explicit challenge. For a large suite, UI authentication should be tested in a few focused journeys; most tests should create a short-lived authenticated `storage_state` through a supported, auditable non-production session API. That reduces run time and prevents MFA/identity-provider availability from obscuring unrelated product failures.

## Cleanup, resilience, and edge cases

| Risk | Handling in this submission | Follow-up if product behavior differs |
| --- | --- | --- |
| API network/5xx on reads | Bounded retry with exponential backoff for safe reads only. | Confirm SLO, retry-after behavior, and observability. |
| POST response lost after server success | Unique `Idempotency-Key`; no blind mutation retry. | Add an idempotency lookup/contract test. |
| Slow asynchronous UI projection | Explicit dashboard loading/visible-list expectations. | Define a projection SLO; use bounded polling on an API state endpoint if necessary. |
| Cleanup fails | `finally` makes cleanup best-effort and the error remains visible. | Persist orphan IDs to a controlled cleanup queue/job. |
| Another-tenant data leak | API expects 403/404 and UI starts a new context. | Add negative list/search/export/download/WebSocket coverage. |
| Mobile responsive regression | Same journey runs on real remote Android/iOS profiles. | Add orientation, touch target, offline/slow-network, and native wrapper coverage as applicable. |
| Duplicate/unknown project status | Typed response parser rejects missing contract fields. | Add JSON Schema/OpenAPI contract validation and versioning. |
| Clock edge at TOTP boundary | TOTP is generated immediately before submit. | Prefer test-session bootstrap for CI; monitor clock skew. |

## Reporting, logging, and scalability

Each API call logs method, path, tenant key, and status - never authorization headers or request bodies. A failed UI test captures a full-page screenshot before teardown; CI stores JUnit/HTML artifacts; BrowserStack adds remote network/console/video diagnostics. The session name is the pytest node ID, making a cloud failure traceable to a test.

Use `pytest-xdist` for independent unit/API tests and shard remote tests by risk area/profile while respecting BrowserStack concurrency. Avoid parallelizing tests that mutate the same tenant feature flag, inbox, or global configuration. Measure total duration, rerun rate, first-pass rate, quarantine count/age, and top failure signatures; scale only after test-data isolation is credible.

---

# Risks and future improvements

The main risk in any take-home framework is creating an impressive but unmaintainable amount of abstraction. This project intentionally starts with a small set of visible contracts. I would next prioritize, in order: supported session bootstrap/test-data provisioning, OpenAPI schema contracts, selector ownership checks in component PRs, observability/trend dashboards, accessibility/visual testing, and a carefully curated risk-based cross-device matrix.

I would not add random retries, hard waits, a generic `BaseTest` god class, CSS-selector fallback chains, or a huge always-on device matrix. Those are common ways a suite can look comprehensive while becoming slow, noisy, and hard to trust.
