# Docker Classroom Labs and SQL Workbench Guide

> **Scope:** Per-learner PostgreSQL 18 containers (`DockerManager`),
> non-blocking `proc_open()` timeouts, resource quotas, `SakilaSeeder`, SQL
> sandbox (`LabSqlRunner`), per-user savepoints, bounded `pgbench`, PG18
> diagnostics, 34-lab readiness, idle reaper, Chaos Engineering, and
> `bin/lab-runner.php`.

![PostgreSQL 18 SQL Sandbox Lab](assets/screenshots/04-sql-sandbox-lab.png)

---

## 1. Container Isolation Architecture

Each authenticated learner receives a dedicated PostgreSQL 18 container
(`lp_pg18_user_<id>`) mapped deterministically to host port `5500 + userId`
(clamped safely to `[1024..65535]`).

```mermaid
flowchart LR
    UI["Lab View (templates/pages/lab_view.php)"] -->|"Base64 UTF-8 SQL + CSRF + Same-Origin"| API["public/index.php -> src/Http/LabApiController.php"]
    API -->|"execCommandWithTimeout (proc_open)"| DM["DockerManager (Savepoints / pgbench / Reaper / Heal)"]
    API -->|"psql -X -U lms_student (15s timeout)"| RUN["LabSqlRunner (Execute / Schema / PG18 Diag / Readiness / 34 Oracles)"]
    DM -->|"Seed & Grants"| SEED["SakilaSeeder (12 Sakila + 4 pgbench + lms_student + pg_read_all_stats)"]
    DM -->|"lp_pg18_user_{id} (Port 5500 + uid)"| CONT["PostgreSQL 18 Container (1 CPU, 1 GiB RAM, 512M SHM, 256 PIDs)"]
```

![Container Isolation diagram](assets/diagrams/docker-labs-guide-d1.png)

### Runtime Detection and Graceful Degradation

`config/app.php` (`'docker'` block) sets the container runtime defaults:

- **`image`:** `docker-pg-primary:18` (falls back to `postgres:18` if absent).
- **`default_db` / `default_user` / `default_password`:** `formation_pg`,
  `postgres`, and `postgres` (`DockerManager::getDefaultPassword()`).
- **`base_port` / `max_containers`:** `5500` and `40`.
- **`wsl_distro`:** `getenv('LMS_WSL_DISTRO') ?: 'Ubuntu-24.04'` on Windows.
- **Forced Simulated Mode:** Set `LMS_DOCKER_FORCE_SIMULATED=1` to bypass local
  Docker probing in CI or restricted PHP hosting.

### Status Truthfulness and Shared-Cluster Guard

- **Uncached State:** Unpopulated cache returns `status => 'not_checked'` and
  `primary_cluster_running => false` (stored via `.lock` + `flock(LOCK_EX)` +
  atomic `@rename` in `storage/data/docker_status_cache.json`).
- **Personal Instance Check:** When `lp_pg18_user_<id>` does not exist,
  `running` and `user_container_running` stay `false` (`'cluster_ready'` or
  `'not_created'`) even when `pg_formation_primary` runs.
- **Shared-Cluster Guard (`$allowSharedFallback = false`):**
  `DockerManager::seedUserContainer()` and `DockerManager::getContainerLogs()`
  block fallback to `pg_formation_primary` unless `$allowSharedFallback` is
  `true`. HTTP routes pass `$auth->isStaff($currentUser)`, while
  `bin/lab-runner.php` retains shared access.

---

## 2. Hardening, Timeouts, and Resource Quotas

- **Non-Blocking Command Timeouts (`DockerManager::execCommandWithTimeout()`):**
  All Docker and WSL2 CLI calls run through `proc_open()` with non-blocking
  pipes and strict timeouts (`4.0s` inspect, `6.0s` logs, `12.0s–18.0s` exec).
- **Per-Container Limits (`DockerManager::startUserContainer()`):**
  - `--shm-size=512m`
  - `--memory=1g --cpus=1.0 --pids-limit=256`
  - `--security-opt=no-new-privileges --restart=no`
  - `--label lms.managed=lightpath --label lms.user_id=<id>`
  - Enforces host limit `max_containers` (default `40`) before spawning.

---

## 3. Canonical Datasets (`src/Docker/SakilaSeeder.php`)

When a container starts, resets, or re-seeds (`api_seed_lab`),
`SakilaSeeder::getBootstrapSql()` idempotently provisions extensions, datasets,
and the sandbox role across `formation_pg` and `dvdrental`:

| Asset Group | Contents | Notes |
| :--- | :--- | :--- |
| **PostgreSQL 18 Extensions** | `pageinspect`, `pg_stat_statements`, `pgstattuple`, `postgres_fdw` | Pre-installed in `public` |
| **Sakila / Pagila Schema (12 Tables)** | `actor` (`14`), `category` (`10`), `film` (`18`), `film_actor` (`26`), `film_category` (`20`), `address` (`12`), `store` (`2`), `staff` (`2`), `customer` (`12`), `inventory` (`30`), `rental` (`24`), `payment` (`24`) | Includes unreturned rentals (`return_date IS NULL`) and multiple MPAA ratings |
| **`pgbench` Schema (4 Tables)** | `pgbench_branches` (`2`), `pgbench_tellers` (`20`), `pgbench_accounts` (`1000`), `pgbench_history` (`10`) | Generated via `generate_series(1, 1000)` for `EXPLAIN` and lock labs |
| **Sandbox Role** | `lms_student` | Non-superuser with `pg_read_all_stats`, `pg_stat_scan_tables`, `public` DDL/DML |

---

## 4. SQL Workbench, Schema Explorer, and Validation Oracles

### Sandboxed SQL Console (`LabSqlRunner::executeSql()`)

- **Allowed Databases:** `formation_pg`, `dvdrental`, and `postgres`
  (`LabSqlRunner::ALLOWED_DATABASES`).
- **UTF-8 Lesson Fence Injection:** Inline *"Exécuter dans le Lab"* buttons emit
  Base64 UTF-8 SQL decoded in `public/assets/js/app.js` using `TextDecoder` and
  `Uint8Array`.
- **Single-Pass Lexical Scanner (`LabSqlRunner::stripCommentsAndLiterals()`):**
  Strips `--` line comments, nested `/* /* */ */` comments, `'...'` literals,
  and dollar-quoted blocks (`$$...$$`, `$tag$...$tag$`), returning
  `comments_stripped` and `outside_quotes`.
- **Blocked Backslash and Escalation Commands:**
  - Interactive `psql` backslash commands (`\!`, `\copy`, `\o`, `\w`, `\i`,
    `\connect`/`\c`, `\cd`, `\e*`, `\prompt`, `\watch`, `\setenv`, `\g`, `\gx`,
    `\gset`, `\gexec`, `\lo_*`) fail on `$outsideQuotes`, so dollar-quoted
    `DO $$ ... $$` blocks pass cleanly.
  - Timeout overrides (`SET`/`RESET` and `set_config(...)` with `||`) fail on
    raw SQL and `$commentsStripped` to block `DO $$ EXECUTE 'SET ...' $$`
    bypasses while allowing `SELECT current_setting('statement_timeout')`.
  - `COPY ... PROGRAM`, server file functions (`pg_read_file`,
    `pg_read_binary_file`, `pg_ls_dir`, `pg_stat_file`, `lo_import`,
    `lo_export`), `ALTER SYSTEM`/`USER`/`ROLE`, `SET`/`RESET ROLE`, and
    `SESSION AUTHORIZATION` fail under `lms_student` with
    `PGOPTIONS="-c statement_timeout=15000 -c lock_timeout=10000"`.

### Schema Explorer Contract (`inspectDatabaseSchema()`)

- Returns `['success', 'mode', 'source', 'database', 'container', 'output',
  'tables']`.
- `'tables'` is always an indexed list of
  `{ schema, table, est_rows, columns }` objects.
- Live Docker queries `information_schema.columns` joined with
  `pg_catalog.pg_class.reltuples` (`source => 'Docker PostgreSQL 18 Live'`).
- Simulated fallback returns the static catalog
  (`source => 'Catalogue Statique Sakila / PG18'`) for `dvdrental`,
  `formation_pg`, and `postgres`.

### Validation Oracles and Workbench Controls

- **`api_validate_lab` / `api_run_oracle`:** Evaluates 34 SQL oracles
  (`LabSqlRunner::getLabOracles()`, IDs `01`..`29`, `sql_01`..`sql_05`) plus
  `extractExpectedMarkers()` and marks the lab complete on pass.
- **`api_run_lab_solution`:** Guarded by `lock_solutions`. Returns both
  `steps_executed` and `steps_count`.
- **Workbench Controls (`templates/pages/lab_view.php`, `app.js`):**
  - `Ctrl+Enter` or `Meta+Enter` inside `#lab-sql-editor` submits SQL
    (`#btn-execute-sql`).
  - `.workbench-subtoolbar` exposes Savepoint controls (`#lab-savepoint-name`),
    bounded `pgbench` (`#btn-run-pgbench`), PG18 Diagnostics (`#btn-pg-diag`),
    and Readiness (`#btn-check-readiness`) with `aria-live="polite"` output.

---

## 5. Savepoints, `pgbench`, PG18 Diagnostics, and 34-Lab Readiness

### 5.1 Per-User Sandbox Savepoints (`DockerManager` + `api_lab_savepoint`)

- **Methods:** `createSavepoint()`, `listSavepoints()`, `restoreSavepoint()`,
  and `deleteSavepoint()`.
- **Guardrails:** Enforces pattern `^[a-zA-Z0-9_-]{1,32}$`, database allowlist
  (`formation_pg`, `dvdrental`, `postgres`), max `5` savepoints per user, and
  `$allowSharedFallback = false` tenant isolation.
- **Execution:** Uses `pg_dump -Fc --clean --if-exists` and `pg_restore` in
  `/tmp/lms_savepoints` on live containers, or stores metadata in
  `savepoints_state_<userId>` under `cloud_simulated`.

### 5.2 Bounded `pgbench` (`runPgbenchBenchmark()` + `api_lab_pgbench`)

Clamps `$clients` (`1..8`) and `$durationSeconds` (`1..5`), supports optional
`$selectOnly` read-only mode, runs via `execCommandWithTimeout()`, and returns
`tps`, `latency_avg_ms`, `transactions`, and `output`.

### 5.3 Live PostgreSQL 18 Diagnostics (`inspectPgDiagnostics()` + `api_lab_pg_diag`)

Uses `pg_read_all_stats` granted to `lms_student` in
[SakilaSeeder.php](../src/Docker/SakilaSeeder.php) to query `pg_stat_activity`,
`pg_settings` (`shared_buffers`, `work_mem`, `max_connections`,
`statement_timeout`, `io_method`), cache hit ratio, and database sizes.

### 5.4 34-Lab Readiness Matrix (`checkLabReadiness()` + `api_lab_readiness`)

Checks every lab (`01..29`, `sql_01..sql_05`) against
`LabSqlRunner::getLabOracles()`, target DB (`dvdrental` or `formation_pg`),
required extensions (`pageinspect`, `pg_stat_statements`, `pgstattuple`,
`postgres_fdw`), and container state.

---

## 6. Chaos Engineering, Idle Reaper, and Fleet Hygiene

### 6.1 Chaos Fault Injection (`DockerManager::triggerChaosScenario()`)

When `chaos_engineering` and `docker_labs` are active, `api_chaos` injects and
heals four failure scenarios:

| Scenario | `inject` Behavior | `heal` Behavior |
| :--- | :--- | :--- |
| `bloat` | Creates `public.chaos_orders` (`autovacuum_enabled = off`, `fillfactor = 100`), inserts `15,000` rows, updates all rows | `DROP TABLE IF EXISTS public.chaos_orders CASCADE;` |
| `lock` | Creates `public.chaos_ledger` (`2` accounts) for lock diagnostics | `DROP TABLE IF EXISTS public.chaos_ledger CASCADE;` |
| `idle_in_tx` | Creates `public.chaos_sessions` with `1,000` rows for idle tracking | `DROP TABLE IF EXISTS public.chaos_sessions CASCADE;` |
| `wal_pressure` | Inserts `25,000` hashed rows into `public.chaos_wal_burst` and runs `CHECKPOINT;` | `DROP TABLE IF EXISTS public.chaos_wal_burst CASCADE;` |

### 6.2 Idle Container Reaper, Fleet Summary, and Chaos Heal

- **Activity Heartbeat (`DockerManager::touchContainerActivity()`):** Updates
  `last_activity_at` on every container or SQL operation.
- **Fleet Summary (`DockerManager::getFleetSummary()`):** Aggregates running,
  stopped, idle, and `max_containers` telemetry for the Docker tab.
- **Idle Reaper (`DockerManager::reapIdleContainers(3600)`):** Stops idle
  containers via **Administration -> Docker** or
  `bin/lab-runner.php reap-idle`.
- **Fleet Chaos Heal (`DockerManager::healChaosScenario()`):** Drops residual
  chaos tables and clears locks via `admin_heal_chaos` or
  `bin/lab-runner.php heal`.

---

## 7. CLI Reference (`bin/lab-runner.php`)

Append `--json` to any subcommand for machine-readable output:

```bash
php bin/lab-runner.php list [--json]
php bin/lab-runner.php fleet [--json]
php bin/lab-runner.php status <user_id> [--json]
php bin/lab-runner.php start <user_id> [--json]
php bin/lab-runner.php stop <user_id> [--json]
php bin/lab-runner.php restart <user_id> [--json]
php bin/lab-runner.php reset <user_id> [--json]
php bin/lab-runner.php seed <user_id> [all|sakila|pgbench] [--no-reset] [--json]
php bin/lab-runner.php logs <user_id> [tail:10..200] [--json]
php bin/lab-runner.php stats <user_id> [--json]
php bin/lab-runner.php oracle <user_id> <lab_id> [--json]
php bin/lab-runner.php savepoint <user_id> <name|list|create|restore|delete> [name_or_db] [db] [--json]
php bin/lab-runner.php restore <user_id> <name> [db] [--json]
php bin/lab-runner.php bench <user_id> [clients:1..8] [duration:1..5] [db] [--select-only] [--json]
php bin/lab-runner.php diag <user_id> [db] [--json]
php bin/lab-runner.php readiness <user_id> <lab_id> [--json]
php bin/lab-runner.php reap-idle [max_idle_seconds] [--json]
php bin/lab-runner.php heal [course_slug] [--json]
php bin/lab-runner.php stop-all [--json]
php bin/lab-runner.php prune [--json]
php bin/lab-runner.php help
```
