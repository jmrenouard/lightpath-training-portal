# LightPath Training Portal

[![Version](https://img.shields.io/docker/v/jmrenouard/lightpath-training-portal?sort=semver)][dh]
[![Pulls](https://img.shields.io/docker/pulls/jmrenouard/lightpath-training-portal)][dh]
[![Size](https://img.shields.io/docker/image-size/jmrenouard/lightpath-training-portal/latest)][dh]
[![Arch](https://img.shields.io/badge/Arch-amd64%20%7C%20arm64-00B0F0.svg)][dh]
[![MIT](https://img.shields.io/badge/License-MIT-blue.svg)][lic]
[![PHP 8.3](https://img.shields.io/badge/PHP-8.3%20Alpine-777BB4.svg)][dh]
[![Docs](https://img.shields.io/badge/Docs-lsm.lightpath.fr-00B0F0.svg)][docs]
[![CI](https://github.com/jmrenouard/lightpath-training-portal/actions/workflows/ci.yml/badge.svg)][ci]

[dh]: https://hub.docker.com/r/jmrenouard/lightpath-training-portal
[docs]: https://lsm.lightpath.fr/
[gh]: https://github.com/jmrenouard/lightpath-training-portal
[lic]: https://github.com/jmrenouard/lightpath-training-portal/blob/main/LICENSE
[ci]: https://github.com/jmrenouard/lightpath-training-portal/actions/workflows/ci.yml

**LightPath Academy v2.0.0** (`LP-LMS-QUALIOPI-2026`) is a zero-dependency PHP `>= 8.3` LMS for technical certifications, isolated PG18 Docker labs, and Qualiopi / OPCO compliance.

## Overview & Key Capabilities

- **Zero-Dependency PHP `>= 8.3`**: Zero Composer/Node runtime deps; zero CDNs (`style-src 'self'`, SHA-256 `script-src`).
- **Dual Persistence**: Atomic `JsonStorage` (`LOCK_EX`) or transactional `PdoStorage` (`pgsql`, `mysql`, `sqlite`) with `lms_kv_store`.
- **Two Bundled MIT Packs**: `examples/demo-course/` (PG18: 2 modules, 1 lab, cheatsheets, `pgscripts`, MP4 stub) and `examples/git-basics-course/` (Git: 3 modules, 3 labs, 6 cheatsheets, Mermaid SVGs), plus external packs via `LMS_COURSE_ROOT`.
- **Per-Learner PG18 Labs**: Isolated `lp_pg18_user_<id>` seeded with `Sakila` (12 tables), `pgbench` (4 tables, 1,000 accounts), `lms_student` role, savepoints, bounded `pgbench`, verification oracles, and `cloud_simulated` fallback.
- **Qualiopi & OPCO Trail**: `15`-Q diagnostic, dual-signed attendance (`J1_AM`..`J11_PM`), `40`-Q timed exam (`75%` pass), CSPRNG certificates + offline SVG QR (`?page=verify`), hot & `J+60` surveys, formula-safe CSV/JSON dossiers.
- **SCORM 1.2 & Studio UI**: Outbound SCORM 1.2 `.zip` (`imsmanifest.xml`) and WCAG 2.1 AA Obsidian (`#0B1120`) / Cyan (`#00B0F0`) UI with `tabular-nums`.

## Supported Tags & Image Specifications

|Spec|Value|
|-|-|
|Tags|`latest`, `2.0.0`, `v2.0.0`|
|Base / Arch|`php:8.3-cli-alpine3.21` (`linux/amd64`, `linux/arm64`)|
|User / Workdir / Port|`lms` (non-root) / `/app` / `8080`|
|Command|`php -S 0.0.0.0:8080 -t public`|
|Healthcheck|`wget -qO- "http://127.0.0.1:8080/index.php?page=verify" >/dev/null \|\| exit 1` (`30s`/`5s`/`5s`)|
|PHP Extensions|`zip`, `pdo_pgsql` (`libzip`, `libpq`); `mbstring`, `pdo_sqlite`, `json`, `pdo` (built-in)|
|OCI Labels|`org.opencontainers.image.*` (`title`, `description`, `version`, `licenses`, `url`, `source`, `documentation`, `vendor`, `revision`)|

## Volumes & Persistent Storage Layout

|Path|Mode|Purpose|
|-|-|-|
|`/app/storage/data`|`rw`|JSON stores, `.lock`, `parsed_cache/`, `catalog_cache_*.json`, `initial_admin_credentials.txt` (`0600`)|
|`/app/storage/cache`|`rw`|Rendering and asset caches (`lms:lms`)|
|`/app/storage/tmp`|`rw`|Export and ZIP staging|
|`/app/storage/courses`|`rw`|Synced manifests (`bin/sync-course.php`)|
|`/course-pack` *(opt.)*|`ro`|External curriculum (`LMS_COURSE_ROOT=/course-pack`)|
|`/pgscripts` *(opt.)*|`ro`|External Python DBA scripts (`LMS_PGSCRIPTS_ROOT=/pgscripts`)|

## Quick Start & Deployment Recipes

### 1. Minimal `docker run` (Standalone Simulated)

```bash
docker run -d --name lightpath-lms -p 8080:8080 -e LMS_DOCKER_FORCE_SIMULATED=1 \
  -e LMS_INIT_ADMIN_PASSWORD="<strong-admin-password>" -v lms_data:/app/storage/data \
  jmrenouard/lightpath-training-portal:latest
```

### 2. Docker Compose with External Course-Pack (`ro`)

```yaml
services:
  lms:
    image: jmrenouard/lightpath-training-portal:latest
    ports: ["${LMS_PORT:-8080}:8080"]
    environment:
      LMS_DOCKER_FORCE_SIMULATED: "1"
      LMS_DATA_DIR: "/app/storage/data"
      LMS_COURSE_ROOT: "/course-pack"
      LMS_PGSCRIPTS_ROOT: "/pgscripts"
      LMS_INIT_ADMIN_PASSWORD: "${LMS_INIT_ADMIN_PASSWORD:-}"
    volumes: [lms_data:/app/storage/data, ./my-course-pack:/course-pack:ro, ./my-pgscripts:/pgscripts:ro]
    restart: unless-stopped
volumes: {lms_data: {}}
```

### 3. Production Docker Compose with PostgreSQL 18 (`PdoStorage`)

```yaml
services:
  postgres:
    image: postgres:18-alpine
    environment: {POSTGRES_DB: lightpath_lms, POSTGRES_USER: lms_app, POSTGRES_PASSWORD: "${LMS_PDO_PASS}"}
    volumes: [pg_data:/var/lib/postgresql/data]
    healthcheck: {test: ["CMD-SHELL", "pg_isready -U lms_app -d lightpath_lms"], interval: 10s, timeout: 5s, retries: 5}
    restart: unless-stopped
  lms:
    image: jmrenouard/lightpath-training-portal:latest
    depends_on: {postgres: {condition: service_healthy}}
    ports: ["${LMS_PORT:-8080}:8080"]
    environment:
      LMS_STORAGE_DRIVER: "pdo"
      LMS_PDO_DSN: "pgsql:host=postgres;port=5432;dbname=lightpath_lms"
      LMS_PDO_USER: "lms_app"
      LMS_PDO_PASS: "${LMS_PDO_PASS}"
      LMS_CERT_HMAC_SECRET: "${LMS_CERT_HMAC_SECRET}"
      LMS_DOCKER_FORCE_SIMULATED: "1"
      LMS_DATA_DIR: "/app/storage/data"
    volumes: [lms_data:/app/storage/data]
    restart: unless-stopped
volumes: {pg_data: {}, lms_data: {}}
```

### 4. Reverse Proxy Notes (Nginx / Caddy / Traefik)

- Terminate TLS (`HTTPS` on `443`) and forward to `8080` preserving `Host`, `X-Forwarded-Proto`, and `X-Forwarded-For` for `verifySameOriginRequest()`.
- Do not override `Content-Security-Policy` (`style-src 'self'`, SHA-256 `script-src`); probe `GET /index.php?page=verify`.

## First-Boot Credentials, Default Accounts & Roles

On empty `users`, unset `LMS_INIT_*_PASSWORD` vars write CSPRNG 24-hex passwords once to `/app/storage/data/initial_admin_credentials.txt` (`0600`). `demo_quick_login` is `false`.

|Role|Default Email|Scope|
|-|-|-|
|`admin`|`jmrenouard@lightpath.fr`|Users, enrollments, courses, audit CSV/hash check, flags, health|
|`trainer`|`formateur@lightpath.fr`|Cohort KPIs, Q&A, classroom locks/presets, attendance, OPCO/SCORM|
|`student`|`stagiaire@lightpath.fr`|Courses, modules, quizzes, SQL labs, diagnostic, attendance, exam, surveys|

```bash
docker exec lightpath-lms cat /app/storage/data/initial_admin_credentials.txt
docker exec lightpath-lms rm -f /app/storage/data/initial_admin_credentials.txt
```

## Complete Environment Variables Reference

|Variable|Default|Purpose|
|-|-|-|
|`LMS_STORAGE_DRIVER`|`json`|Selects `JsonStorage` (`json`) or `PdoStorage` (`pdo`).|
|`LMS_DATA_DIR`|`<repo>/storage/data`|Storage dir (`/app/storage/data` in Compose).|
|`LMS_PDO_DSN`|`pgsql:host=localhost;port=5432;dbname=lightpath_lms`|PDO DSN (`pgsql:`, `mysql:`, `sqlite:`).|
|`LMS_PDO_USER` / `LMS_PDO_PASS`|`postgres` / `""`|PDO user and password for `lms_kv_store`.|
|`LMS_PORT`|`8080`|Host port mapped to `8080`.|
|`LMS_CERT_HMAC_SECRET`|unset|Production certificate HMAC secret (64-hex).|
|`APP_SECRET`|unset|Fallback secret when `LMS_CERT_HMAC_SECRET` is unset.|
|`LMS_INIT_ADMIN_PASSWORD`|unset (24-hex)|Initial `admin` password.|
|`LMS_INIT_TRAINER_PASSWORD`|unset (24-hex)|Initial `trainer` password.|
|`LMS_INIT_STUDENT_PASSWORD`|unset (24-hex)|Initial `student` password.|
|`LMS_COURSE_ROOT`|`../../training_postgresql` / `examples/demo-course`|Source root for `postgresql-18`.|
|`LMS_PGSCRIPTS_ROOT`|`../../pgscripts` / `examples/demo-course/pgscripts`|Directory for Python DBA scripts.|
|`LMS_DOCKER_FORCE_SIMULATED`|unset (`1` Compose)|Forces deterministic `cloud_simulated` mode.|
|`LMS_WSL_DISTRO`|`Ubuntu-24.04`|Target WSL2 distro in `config/app.php`.|

## Modular Feature Flags (10) & Deployment Profiles (4)

Managed via **Administration -> Système** (`config/features.php`) with `requires` checks and per-course overrides:

|Flag Key|Default|Requires|Controlled Capability|
|-|-|-|-|
|`self_registration`|`true`|`—`|Self-service registration on `?page=login`|
|`demo_quick_login`|`false`|`—`|1-click Admin/Trainer/Student demo buttons|
|`docker_labs`|`true`|`—`|Per-learner PG18 labs, savepoints, `pgbench`, diagnostics, SQL console|
|`chaos_engineering`|`true`|`docker_labs`|Failure injection (`bloat`, `lock`, `idle_in_tx`, `wal_pressure`)|
|`gamification`|`true`|`—`|XP scoring, 5 DBA grades, 8 badges|
|`qna_forum`|`true`|`—`|Module/lab Q&A threads and moderation|
|`personal_notes`|`true`|`—`|Markdown notes (`?page=notes`) and `.md` export|
|`flashcards_srs`|`true`|`—`|SRS flashcards (`?page=flashcards`) and glossary|
|`scorm_export`|`true`|`—`|SCORM 1.2 `imsmanifest.xml` and `.zip` exports|
|`cold_satisfaction_j60`|`true`|`—`|Qualiopi `J+60` cold satisfaction survey|

**Profiles (`FeatureManager::getProfiles()`)**: `full_enterprise` (all 10), `classroom_workshop` (no `self_registration`/`demo_quick_login`), `exam_lockdown` (only `scorm_export` + `cold_satisfaction_j60`), `static_hosting_nodocker` (no `demo_quick_login`/`docker_labs`/`chaos_engineering`).

## Container CLI Utilities (`docker exec`)

```bash
docker exec lightpath-lms php bin/lab-runner.php fleet --json
docker exec lightpath-lms php bin/lab-runner.php readiness 3 01 --json
docker exec lightpath-lms php bin/sync-course.php postgresql-18 /course-pack
```

## Security & Hardening Posture

- **Unprivileged Runtime**: Non-root `lms` user scoped to `/app/storage`.
- **Strict CSP & Zero CDNs**: `style-src 'self'`, SHA-256 `script-src`, zero inline `style=` / `on*=` handlers.
- **Auth & Audit Integrity**: CSRF tokens, `verifySameOriginRequest()`, `Auth::isUserActive()`, `(email, ip)` throttling, SHA-256 audit hash chains.
- **SQL Containment**: `lms_student` role (`statement_timeout=15000`) guarded by `stripCommentsAndLiterals()`.

## Documentation, Source & License

- **Docs**: [https://lsm.lightpath.fr/](https://lsm.lightpath.fr/) · **GitHub**: [jmrenouard/lightpath-training-portal][gh] ([Releases][gh]/releases, [Issues][gh]/issues, [SECURITY.md][gh]/blob/main/SECURITY.md)
- **License**: LMS engine & bundled packs (`examples/demo-course/`, `examples/git-basics-course/`) are **MIT**. Commercial curricula keep their commercial license via `LMS_COURSE_ROOT`.
- **Author**: **LightPath SARL** — **Jean-Marie Renouard** (https://www.lightpath.fr | `contact@lightpath.fr`)
