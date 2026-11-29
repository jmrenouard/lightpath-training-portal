# Deployment and Operations Runbook

> **Organization:** LightPath SARL (`https://www.lightpath.fr`,
> `contact@lightpath.fr`).
>
> **Lead Instructor and Author:** Jean-Marie Renouard (Database and DataOps
> Expert, Co-developer of MySQLTuner).
>
> **Scope:** Covers production, workshop, and shared hosting deployment on
> PHP 8.3+ with strict CSP. Also covers storage drivers, Docker, cron jobs,
> audit checks, and backup/restore checklists.

![LightPath Login Portal](assets/screenshots/01-login-portal.png)

---

## 1. Deployment Topologies and Profile Selection

LightPath Training Portal (`v2.0.0`, Ref. `LP-LMS-QUALIOPI-2026`) supports four
deployment profiles configured via [config/features.php](../config/features.php)
and `FeatureManager::applyProfile()`.

| Profile Key | Intended Environment | Storage Driver | Docker Runtime | Key Behavioral Characteristics |
| :--- | :--- | :--- | :--- | :--- |
| `full_enterprise` | Dedicated LMS server / Cloud VM | `pdo` (`pgsql` / `mysql`) or `json` | Native Linux Docker / WSL2 | All 10 modular features active (`docker_labs`, `chaos_engineering`, `personal_notes`, `flashcards_srs`, `scorm_export`, `cold_satisfaction_j60`) |
| `classroom_workshop` | Live instructor-led workshop (`10–30` trainees) | `json` or `pdo` | Native Docker / WSL2 (`max_containers=40`) | Enables Docker labs (SQL console, savepoints, bounded `pgbench`), notes, flashcards, Q&A, and 4 classroom presets |
| `exam_lockdown` | Supervised Qualiopi certification session | `pdo` or `json` | Disabled or read-only | Disables self-registration, demo login, and non-essential collaboration while keeping diagnostic, exam, attendance, and verification |
| `static_hosting_nodocker` | Shared PHP hosting / CI smoke runtime | `json` or `sqlite` PDO | `LMS_DOCKER_FORCE_SIMULATED=1` | Disables live Docker and chaos daemon expectations while serving static Sakila/PG18 catalog and simulated workbench telemetry |

```mermaid
flowchart TB
    TLS["TLS Reverse Proxy (Nginx / Apache)"] -->|"X-Forwarded-Proto + Strict Header Pass-Through"| PHP["PHP 8.3+ FPM / Apache Handler (DocRoot: public/)"]
    PHP -->|"Dispatch"| HTTP["public/index.php -> src/Http/* Controllers"]
    HTTP -->|"StorageInterface"| STORE{"Storage Driver"}
    STORE -->|"LMS_STORAGE_DRIVER=json"| JSON["JsonStorage (storage/data/*.json + .lock)"]
    STORE -->|"LMS_STORAGE_DRIVER=pdo"| PDO["PdoStorage (PostgreSQL 18 lms_kv_store)"]
    HTTP -->|"DockerManager / LabSqlRunner"| DOCK{"Docker Runtime"}
    DOCK -->|"Linux / WSL2"| CONT["lp_pg18_user_{id} (Port 5500 + uid)"]
    DOCK -->|"LMS_DOCKER_FORCE_SIMULATED=1"| SIM["cloud_simulated Fallback"]
```

![1. Deployment Topologies and Profile Selection diagram 1](assets/diagrams/deployment-and-operations-d1.png)

---

## 2. PHP 8.3+ Runtime and Extension Requirements

[composer.json](../composer.json) sets a floor of PHP `>= 8.1`. Production and
workshop deployments target **PHP 8.3+** with zero external Composer libraries.

### Required and Recommended Extensions

| Extension | Requirement | Purpose in LightPath LMS |
| :--- | :--- | :--- |
| `json` | Mandatory | Atomic KV persistence, catalog/parsed caches, API JSON payloads, Qualiopi JSON exports |
| `mbstring` | Mandatory | UTF-8 case-insensitive user/audit filtering (`AdminService`), UTF-8 safe truncation (`CourseRepository::truncateUtf8`) |
| `pdo` + `pdo_pgsql` | Mandatory for `pdo` driver | Transactional `lms_kv_store` persistence (`PdoStorage` with `ON CONFLICT DO UPDATE` and `FOR UPDATE`) |
| `pdo_mysql` / `pdo_sqlite` | Optional | Alternative relational backends when PostgreSQL is not the portal store |
| `zip` | Recommended | Native `ZipArchive` packaging for SCORM 1.2 exports (pure-PHP PKZIP fallback runs automatically when absent) |
| `openssl` / CSPRNG | Built-in | `random_bytes()` for 256-bit CSRF tokens and `LP-PG18-CERT-<uid>-<8HEX>` certificate IDs |

### Recommended `php.ini` Production Settings

```ini
date.timezone = Europe/Paris
expose_php = Off
memory_limit = 256M
max_execution_time = 60
post_max_size = 32M
upload_max_filesize = 32M
session.use_strict_mode = 1
session.use_only_cookies = 1
session.cookie_httponly = 1
session.cookie_samesite = Lax
session.gc_maxlifetime = 7200
```

> [!NOTE]
> [src/bootstrap.php](../src/bootstrap.php) enforces `Europe/Paris` timezone,
> `session.use_strict_mode=1`, `session.use_only_cookies=1`, `httponly`,
> `samesite=Lax`, and TLS-conditional `secure`. It also aligns
> `session.gc_maxlifetime` and cookie `lifetime` with `'session_idle_ttl'`
> (`7200` seconds default in [config/app.php](../config/app.php)).

---

## 3. Environment Variables Reference

Configure runtime behavior through OS environment variables, systemd unit
overrides, FastCGI `fastcgi_param`, or Apache `SetEnv` directives:

| Variable | Default | Production Recommendation | Purpose |
| :--- | :--- | :--- | :--- |
| `LMS_STORAGE_DRIVER` | `json` | `pdo` (multi-worker prod) or `json` (workshop) | Selects `JsonStorage` versus `PdoStorage` |
| `LMS_DATA_DIR` | `<repo>/storage/data` | Dedicated persistent volume (`/var/lib/lightpath-lms/data`) | Overrides JSON store, lockfiles, `parsed_cache/`, and `catalog_cache_*.json` |
| `LMS_PDO_DSN` | `pgsql:host=localhost;port=5432;dbname=lightpath_lms` | `pgsql:host=127.0.0.1;port=5432;dbname=lightpath_lms` | PDO DSN used when `LMS_STORAGE_DRIVER=pdo` |
| `LMS_PDO_USER` | `postgres` | Dedicated non-superuser DB role (`lms_app`) | Database user for `lms_kv_store` |
| `LMS_PDO_PASS` | `""` | Strong rotated secret | Database password for `PdoStorage` |
| `LMS_WSL_DISTRO` | `Ubuntu-24.04` | Target WSL2 distro name (Windows hosts only) | Linux distribution queried via `wsl.exe` |
| `LMS_DOCKER_FORCE_SIMULATED` | unset (`0`) | `1` on shared/no-Docker hosts and CI, unset on lab hosts | Forces deterministic `cloud_simulated` mode without Docker/WSL2 calls |
| `LMS_CERT_HMAC_SECRET` / `APP_SECRET` | unset | 64-char random hex secret | Clears the dev secret warning in `AdminService::getSystemHealthReport()` |

---

## 4. Storage Backend Configuration (`JsonStorage` vs `PdoStorage`)

### Option A: `JsonStorage` (Default Zero-Config Mode)

- Use `JsonStorage` for single-node workshops and offline evaluation.
- Stores 14+ collections under `LMS_DATA_DIR` (`users.json`, `progress.json`,
  `audit_logs.json`, `audit_logs_YYYYMM.json`, `feature_flags.json`,
  `course_features.json`, `classroom_state.json`, `login_throttles.json`).
- Enforces concurrency safety via `.lock` sidecars (`flock($fp, LOCK_EX)`) and
  atomic temp-file `rename()` with Windows retry backoff.
- **Permissions Checklist:** Assign `LMS_DATA_DIR` to the PHP FPM/web user
  (`0750` directories, `0640` files). Never place `LMS_DATA_DIR` on unlocked
  network filesystems (such as NFSv3 without lockd).

### Option B: `PdoStorage` (Production Relational Persistence)

1. Provision a PostgreSQL 18 database and least-privilege application role:

   ```sql
   CREATE ROLE lms_app WITH LOGIN PASSWORD 'REPLACE_WITH_STRONG_SECRET';
   CREATE DATABASE lightpath_lms OWNER lms_app;
   ```

2. Export `LMS_STORAGE_DRIVER=pdo`, `LMS_PDO_DSN`, `LMS_PDO_USER`, and
   `LMS_PDO_PASS`.
3. On first boot, `PdoStorage::initSchema()` creates `lms_kv_store`:

   ```sql
   CREATE TABLE IF NOT EXISTS lms_kv_store (
       store_key VARCHAR(128) PRIMARY KEY,
       payload TEXT NOT NULL,
       updated_at VARCHAR(32) NOT NULL
   );
   ```

4. All mutations execute inside `BEGIN` ...
   `SELECT payload FROM lms_kv_store WHERE store_key = :k FOR UPDATE` ...
   `INSERT ... ON CONFLICT (store_key) DO UPDATE` ... `COMMIT`.
5. **Failure Mode Guarantee:** Once PDO connects at boot, runtime write
   failures never fall back to local JSON (preventing split-brain writes).
   Errors log via `error_log()` and surface in **Administration -> Système** via
   `PdoStorage::getLastError()`.

---

## 5. Web Server Setup and Strict CSP Compatibility

### Strict Zero-`unsafe-inline` Portal CSP Architecture

Every portal route emits hardened headers from
`Security::sendSecurityHeaders()`:

- **`script-src`:**
  `'self' 'sha256-Y+Iy31+SIVnkv2t35OtFkyF8C43lr3XQSadODH27V58='` (matches
  `Security::UNLOAD_SHIM_JS`, zero `'unsafe-inline'`).
- **`style-src`:** `'self'` (zero `'unsafe-inline'`). Templates use classes in
  [public/assets/css/app.css](../public/assets/css/app.css) and `data-progress`
  hydration in [public/assets/js/app.js](../public/assets/js/app.js).
- **Standalone HTML Preview Exception:** Inline course `.html` streams
  (`action=course_asset` and `DownloadController::streamFile()`) emit
  `Security::sendStandaloneDocumentCspHeader()`, scoping
  `style-src 'self' 'unsafe-inline'` strictly to that standalone document.

> [!IMPORTANT]
> Do not add `add_header Content-Security-Policy "..." always;` in Nginx or
> `Header always set Content-Security-Policy` in Apache unless it matches PHP's
> exact directive. Overriding CSP in the proxy breaks the SHA-256 unload shim
> hash or standalone HTML course previews. Let PHP emit CSP headers directly.

### Nginx Production Virtual Host Example

```nginx
server {
    listen 443 ssl http2;
    server_name academy.lightpath.fr;

    root /var/www/lightpath-training-portal/public;
    index index.php;

    # Reject dot-files and accidental sensitive paths
    location ~ /\. {
        deny all;
    }

    # Static studio assets (zero external CDNs)
    location /assets/ {
        expires 7d;
        add_header Cache-Control "public, immutable";
        add_header X-Content-Type-Options "nosniff" always;
        try_files $uri =404;
    }

    # Route all application requests through public/index.php
    location / {
        try_files $uri $uri/ /index.php?$query_string;
    }

    location ~ \.php$ {
        try_files $uri =404;
        include fastcgi_params;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
        fastcgi_param HTTP_X_FORWARDED_PROTO $scheme;
        fastcgi_param LMS_STORAGE_DRIVER "pdo";
        fastcgi_param LMS_PDO_DSN "pgsql:host=127.0.0.1;port=5432;dbname=lightpath_lms";
        fastcgi_param LMS_PDO_USER "lms_app";
        fastcgi_param LMS_PDO_PASS "REPLACE_WITH_STRONG_SECRET";
        fastcgi_param LMS_CERT_HMAC_SECRET "REPLACE_WITH_64_HEX_SECRET";
        fastcgi_buffering off;
        fastcgi_read_timeout 120s;
        fastcgi_pass unix:/run/php/php8.3-fpm.sock;
    }
}
```

### Apache `.htaccess` and VirtualHost Notes

- Set `DocumentRoot` strictly to `/var/www/lightpath-training-portal/public`.
- Enable `mod_headers`, `mod_rewrite`, and `php-fpm`
  (`SetHandler "proxy:unix:/run/php/php8.3-fpm.sock|fcgi://localhost"`).
- Forward `HTTP_X_FORWARDED_PROTO` behind TLS load balancers so
  `Security::isHttpsRequest()` enables HSTS and `Secure` session cookies.

---

## 6. Docker Daemon Setup and Workshop Capacity Sizing

On lab hosts running per-student PostgreSQL 18 containers:

1. **Install Docker Engine:** Configure native Linux Docker (`docker-ce`) or
   Windows Docker Desktop / WSL2 (`Ubuntu-24.04`). Grant the PHP user group
   access (`usermod -aG docker www-data`) or use a dedicated socket wrapper.
2. **Pre-Pull Lab Images:** Avoid class kickoff download delays:

   ```bash
   docker pull postgres:18
   # Or tag the classroom primary image referenced in config/app.php
   docker tag postgres:18 docker-pg-primary:18
   ```

3. **Capacity Planning Formula:**
   - Each `lp_pg18_user_<id>` container uses
     `--memory=1g --cpus=1.0 --shm-size=512m --pids-limit=256`.
   - Default host limit is `max_containers = 40` (`port = 5500 + userId`).
   - Size hosts at `>= (expected_concurrent_students * 1.2) GiB RAM` (for
     example `32 GiB RAM` and `8+ vCPU` for 20 learners).
4. **Verify Host Readiness via CLI:**

   ```bash
   php bin/lab-runner.php list --json
   php bin/lab-runner.php start 3 --json
   php bin/lab-runner.php seed 3 all --json
   php bin/lab-runner.php diag 3 --json
   php bin/lab-runner.php readiness 3 01 --json
   ```

---

## 7. Automated Operations and Cron Jobs (`bin/lab-runner.php`)

Schedule automated fleet hygiene and idle container reclamation to protect
workshop memory and CPU capacity.

### Recommended Cron Schedule (`/etc/cron.d/lightpath-lms`)

```cron
# Reap student PostgreSQL lab containers idle for more than 60 minutes (3600s) every 15 minutes
*/15 * * * * www-data /usr/bin/php /var/www/lightpath-training-portal/bin/lab-runner.php reap-idle 3600 --json >> /var/log/lightpath-lms/reaper.log 2>&1

# Prune exited/stopped containers nightly at 02:30 Europe/Paris
30 2 * * * www-data /usr/bin/php /var/www/lightpath-training-portal/bin/lab-runner.php prune --json >> /var/log/lightpath-lms/prune.log 2>&1
```

### Operational CLI Reference (`bin/lab-runner.php`)

| Command | Purpose |
| :--- | :--- |
| `fleet [--json]` | Reports fleet telemetry (`docker_live` vs `cloud_simulated`, running/stopped/max, idle count) |
| `reap-idle [max_idle_seconds] [--json]` | Stops containers whose `last_activity_at` exceeds threshold (default `3600s`, supports `--max-idle=`) |
| `heal [course_slug] [--json]` | Terminates chaos blockers and drops residual chaos tables (`--course=` supported) |
| `savepoint <uid> <name\|list\|create\|restore\|delete> [name_or_db] [db] [--json]` | Manages named sandbox checkpoints (`^[a-zA-Z0-9_-]{1,32}$`, max `5` per user, `--db=`) |
| `restore <uid> <name> [db] [--json]` | Restores a named checkpoint into `formation_pg`, `dvdrental`, or `postgres` |
| `bench <uid> [clients] [duration] [db] [--select-only] [--json]` | Runs bounded non-blocking `pgbench` (`1..8` clients, `1..5` seconds) |
| `diag <uid> [db] [--json]` | Captures live PG18 diagnostics (`pg_stat_activity`, `pg_settings`, buffer hit ratio, DB sizes) |
| `readiness <uid> <lab_id> [--json]` | Evaluates container, DB, extension, and oracle readiness across 34 labs (`01..29`, `sql_01..sql_05`) |

---

## 8. Audit Log Rotation and Cryptographic Integrity Verification

### Monthly Rotation and Tamper-Evident SHA-256 Chain

- `JsonStorage::logAuditEvent()` keeps an active rolling window of `1,000`
  records in `audit_logs`. Overflow records rotate into monthly
  `audit_logs_YYYYMM` buckets inside atomic `mutateFile()` transactions.
- Each new audit entry stores `prev_hash` and `entry_hash` hashing timestamp,
  actor, action, details, and `prev_hash`.
- `verifyAuditIntegrity(bool $includeArchives = false)` walks active and
  archived chains. It separates pre-chain `legacy_unchained` rows from real
  `broken_links` and returns `['valid', 'total_checked', 'chained_entries',
  'legacy_unchained', 'broken_links']`.
- **Administration -> Journal d'Audit** renders `.integrity-pill-ok` or
  `.integrity-pill-error`, and Qualiopi dossiers embed the check result.

### Periodic CLI Integrity Audit Check

```bash
php -r 'require "src/bootstrap.php"; $cfg = require "config/app.php"; $s = new LightPath\LMS\Core\JsonStorage($cfg["storage_path"]); echo json_encode($s->verifyAuditIntegrity(true), JSON_PRETTY_PRINT) . "\n";'
```

---

## 9. Course-Pack Sync, Backup, and Restore Checklists

### Updating Course Content (`training_postgresql`)

1. Pull or deploy the updated course-pack directory (`../training_postgresql`).
2. Re-sync the course manifest:

   ```bash
   php bin/sync-course.php postgresql-18 ../training_postgresql
   ```

3. Regenerate Studio 16:9 PNG slide caches if `.pptx` or `_slides.pdf` changed:

   ```bash
   python bin/export_slides_cache.py
   ```

4. Flush caches from **Administration -> Système** (`action=admin_clear_cache`)
   or delete stale `catalog_cache_*.json` and `parsed_cache/*.json` files.

### Backup Checklist (Daily and Pre-Upgrade)

- [ ] **JSON Mode:** Back up `LMS_DATA_DIR/*.json` (`users`, `progress`,
  `diagnostics`, `exams`, `attendance`, `satisfaction`, `cold_satisfaction`,
  `audit_logs*`, `feature_flags`, `course_features`, `custom_courses`,
  `classroom_state`). Exclude `*.lock`, `docker_status_cache.json`, and
  `parsed_cache/`.
- [ ] **PDO Mode:** Run a compressed PostgreSQL dump:

  ```bash
  pg_dump -Fc -h 127.0.0.1 -U lms_app -f /var/backups/lightpath_lms_$(date +%F).dump lightpath_lms
  ```

- [ ] **Audit Integrity Snapshot:** Run `verifyAuditIntegrity(true)` and verify
  `'valid' === true` before rotating backups offsite.
- [ ] **Feature Configuration Snapshot:** Export JSON config from
  **Administration -> Système** (`FeatureManager::exportConfigJson()`).

### Restore and Post-Recovery Verification Checklist

- [ ] Restore `LMS_DATA_DIR` JSON files (`0750`/`0640` permissions) or run
  `pg_restore --clean --if-exists -d lightpath_lms <backup.dump>`.
- [ ] Flush `catalog_cache_*.json` and `parsed_cache/*.json` so HTML caches
  rebuild on demand.
- [ ] Run staging tests: `php tests/run_tests.php` and
  `php tests/test_functional_http.php`.
- [ ] Log in as Administrator, verify **Administration -> Système** (`PDO` or
  `JSON`, cache paths, secret hygiene), and confirm
  **Administration -> Journal d'Audit** displays `valid` hash-chain integrity.
- [ ] Test one lab container start and SQL query (`SELECT version();`), or
  confirm `cloud_simulated` mode when Docker is disabled.
