# Security Architecture and Hardening Guide

> **Scope:** Covers threat model, authentication, RBAC, course scoping, and
> strict CSP (`style-src 'self'`). Also covers same-origin, CSRF/XSS/path/CSV
> guards, SHA-256 audit chains, SQL sandbox, and Docker quotas.

```mermaid
flowchart TB
    REQ["HTTP Request"] --> TLS["TLS + Security Headers (CSP style-src 'self', HSTS, COOP)"]
    TLS --> ORIG["Same-Origin + 256-bit CSRF Token Check"]
    ORIG --> AUTH["Auth (Bcrypt, Dual-Bucket Throttle, Active Check, Idle TTL)"]
    AUTH --> RBAC["RBAC (student / trainer / admin) + Enrolled Course Scope"]
    RBAC --> DATA["Sanitized I/O (Path Inside, CSV Neutralizer, SHA-256 Audit Chain)"]
    RBAC --> SQL["PG18 Docker Sandbox (lms_student, 15s Timeout, Lexer Scanner)"]
```

![Security Architecture diagram](assets/diagrams/security-d1.png)

---

## 1. Threat Model and Trust Boundaries

During workshops and cloud hosting, the portal enforces four trust boundaries:

1. **Unauthenticated Surface:** Login, self-registration (`self_registration`
   flag), and public Qualiopi verification (`page=verify`) defend against user
   enumeration, credential stuffing, session fixation, and CSRF.
2. **Authenticated Student vs Course Content:** Learners access only courses in
   `enrolled_courses` and cannot view `lock_solutions` or `lock_exam` items.
   Server-side grading prevents forged quiz scores (`api_submit_quiz`).
3. **Trainer vs Administrator Separation:** Trainers (`trainer`) operate
   classroom tabs (`cohort`, `qna`, `docker`), attendance countersignatures, and
   OPCO/SCORM exports. Administrators (`admin`) manage users, enrollments,
   custom courses, audit exports, system health, and feature flags.
4. **Untrusted Student SQL vs Host OS:** Queries to `api_run_sql` run inside
   per-user PostgreSQL 18 containers (`lp_pg18_user_<id>`) as `lms_student`.
   This non-superuser role blocks filesystem and shell escapes.

---

## 2. Authentication, Sessions, and Brute-Force Defense

Implemented in [src/Core/Auth.php](../src/Core/Auth.php) and
[src/bootstrap.php](../src/bootstrap.php):

- **Password Hashing and Minimum Policy:** Passwords hash with
  `PASSWORD_BCRYPT`. Minimum password length is `6` characters
  (`registerUser()` and `changePassword()`), and new users start with
  `'active' => true`.
- **Account Active Lifecycle (`Auth::isUserActive()`):**
  - Evaluates `false`, `0`, and `'0'` as suspended.
  - `verifyCredentials()` runs a constant-time check on suspended accounts, and
    `currentUser()` calls `logout()` mid-session upon suspension.
  - Administrators call `setUserActive()` (protecting super-admin `#1`) and
    `adminResetUserPassword()`.
- **Anti-Enumeration Timing Defense:** `verifyCredentials()` runs
  `password_verify($password, self::DUMMY_BCRYPT_HASH)` whenever an email is
  missing or inactive.
- **Persistent Multi-Bucket Rate Limiting:**
  - `MAX_LOGIN_ATTEMPTS = 5` per normalized `email|ip` within `LOCKOUT_SECONDS
    = 300` (5 minutes).
  - `MAX_IP_LOGIN_ATTEMPTS = 25` per `ip` within `300` seconds to block
    distributed password spraying.
  - Counters persist atomically through `StorageInterface` (`getLoginThrottle`,
    `recordLoginFailure`, `clearLoginThrottle`, `listLoginThrottles`).
    Administrators unlock lockouts in **Administration -> Utilisateurs**
    (`admin_unlock_throttle`).
- **Verified Password Changes:** `Auth::changePassword($userId,
  $currentPassword, $newPassword)` verifies `$currentPassword` and runs
  `session_regenerate_id(true)`.
- **Session Hardening ([src/bootstrap.php](../src/bootstrap.php)):**
  - Enforces `session.use_strict_mode=1`, `session.use_only_cookies=1`,
    `httponly=true`, `samesite=Lax`, and TLS-aware `secure`.
  - Aligns `session.gc_maxlifetime` and cookie `lifetime` with
    `session_idle_ttl` (`7200` seconds in [config/app.php](../config/app.php)).
  - `Auth::login()` rotates session IDs, and `Auth::currentUser()` closes idle
    sessions.

---

## 3. Role-Based Access Control (RBAC) and Server Integrity

- **Strict Role Allowlist:** `Auth::VALID_ROLES = ['student', 'trainer',
  'admin']` is enforced by `Auth::isValidRole()` on user creation,
  `admin_update_user`, and CSV import (`JsonStorage::importUsersFromCsv()`).
- **Course Enrollment Scoping:** `Auth::canAccessCourse($user, $courseSlug)`
  grants global access to `trainer` and `admin`. For students, unset or `null`
  `enrolled_courses` defaults to `['postgresql-18']`, while an explicit `[]`
  denies all courses.
- **Explicit HTTP `403` Enforcement:** Privileged routes (`users`, `courses`,
  `audit`, `system`, `admin_update_enrollments`, `admin_reset_user_progress`,
  `admin_toggle_course`, `admin_delete_course`, `admin_save_features`,
  `export_audit_csv`) return HTTP `403` on insufficient role.
- **Server-Side Quiz Grading:** When `MarkdownParser::extractQuizQuestions()`
  finds QCM keys, `api_submit_quiz` rejects submissions missing a valid
  `answers` map with HTTP `400 Bad Request`.

---

## 4. HTTP Headers, CSRF, XSS, Path, and CSV Protections

Implemented in [src/Core/Security.php](../src/Core/Security.php) and emitted on
every web response via [src/bootstrap.php](../src/bootstrap.php):

| Header | Value / Purpose |
| :--- | :--- |
| `X-Content-Type-Options` | `nosniff` — disables MIME-type sniffing |
| `X-Frame-Options` | `SAMEORIGIN` — prevents cross-origin clickjacking |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Permissions-Policy` | `unload=*, fullscreen=(self)` |
| `Cross-Origin-Opener-Policy` | `same-origin` — isolates browsing context group |
| `Content-Security-Policy` | `default-src 'self'; script-src 'self' 'sha256-Y+Iy31+SIVnkv2t35OtFkyF8C43lr3XQSadODH27V58='; style-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; font-src 'self' data:; connect-src 'self'; frame-ancestors 'self'; base-uri 'self'; form-action 'self'` |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` (emitted over HTTPS / reverse-proxy TLS) |

> [!IMPORTANT]
> **Strict Zero-Inline-Style and Standalone Document CSP (`P1-6` Resolved):**
> Portal routes emit `style-src 'self'` with zero `'unsafe-inline'` and zero
> inline `style=` attributes in `src/` or `templates/`. Widths hydrate via
> `data-progress` in [public/assets/js/app.js](../public/assets/js/app.js), and
> QR SVGs use `.lms-qr-verify-svg` in
> [public/assets/css/app.css](../public/assets/css/app.css). Standalone `.html`
> course previews streamed by `DownloadController::streamFile()` emit
> `Security::sendStandaloneDocumentCspHeader(array $extraScriptHashes = [])`
> strictly for that iframe document.

### Input/Output Sanitization, CSRF, and Same-Origin Helpers

- **CSRF Tokens (`getCsrfToken`, `verifyCsrfToken`):** Per-session 256-bit
  token via `random_bytes(32)`, checked with constant-time `hash_equals()` on
  POST forms and mutating `api_*` calls.
- **Same-Origin Check (`Security::verifySameOriginRequest()`):** Validates HTTP
  `Origin` or `Referer` host and port against `HTTP_HOST` or `SERVER_NAME`.
  Rejects cross-origin requests, `Origin: null`, and port mismatches while
  allowing absent headers in CLI/curl tests.
- **XSS Encoding (`Security::e`):** Wraps
  `htmlspecialchars(..., ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8')`. Delegated
  listeners in `public/assets/js/app.js` replace inline event handlers.
- **Path Traversal Guard (`isSafeRelativePath`, `isPathInside`,
  `sanitizeFilename`):** Validates downloadable files, course assets, and video
  streams against canonical `realpath()` roots (`DownloadController.php`).
- **Spreadsheet Formula Neutralization (`Security::sanitizeCsvCell()`):**
  Prefixes `'` when non-numeric strings start with `\t` or `\r`, or when
  trimmed strings start with `=`, `+`, `-`, or `@`. Applied across user imports
  and all CSV exports.
- **Inline Static HTML Preview Isolation:** `DownloadController::streamFile()`
  rewrites `../assets/` links to `assets/`, adds `Permissions-Policy: unload=*`,
  hashes trusted inline `<script>` tags (`'sha256-...'`), calls
  `Security::sendStandaloneDocumentCspHeader($inlineHashes)`, and appends
  `Security::renderUnloadShimScript()` (`pagehide`).

---

## 5. PostgreSQL SQL Sandbox and Container Isolation

Implemented in [src/Docker/LabSqlRunner.php](../src/Docker/LabSqlRunner.php)
and [src/Docker/DockerManager.php](../src/Docker/DockerManager.php).

### Least-Privilege Database Execution (`lms_student`)

Provisioned idempotently by `SakilaSeeder::getSandboxRoleSql()`:

- Role `lms_student` has `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT
  NOREPLICATION NOBYPASSRLS`.
- Revoked roles: `pg_execute_server_program`, `pg_read_server_files`, and
  `pg_write_server_files`.
- Granted roles: `pg_read_all_stats` and `pg_stat_scan_tables` plus `USAGE,
  CREATE` on schema `public` and DML/sequence rights.
- Student queries via `api_run_sql` run as `psql -X -U lms_student`. Trusted
  oracle validation uses `$trustedOracle = true`.

### Timeout Enforcement and Lexical Command Filtering

- **Transport and Timeouts:** SQL travels base64-encoded (`base64 -d`) into
  `psql -X` with `PGOPTIONS="-c statement_timeout=15000 -c lock_timeout=10000"`,
  executed under `execCommandWithTimeout()`.
- **Lexical Scanner (`LabSqlRunner::stripCommentsAndLiterals()`):** Strips `--`
  comments, nested `/* /* */ */` comments, `'...'` literals, and dollar-quoted
  blocks (`$$...$$`, `$tag$...$tag$`) into `comments_stripped` and
  `outside_quotes`.
- **Backslash Rejection:** Interactive `psql` commands (`\!`, `\copy`, `\o`,
  `\w`, `\i`, `\connect`/`\c`, `\cd`, `\e*`, `\prompt`, `\watch`, `\setenv`,
  `\g`, `\gx`, `\gset`, `\gexec`, `\lo_*`) fail strictly on `$outsideQuotes`.
- **Timeout and Escalation Blocks:**
  - `SET`/`RESET` on timeouts and `set_config(...)` fail on raw SQL and
    `$commentsStripped`, while `SELECT current_setting('statement_timeout')`
    passes.
  - `COPY ... PROGRAM`, `ALTER SYSTEM`/`USER`/`ROLE`, `SET`/`RESET ROLE`,
    `SESSION AUTHORIZATION`, `pg_read_file`, `pg_ls_dir`, `lo_import`, and
    `lo_export` fail.
- **Shared-Cluster Guard (`$allowSharedFallback = false`):**
  `seedUserContainer()`, `getContainerLogs()`, savepoint methods,
  `runPgbenchBenchmark()`, `inspectPgDiagnostics()`, and `checkLabReadiness()`
  block fallback to `pg_formation_primary` unless `$allowSharedFallback` is
  `true`.
- **Savepoint and `pgbench` Limits:** Savepoint names require
  `^[a-zA-Z0-9_-]{1,32}$` (max `5` per user, DB allowlist `formation_pg`,
  `dvdrental`, `postgres`). Bounded `pgbench` clamps `$clients` (`1..8`) and
  `$durationSeconds` (`1..5`).

### Container Resource Quotas (`DockerManager::startUserContainer()`)

Each `lp_pg18_user_<id>` container enforces cgroup and privilege limits:

- `--shm-size=512m` (PostgreSQL shared memory and parallel workers)
- `--memory=1g --cpus=1.0 --pids-limit=256` (fork-bomb protection)
- `--security-opt=no-new-privileges --restart=no`
- `--label lms.managed=lightpath --label lms.user_id=<id>`
- Host capacity cap: `max_containers` (default `40`)

---

## 6. Cryptographic Certificates and Tamper-Evident Audit Chain

- **Certificate Codes:** `JsonStorage::saveExamAttempt()` generates IDs
  matching `LP-PG18-CERT-<uid>-<8HEX>` via `random_bytes(4)`.
- **Audit Retention and Rotation:** `JsonStorage::logAuditEvent()` keeps up to
  `1,000` active events in `audit_logs` and rotates overflow into monthly
  `audit_logs_YYYYMM` buckets inside `mutateFile()`.
- **SHA-256 Hash Chain (`verifyAuditIntegrity()`):** Each new audit entry
  stores `prev_hash` and `entry_hash` links.
  `StorageInterface::verifyAuditIntegrity(bool $includeArchives = false)`
  returns `['valid', 'total_checked', 'chained_entries', 'legacy_unchained',
  'broken_links']`.
- **Production Secrets Hygiene:** Set `LMS_CERT_HMAC_SECRET` (or `APP_SECRET`)
  and override the default container password (`postgres`) in deployment env
  config. `AdminService::getSystemHealthReport()` warns on dev defaults in
  **Administration -> Système**.
