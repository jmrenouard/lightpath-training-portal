# API and Route Reference

> **Entrypoint:** [public/index.php](../public/index.php) dispatches requests
> through `AuthController`, `LearnerController`, `LabApiController`, and
> `AdminController` under `src/Http/` using `?action=...` and `?page=...`.
>
> **Session and Security:** Cookie-backed PHP sessions use `session_idle_ttl`
> (`7200s` default in [config/app.php](../config/app.php)), per-session CSRF
> tokens (`Security::verifyCsrfToken()`), same-origin checks
> (`Security::verifySameOriginRequest()`), and strict `style-src 'self'` CSP.

---

## 1. Request and Response Conventions

- **JSON Endpoints (`action=api_*`):** Return
  `Content-Type: application/json; charset=utf-8` with unescaped UTF-8 JSON
  (`JSON_UNESCAPED_UNICODE`).
- **Unauthenticated Access:** Protected `api_*` calls return HTTP `401` or
  `403` JSON errors. Web page routes redirect to `?page=login`.
- **Account Status Check:** Suspended accounts (`!Auth::isUserActive($user)`)
  fail at login and log out immediately during active session checks.
- **Role and Feature Gates:** Insufficient roles (for example `student` calling
  staff routes or `trainer` calling `admin` mutations) return HTTP `403`.
  Disabled flags (`self_registration`, `chaos_engineering`, `scorm_export`,
  `docker_labs`, `personal_notes`, `flashcards_srs`) also return HTTP `403`,
  including `requires` cascades and `FeatureManager::isEnabledForCourse()`.
- **Input Validation:** Malformed payloads (for example `api_submit_quiz`
  without `answers` when module QCM keys exist) return HTTP `400`.
- **HTTP Method, CSRF, and Same-Origin Rules:**
  - Read-only `GET` queries on `api_*` allow `api_docker_status`,
    `api_docker_logs`, `api_docker_stats`, `api_schema_inspect`,
    `api_lab_pg_diag`, `api_lab_readiness`, and `api_search`.
  - Mutating `api_*` actions reject `GET` with HTTP `405 Method Not Allowed`
    (`Allow: POST`) and require `csrf_token` or `X-CSRF-Token` plus
    `Security::verifySameOriginRequest()`.
- **Docker Flag Gate:**
  - When `docker_labs` is disabled in `FeatureManager`, non-staff calls to lab
    endpoints return HTTP `403`.
  - This gate covers `api_docker_*`, `api_seed_lab`, `api_run_sql`,
    `api_schema_inspect`, `api_run_oracle`, `api_validate_lab`,
    `api_run_lab_solution`, `api_lab_savepoint`, `api_lab_pgbench`,
    `api_lab_pg_diag`, and `api_lab_readiness`.

---

## 2. Public and Authentication Actions

| Action / Page | Method | Auth | Key Parameters | Behavior |
| :--- | :--- | :--- | :--- | :--- |
| `action=login` | `POST` | Public | `email`, `password` (1-click `[data-demo-email]` fills `#login-form` via `app.js` when `demo_quick_login` is active) | Checks `Auth::isLoginRateLimited()` (`5` / `email\|ip`, `25` / `ip` per `300s`), constant-time `verifyCredentials()`, session regeneration |
| `action=register` | `POST` | Public | `name`, `email`, `password` (`>= 6` chars), `company`, `csrf_token` | Active only when `self_registration` is enabled, enrolls into `postgresql-18` as `student` |
| `action=logout` | `GET`/`POST` | Auth | — | Logs `AUTH_LOGOUT` audit event and destroys PHP session |
| `page=verify` | `GET` | Public | `code` (`LP-PG18-CERT-<uid>-<8HEX>`) | Public Qualiopi certificate lookup (`JsonStorage::findCertificateByCode()`) |

---

## 3. JSON AJAX APIs (`action=api_*`)

### 3.1 Pedagogy, Notes, Bookmarks, Flashcards, and Search

| Action | Method | Role | Request Payload | Key JSON Response Fields |
| :--- | :--- | :--- | :--- | :--- |
| `api_toggle_complete` | `POST` | Auth | `item_type` (`module`\|`lab`), `item_id`, `completed`, `course` | Validates item via `CourseRepository` (`400` if unknown), returns `{ success, completed, completed_modules_count, completed_labs_count }` |
| `api_submit_quiz` | `POST` | Auth | `module_id`, `answers` (`{ idx: choice }`), `course` | Rejects unknown `module_id` or missing `answers` (`400`), grades via `MarkdownParser::extractQuizQuestions()`, returns `{ success, quiz_result }` |
| `api_save_note` | `POST` | Auth (`personal_notes`) | `item_id`, `note`, `course` | Requires `personal_notes` enabled for `$course` (`403` otherwise), returns `{ success, saved_at }` |
| `api_heartbeat` | `POST` | Auth | `seconds` (`1..300`), `course` | Accumulates study time (`recordLearningTime`), returns `{ success, learning_seconds, formatted, classroom_state }` |
| `api_toggle_bookmark` | `POST` | Auth | `item_type`, `item_id`, `title`, `course` | Returns `{ success, bookmarked, bookmarks }` |
| `api_flashcard_rate` | `POST` | Auth (`flashcards_srs`) | `card_id`, `level`, `course` | Requires `flashcards_srs` enabled for `$course` (`403`), returns `{ success, card_id, level }` |
| `api_reset_flashcards` | `POST` | Auth (`flashcards_srs`) | `course` | Requires `flashcards_srs` enabled for `$course` (`403`), resets SRS history and returns `{ success, message }` |
| `api_post_discussion` | `POST` | Auth | `item_id`, `message`, `parent_id?`, `course` | Requires `qna_forum` flag (`403`), rejects empty `item_id` or `message` (`400`), returns `{ success, entry }` |
| `api_search` | `GET` | Auth | `q`, `course` | Searches modules, labs, cheatsheets, referentiel, scripts, examples, flashcards, glossary (max `50` snippets), returns `{ success, results }` |

### 3.2 Docker Labs, SQL Console, Schema Explorer, and Chaos APIs

| Action | Method | Role | Request Payload | Key JSON Response Fields |
| :--- | :--- | :--- | :--- | :--- |
| `api_docker_status` | `GET`/`POST` | Auth | — | `container_name`, `port`, `status` (`not_checked`, `cluster_ready`, `not_created`, `running`, `simulated`), `running`, `user_container_running`, `primary_cluster_running`, `default_password`, `runtime_mode`, `connection_string` |
| `api_docker_action` | `POST` | Auth (Staff for `target_user_id`) | `docker_cmd` (`start`\|`stop`\|`restart`\|`reset`\|`status`), `target_user_id?` | `{ success, simulated?, mode, message, status }` |
| `api_seed_lab` | `POST` | Auth (Staff for `target_user_id` and shared fallback) | `dataset` (`all`\|`sakila`\|`pgbench`), `force_reset?`, `target_user_id?` | Calls `DockerManager::seedUserContainer(..., $allowSharedFallback = $auth->isStaff())`, students need a personal container, returns `{ success, mode, container, dataset, force_reset, catalog, message, status }` |
| `api_docker_logs` | `GET`/`POST` | Auth (Staff for `target_user_id` and shared fallback) | `tail?` (HTTP `10..500`, clamped `10..200` in `DockerManager`), `target_user_id?` | Guards `pg_formation_primary` fallback with `$allowSharedFallback = $auth->isStaff()`, returns `{ success, simulated, mode, container, tail, logs }` |
| `api_docker_stats` | `GET`/`POST` | Auth (Staff for `target_user_id`) | `target_user_id?` | `{ success, simulated, mode, container, running, cpu_percent, mem_usage, mem_percent, pids }` |
| `api_run_sql` | `POST` | Auth | `sql`, `database` (`formation_pg`\|`dvdrental`\|`postgres`) | Guarded by `LabSqlRunner::stripCommentsAndLiterals()`, runs as `lms_student` with `statement_timeout=15000`, returns `{ success, container, database, role, output, duration_ms }` |
| `api_schema_inspect` | `GET`/`POST` | Auth | `database` (`dvdrental`\|`formation_pg`\|`postgres`) | `{ success, mode, source, database, container, output, tables: [{ schema, table, est_rows, columns }] }` |
| `api_run_oracle` | `POST` | Auth | `lab_id`, `database?` | Runs server-side oracle (`$trustedOracle=true`), returns `{ passed, checks, output, duration_ms }` |
| `api_validate_lab` | `POST` | Auth | `lab_id`, `database?`, `course?` | Evaluates lab oracle and expected output markers, marks lab complete on pass |
| `api_run_lab_solution` | `POST` | Auth (Blocked if `lock_solutions`) | `lab_id`, `database?`, `course?` | Runs official solution SQL (`403` when locked for non-staff), returns `steps_executed` and `steps_count` |
| `api_lab_savepoint` | `POST` | Auth (`docker_labs`) | `op` (`create`\|`list`\|`restore`\|`delete`), `name?` (`^[a-zA-Z0-9_-]{1,32}$`), `db?` | Manages up to `5` per-user checkpoints (`$allowSharedFallback = $auth->isStaff()`), returns `{ success, simulated, mode, container, savepoints, count, max_savepoints, duration_ms?, message }` |
| `api_lab_pgbench` | `POST` | Auth (`docker_labs`) | `clients?` (`1..8`), `duration?` (`1..5`), `select_only?`, `db?` | Runs bounded non-blocking `pgbench`, returns `{ success, simulated, mode, clients, duration_seconds, select_only, database, tps, latency_avg_ms, transactions, output, container }` |
| `api_lab_pg_diag` | `GET`/`POST` | Auth (`docker_labs`) | `db?` (`formation_pg`\|`dvdrental`\|`postgres`) | Inspects live PG18 diagnostics (`pg_stat_activity`, `pg_settings`, cache hit ratio, DB sizes, extensions), returns `{ success, simulated, mode, container, database, server_version, settings, cache_hit_ratio, activity, databases, extensions }` |
| `api_lab_readiness` | `GET`/`POST` | Auth (`docker_labs`) | `lab_id` (`01`..`29`, `sql_01`..`sql_05`) | Evaluates DB, extensions, tables, container state, and oracle readiness, returns `{ success, simulated, ready, mode, lab_id, lab_code, bloom, title, oracle_found, recommended_database, required_extensions, required_tables, container_running, checks }` |
| `api_chaos` | `POST` | **Staff / Admin** + `chaos_engineering` (`403` otherwise) | `scenario` (`bloat`\|`lock`\|`idle_in_tx`\|`wal_pressure`), `chaos_action` (`inject`\|`heal`) | Runs controlled fault SQL via `DockerManager::triggerChaosScenario()`, returns `{ success, message, targets }` |

---

## 4. Downloads, Media Streaming, and Compliance Exports (`GET`)

| Action | Role | Parameters | Output and Headers |
| :--- | :--- | :--- | :--- |
| `download` | Auth (`canAccessCourse`) | `course`, `path` | Checked with `Security::isPathInside()` and `isSafeRelativePath()`, streams file as attachment |
| `course_asset` | Auth (`canAccessCourse`) | `course`, `path` | Serves local HTML (rewritten `assets/` URLs, `Security::sendStandaloneDocumentCspHeader()`, `Permissions-Policy: unload=*`, `renderUnloadShimScript()`), PNG diagrams, or MP4 videos via `DownloadController::resolveHttpRange()` (`200`, `206` in `64 KB` chunks, or `416`) |
| `export_notes_md` | Auth (`personal_notes`) | `course` | Downloads learner Markdown study notebook (`403` when `personal_notes` is off) |
| `export_scorm_manifest` | Staff (`scorm_export`) | `course` | Generates SCORM 1.2 `imsmanifest.xml` |
| `export_scorm_zip` | Staff (`scorm_export`) | `course` | Generates SCORM 1.2 `.zip` package (`ZipArchive` or pure-PHP PKZIP fallback) |
| `export_attendance_csv` | Staff | `course`, `track?` | OPCO/Qualiopi UTF-8 BOM semicolon-delimited attendance sheet (`Security::sanitizeCsvCell()`) |
| `export_qualiopi_csv` | Staff | `course` | Consolidated diagnostics, exams, and hot/cold satisfaction UTF-8 BOM CSV |
| `export_cohort_csv` | Staff | `course` | Cohort progress and quiz metrics UTF-8 BOM semicolon-delimited CSV (`AdminService::exportCohortCsv()`) |
| `export_qualiopi_json` | Staff | `course` | Qualiopi dossier JSON (`schema_version: 2.0`, `audit_integrity`, `at_risk_learners`, `module_completion_matrix`, `learners`, `audit_logs`) via `AdminService::exportQualiopiJson()` |
| `export_audit_csv` | **Admin Only** | `category?`, `actor?` | Filters `$storage->getAuditLogs(1000, true)` via `AdminService::filterAuditLogs()` into UTF-8 BOM CSV (`AdminService::exportAuditLogsCsv()`) with `X-Audit-Chain-Status` header |
| `export_features_json` | **Admin Only** | — | Downloads portable JSON feature snapshot (`FeatureManager::exportConfigJson()`) |

---

## 5. Authenticated Form Actions (`POST` + CSRF)

### Learner and Classroom Forms

- **`update_profile`:** Updates `name` and `company`. Rotates password only
  after verifying `current_password` via `Auth::changePassword()`.
- **`submit_diagnostic`:** Scores `15` positioning QCM items and stores the
  recommended track (`fondamentaux-sql`, `cursus-complet`,
  `performance-tuning`).
- **`submit_exam`:** Scores `40` final exam QCM items (`75%` pass threshold).
  Blocked for non-staff when `lock_exam` is active. Issues CSPRNG certificate
  code `LP-PG18-CERT-<uid>-<8HEX>`.
- **`sign_attendance`:** Stores student signature and IP timestamp for half-day
  slot `J1_AM`..`J11_PM` checked by `Security::isValidHalfDayKey()`.
- **`sign_trainer_attendance` (Staff Only):** Countersigns learner attendance
  slots while keeping `return_student_id` and `return_track`.
- **`submit_satisfaction` / `submit_cold_satisfaction`:** Records hot and J+60
  Qualiopi satisfaction ratings.
- **`save_note_form`:** Server-side form fallback for personal note saves.
- **`save_classroom_state` (Staff Only):** Updates `broadcast_message`,
  `broadcast_level`, `lock_solutions`, `lock_exam`, and `active_track`.
- **`admin_apply_classroom_preset` (Staff Only):** Applies 1-click preset
  (`lecture`, `guided_lab`, `exam_lockdown`, or `open_review`).
- **`post_discussion` / `moderate_discussion`:** Creates posts, or resolves
  and deletes posts (Staff Only for moderation).

### Administrator-Only Control Plane (`$auth->isAdmin() === true`)

Non-admin callers receive HTTP `403` on all endpoints below:

- **`admin_clear_cache`:** Calls `CourseRepository::clearCatalogCache(): int`
  and logs deleted cache count.
- **`admin_create_user`:** Creates an account with `Auth::isValidRole()` check.
- **`admin_update_user`:** Updates profile, active flag, optional password, and
  `role` (`Auth::VALID_ROLES`). Protects super-admin `#1` and active self-admin
  (`$targetId === $selfId`) from self-demotion or deactivation.
- **`admin_toggle_user_active`:** Toggles active or suspended state
  (`StorageInterface::setUserActive()`). Suspended users fail login and log out
  mid-session (`Auth::isUserActive()`).
- **`admin_reset_password`:** Resets a user's bcrypt hash directly via
  `StorageInterface::adminResetUserPassword()`.
- **`admin_bulk_users`:** Executes `bulk_op` (`enroll`, `suspend`, `activate`)
  across `selected_user_ids` (`[data-bulk-select-all]`).
- **`admin_unlock_throttle`:** Clears an `email|ip` or `ip|<addr>` rate-limit
  entry via `StorageInterface::clearLoginThrottle()`.
- **`admin_delete_user`:** Deletes user accounts while blocking deletion of
  super-admin `#1` and the active admin
  (`$targetId <= 1 || $targetId === $selfId`).
- **`admin_update_enrollments`:** Updates `enrolled_courses` for one learner.
- **`admin_reset_user_progress`:** Calls
  `StorageInterface::resetUserProgress($userId, $courseSlug)`.
- **`admin_import_users_csv`:** Parses `csv_content` or `csv_payload`, detects
  `;`, `,`, or `\t`, strips UTF-8 BOM, and sanitizes cells with
  `Security::sanitizeCsvCell()`.
- **`admin_add_course` / `admin_toggle_course` / `admin_delete_course`:**
  Manages custom courses in `custom_courses.json`.
- **`admin_save_features`:** Persists overrides for all 10 flags in
  [config/features.php](../config/features.php) via
  `FeatureManager::updateFlags()`.
- **`admin_apply_feature_profile`:** Applies `profile_key` (`full_enterprise`,
  `classroom_workshop`, `exam_lockdown`, `static_hosting_nodocker`) via
  `FeatureManager::applyProfile()`.
- **`admin_save_course_features`:** Saves or clears per-course overrides via
  `FeatureManager::setCourseOverrides()` or `clearCourseOverrides()`.
- **`admin_import_features_json`:** Validates and imports `features_json` via
  `FeatureManager::importConfigJson()` (paired with `export_features_json`).
- **`admin_bulk_docker` (Staff / Admin):** Runs `$_POST['bulk_cmd']`
  (`stop_all`, `prune_stopped`, or `refresh_runtime`).
- **`admin_reap_idle_docker` (Staff / Admin):** Calls
  `DockerManager::reapIdleContainers()` (`max_idle_seconds`) to stop idle
  student containers.
- **`admin_heal_chaos` (Staff / Admin):** Calls
  `DockerManager::healChaosScenario()` to clean residual chaos locks and tables.
