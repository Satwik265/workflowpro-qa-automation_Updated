# Architecture and Operational Design

## Execution flow

```mermaid
sequenceDiagram
  participant CI as Developer / CI
  participant P as pytest fixture layer
  participant API as WorkFlow Pro API
  participant UI as Local Playwright or BrowserStack
  participant R as Reports

  CI->>P: select environment, tenant, role and target profile
  P->>API: POST /projects (tenant header + idempotency key)
  API-->>P: canonical project ID
  P->>UI: login to owner tenant
  UI-->>P: dashboard readiness signals
  P->>UI: assert project representation
  P->>API: GET project as other tenant
  API-->>P: 403 or 404
  P->>UI: fresh context, other-tenant login, assert card absent
  P->>API: DELETE project in owner tenant
  P->>R: logs, screenshot/report/session result
```

## Test pyramid and execution policy

| Tier | Purpose | Trigger | Expected duration | Example |
| --- | --- | --- | --- | --- |
| Unit | Validate framework/data transformation logic without a browser. | Every PR | Seconds | Settings, project response parsing. |
| API | Validate service behavior/negative authorization contracts. | Every PR when staging is available | Minutes | Project CRUD, 403/404 isolation. |
| UI smoke | Validate critical user journeys in one representative browser. | PR or pre-merge | Minutes | Login to ready dashboard. |
| Integration | Prove API-created state renders correctly in UI. | Pre-merge/release | Minutes | Project creation flow. |
| Cross-platform | Detect browser/device rendering/runtime issues. | Manual release/nightly | Minutes to tens of minutes | Android/iOS and desktop BrowserStack profiles. |

The execution policy follows risk, not tool enthusiasm. Run the small tests frequently; spend cloud concurrency where customer/browser risk or historical defect concentration justifies it.

## Observability contract

```mermaid
flowchart LR
  F[Test failure] --> SS[Full-page screenshot]
  F --> L[Framework log]
  F --> J[JUnit XML]
  F --> H[HTML report]
  F --> B[BrowserStack video / console / network]
  SS --> A[GitHub artifact]
  L --> A
  J --> A
  H --> A
  B --> D[BrowserStack dashboard]
```

Every failure should identify test name, environment, browser/device profile, tenant key (not personal data), status code/action, timestamp, and relevant artifact URL. Do not log tokens, passwords, TOTP codes, full request payloads, or customer content.

## Quality gates

1. Pull request: compilation plus isolated unit suite.
2. Pre-merge: one representative smoke/integration run when staging credentials are available.
3. Release candidate: defined desktop/mobile risk matrix and API authorization checks.
4. Nightly: expanded version/locale/network matrix, test-data reconciliation, flake analysis.

A failure should block the appropriate gate unless it is placed in a time-boxed quarantine with an owner, defect link, risk assessment, and expiry. Quarantine is a visibility mechanism, not deletion of the test.

## Security boundaries

The framework uses separate users and browser contexts for company1/company2. It verifies that cross-tenant direct project reads are rejected and that a project card is absent after a fresh login to the other tenant. This catches two different classes of defect: backend authorization failure and frontend cache/routing/filtering leakage.

For a production suite, add list, search, deep-link, attachment, export, notification, audit-log, WebSocket, and background-job authorization coverage. A passing dashboard list alone is not proof of tenant isolation.
