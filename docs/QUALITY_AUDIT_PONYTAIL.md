# Quality Audit and Ponytail Remediation Ledger

> **Scope:** Authoritative record of the `/ponytail-audit` and `/dev-team`
> 7-axis audit on `feat/issue-39-ponytail-audit-7-axes` and Issue `#41` deep
> 7-axis iterations. Preserves `Qualiopi` and exclusive LightPath SARL branding
> (`0` third-party brand leaks).
>
> **Load Baseline:** Classroom cohorts of 1 trainer and 10–30 concurrent
> learners during live workshops, plus shared PHP hosting without Docker.

```mermaid
flowchart LR
    A1["1. Security & CSP"] --> A2["2. Docs & Portal"]
    A2 --> A3["3. Modularity & Flags"]
    A3 --> A4["4. Admin Richness"]
    A4 --> A5["5. Container Ops"]
    A5 --> A6["6. UI & Zero-Inline CSS"]
    A6 --> A7["7. Coverage & E2E QA"]
    A7 -->|"Iteration Sign-Off"| GATE["0 P0 / 0 Deferred Items"]
```

![Quality Audit and Ponytail Remediation Ledger diagram 1](assets/diagrams/quality-audit-ponytail-d1.png)

---

## 1. Iteration 1 Audit Baseline and Measured Metrics

Static inspection in Iteration 1 measured this repository baseline:

| Metric | Iteration 1 Baseline | Target State |
| :--- | :---: | :--- |
| PHP source syntax (`php -l`) | `42` PHP files (`0` errors) | `0` lint errors across all PHP files |
| JS/MJS syntax (`node --check`) | `3` JS/MJS files (`0` errors) | `0` syntax errors (`app.js` + E2E runners) |
| External CDN / third-party leaks | `0` CDN, `0` third-party tokens | Strictly `0` |
| French source comment lines | `514` lines across `32` files | `0` French comments in source code (`AGENTS.md`) |
| Inline `style=` attributes | `616` across `21` PHP files | Consolidated into CSS utility classes |
| Inline `on*=` / `<script>` blocks | `10` handlers / `6` `<script>` blocks | Delegated listeners in `app.js` for strict CSP |
| Dark `--text-muted` contrast (`#64748B`) | `3.96:1` (`#0B1120`), `3.75:1` (`#0F172A`), `3.07:1` (`#1E293B`) | WCAG AA `>= 4.5:1` (`#94A3B8` dark / `#475569` light) |
| Light `--text-muted` contrast (`#64748B`) | `4.34:1` (`#F1F5F9`) | WCAG AA `>= 4.5:1` |
| Source-grep test invariants | `56` `file_get_contents()` checks (`46` `run_tests.php`, `10` `b1..b5`) | Preserved or migrated cleanly to HTTP tests |
| Engineering docs (`PROJECT-CONTEXT.md`, `docs/`) | Missing (`README.md` `56` lines) | Complete 9-document baseline suite |

---

## 2. Iteration 1 `/ponytail-audit` Ranked Findings (20 Items)

### Must Fix (P0)

1. **Web SQL Blacklist and `statement_timeout` Bypass as `postgres` Superuser**
   (`src/Docker/LabSqlRunner.php:54-85`)
   - **Issue:** Student queries ran as `postgres` superuser, allowing
     `COPY ... FROM PROGRAM`, `pg_read_file()`, `\g |cmd`, `\lo_export`, and
     `set_config('statement_timeout', '0', false)`.
   - **Fix:** Run untrusted queries as `lms_student` with `psql -X`, expand
     backslash blocks (`\g`, `\lo_*`), and block `set_config()`, `ALTER SYSTEM`,
     `ALTER USER`/`ROLE`, `SET ROLE`, and filesystem functions.
2. **`inspectDatabaseSchema()` Breaks JS Schema Explorer Contract**
   (`src/Docker/LabSqlRunner.php:372-407`, `public/assets/js/app.js:927-935`)
   - **Issue:** PHP returned an associative map `'tables' => ['film' => [...]]`,
     while `app.js` expected `Array.isArray(data.tables)` and `data.source`.
   - **Fix:** Return `'source'` and an indexed array of
     `['schema', 'table', 'est_rows', 'columns']` objects.
3. **Lab Solution Runner Key Mismatch (`steps_count` vs `steps_executed`)**
   (`src/Docker/LabSqlRunner.php:259`, `public/assets/js/app.js:1003`)
   - **Issue:** PHP returned `'steps_count'` while `app.js` read
     `data.steps_executed`.
   - **Fix:** Return both `'steps_executed'` and `'steps_count'` in PHP.
4. **Docker Password Mismatch and Shared-Cluster False Positive**
   (`config/app.php:35`, `src/Docker/DockerManager.php`, `lab_view.php`)
   - **Issue:** Config used `'postgres'`, while code and UI hardcoded
     `'postgres_master_pw'` and reported `'running' => true` from shared
     `pg_formation_primary`.
   - **Fix:** Align via `DockerManager::getDefaultPassword()` and keep
     `'running' => false` unless `lp_pg18_user_<id>` is active.
5. **Blocking `@exec()` Docker/WSL2 Calls Without Timeouts or Quotas**
   (`src/Docker/DockerManager.php`, `src/Docker/LabSqlRunner.php`)
   - **Issue:** Synchronous `@exec()` had no timeout, and `docker run` lacked
     resource caps.
   - **Fix:** Use non-blocking `proc_open()` (`execCommandWithTimeout`), honor
     `LMS_DOCKER_FORCE_SIMULATED=1`, and apply `--memory=1g --cpus=1.0
     --pids-limit=256 --security-opt=no-new-privileges --restart=no` plus
     `max_containers` (`40`).
6. **Auth and RBAC Bypasses**
   (`public/index.php`, `src/Core/Auth.php`, `templates/layout.php`)
   - **Issue:** Unchecked `$_POST['role']`, password changes without
     `current_password`, forged quiz scores, session-only throttle, unenforced
     `enrolled_courses`, and HTTP 200 on unauthorized calls.
   - **Fix:** Validate `Auth::VALID_ROLES`, add `Auth::changePassword()`,
     require quiz `answers` (`400`), persist throttles, add `DUMMY_BCRYPT_HASH`,
     enforce `Auth::canAccessCourse()`, and return HTTP `403`. Preserve
     `'pwd12345'` minimum length `6` in `Auth::registerUser()` with
     `test_adversarial_b5.php`.
7. **Trainer Sees Admin Forms and Plaintext Password Default**
   (`templates/pages/admin.php`, `public/index.php`)
   - **Issue:** Trainers saw Create User (pre-filled `LightPath2026!`), CSV
     import, Courses, Audit, and System forms. Cohort `Reset` had no confirm.
   - **Fix:** Restrict `users`, `courses`, `audit`, and `system` to
     `$auth->isAdmin()`, use `type="password"`, and add confirmation dialogs.
8. **UTF-8 SQL Mojibake via `atob()` in Lesson Code Fences**
   (`src/Course/MarkdownParser.php:614`, `public/assets/js/app.js:654`)
   - **Issue:** Raw `atob(b64)` corrupted French accents in UTF-8 SQL.
   - **Fix:** Decode Base64 bytes using `TextDecoder` and `Uint8Array`.

### Should Fix (P1)

9. **Brittle `file_get_contents()` Test Locks vs Untested APIs:** Added HTTP,
   contract, RBAC, and container checks while keeping legacy test anchors.
10. **Monolithic Controller and Hardcoded Counters:** Added
    `config/features.php` (`FeatureManager`), `AdminService`, normalized
    `'module_filter'`, and dynamic course counters.
11. **Minimal Sakila Stub and Missing `pgbench`:** Created `SakilaSeeder` (12+
    Sakila tables, 1,000-row `pgbench`, `lms_student`) and `bin/lab-runner.php`
    operational commands.
12. **Admin Console Gaps:** Added `AdminService::computeCohortKpis()`,
    search/role filters, enrollment and progress resets, course toggle/delete,
    audit CSV export, and System Health UI.
13. **`514` French Source Comments and Missing Docs:** Translated all source
    comments to English and added `PROJECT-CONTEXT.md`, `docs/*.md`, and
    `README.md`.
14. **WCAG AA Contrast and Accessibility Failures:** Upgraded `--text-muted`
    (`#94A3B8` dark, `#475569` light), added `:focus-visible`, reduced-motion
    CSS, skip link, and semantic labels.
15. **`616` Inline Styles, Inline Handlers, and Mobile Layout:** Extracted CSS
    classes, bound delegated JS listeners, collapsed sidebars at `<= 1024px`,
    and fixed `375px` grid stacking.
16. **Duplicated Inline Parser and `clearCatalogCache()`:** Shared helpers
    and returned deleted file count (`int`) from `clearCatalogCache()`.

### Nice to Have (P2)

17. **Non-Atomic `copy()` and Default Secrets:** Added `rename()` retry backoff
    and System Health secret warnings.
18. **Optimistic Docker Status Cache:** Default uncached status to
    `'not_checked'` with `'primary_cluster_running' => false`.
19. **Dual SCORM Builders and 250-Entry Audit Cap:** Raised active audit cap to
    `1,000` with monthly `audit_logs_YYYYMM` rotation.
20. **`PdoStorage` Silent Failures:** Log write errors via `error_log()` and
    expose `getLastError(): ?string`.

---

## 3. Iteration 1 `/dev-team` 4-Role Synthesis

| Perspective | Key Observations and Blocking Concerns |
| :--- | :--- |
| **PM** | Broken Lab feedback (`0 table(s)`, `0 bloc(s)`, `postgres_master_pw` mismatch), trainer tab confusion, and hardcoded PG18 counts hurt live workshops |
| **Architect** | Superuser `psql`, shared container fallback, blocking `@exec()`, and 867-line `index.php` required isolation and lean services (`FeatureManager`, `AdminService`, `SakilaSeeder`) |
| **Developer** | `56` `file_get_contents()` checks, `'pwd12345'`, Windows/WSL2 quirks, `514` French comments, and `616` inline styles required disjoint file waves |
| **QA** | Negative HTTP branches, RBAC 403s, and `375px` layout needed automated PHP and Playwright (`1440x900`, `768x1024`, `375x812`) coverage |

### Key Decisions Adopted

1. Keep `admin.php` entry point with `$auth->isAdmin()` gating on `users`,
   `courses`, `audit`, and `system`, leaving `cohort`, `qna`, and `docker` for
   trainers.
2. Keep legacy `file_get_contents()` markers intact while expanding HTTP, API,
   and E2E test suites.
3. Add `config/features.php`, `FeatureManager`, `AdminService`, and
   `SakilaSeeder` with strict English code comments.

---

## 4. Remediation Roadmap and Wave Execution Plan

| Wave | Agents | Scope and Owned Files |
| :--- | :--- | :--- |
| **Wave 1** | `auditor` | Read-only 7-axis `/ponytail-audit` + `/dev-team` synthesis (Complete — Board `#3`) |
| **Wave 2** | `sec-core`, `containers-labs`, `admin-ui`, `docs-author` | Parallel slices: Security and Core, Docker and Sakila Sandbox, Admin/Course/UI, and 9-doc Engineering Suite |
| **Wave 3** | `qa-verifier` | Expand `tests/`, run `run_tests.php`, `b1..b5`, Playwright E2E (`1440`/`768`/`375`), `php -l`, `node --check`, English comments, zero-CDN/brand audit |
| **Wave 4** | Coordinator, Docs, QA | Iteration 2 re-audit, governance logs, final sign-off, 9-step GitHub PR/merge/issue closure |

---

## 5. Iteration 2 Re-Audit, Wave 4, and Final Sign-Off

### 5.1 Iteration 2 Ranked Delta (15 Residual Findings)

Iteration 2 audit (`#19`) measured `48/48` `php -l` pass, clean `node --check`,
`0` CDN or vendor leaks, `0` inline `on*=` attributes, and `15` residual items:

| ID | Sev | Finding Summary (Iteration 2 Audit `#19`) | Wave 4 Resolution and Owner |
| :--- | :---: | :--- | :--- |
| **P0-1** | P0 | `seedUserContainer()` and `getContainerLogs()` fell back to `pg_formation_primary` | Fixed (`containers-labs`, `admin-ui`): added `$allowSharedFallback = false`, HTTP passes `$auth->isStaff()` |
| **P0-2** | P0 | `api_submit_quiz` accepted forged score/total on empty `module_id` | Fixed (`admin-ui`): rejects `null` modules or empty `$parsedQuiz` with HTTP `400` |
| **P0-3** | P0 | `Auth::canAccessCourse([])` returned `true` and `admin_add_course` accepted `'postgresql-18'` | Fixed (`sec-core`, `admin-ui`): `null` defaults to `['postgresql-18']`, `[]` grants 0 courses, built-in slugs rejected |
| **P0-4** | P0 | Admin live search/role filters mismatched DOM selectors | Fixed (`admin-ui`): bound `[data-filter-table]` and `[data-filter-role-table]` in `app.js` |
| **P0-5** | P0 | SQL regex missed nested `DO $$` timeout overrides and flagged `\g` inside `$$...$$` | Fixed (`containers-labs`): added single-pass `LabSqlRunner::stripCommentsAndLiterals()` |
| **P1-1** | P1 | `getSystemHealthReport()` probed phantom `/cache` and skipped `$pdoCheck->getLastError()` | Fixed (`admin-ui`): probes `parsed_cache/*.html` + `catalog_cache_*.json` and surfaces `getLastError()` |
| **P1-2** | P1 | `app.js` omitted `&course=...` and `api_toggle_complete` skipped `$itemId` check | Fixed (`admin-ui`): extracted `buildApiUrl()`/`postApiJson()` and validated `item_id` (`400`) |
| **P1-3** | P1 | `docker_labs=false` leaked UI controls and `FeatureManager::isEnabled()` re-read storage | Fixed (`sec-core`, `containers-labs`, `admin-ui`): memoized `$resolvedFlags` and gated UI CTAs |
| **P1-4** | P1 | `admin.php` eager-loaded tabs and ignored monthly `audit_logs_YYYYMM` archives | Fixed (`sec-core`, `admin-ui`): lazy-loaded tabs and added `$includeArchives` to `getAuditLogs()` |
| **P1-5** | P1 | `DownloadController::streamFile()` lacked HTTP `416` (`160/161` covered) | Fixed (`admin-ui`, `qa-browser`): extracted `resolveHttpRange()` (`200`/`206`/`416`) |
| **P1-6** | P1 | CSP kept `script-src 'unsafe-inline'` for `login.php` inline `<script>` | Fixed for `script-src` (`sec-core`, `admin-ui`): SHA-256 `UNLOAD_SHIM_JS` hash, `app.js` `defer` on `login.php` |
| **P1-7** | P1 | `public/index.php` and `admin.php` split deferred to protect `file_get_contents()` checks | Deferred past Wave 4 while isolating per-tab lazy loads |
| **P1-8** | P1 | Documentation contract drift and pending governance logs | Fixed (`docs-author`): reconciled 9 docs and internal governance registers |
| **P2-1** | P2 | Residual French comments in E2E `.mjs`, 2 docblocks, and `b2.php` | Fixed (`containers-labs`, `admin-ui`, `qa-browser`): `0` non-English comments |
| **P2-2** | P2 | Needed negative HTTP and live E2E checks for P0/P1 invariants | Completed in Wave 4B (`qa-browser`): expanded `run_tests.php`, HTTP, audit, Playwright |

### 5.2 Iteration 2 `/dev-team` and `/browser` QA Summary

- **PM Delta:** Cohort KPIs, 8 toggles, Sakila + `pgbench`, and 6-format exports
  met scope. Filter, `[]` enrollment, and `docker_labs` leaks resolved.
- **Architect Delta:** Verified `FeatureManager`, `AdminService`, and
  `SakilaSeeder` boundaries, `pg_formation_primary` guard (`P0-1`), and
  `script-src` `'unsafe-inline'` removal (`P1-6`).
- **Developer Delta:** Landed surgical Wave 4A fixes without breaking `56`
  legacy string anchors or `'pwd12345'`.
- **QA and Browser Summary:** Added negative HTTP assertions and tablet
  `<= 1024px` sidebar collapse. Wave 4B verified `100%` pass.

### 5.3 Verification Baseline and Wave 4 Sign-Off

- **Wave 3 Baseline (`#16`):** `48/48` `php -l`, `509` unit pass, `70` HTTP
  pass, `160/161` coverage, `b1..b5` all `APPROVE`.
- **Wave 4A Targeted (`#23`–`#25`):** `sec-core` (`12/12`), `containers-labs`
  (`182` checks), and `admin-ui` (`WAVE4A_CHECKS_OK`, `0` French comments) all
  passed.
- **Wave 4B Certification (`#30`, `#33`):** `541` unit pass, `88` HTTP pass,
  and `162/162` (`100.0%`) API coverage passed. `b1..b5` returned `APPROVE`,
  and browser QA passed at `1440x900` and `768x1024` with zero CSP errors.

---

## 6. Issue `#41` Deep 7-Axis Execution and Final Certification

Issue `#41` (`feat/issue-41-deep-7-axis-iterations`) resolved the final Wave 4B
deferrals (`P1-6` zero-inline-style CSP and `P1-7` modular controller and
template splits) with **zero deferred items**.

### 6.1 Iteration A Principal Audit Findings (`#40`) and Targets

| Axis | Audited Baseline (`#40`) | Issue `#41` Remediation (`P1-6` and `P1-7` Resolved) |
| :--- | :--- | :--- |
| **Axis 1 — Security** | `style-src 'self' 'unsafe-inline'`, missing Origin guard, unaligned session TTL, unchained audit logs | Enforced `style-src 'self'` on portal + `sendStandaloneDocumentCspHeader()` for inline HTML frames, added `verifySameOriginRequest()`, aligned `session_idle_ttl` (`7200s`), enforced `isUserActive()` logout, added `session_regenerate_id(true)` on `changePassword()`, added SHA-256 `prev_hash`/`entry_hash` audit chain + `verifyAuditIntegrity()` |
| **Axis 2 — Documentation** | `9` docs reflected Issue `#39` baseline, deployment and dev guides absent | Created [DEPLOYMENT_AND_OPERATIONS.md](DEPLOYMENT_AND_OPERATIONS.md) and [DEVELOPER_AND_TESTING_GUIDE.md](DEVELOPER_AND_TESTING_GUIDE.md), reconciled `11` docs and audit registers |
| **Axis 3 — Modularity** | Monolithic `index.php` (`1,164` lines) and `admin.php` (`915` lines), `8` flags without profiles | Split `index.php` (`347` lines) into `src/Http/{Auth,Learner,LabApi,Admin}Controller.php`, split `admin.php` into `7` `tab_*.php` partials, expanded `FeatureManager` to **10** flags, `requires` chains, **4** profiles, course overrides, JSON export/import |
| **Axis 4 — Admin Richness** | `AdminService` had `5` methods, lacked at-risk, matrix, throttle unlock, presets, fleet reaper | Added `detectAtRiskLearners()`, `computeModuleCompletionMatrix()`, `exportCohortCsv()`, `exportQualiopiJson()`, `buildAuditExportMetadata()`, suspend/reset/bulk ops, throttle unlock, presets, SHA-256 badge, fleet reaper, chaos heal |
| **Axis 5 — Container Ops** | Lacked savepoints, bounded `pgbench`, idle reaper, PG18 diag, 34-lab readiness | Added savepoint CRUD, `runPgbenchBenchmark()`, `touchContainerActivity()`, `getFleetSummary()`, `reapIdleContainers()`, `healChaosScenario()`, `inspectPgDiagnostics()`, `checkLabReadiness()` (`34` labs), `pg_read_all_stats`, parity in [bin/lab-runner.php](../bin/lab-runner.php) |
| **Axis 6 — UI and Strict CSP** | **420** inline `style=` attributes, narrow `.reader-grid` (`330px`) | Eliminated **100%** of inline `style=` (`0` in `src/` and `templates/`), hydrated widths via `data-progress` in `app.js`, added `.admin-split-grid`, `.table-col-nowrap`, `.lms-qr-verify-svg`, Lab Workbench toolbar, `[data-bulk-select-all]` |
| **Axis 7 — Code Quality and QA** | Reflection audit skipped `src/Http` (`162/162`), `71` HTTP assertions | Added `src/Http` (`211/211` = `100.0%`), enforced `style-src 'self'` + `0` inline `style=` + ES `v`-mode `pattern=`, expanded HTTP suite to `155` assertions, live `@playwright/mcp` sign-off |

### 6.2 Wave 1, Iteration B Delta (`#59`), and Wave 3 Remediation (`#63`–`#68`)

1. **Wave 1 (`#46`–`#50`) and Pass 1 (`#52`–`#54`):** Delivered modular slices,
   fixed `LabApiController` scalar savepoint handling and `AdminController`
   `chain_valid` header (`637/637` unit, `142/142` HTTP, `211/211` coverage).
2. **Iteration B Live Browser and Delta Re-Audit (`#58`–`#59`):** Resolved all
   residual blockers cleanly in Wave 3 (`#63`–`#68`):
   - **P0-1 (`mode=html_preview` Inline Script Hash):** Added dynamic SHA-256
     digest extraction in `DownloadController::streamFile()` and
     `Security::sendStandaloneDocumentCspHeader(array $extraScriptHashes = [])`
     while keeping main portal CSP locked (`style-src 'self'`).
   - **P0-2 (`#lab-savepoint-name` `v`-Mode Regex):** Escaped hyphen in
     `templates/pages/lab_view.php` (`pattern="[a-zA-Z0-9_\-]{1,32}"`) for
     Chromium `unicodeSets`.
   - **P1 Self-Admin Lockout and Mutating `POST` Guard:** Protected
     `$targetId === $selfId` in `AdminController` and enforced HTTP `405`
     (`Allow: POST`) on `GET` requests to mutating `api_*` endpoints.
   - **P1/P2 Polish:** Normalized `'prefix'` to `'docker'` in
     `runPgbenchBenchmark()`, aligned `tab_audit.php` category filters, updated
     `session_idle_ttl` (`7200`s) docs, and added regression tests.

### 6.3 Final Wave 3 QA and Iteration B Sign-Off (100% PASS)

- **`php -l` (`59` PHP files):** `59 / 59` valid (`0` syntax errors).
- **`node --check` (`app.js`, `run_playwright_campaign.mjs`,
  `test_adversarial_challenger.mjs`):** `3 / 3` valid (`exit 0`).
- **`python -m py_compile bin/export_slides_cache.py`:** `exit 0`.
- **`php tests/run_tests.php` (`LMS_DOCKER_FORCE_SIMULATED=1`):** `641` passed,
  `0` failed (`11/11` docs checks).
- **`php tests/test_functional_http.php`:** `155` passed, `0` failed (`0` stderr
  warnings).
- **`php tests/test_coverage_audit.php`:** `211 / 211` public methods
  (`100.0%`), `0` vendor leaks, `0` CDNs, `0` `on*=`, and `0` inline `style=`.
  It also verified `0` ES `v`-mode errors, `0` non-English comments, and strict
  CSP `PASS`.
- **Adversarial Suites (`b1..b5`):** `B1` `69/69`, `B2` `50/50`, `B3` `69/69`,
  `B4` `78/78`, `B5` `78/78` — all `APPROVE`.
- **Iteration B Browser QA (`http://127.0.0.1:18090`):** `0` CSP errors, `0` JS
  console errors, `0` horizontal overflow at `1440x900`, `768x1024`, and
  `375x812`.
- **Markdown Check (`13` docs):** `CHECKED_FILES=13`, `ERRORS=[]`.
