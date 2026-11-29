# Administrator and Trainer Operations Guide

> **Scope:** Role boundaries (`student`, `trainer`, `admin`), modular Admin
> partials (`templates/partials/admin/tab_*.php`), Trainer Classroom Cockpit,
> Administrator Control Plane, and Qualiopi, Datadock, and SCORM 1.2 workflows.

![Admin and Qualiopi Cockpit](assets/screenshots/05-admin-qualiopi-cockpit.png)

---

## 1. Role Matrix (`Auth::VALID_ROLES`)

The portal checks every role value against
`Auth::VALID_ROLES = ['student', 'trainer', 'admin']`.

| Capability | `student` | `trainer` (`isStaff`) | `admin` (`isStaff` + `isAdmin`) |
| :--- | :---: | :---: | :---: |
| Course catalog, modules, quizzes, labs, notes | Enrolled courses | All courses | All courses |
| Personal Docker SQL sandbox and Chaos lab | Own container | Own + inspect student | Own + inspect student |
| Qualiopi Diagnostic, Attendance, Exam, Surveys | Self only | Countersign and inspect | Countersign and inspect |
| Trainer Cockpit (`cohort`, `qna`, `docker`) | HTTP `403` | Full access | Full access |
| Live Classroom Broadcast and Locks | — | Full access | Full access |
| Q&A Discussion Moderation (resolve, delete) | — | Full access | Full access |
| OPCO Attendance, Qualiopi Surveys, SCORM 1.2 | — | Full access | Full access |
| Bulk Docker Operations (`stop_all`, `reap_idle`) | — | Full access | Full access |
| Cohort CSV, Qualiopi JSON, Classroom Presets | — | Full access | Full access |
| Users Tab (create, suspend, reset, throttle, CSV) | — | Hidden / HTTP `403` | Full access |
| Courses Tab (`add`, `toggle`, `delete` custom) | — | Hidden / HTTP `403` | Full access |
| Audit Tab (filter, SHA-256 badge, CSV export) | — | Hidden / HTTP `403` | Full access |
| System Tab (10 flags, 4 profiles, 7 probes) | — | Hidden / HTTP `403` | Full access |

> [!NOTE]
> Any request to a trainer or admin action without the required role returns an
> explicit HTTP `403` status. JSON `api_*` routes return a JSON error payload,
> and web routes display a restricted access state.

---

## 2. Trainer Cockpit (`page=admin`)

Trainers and Administrators share the `admin` workspace orchestrated by
`src/Http/AdminController.php` and
[templates/pages/admin.php](../templates/pages/admin.php).

The controller checks `$auth->isAdmin($currentUser)` and lazy-loads datasets
into seven partial views under `templates/partials/admin/`:

- `tab_cohort.php` and `tab_qna.php` and `tab_docker.php`
- `tab_users.php` and `tab_courses.php` and `tab_audit.php` and `tab_system.php`

```mermaid
flowchart LR
    T["Trainer Login"] --> C["Cohort Tab (KPIs and At-Risk)"]
    C --> P["Apply Classroom Preset (lecture / guided_lab / exam_lockdown)"]
    P --> D["Docker Tab (Seed, Logs, Reap Idle, Heal Chaos)"]
    D --> Q["Q&A Tab (Reply and Resolve Threads)"]
    Q --> E["Compliance Exports (OPCO CSV, Cohort CSV, Qualiopi JSON)"]
```

![2. Trainer Cockpit (page=admin) diagram 1](assets/diagrams/admin-and-trainer-guide-d1.png)

![LightPath Learner Dashboard](assets/screenshots/02-learner-dashboard.png)

### 2.1 Executive Cohort KPIs, At-Risk Detection, and Completion Matrix

The `tab_cohort.php` partial computes cohort metrics in a single pass for
`$currentCourseSlug`. Preloaded progress payloads eliminate N+1 storage reads,
and cards display values with `tabular-nums`:

- **Roster Counts:** Active students (`active_students_count` and
  `students_count`) and staff count (`staff_count`).
- **Average Progress:** Cohort completion (`avg_modules_pct` and
  `avg_labs_pct`) across real module and lab counts.
- **Evaluations:** Certification pass count and rate (`exams_passed_count`,
  `exam_pass_rate`), completed diagnostics (`diagnostics_count`), and total quiz
  attempts (`quizzes_total_count`).
- **Attendance and Surveys:** Average signed attendance
  (`avg_attendance_half_days` slots and `avg_attendance_hours` at `3.5h` per
  slot) and survey responses (`surveys_count`).
- **At-Risk Detection (`AdminService::detectAtRiskLearners()`):** Flags active
  enrolled learners below the threshold (default `20%`) with `.at-risk-badge`
  indicators (`0%` inactivity or `< threshold`).
- **Completion Matrix (`AdminService::computeModuleCompletionMatrix()`):**
  Displays per-module and per-lab completion percentages, quiz attempts, and
  average quiz scores.

Staff members export cohort records through two endpoints:

- **`action=export_cohort_csv` (`AdminService::exportCohortCsv()`):** Emits a
  formula-safe, semicolon-delimited UTF-8 BOM CSV file.
- **`action=export_qualiopi_json` (`AdminService::exportQualiopiJson()`):**
  Emits a JSON dossier (`schema_version: 2.0`) with `audit_integrity`,
  `at_risk_learners`, `module_completion_matrix`, metrics, and audit logs.

### 2.2 Live Classroom Broadcast, Presets, and Security Locks

Trainers manage live workshop state per course slug using
`save_classroom_state` and `admin_apply_classroom_preset`:

- **1-Click Presets (`.preset-toolbar`):** `action=admin_apply_classroom_preset`
  applies `lecture`, `guided_lab`, `exam_lockdown`, or `open_review`. Each
  preset updates `lock_solutions`, `lock_exam`, and broadcast state atomically.
- **Broadcast Banner:** `broadcast_message`, `broadcast_level`, and
  `active_track` show a top alert banner (`info` or `warning`) across learner
  pages and set the active track filter.
- **Solution Lock (`lock_solutions`):** Hides lab `Corrigé` views and blocks
  `api_run_lab_solution` for non-staff users.
- **Exam Lock (`lock_exam`):** Blocks non-staff users
  (`!$auth->isStaff($currentUser)`) from starting or submitting the 40-question
  Certification Exam.
- **Per-Learner Navigation (`return_student_id`, `return_track`):** Opens an
  individual learner Attendance sheet or Diagnostic without losing track state.

### 2.3 Q&A Moderation (`qna` Tab)

- List all unresolved and resolved course threads via
  `StorageInterface::getAllCourseDiscussions()`.
- Reply officially (`action=post_discussion`), resolve or reopen threads
  (`action=moderate_discussion`), or delete inappropriate posts.

### 2.4 Classroom Docker Fleet Operations (`docker` Tab)

- **Fleet Summary (`DockerManager::getFleetSummary()`):** Reports `docker_live`
  versus `cloud_simulated` mode, running/stopped/max container counts, primary
  cluster status, and idle container counts.
- **Per-User Controls:** Inspect containers (`lp_pg18_user_<id>`, port
  `5500 + userId`), run **Start**, **Restart**, **Stop**, **Seed**
  (`api_seed_lab`), read **PostgreSQL Logs** (`api_docker_logs`), or **Reset**
  (`data-cmd="reset"` with browser confirmation).
- **Room-Wide Cleanup:** Execute `action=admin_bulk_docker` (`stop_all`,
  `prune_stopped`, `refresh_runtime`), `action=admin_reap_idle_docker`
  (`DockerManager::reapIdleContainers()`), and `action=admin_heal_chaos`
  (`DockerManager::healChaosScenario()`).

---

## 3. Administrator Control Plane (`admin`-Only Tabs)

Only `$auth->isAdmin($currentUser)` users can view and submit requests to the
four administrative tabs.

### 3.1 Users, Bulk Lifecycle, and Throttle Management (`tab_users.php`)

- **Live Filtering (`AdminService::filterUsers()`):** Search by name, email, or
  company (UTF-8 case-insensitive) and filter by role (`student`, `trainer`,
  `admin`).
- **Account Lifecycle:** Password inputs use `type="password"` with zero default
  values in HTML. Role updates check `Auth::VALID_ROLES`.
- **Status and Resets:** Toggle active state via
  `action=admin_toggle_user_active` (`setUserActive()`), which terminates active
  sessions for suspended accounts via `Auth::isUserActive()`. Reset passwords
  via `action=admin_reset_password` (`adminResetUserPassword()`).
- **Bulk Operations (`action=admin_bulk_users`):** Select rows with
  `[data-bulk-select-all]` checkboxes and run `enroll`, `suspend`, or
  `activate`.
- **Login Throttle Unlock (`action=admin_unlock_throttle`):** Inspect active
  `email|ip` and `ip|<addr>` buckets with
  `StorageInterface::listLoginThrottles()` and clear lockouts via
  `clearLoginThrottle()`.
- **Course Enrollments (`action=admin_update_enrollments`):** Assign course
  slugs per learner. `Auth::canAccessCourse()` maps unset or `null` enrollments
  to `['postgresql-18']`, maps an explicit `[]` to zero courses, and grants
  staff global visibility.
- **Reset Progress (`action=admin_reset_user_progress`):** Clear module, lab,
  and quiz completion history for one learner and course slug.
- **Bulk CSV Import (`action=admin_import_users_csv`):** Paste CSV or TSV text
  (`csv_content` or `csv_payload`). The parser detects `;`, `,`, or `\t`, strips
  UTF-8 BOM, and skips header rows. It expects
  `Name;Email;Company;Role;Password`, sets a CSPRNG fallback password, maps
  invalid roles to `student`, and calls `Security::sanitizeCsvCell()`.

### 3.2 Course Catalog (`tab_courses.php`)

- **Register Custom Course (`action=admin_add_course`):** Add external course
  directories verified via `Security::isPathInside()` into
  `custom_courses.json`. Reserved slugs such as `'postgresql-18'` are rejected.
- **Toggle and Delete (`action=admin_toggle_course`, `admin_delete_course`):**
  Enable, disable, or delete custom course entries without editing core config.

### 3.3 Audit Trail, SHA-256 Chain Verification, and CSV Export (`tab_audit.php`)

- **Retention and Rotation:** Active logs hold up to `1,000` events. Older
  records archive automatically into monthly `audit_logs_YYYYMM` buckets via
  `JsonStorage::logAuditEvent()`.
- **Tamper-Evident SHA-256 Chain:**
  `AdminService::buildAuditExportMetadata()` calls `verifyAuditIntegrity(true)`
  across active and archived logs. It reports total checked entries, chained
  entries, pre-chain `legacy_unchained` records, and `broken_links_count` using
  `.integrity-pill-ok` or `.integrity-pill-error`.
- **Filter and Export (`action=export_audit_csv`):**
  - The Audit tab lazy-loads `$storage->getAuditLogs(200, true)`.
  - `export_audit_csv` filters up to `1,000` entries via
    `AdminService::filterAuditLogs()` by `category` (`AUTH_`, `ADMIN_`,
    `DOCKER_`) and `actor`, sanitized by `Security::sanitizeCsvCell()`.

### 3.4 Feature Flags, Profiles, Overrides, and System Health (`tab_system.php`)

Administrators toggle 10 categorized runtime flags via
`action=admin_save_features` and `FeatureManager`:

| Flag Key | Category | Dependencies | Effect When Disabled |
| :--- | :--- | :--- | :--- |
| `self_registration` | Authentication and Access | — | Hides registration form and blocks `action=register` |
| `demo_quick_login` | Authentication and Access | — | Hides 1-click demo login buttons on login page |
| `docker_labs` | Labs and Practice | — | Hides Docker controls, Savepoints, `pgbench`, PG18 Diag, Readiness, SQL workbench |
| `chaos_engineering` | Labs and Practice | `docker_labs` | Disables `api_chaos` fault injection automatically when `docker_labs` is off |
| `gamification` | Pedagogy and Engagement | — | Hides XP bar, DBA rank, and competency badges |
| `qna_forum` | Pedagogy and Engagement | — | Hides module and lab Q&A thread forms |
| `personal_notes` | Pedagogy and Engagement | — | Hides `notes` sidebar link and blocks note editing and export |
| `flashcards_srs` | Pedagogy and Engagement | — | Hides `flashcards` sidebar link and blocks SRS endpoints |
| `scorm_export` | Compliance and Exports | — | Hides and blocks SCORM 1.2 manifest and ZIP export controls |
| `cold_satisfaction_j60` | Compliance and Exports | — | Hides the Qualiopi J+60 delayed satisfaction workflow |

Additional controls on `tab_system.php` include:

- **Deployment Profiles (`action=admin_apply_feature_profile`):** Apply
  `full_enterprise`, `classroom_workshop`, `exam_lockdown`, or
  `static_hosting_nodocker` via `FeatureManager::applyProfile()`.
- **Per-Course Overrides (`action=admin_save_course_features`):** Call
  `FeatureManager::setCourseOverrides()` or `clearCourseOverrides()` to tailor
  any of the 10 flags for one course slug.
- **JSON Config Export and Import (`export_features_json`,
  `admin_import_features_json`):** Transfer snapshots with
  `FeatureManager::exportConfigJson()` and `importConfigJson()`.
- **Catalog Cache Flush (`action=admin_clear_cache`):** Run
  `CourseRepository::clearCatalogCache(): int` and log the deleted file count.

The **System Health** panel (`.admin-split-grid` +
`AdminService::getSystemHealthReport()`) runs 7 real-time probes with
`.table-col-nowrap` status badges:

1. PHP version and required extensions (`json`, `mbstring`, `zip`, `pdo`).
2. Persistence status (PDO active flag and `$pdoCheck->getLastError()` versus
   writable JSON directory).
3. Cache directory writability and footprint (`storage/data/parsed_cache/*.html`
   and `catalog_cache_*.json`).
4. Docker orchestration runtime (`wsl`, `native`, or `cloud_simulated`, plus
   active versus total containers).
5. Loaded course catalog count (`$courseRepo->getAllCourses()`).
6. Production secret hygiene (`LMS_CERT_HMAC_SECRET` or `APP_SECRET` presence
   and non-default Docker password check).
7. Tamper-evident SHA-256 audit chain integrity via
   `buildAuditExportMetadata()`.

---

## 4. Qualiopi, Datadock, and SCORM 1.2 Compliance Workflows

1. **Positioning Diagnostic (`page=diagnostic`):** `15` balanced QCM items
   (`LmsCatalog::getDiagnosticQuestions()`) assign learners to recommended
   tracks:
   - Score `< 45%` maps to `fondamentaux-sql`.
   - Score `45%` to `74%` maps to `cursus-complet`.
   - Score `>= 75%` maps to `performance-tuning`.
2. **Half-Day OPCO Attendance (`page=attendance`, `J1_AM`..`J11_PM`):** Learner
   signatures record an IP timestamp and pair with trainer countersignatures
   (`sign_trainer_attendance`). Export via `action=export_attendance_csv`.
3. **Formative and Summative Evaluation:**
   - Module quizzes run server-side grading (`api_submit_quiz`).
   - Practical 7-pillar labs validate via SQL oracles (`api_validate_lab`).
   - Final Exam (`page=exam`) asks `40` questions (`8` per DBA domain, `75%`
     pass threshold) and issues `LP-PG18-CERT-<uid>-<8HEX>` verifiable at
     `index.php?page=verify&code=...` with an offline SVG QR code
     (`Security::renderVerificationQrSvg()`).
4. **Hot and Cold J+60 Satisfaction (`page=satisfaction`):** Record immediate
   and J+60 feedback, then export via `action=export_qualiopi_csv`.
5. **SCORM 1.2 Interoperability (`export_scorm_manifest`, `export_scorm_zip`):**
   Package `imsmanifest.xml` and SCO files using `ZipArchive` or the pure-PHP
   PKZIP fallback (`DownloadController::buildScorm12ZipPackage()`).
