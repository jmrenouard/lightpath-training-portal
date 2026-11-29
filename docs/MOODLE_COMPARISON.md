# Moodle LMS (4.5 LTS / 5.0) vs LightPath Training Portal (`v2.0.0`)

> **Scope:** Objective technical benchmark comparing **Moodle LMS (4.5 LTS /
> 5.0)** with **LightPath Training Portal (`v2.0.0`, Ref.
> `LP-LMS-QUALIOPI-2026`)**, followed by a prioritized roadmap (`FEAT-01`
> through `FEAT-20`) and explicit architectural anti-goals.
>
> **Related Docs:** [README.md](../README.md) |
> [ARCHITECTURE.md](ARCHITECTURE.md) | [SECURITY.md](SECURITY.md)

---

## 1. Executive Positioning and Architectural Philosophy

**Moodle LMS (4.5 LTS / 5.0)** and **LightPath Training Portal (`v2.0.0`)**
target different operational models:

- **Moodle 4.5 LTS / 5.0** serves universities, K-12 districts, and
  multi-department enterprises. It uses a monolithic PHP codebase with a
  mandatory DB (`PostgreSQL`, `MySQL`, or `MariaDB`) and `moodledata` storage.
  It also requires Composer, Node/Grunt/Babel builds, a 1-minute `cron.php`
  worker, Redis/Memcached caches, and 2,000+ community plugins.
- **LightPath Training Portal (`v2.0.0`)** is a **Zero-Dependency PHP `>= 8.3`
  DevOps and Qualiopi Engine** for technical bootcamps.
  - It boots without Composer runtime libs or Node.js via
    [src/bootstrap.php](../src/bootstrap.php) in `php:8.3-cli-alpine3.21` or
    `php -S`.
  - It reads Git-tracked Markdown (`LMS_COURSE_ROOT`), runs PostgreSQL 18
    Docker sandboxes, and enforces `style-src 'self'` with zero CDNs.

### Architectural Comparison at a Glance

| Dimension | Moodle LMS (4.5 LTS / 5.0) | LightPath Training Portal (`v2.0.0`) |
| :--- | :--- | :--- |
| **Core Philosophy** | Academic breadth via web-configured courses and plugin ecosystem | High-rigor technical labs, Git-native content, turnkey Qualiopi compliance |
| **PHP and Build Toolchain** | PHP `8.1–8.3` (`4.5 LTS`) / `8.2–8.4` (`5.0`), Composer vendor libs, Node/Grunt JS build | PHP `>= 8.3` (`composer.json`), custom PSR-4 autoloader ([src/bootstrap.php](../src/bootstrap.php)), zero runtime Composer/Node dependencies |
| **Mandatory Infrastructure** | Relational DB + `moodledata` + web server + 1-min `cron.php` + MUC/Redis cache | Single PHP process or container, dual driver via `StorageInterface` (`JsonStorage` flat files or `PdoStorage` via `lms_kv_store`) |
| **Course Authoring Source** | Database-stored HTML edited via TinyMCE 6 WYSIWYG (`mod_page`, `mod_book`) | Git-tracked Markdown course packs (`config/courses.php`, `CourseRepository`, `MarkdownParser`) + offline 16:9 PNGs and Mermaid SVGs |
| **Hands-On Technical Labs** | External plugins required (`mod_vpl` + jail server, `qtype_coderunner` + Jobe, or LTI) | Built-in `DockerManager` + `LabSqlRunner` + `SakilaSeeder` (per-learner PG18 containers, savepoints, bounded `pgbench`, `DO $$` oracles) |
| **Regulatory Audit Trail** | Assembled via optional plugins (`mod_attendance`, `mod_customcert`, `mod_feedback`) | Native 7-pillar Qualiopi workflow, half-day OPCO dual signatures, CSPRNG + offline SVG QR check, SHA-256 hash-chained audit logs |
| **Security and CSP Posture** | Rich plugin surface, TinyMCE/AMD/plugins often require relaxed CSP (`'unsafe-inline'`) | Strict `style-src 'self'`, SHA-256 `script-src`, zero inline `style=` / `on*=` attributes in `src/` and `templates/`, zero external CDNs |

### Selection and Coexistence Strategy

```mermaid
flowchart LR
    Org["Training Organization / Engineering Team"] --> Q{"Primary Workload?"}
    Q -->|"University / Multi-Faculty Catalog / Complex Grading"| M["Deploy Moodle 4.5 LTS / 5.0"]
    Q -->|"Hands-On DevOps & SQL Labs / Zero-Ops / Qualiopi Audits"| L["Deploy LightPath Portal v2.0.0"]
    L -->|"Current Export (v2.0.0)"| SC["SCORM 1.2 ZIP Package (DownloadController::buildScorm12ZipPackage)"]
    SC -->|"Import SCO"| M
    M -->|"Planned Interop (FEAT-12 / v2.3)"| LTI["Launch LightPath Docker SQL Labs via LTI 1.3 Advantage"]
    LTI --> L
```

![Selection and Coexistence diagram](assets/diagrams/moodle-comparison-d1.png)

1. **Choose LightPath Training Portal (`v2.0.0`):** Deploy it for technical
   bootcamps that need per-learner Docker labs and Git-versioned content. It
   delivers zero-CDN CSP and out-of-the-box Qualiopi and OPCO audit evidence.
2. **Choose Moodle (4.5 LTS / 5.0):** Deploy it for large multi-faculty
   programs that need 15+ question types, peer workshops, and weighted
   gradebooks. It also fits teams needing `mod_assign` rubrics, SAML/OIDC, and
   100+ UI languages.
3. **Coexist Today and Tomorrow:** Organizations running Moodle can export
   LightPath courses today as standalone SCORM 1.2 archives
   (`action=export_scorm_zip`). They can launch PG18 Docker labs from Moodle
   once LTI 1.3 Advantage (`FEAT-12`) ships in `v2.3`.

---

## 2. Comprehensive 12-Domain Feature Matrix

All LightPath capabilities below reflect `config/courses.php`,
`config/features.php`, `public/index.php`, `src/Core/*`, `src/Course/*`, and
`src/Docker/*` in `v2.0.0`.

| # | Domain | Moodle LMS (4.5 LTS / 5.0) | LightPath Training Portal (`v2.0.0`) | Assessment and Gap Status |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **Runtime Footprint and Installation** | Requires relational DB (`pgsql`/`mysql`/`mariadb`), `moodledata` filestore, Composer libraries, Node/Grunt tooling, 1-min `admin/cli/cron.php`, and Redis/Memcached MUC caches. | Zero Composer/Node runtime deps, custom PSR-4 autoloader ([src/bootstrap.php](../src/bootstrap.php)), PHP `>= 8.3` + `ext-json` + `ext-pdo`, pure-PHP UTF-8 and PKZIP fallbacks, boots via `docker compose up -d` or `php -S`, dual `JsonStorage` / `PdoStorage`. | **LightPath Leads** on simplicity, startup time, and zero-ops portability. |
| **2** | **Content Authoring and Studio Rendering** | Browser WYSIWYG authoring (TinyMCE 6 default, Atto removed in 5.0), `mod_page`, `mod_book`, `mod_lesson`, `mod_folder`, course subsections (`4.5+`), native H5P content bank, manual export without slide generation. | Git-tracked Markdown engine (`CourseRepository`, `MarkdownParser`, `DownloadController`), ships 2 MIT packs (`examples/demo-course/` and `examples/git-basics-course/`) plus `LMS_COURSE_ROOT` (`postgresql-18`: `34` modules, `34` labs, `69` cheatsheets, `18` ref docs, `35` `pgscripts`), 5 GitHub alerts, cached Mermaid + local `mermaid.min.js`, 16:9 slide viewer (`slides_cache`), multi-format downloads, HTTP `206`/`416` MP4 streaming, Markdown notes (`export_notes_md`). | **Parity / Different Model** — LightPath leads on Git/Markdown + Studio deliverables, Moodle leads on WYSIWYG editing. |
| **3** | **Interactive Hands-On Labs and Sandboxing** | Core lacks container orchestration or SQL execution, requiring `mod_vpl` (+ jail server), `qtype_coderunner` (+ Jobe), or LTI tools. | Built-in `DockerManager`, `LabSqlRunner`, `SakilaSeeder`: per-learner `lp_pg18_user_<id>` PG18 containers (`port = 5500 + userId`, `--memory=1g --cpus=1.0`, quota `40`), native/WSL2/`cloud_simulated`, **12 Sakila tables**, **4 `pgbench` tables (`1,000` rows)**, **4 extensions**, `lms_student` + `PGOPTIONS` + `stripCommentsAndLiterals()`, `5` `pg_dump -Fc` savepoints, bounded `pgbench`, PG18 diag, 34-lab readiness and oracles, `splitLabEnonceAndCorrige()`, `reapIdleContainers()`, 4 Chaos scenarios + `healChaosScenario()`. | **LightPath Leads** decisively for SQL, PostgreSQL, and containerized CLI/DBA workshops. |
| **4** | **Assessments, Question Banks, and Assignments** | Shared Question Bank (`mod_quiz`, redesigned course shared bank in `5.0`) with 15+ question types plus `mod_assign` (file/text uploads, blind grading, PDF annotation, rubrics). | Server-graded single-choice (`A–D`) MCQs (`MarkdownParser::extractQuizQuestions()`, `LmsCatalog::evaluateDiagnostic()`, `LmsCatalog::evaluateFinalExam()` at `>= 75%` pass threshold). Lacks reusable Question Bank (`FEAT-04`) and assignment uploads/rubrics (`FEAT-05`). | **Moodle Leads** — Addressed in `P1 / v2.2` via `FEAT-04` and `FEAT-05`. |
| **5** | **Grading, Completion, and Conditional Progression** | Unified Gradebook (weighted categories, natural/mean/median aggregation, custom scales, overrides, history, exports), Activity/Course Completion, Restrict Access rules. | Tracks `completed_modules`, `completed_labs`, `quiz_scores`, diagnostic/exam scores, global percentage, plus `lock_solutions` and `lock_exam`. Lacks weighted gradebook (`FEAT-06`) and prerequisite chains (`FEAT-07`). | **Moodle Leads** — Addressed in `P1 / v2.2` via `FEAT-06` and `FEAT-07`. |
| **6** | **Compliance, Proctoring, and Regulatory Trails** | No native Qualiopi 7-pillar lab standard, half-day OPCO dual-countersigned register, J+60 survey flow, or offline deterministic QR check. | Native Qualiopi/Datadock pipeline: Indicator 8 diagnostic, half-day attendance (`J1_AM`..`J11_PM`) with IP/SHA-256 + trainer countersignature, `api_heartbeat`, Indicator 11 exam + CSPRNG certificates, `21x21` SVG QR (`page=verify`), hot + J+60 cold surveys, CSV/JSON dossiers (`exportQualiopiJson()`), SHA-256 hash-chained audit logs (`verifyAuditIntegrity()`). | **LightPath Leads** natively for Qualiopi, Datadock, and OPCO auditability. |
| **7** | **Interoperability and Standards** | Inbound SCORM 1.2 (`mod_scorm`), H5P (`mod_h5pactivity`), LTI 1.3 Provider and Consumer (`mod_lti`, `enrol_lti`), Open Badges v2.0/v2.1, `.mbz` backups, plugin `xAPI`/`cmi5`. | Outbound SCORM 1.2 `imsmanifest.xml` (`generateScormManifest()`) and `.zip` (`buildScorm12ZipPackage()`). Lacks `.lpcourse.zip` archives (`FEAT-10`), inbound SCORM/H5P/`xAPI`/`cmi5` (`FEAT-11`), LTI 1.3 (`FEAT-12`), and Open Badges v3.0 (`FEAT-13`). | **Moodle Leads** — Addressed in `P2 / v2.3` via `FEAT-10`, `FEAT-11`, `FEAT-12`, `FEAT-13`. |
| **8** | **Authentication, RBAC, and Enterprise Identity** | OAuth 2.0 / OIDC, LDAP, SAML 2.0 (`auth_saml2`), core `tool_mfa` (TOTP/WebAuthn), self-service email reset, granular capabilities. | CSPRNG first-boot admin credentials, `demo_quick_login` off by default, dummy bcrypt check, dual-bucket `login_throttle` (`5` / `email\|ip`, `25` / `ip`), session idle TTL (`7200s`), `isUserActive()`, 3 roles, `Auth::canAccessCourse()`, CSV roster import, bulk actions. Lacks self-service password reset (`FEAT-03`) and SSO/TOTP (`FEAT-09`). | **Moodle Leads** on enterprise IdP federation — Addressed in `P0` (`FEAT-03`) and `P2` (`FEAT-09`). |
| **9** | **Cohort and Schedule Management** | Site/category Cohorts, Groups and Groupings, Calendar UI with `.ics` feeds, `enrol_self` keys and windows, BigBlueButton sessions. | Track/day schedules in `config/courses.php`, `enrolled_courses`, CSV cohort import, live broadcast banner with 4 presets, `FeatureManager` (`10` flags, `4` profiles, course overrides). Lacks multi-session cohorts + `.ics` (`FEAT-08`) and enrollment keys/windows (`FEAT-20`). | **Moodle Leads** — Addressed in `P1` (`FEAT-08`) and `P3` (`FEAT-20`). |
| **10** | **Collaborative Learning and Communication** | `mod_forum`, `mod_workshop` peer review, `mod_choice` polls, `mod_wiki`, `mod_glossary`, messaging, cron-dispatched notifications. | Per-module/per-lab Q&A threads (`qna_forum`) with trainer moderation (`tab_qna.php`), searchable glossary (`LmsCatalog::getGlossary()`), broadcast banner. Lacks outbound notifications (`FEAT-14`) and peer workshops, polls, or wikis (`FEAT-16`). | **Moodle Leads** — Addressed in `P2` (`FEAT-14`) and `P3` (`FEAT-16`). |
| **11** | **Analytics, Gamification, and AI** | Competency-Based Education (`CBE`), `quiz_statistics` psychometrics, `tool_analytics` ML models, `core_ai` (`4.5` / `5.0`) for OpenAI/Ollama, XP via external plugins. | Built-in `Gamification::computeUserBadgesAndXp()` (`5` ranks, `8` badges), SRS flashcards (`53` PG18 / `12` Git), `computeCohortKpis()`, `detectAtRiskLearners()`, `computeModuleCompletionMatrix()`, `verifyAuditIntegrity()`. Lacks CBE (`FEAT-17`), psychometrics (`FEAT-18`), and opt-in AI (`FEAT-19`). | **Mixed** — LightPath includes zero-plugin XP/SRS/KPIs, Moodle leads on CBE, psychometrics, and AI (`P3`: `FEAT-17`..`FEAT-19`). |
| **12** | **Internationalization, Branding, and Security** | 100+ AMOS language packs, Boost/custom themes, 2,000+ plugins, broad surface often requires relaxed CSP (`'unsafe-inline'`). | Audited by `tests/test_coverage_audit.php`: `style-src 'self'`, SHA-256 `script-src`, zero inline `style=`/`on*=`, zero external CDNs, `verifySameOriginRequest()`, CSRF, `sanitizeCsvCell()`, `isPathInside()`, WCAG 2.1 AA, `tabular-nums`. French-only UI (`FEAT-01`), fixed branding (`FEAT-02`), no REST API (`FEAT-15`) or hooks (`FEAT-20`). | **Mixed** — LightPath leads on CSP/supply-chain security, Moodle leads on i18n and white-labeling (`P0`: `FEAT-01`, `FEAT-02`). |

---

## 3. Where LightPath Leads Today (5 Concrete Advantages)

1. **Zero-Dependency Operational Footprint and Instant Portability:**
   - LightPath `v2.0.0` runs on PHP `>= 8.3` with `ext-json` and `ext-pdo`
     (`composer.json`) and zero Composer vendor trees or Node.js builds.
   - Workshops start in seconds via `docker compose up -d` or `php -S` using
     `JsonStorage` or `PdoStorage` plus pure-PHP UTF-8 and PKZIP fallbacks.
2. **Native Per-Learner PostgreSQL 18 Docker Sandboxes and SQL Oracles:**
   - `DockerManager`, `LabSqlRunner`, and `SakilaSeeder` provision
     `lp_pg18_user_<id>` containers (`--memory=1g --cpus=1.0`, quota `40`) with
     12 Sakila tables, 4 `pgbench` tables, and 4 extensions.
   - Queries run under `lms_student` with `PGOPTIONS` timeouts,
     `stripCommentsAndLiterals()`, `5` savepoints, bounded `pgbench`, 34-lab
     readiness and oracles, `4` Chaos scenarios, and `cloud_simulated` fallback.
3. **Git-Native Markdown and Multi-Format Studio Course Packs:**
   - `CourseRepository` and `MarkdownParser` read Git-versioned directories
     (`LMS_COURSE_ROOT`, `examples/demo-course/`,
     `examples/git-basics-course/`).
   - One source drives HTML views, ScrollSpy TOC, `<details>` quizzes, 7-pillar
     labs, 16:9 slide decks (`slides_cache`), Mermaid SVGs/PNGs, downloads, and
     HTTP `206`/`416` MP4 streams.
4. **Turnkey Qualiopi, Datadock, and OPCO Compliance Pipeline:**
   - The portal includes Indicator 8 diagnostics and half-day attendance
     (`J1_AM`..`J11_PM`, `3.5h` per slot) with trainee and trainer signatures.
   - It tracks `api_heartbeat`, runs Indicator 11 exams with CSPRNG
     certificates, verifies `21x21` SVG QR codes (`page=verify`), and exports
     surveys, CSV/JSON dossiers, and SHA-256 audit chains.
5. **Strict Zero-CDN, Zero-Inline-Style CSP and Supply-Chain Security:**
   `tests/test_coverage_audit.php` checks `style-src 'self'`, SHA-256
   `script-src`, zero inline `style=` or `on*=` attributes, and zero CDNs. It
   also verifies `verifySameOriginRequest()`, CSRF checks, timing-safe `Auth`,
   `login_throttle` lockouts, `isPathInside()`, and `sanitizeCsvCell()`.

---

## 4. Canonical Gap Analysis and Feature Backlog (`FEAT-01`..`FEAT-20`)

Each backlog item maps a gap against Moodle 4.5 LTS / 5.0 into an actionable
feature that keeps LightPath's zero-dependency, zero-CDN, strict CSP design.

### Priority P0 (`v2.1` — Global OSS Adoption and Self-Service Auth)

| ID | Feature and Scope | Moodle Baseline | LightPath `v2.0.0` Gap and Target Plan |
| :--- | :--- | :--- | :--- |
| `FEAT-01` | **Multi-Language i18n Engine (`FR`/`EN` dictionaries, locale switcher, English demo pack)** | 100+ AMOS language packs, per-user and per-course locale resolution | **Gap:** UI strings in `templates/*`, `src/*`, and `LmsCatalog` are French-only.<br/>**Plan:** Add zero-dep dictionary loader (`src/Core/I18n.php`, `config/lang/{fr,en}.php`), `locale` switcher, English pack `examples/demo-course-en/`, and localized diagnostic/exam items. |
| `FEAT-02` | **Visual Identity, Hero Banner (`1280x640`), OpenGraph Preview, White-Label Tokens** | Boost/Classic themes with logo, favicon, color presets, SCSS overrides | **Gap:** Branding hardcodes LightPath assets without `1280x640` OpenGraph preview or tenant overrides.<br/>**Plan:** Add `public/assets/img/og_banner_1280x640.png`, `<meta property="og:*">` tags, and `config/branding.php` generating a static CSS token sheet under `style-src 'self'`. |
| `FEAT-03` | **Self-Service Password Reset and Email Verification** | Built-in forgot-password token flow and SMTP email confirmation | **Gap:** Unauthenticated users cannot reset forgotten passwords or verify email.<br/>**Plan:** Add hashed CSPRNG `password_resets` tokens, rate-limited `forgot_password` / `reset_password` / `verify_email` actions in `AuthController`, and pluggable mail transport. |

### Priority P1 (`v2.2` — Rich Assessment, Assignments, Gradebook, and Cohorts)

| ID | Feature and Scope | Moodle Baseline | LightPath `v2.0.0` Gap and Target Plan |
| :--- | :--- | :--- | :--- |
| `FEAT-04` | **Shared Question Bank and Rich Question Types (multi-select, Cloze, code/SQL match, random pools)** | `mod_quiz` + Moodle `5.0` shared Question Bank (15+ types, random draws) | **Gap:** `MarkdownParser` and `LmsCatalog` support only single-choice `A–D` MCQs.<br/>**Plan:** Add `src/Course/QuestionBank.php` for tagged categories, random draws, multi-select, Cloze, and SQL/CLI output-matching checks via `LabSqlRunner`. |
| `FEAT-05` | **Learner Assignment Submissions and Trainer Rubric Grading (`mod_assign`)** | `mod_assign` with file uploads, online text, due dates, blind grading, rubrics | **Gap:** Non-SQL deliverables (diagrams, Python scripts, post-mortems) cannot be submitted or rubric-graded.<br/>**Plan:** Add `src/Course/AssignmentService.php` with MIME/size/`isPathInside()` checks, rubric scoring, trainer feedback, and audit events. |
| `FEAT-06` | **Unified Weighted Gradebook, Scales, and Transcript Export** | Weighted categories, custom scales, overrides, grade history, exports | **Gap:** Quizzes, labs, diagnostics, and exams lack unified weights or transcripts.<br/>**Plan:** Add `src/Core/GradebookService.php` aggregating weighted scores with pass scales, audited overrides, and formula-safe CSV/PDF transcripts. |
| `FEAT-07` | **Conditional Access and Prerequisite Chains** | Restrict Access rules by completion, min score, date window, or group | **Gap:** Classroom locks (`lock_solutions`, `lock_exam`) apply globally per course.<br/>**Plan:** Add declarative `prerequisites` (`min_quiz_pct`, `required_modules`, `required_labs`, `unlock_after`, `unlock_until`) evaluated in `CourseRepository` and controllers. |
| `FEAT-08` | **Multi-Session Cohorts, Course Groups, and `.ics` Calendar Export** | Site Cohorts, Groups/Groupings, Calendar UI with `.ics` feeds | **Gap:** Enrollments bind directly to slugs without delivery sessions (`2026-Q2-Paris`), sub-groups, or `.ics` feeds.<br/>**Plan:** Add `cohorts` and `sessions` entities (`cohort_id`, trainer, `AM`/`PM` dates) plus pure-PHP RFC 5545 `.ics` export in `DownloadController`. |

### Priority P2 (`v2.3` — Enterprise Auth, LMS Interoperability, and Notifications)

| ID | Feature and Scope | Moodle Baseline | LightPath `v2.0.0` Gap and Target Plan |
| :--- | :--- | :--- | :--- |
| `FEAT-09` | **Enterprise SSO (`OIDC / OAuth 2.0 / SAML 2.0 / LDAP`) and TOTP 2FA** | OAuth 2.0/OIDC, LDAP, `auth_saml2`, core `tool_mfa` | **Gap:** Authentication uses local email + bcrypt only.<br/>**Plan:** Build pure-PHP OIDC/PKCE client, SAML 2.0/LDAP adapters behind `FeatureManager`, and RFC 6238 TOTP 2FA with offline SVG QR (`renderVerificationQrSvg()`). |
| `FEAT-10` | **Portable Course and Cohort Archives (`.lpcourse.zip`)** | Portable `.mbz` course backup/restore with optional user data | **Gap:** Courses/cohorts cannot be exported or restored across portal instances via UI.<br/>**Plan:** Define checksummed `.lpcourse.zip` archives bundling Markdown, assets, `courses.php` metadata, `FEAT-04` banks, and cohort progress with zip-slip checks (`isPathInside()`). |
| `FEAT-11` | **Inbound SCORM 1.2 / H5P Player and `xAPI` / `cmi5` LRS Telemetry** | `mod_scorm`, `mod_h5pactivity`, plugin `xAPI`/`cmi5` LRS forwarding | **Gap:** LightPath exports outbound SCORM 1.2 only and lacks `xAPI`/`cmi5` LRS.<br/>**Plan:** Add sandboxed iframe SCORM 1.2 (`window.API`) / self-hosted H5P runtime plus async `xAPI` (`1.0.3`) / `cmi5` emitter and local `StorageInterface` store. |
| `FEAT-12` | **LTI 1.3 Advantage Provider and Consumer (Docker Labs in Moodle/Canvas)** | Core `mod_lti` and `enrol_lti` with OIDC launch, Deep Linking, AGS passback | **Gap:** External LMS platforms cannot launch PG18 Docker labs via SSO or pull grades.<br/>**Plan:** Implement LTI 1.3 OIDC + RS256 JWT (`openssl_*` stdlib) as an **LTI Tool Provider** exposing Docker labs and AGS score passback, plus optional Consumer. |
| `FEAT-13` | **Open Badges v3.0 Verifiable Credentials Export** | Core `core_badges` issuing Open Badges v2.0/v2.1 JSON-LD assertions | **Gap:** Learners earn 8 internal badges but cannot export portable verifiable badges.<br/>**Plan:** Generate signed W3C VC / 1EdTech Open Badges v3.0 JSON-LD assertions linked to `page=verify`. |
| `FEAT-14` | **Outbound Notifications (SMTP, Webhooks, Slack/Teams, J+60 Triggers)** | Cron-scheduled email, mobile push, and messaging providers | **Gap:** `cold_satisfaction_j60` and Q&A replies lack outbound reminders.<br/>**Plan:** Add pure-PHP `STARTTLS`/`SMTPS` and signed JSON webhook dispatcher (`src/Core/Notifier.php`) triggered on Q&A, `FEAT-03` resets, missing attendance, and `bin/notify-due.php`. |
| `FEAT-15` | **Token-Authenticated REST API and Outbound Webhooks** | Moodle Web Services (`REST`/`SOAP`/`XML-RPC`) with service tokens | **Gap:** External ERP/HRIS/OPCO systems cannot automate enrollments or pull dossiers via API tokens.<br/>**Plan:** Add SHA-256 Bearer tokens on `/api/v1/*` for provisioning, enrollments, and dossiers, plus HMAC webhooks (`EXAM_PASSED`, `CERTIFICATE_ISSUED`, `LAB_ORACLE_PASS`). |

### Priority P3 (`v2.4+` — Collaborative Pedagogy, Analytics, and Extensibility)

| ID | Feature and Scope | Moodle Baseline | LightPath `v2.0.0` Gap and Target Plan |
| :--- | :--- | :--- | :--- |
| `FEAT-16` | **Peer-Review Workshops, Live Classroom Polls, and Collaborative Wiki/Glossary** | `mod_workshop`, `mod_choice`, `mod_wiki`, editable `mod_glossary` | **Gap:** Only Q&A threads (`discussions`) and static `LmsCatalog::getGlossary()` exist.<br/>**Plan:** Add live polls via `classroom_state`, peer-review calibration for `FEAT-05`, and staff-moderated collaborative wiki/glossary entries. |
| `FEAT-17` | **Cross-Course Competency Frameworks (`CBE`) and Individual Learning Plans** | Site Competency Frameworks with evidence review and Learning Plans | **Gap:** Bloom skills track per module without cross-course aggregation.<br/>**Plan:** Add `competencies.json` taxonomies linking modules, labs, oracles, and exam domains into a learner skill radar and Learning Plan tracker. |
| `FEAT-18` | **Psychometric Question Analytics and Predictive At-Risk Rules** | `quiz_statistics` (facility, discrimination, SD) and `tool_analytics` ML | **Gap:** `AdminService` computes averages and `< thresholdPct` flags without item psychometrics.<br/>**Plan:** Log anonymized per-question attempts for facility, discrimination, distractors, and multi-signal early warnings (`J1`/`J2` + `0` lab runs + quiz stall). |
| `FEAT-19` | **Opt-In Local AI Study Coach (`Ollama` / OpenAI off-by-default)** | Moodle `4.5` / `5.0` `core_ai` subsystem for OpenAI, Azure, or Ollama | **Gap:** No AI assistant exists, and browser API calls violate `connect-src 'self'`.<br/>**Plan:** Add off-by-default PHP proxy (`ai_study_coach` flag) calling local `Ollama` or opt-in OpenAI from backend only, grounded in Markdown and `extractLabHint()` without leaking exam keys. |
| `FEAT-20` | **Event Hook Contract and Self-Enrollment Keys / Time Windows** | Event observer/plugin API plus `enrol_self` keys and access dates | **Gap:** `self_registration` lacks cohort keys, expiry dates, and typed internal event hooks.<br/>**Plan:** Add `src/Core/EventDispatcher.php` (`user.enrolled`, `lab.validated`, `exam.passed`, `attendance.signed`) plus `enrollment_keys` with seat caps and `valid_from`/`valid_until` windows. |

---

## 5. Explicit YAGNI Anti-Goals

Following LightPath's **Ponytail / YAGNI** discipline, LightPath refuses to
adopt five categories of Moodle complexity:

1. **No Unvetted Third-Party PHP Plugin Marketplace:** Arbitrary plugins bring
   upgrade breakage and XSS/SQL risks. LightPath keeps features modular inside
   its audited PSR-4 codebase behind `FeatureManager`, extending externally via
   `LMS_COURSE_ROOT`, Docker, LTI 1.3 (`FEAT-12`), REST/webhooks (`FEAT-15`),
   and internal events (`FEAT-20`).
2. **No Browser WYSIWYG Bundles Replacing Git-Tracked Markdown:** TinyMCE forces
   permissive CSP and hides content in database blobs. Git-native Markdown plus
   Mermaid supports code review and `PPTX`/`PDF`/`DOCX` compilation.
3. **No Mandatory Composer Vendor Bloat, Node.js Builds, or Cron/Redis:**
   Every feature—including `FEAT-01`..`FEAT-20`—must run on PHP `>= 8.3` with
   graceful degradation (`JsonStorage`, `cloud_simulated`, opt-in SMTP/AI).
4. **No Multi-Thousand-Capability ACL Matrix:** LightPath keeps its 3-role RBAC
   (`student`, `trainer`, `admin`), course/cohort scoping, and 7-tab cockpit
   (`templates/partials/admin/tab_*.php`).
5. **No External CDN Assets:** Fonts, stylesheets, scripts, diagrams, and QR
   matrices remain 100% self-hosted under `public/assets/`. Automated checks in
   `tests/test_coverage_audit.php` enforce this rule on every run.
