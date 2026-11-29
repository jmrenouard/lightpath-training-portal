# Developer Onboarding and Testing Guide

> **Organization:** LightPath SARL (`https://www.lightpath.fr`,
> `contact@lightpath.fr`).
>
> **Lead Instructor and Author:** Jean-Marie Renouard (Database and DataOps
> Expert, Co-developer of MySQLTuner).
>
> **Scope:** Covers modular PHP 8.3+ architecture (`src/Http/*`, `src/Core/*`,
> `src/Course/*`, `src/Docker/*`, `templates/partials/admin/*`) and CSP rules.
> Also covers the 6-tier test pyramid, `b1`..`b5` suites, Playwright MCP, and
> Git workflow.

---

## 1. Codebase Architecture Overview

`lightpath-training-portal` uses a zero-framework, PSR-4 domain-modular layout
(`LightPath\LMS\` maps to `src/` in [src/bootstrap.php](../src/bootstrap.php)):

```mermaid
flowchart LR
    FC["public/index.php (Front Controller)"] --> HTTP["src/Http/ (AuthController, LearnerController, LabApiController, AdminController)"]
    HTTP --> CORE["src/Core/ (Auth, Security, StorageInterface, JsonStorage, PdoStorage, FeatureManager, AdminService, Gamification)"]
    HTTP --> COURSE["src/Course/ (CourseRepository, MarkdownParser, LmsCatalog, DownloadController)"]
    HTTP --> DOCKER["src/Docker/ (DockerManager, LabSqlRunner, SakilaSeeder)"]
    HTTP --> TPL["templates/layout.php + templates/pages/*.php"]
    TPL --> PART["templates/partials/admin/tab_*.php"]
```

![1. Codebase Architecture Overview diagram 1](assets/diagrams/developer-and-testing-guide-d1.png)

### Module Ownership Map

| Layer / Folder | Modules and Responsibility |
| :--- | :--- |
| **HTTP Dispatch** | [public/index.php](../public/index.php) delegates to `src/Http/{AuthController,LearnerController,LabApiController,AdminController}.php` while keeping route compatibility anchors |
| **Core Security and Persistence** | [Security.php](../src/Core/Security.php), [Auth.php](../src/Core/Auth.php), [StorageInterface.php](../src/Core/StorageInterface.php), [JsonStorage.php](../src/Core/JsonStorage.php), [PdoStorage.php](../src/Core/PdoStorage.php), [FeatureManager.php](../src/Core/FeatureManager.php), [AdminService.php](../src/Core/AdminService.php), [Gamification.php](../src/Core/Gamification.php) |
| **Course Engine and Streaming** | [CourseRepository.php](../src/Course/CourseRepository.php), [MarkdownParser.php](../src/Course/MarkdownParser.php), [LmsCatalog.php](../src/Course/LmsCatalog.php), [DownloadController.php](../src/Course/DownloadController.php) |
| **Container Sandbox and Oracles** | [DockerManager.php](../src/Docker/DockerManager.php), [LabSqlRunner.php](../src/Docker/LabSqlRunner.php), [SakilaSeeder.php](../src/Docker/SakilaSeeder.php) |
| **Templates and Partials** | [templates/layout.php](../templates/layout.php), 16 pages under `templates/pages/`, and [templates/pages/admin.php](../templates/pages/admin.php) loading `templates/partials/admin/tab_*.php` |
| **Self-Hosted Assets** | [public/assets/css/app.css](../public/assets/css/app.css), [public/assets/js/app.js](../public/assets/js/app.js), [public/assets/js/mermaid.min.js](../public/assets/js/mermaid.min.js), `public/assets/slides_cache/`, `public/assets/img/` |

---

## 2. Mandatory Coding and Security Standards

[tests/test_coverage_audit.php](../tests/test_coverage_audit.php) audits all
contributions automatically across these rules:

### 2.1 Zero Inline `style=` and Strict `style-src 'self'` CSP

- **Zero Inline Styles:** Never add `style="..."` attributes in `src/` or
  `templates/`. Portal responses emit `style-src 'self'` without
  `'unsafe-inline'`.
- **Static Styling:** Add utility classes in
  [public/assets/css/app.css](../public/assets/css/app.css), such as
  `.admin-split-grid`, `.table-col-nowrap`, `.lms-qr-verify-svg`,
  `.workbench-subtoolbar`, `.at-risk-badge`, `.integrity-pill-ok`,
  `.integrity-pill-error`, and `.preset-toolbar`.
- **Dynamic Widths and Accents:** Render `data-progress="<?= (int)$pct ?>"` or
  `data-accent="..."` attributes in PHP. Hydrate `el.style.width` on
  `DOMContentLoaded` in [public/assets/js/app.js](../public/assets/js/app.js).
- **Standalone HTML Preview Exception:** Inline static course HTML streams
  served by `DownloadController::streamFile()` emit
  `Security::sendStandaloneDocumentCspHeader()`.

### 2.2 Zero Inline `on*=` Handlers and Zero Inline `<script>` Tags

- **Delegated Events Only:** Never write `onclick=`, `onchange=`, `onsubmit=`,
  or inline `<script>` tags in `templates/`. `script-src` allows only `'self'`
  and the exact SHA-256 hash of `Security::UNLOAD_SHIM_JS`.
- **DOM Hooks:** Use `data-*` attributes (`[data-demo-email]`,
  `[data-filter-table]`, `[data-filter-role-table]`, `[data-bulk-select-all]`)
  bound in [public/assets/js/app.js](../public/assets/js/app.js).

### 2.3 Strict Technical English Source Comments

- Write every PHP, JavaScript, CSS, Python, SQL, and `.mjs` comment and
  docstring in technical English (`0` French comments in source code).
- Keep learner-facing UI labels, Qualiopi forms, and `training_postgresql/`
  course Markdown files in French.

### 2.4 Zero External CDNs and Exclusive LightPath SARL Branding

- Never add external CDN links or third-party vendor branding.
- Maintain WCAG 2.1 AA contrast (`--text-muted`: `#94A3B8` dark, `#475569`
  light), `:focus-visible`, `font-variant-numeric: tabular-nums`, and responsive
  layouts down to `375x812`.

### 2.5 Security, Storage, and Docker Guardrails

- **Mutating Requests:** Always call `Security::verifySameOriginRequest()` and
  `Security::verifyCsrfToken()` on POST forms and `api_*` endpoints.
- **Explicit RBAC `403`:** Return HTTP `403` (never silent `200`) on
  unauthorized roles or disabled features. Check `Auth::isUserActive()` and
  `Auth::canAccessCourse()`.
- **Multi-Tenant Container Boundary:** Keep `$allowSharedFallback = false` on
  student Docker/SQL calls. Allow shared fallback only for staff
  (`$auth->isStaff($currentUser)`) or host CLI (`bin/lab-runner.php`).
- **SQL Sandbox:** Never weaken `LabSqlRunner::stripCommentsAndLiterals()` or
  remove `PGOPTIONS="-c statement_timeout=15000 -c lock_timeout=10000"` or
  `lms_student`.
- **Legacy `file_get_contents()` Invariants:** Read
  [PROJECT-CONTEXT.md](../PROJECT-CONTEXT.md) before refactoring guarded tokens
  in `public/index.php`, `templates/pages/admin.php`, `src/Core/`,
  `src/Course/`, or `src/Docker/`.

---

## 3. Complete Verification and Test Pyramid

Every PR must pass all six verification tiers with zero skipped or relaxed
assertions.

### Tier 1 — Static Syntax and Linting

```bash
# PHP syntax check across config, src, public, templates (including partials), bin, tests
find config src public templates bin tests -name "*.php" -print0 | xargs -0 -n1 php -l

# JavaScript & Playwright E2E syntax check
node --check public/assets/js/app.js
node --check tests/e2e/run_playwright_campaign.mjs
node --check tests/e2e/test_adversarial_challenger.mjs

# Python slide exporter syntax check
python -m py_compile bin/export_slides_cache.py
```

### Tier 2 — Unit and Integration TDD Suite (`tests/run_tests.php`)

```bash
php tests/run_tests.php
# or:
composer test
```

Validates `JsonStorage`, `PdoStorage`, `Auth`, `Security`, `FeatureManager`,
`AdminService`, `MarkdownParser`, `LabSqlRunner` oracles, `DownloadController`,
and documentation integrity.

### Tier 3 — Isolated Ephemeral HTTP Functional Suite (`tests/test_functional_http.php`)

```bash
php tests/test_functional_http.php
```

Starts an isolated `php -S 127.0.0.1:<port>` server using temporary
`LMS_DATA_DIR` and `LMS_DOCKER_FORCE_SIMULATED=1`. Tests real HTTP
GET/POST/API/CSRF/RBAC flows, feature gates, standalone HTML CSP vs portal
`style-src 'self'`, and Lab/Admin APIs.

### Tier 4 — Reflection Coverage and Governance Audit (`tests/test_coverage_audit.php`)

```bash
php tests/test_coverage_audit.php
```

Programmatically checks the repository across six gates:

1. `100.0%` public method reflection coverage across `src/Core`, `src/Course`,
   `src/Docker`, and `src/Http`.
2. `0` prohibited third-party vendor leaks across code and docs.
3. `0` external CDN references across `templates/`, `public/`, `docs/`,
   `README.md`, and `PROJECT-CONTEXT.md`.
4. `0` inline `on*=` attributes, `0` inline `style=` attributes across `src/`
   and `templates/`, and `0` invalid ES `v`-mode `pattern="..."` attributes.
5. `0` non-English source comments across PHP, JS, CSS, Python, and `.mjs`.
6. Strict SHA-256 `script-src` and `style-src 'self'` CSP verification in
   [src/Core/Security.php](../src/Core/Security.php).

### Tier 5 — Adversarial Security and Regression Suites (`B1` through `B5`)

```bash
php tests/test_adversarial_b1.php
php tests/test_adversarial_b2.php
php tests/test_adversarial_b3.php
php tests/test_adversarial_b4.php
php tests/test_adversarial_b5.php
```

Stress-tests `lock_solutions`, certificate checks, 74%/75% exam thresholds,
`PGOPTIONS` injection, SCORM RBAC, OPCO CSV formatting, and open redirects. Also
tests Markdown alerts, countersignatures, `LabSqlRunner` bypasses, session
timeout (`session_idle_ttl` = `7200s`, tested at `14400s`), and Admin tabs.

### Tier 6 — Headless Chrome E2E Campaign (`@playwright/mcp`)

```bash
node tests/e2e/run_playwright_campaign.mjs
node tests/e2e/test_adversarial_challenger.mjs
```

Uses [config/playwright-mcp.config.json](../config/playwright-mcp.config.json)
(restricted to `localhost` and `127.0.0.1`) with isolated `LMS_DATA_DIR`.
Verifies zero console or CSP errors, HTTP 200 across all pages, Lab workbench
flows, and zero overflow at `1440x900`, `768x1024`, and `375x812`.

---

## 4. Local Setup and Git Workflow

1. **Enable Git Hooks After Cloning:**

   ```bash
   git config core.hooksPath .githooks
   ```

   `.githooks/pre-commit` blocks commits on `main` and runs
   `php tests/run_tests.php`. `.githooks/pre-push` blocks pushes to `main`.
2. **Cache Isolation Hygiene:** Set a fresh temporary `LMS_DATA_DIR` before
   running local HTTP or Playwright scripts so shared
   `storage/data/parsed_cache` stays clean.
3. **Mandatory 9-Step English GitHub Lifecycle:** `gh issue create`, dedicated
   branch (`feat/...`, `fix/...`, `docs/...`), 100% test pass, selective
   `git add`, English Conventional Commit, `git push -u origin <branch>`,
   `gh pr create`, `/ponytail-review` + `gh pr merge`, and
   `gh issue close --comment "..."`.
