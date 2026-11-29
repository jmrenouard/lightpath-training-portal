# System Architecture

> **Scope:** Runtime topology, request dispatch, persistence drivers,
> course-pack engine, Docker lab bridge, and self-hosted UI architecture for
> `lightpath-training-portal`.

---

## 1. System Topology

The LMS runs as a domain-modular PHP 8.1+ (PHP 8.3+ target) web application.
It uses atomic JSON files or a PDO database and reads Markdown course packs
(`../training_postgresql`). It also orchestrates per-student PostgreSQL 18
Docker containers.

```mermaid
flowchart LR
    U["Browser / Trainee / Trainer / Admin"] -->|"HTTP / HTTPS (CSRF + Same-Origin)"| FC["public/index.php (Front Controller)"]
    FC -->|"Domain Dispatch"| HTTP["src/Http (AuthController, LearnerController, LabApiController, AdminController)"]
    HTTP -->|"Auth & RBAC"| CORE["src/Core (Auth, Security, FeatureManager, AdminService, Gamification)"]
    HTTP -->|"Content & Exports"| COURSE["src/Course (CourseRepository, MarkdownParser, LmsCatalog, DownloadController)"]
    HTTP -->|"Labs & Oracles"| DOCKER["src/Docker (DockerManager, LabSqlRunner, SakilaSeeder)"]
    CORE -->|"StorageInterface"| STORE["JsonStorage / PdoStorage (storage/data or lms_kv_store)"]
    COURSE -->|"Read & Fingerprint"| CP["Course Pack (../training_postgresql + assets/mermaid_cache)"]
    COURSE -->|"Self-Hosted Assets"| ASSETS["public/assets (CSS/JS, slides_cache, mermaid.min.js)"]
    DOCKER -->|"proc_open (Timeout)"| ENG["Docker Engine / WSL2 / cloud_simulated"]
    ENG -->|"Isolated DB (Port 5500 + userId)"| PG["lp_pg18_user_{id} (PostgreSQL 18 + Sakila + pgbench)"]
```

![1. System Topology diagram 1](assets/diagrams/architecture-d1.png)

---

## 2. Bootstrap and Request Lifecycle

Every HTTP request and CLI command loads
[src/bootstrap.php](../src/bootstrap.php):

1. Set timezone to `Europe/Paris`.
2. Register an anonymous PSR-4 autoloader mapping `LightPath\LMS\` to `src/`.
3. For web SAPI requests (excluding CLI):
   - Align `session.gc_maxlifetime` and cookie `lifetime` with
     `session_idle_ttl` (`7200`s default in
     [config/app.php](../config/app.php)).
   - Enforce `session.use_strict_mode=1`, `session.use_only_cookies=1`,
     `httponly=true`, `samesite=Lax`, and TLS-conditional `secure`.
   - Start the PHP session and emit security headers via
     `Security::sendSecurityHeaders()` (strict `style-src 'self'` and SHA-256
     locked `script-src`).

### Front Controller and Domain Router

[public/index.php](../public/index.php) routes requests to `src/Http/*`
controllers.

```mermaid
flowchart TD
    REQ["Incoming Request"] --> INIT["Instantiate Storage, Auth, FeatureManager, AdminService, CourseRepository, DockerManager"]
    INIT --> ROUTE{"Determine Action / Page"}
    ROUTE -->|"Auth & Verify"| AUTH_ACT["AuthController (login, register, logout, page=verify)"]
    ROUTE -->|"Downloads & Exports (GET)"| DL["DownloadController / Exports (HTTP 206 / 416, standalone doc CSP, SCORM 1.2, OPCO, Cohort, Qualiopi, Audit)"]
    ROUTE -->|"Lab & Docker JSON APIs"| LAB_API["LabApiController (SQL, Schema, Savepoints, pgbench, PG18 Diag, Readiness, Chaos, Oracle)"]
    ROUTE -->|"Learner Actions & Pages"| LEARN["LearnerController (Quiz, Notes, Heartbeat, Bookmarks, Flashcards, Q&A, Search, Views)"]
    ROUTE -->|"Trainer / Admin Cockpit"| ADM["AdminController -> templates/pages/admin.php -> templates/partials/admin/tab_*.php"]
```

![Front Controller diagram](assets/diagrams/architecture-d2.png)

Resolving `P1-7`, request orchestration splits cleanly across four controllers
under `src/Http/` (`AuthController`, `LearnerController`, `LabApiController`,
`AdminController`).

[public/index.php](../public/index.php) remains a lean front controller that
preserves routing guards and calls `session_write_close()` on streaming and
concurrent AJAX endpoints.

---

## 3. Domain Layer Organization

| Domain | Classes | Responsibilities |
| :--- | :--- | :--- |
| **HTTP Controllers** | `AuthController`, `LearnerController`, `LabApiController`, `AdminController` | Request handling, CSRF and `Security::verifySameOriginRequest()` guards, RBAC `403`, feature gates, JSON and page dispatch |
| **Security and Governance** | `Security`, `Auth`, `FeatureManager` | CSRF tokens, `style-src 'self'`, SHA-256 `script-src`, `sendStandaloneDocumentCspHeader()`, path and CSV guards, `isUserActive()`, 10 flags, 4 profiles, per-course overrides |
| **Administration** | `AdminService` | Course-scoped KPIs (zero N+1), `detectAtRiskLearners()`, `computeModuleCompletionMatrix()`, Cohort CSV and Qualiopi JSON, user and audit filters, 7 System Health probes |
| **Persistence** | `StorageInterface`, `JsonStorage`, `PdoStorage` | Atomic key-value store across 16+ collections (users, progress, courses, tamper-evident `audit_logs` + `audit_logs_YYYYMM`, exams, attendance, surveys, throttles, flags) |
| **Pedagogy and Gamification** | `Gamification`, `LmsCatalog` | XP calculation, 5 DBA ranks, 8 badges, 15-question diagnostic, 40-question final exam across 5 DBA domains, 53 SRS flashcards, 56 glossary entries, SCORM 1.2 XML |
| **Content and Streaming** | `CourseRepository`, `MarkdownParser`, `DownloadController` | Course discovery, fingerprint cache invalidation, Markdown rendering, 5 GitHub alerts, slide extraction, 7-pillar split, `resolveHttpRange()` (`206`/`416`), ZIP/SCORM |
| **Container Labs** | `DockerManager`, `LabSqlRunner`, `SakilaSeeder` | WSL2/native Docker via `proc_open` timeouts, quotas, savepoints, bounded `pgbench`, idle reaper, chaos heal, `lms_student` SQL sandbox, PG18 diag, 34-lab readiness and oracles, Sakila + 1,000-row `pgbench` seeding |

---

## 4. Dual Persistence and Concurrency Design

`StorageInterface` decouples domain services from storage backends. Both drivers
provide atomic read-modify-write semantics via
`mutateFile(string $name, callable $mutator, mixed $default = [])`.

```mermaid
sequenceDiagram
    participant Caller as Auth / JsonStorage / Index
    participant Lock as Sidecar .lock / DB Row Lock
    participant Store as *.json File / lms_kv_store Table
    Caller->>Lock: Acquire EXCLUSIVE Lock (flock LOCK_EX / SELECT ... FOR UPDATE)
    Caller->>Store: Read Current Payload (or Default Seed)
    Caller->>Caller: Execute Pure Mutator Closure ($current -> $next)
    Caller->>Store: Atomic Write (.tmp + rename backoff / UPSERT)
    Caller->>Lock: Release Lock (LOCK_UN / COMMIT)
```

![Dual Persistence diagram](assets/diagrams/architecture-d3.png)

### Driver Comparison

| Aspect | `JsonStorage` (`LMS_STORAGE_DRIVER=json`) | `PdoStorage` (`LMS_STORAGE_DRIVER=pdo`) |
| :--- | :--- | :--- |
| **Locking Mechanism** | `fopen('<name>.lock', 'c+')` + `flock($fp, LOCK_EX)` | `PDO::beginTransaction()` + `SELECT payload FROM lms_kv_store WHERE store_key = :k FOR UPDATE` |
| **Write Atomicity** | Write `.tmp.<pid>.<uniqid>`, `rename()` with Windows retry backoff | PostgreSQL/SQLite `ON CONFLICT (store_key) DO UPDATE`, MySQL `ON DUPLICATE KEY UPDATE` |
| **Audit Log Lifecycle** | Active window capped at `1,000` with SHA-256 chain (`prev_hash`, `entry_hash`), rotated to `audit_logs_YYYYMM`, `getAuditLogs($limit, true)` merges newest-first, `verifyAuditIntegrity()` checks chain | Same logical keys, SHA-256 hash chain, and monthly archive merging in `lms_kv_store` |
| **Failure Handling** | Corruption backup before default reset, returns explicit status | Falls back gracefully if DB unreachable at boot, retains `getLastError()` on runtime write failures |

---

## 5. Course-Pack Discovery and Multi-Layer Caching

To keep page loads under 50ms across 34 modules, 34 labs, 69 cheatsheets, and
35 `pgscripts`, parsing uses two file-mtime cache layers:

1. **Course Catalog Cache (`storage/data/catalog_cache_<slug>.json`):**
   - Managed by `CourseRepository::loadCourse()`.
   - Invalidated via `computeCatalogFingerprint()` (`v8_rca164` plus directory
     and `.md` mtimes) or manually via `clearCatalogCache(): int`.
2. **Parsed Markdown Cache (`storage/data/parsed_cache/*.json`):**
   - `MarkdownParser::parseModuleFile()` caches HTML, TOC, QCMs, and slides
     using key `md5('mod_v8_rca158:' . ... . $manifestMtime)`.
   - `MarkdownParser::parseLabFile()` caches full, Enonce, and Corrige HTML/TOC
     plus SQL snippets keyed by
     `md5('lab_v9_rca158:' . $courseSlug . ':' . $mdPath . ':' . $mtime)`.
3. **Static Visual Caches (`public/assets/` and `$sourceRoot/assets/`):**
   - `public/assets/slides_cache/<module_id>/slide_NNN.png` and `manifest.json`
     are generated offline by
     [bin/export_slides_cache.py](../bin/export_slides_cache.py).
   - `$sourceRoot/assets/mermaid_cache/mermaid_<sha256_first16>.png` stores
     Retina 2x diagrams resolved in `MarkdownParser::renderMermaidBlock()`,
     falling back to local `public/assets/mermaid.min.js` when uncached.

---

## 6. Frontend and Responsive UI Architecture

### Design Tokens (`public/assets/css/app.css`)

- **Brand Palette:** Dark theme uses Obsidian `#0B1120`, Navy `#0F172A`,
  Surface `#1E293B`, and Cyan `#00B0F0` / `#38BDF8`. Light theme uses Slate
  `#F8FAFC` / `#F1F5F9`.
- **WCAG 2.1 AA Compliance:** `--text-muted` uses `#94A3B8` on dark surfaces
  (`>= 6.9:1` on `#0F172A`) and `#475569` on light surfaces. UI controls include
  `:focus-visible` outlines, `@media (prefers-reduced-motion: reduce)`, skip
  links, and explicit `<label for>` and `aria-label` attributes.
- **Numeric Precision:** KPI counters, timings, TPS rates, XP metrics, and
  cohort tables enforce `font-variant-numeric: tabular-nums`.
- **Zero-Inline-Style CSP (`P1-6` Resolved):** Zero `style=` attributes exist in
  `src/` or `templates/`. Dynamic widths hydrate via `data-progress` in CSSOM,
  while the Admin `system` tab uses `.admin-split-grid` and `.table-col-nowrap`.

### Workspace Shell and Client Interactivity

- **Collapsible Sidebars (`templates/layout.php`):** Left curriculum navigation
  includes `#sidebar-module-filter`. Right sticky TOC runs ScrollSpy
  (`updateScrollSpy` and `centerElementInScrollBox`). `notes` and `flashcards`
  links check `FeatureManager::isEnabledForCourse()`.
- **Lazy Admin Partials:**
  [templates/pages/admin.php](../templates/pages/admin.php) dispatches lazily to
  seven partials under `templates/partials/admin/` (`tab_cohort.php`,
  `tab_users.php`, `tab_qna.php`, `tab_docker.php`, `tab_courses.php`,
  `tab_audit.php`, `tab_system.php`).
- **Responsive Viewports:** `body { overflow-x: clip }` preserves right sidebar
  `position: sticky`. Sidebars auto-collapse at `<= 1024px`, and grids stack
  cleanly down to `375x812`.
- **Vanilla JS (`public/assets/js/app.js`):**
  - Loaded with `defer` on all pages including `login.php` (zero inline
    `<script>` tags).
  - Handles `syncThemeLogos`, `[data-demo-email]` quick-login, `data-progress`
    hydration, `[data-bulk-select-all]`, `buildApiUrl()`, `postApiJson()`, and
    `data-filter-table`.
  - Manages `switchSlideEngine`, Base64 UTF-8 SQL (`TextDecoder` +
    `Uint8Array`), `Ctrl+Enter` SQL, Savepoints, `pgbench`, PG18 Diag,
    Readiness, and schema rendering.
