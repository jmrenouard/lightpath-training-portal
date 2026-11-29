# How-To: Deploy Portal With Docker and PDO

Read [Environment and Feature Flags](../../03-reference/configuration/environment-and-feature-flags.md)
before you start this deployment procedure.

## Preconditions

1. Confirm root or `sudo` access on the target host.
2. Confirm that PHP `>= 8.3` runs with `ext-json`, `ext-mbstring`, and
   `ext-pdo`.
3. Confirm that `ext-pdo_pgsql` is active if you select PostgreSQL
   `PdoStorage`.
4. Confirm that Docker Engine and Docker Compose v2 run for container deploys.

## Safety Instructions

**CAUTION:** Do not add a global `Content-Security-Policy` header in Nginx or
Apache. Duplicate headers break the SHA-256 script hash and HTML previews.

**WARNING:** Set `LMS_INIT_ADMIN_PASSWORD` and `LMS_CERT_HMAC_SECRET` before
public network exposure. Default secrets permit unauthorized admin access.

## Deployment Sequence

```mermaid
flowchart LR
    Env["1. Configure .env or PDO"] --> Boot["2. Start Compose or PHP-FPM"]
    Boot --> Proxy["3. Configure Nginx & PG18 Image"]
    Proxy --> Check["4. Curl ?page=verify & Health OK"]
```

![Deployment Sequence diagram 1](../../assets/diagrams/02-how-to-guides-deployment-deploy-portal-docker-and-pdo-d1.png)

## Procedure

### Deploy With Docker Compose

1. Copy `.env.example` to `.env` in the repository root:

```bash
cp .env.example .env
```

2. Edit `.env` to set `LMS_PORT`, `LMS_STORAGE_DRIVER`, and
   `LMS_INIT_ADMIN_PASSWORD`.

3. If no Docker socket exists for student containers, set
   `LMS_DOCKER_FORCE_SIMULATED=1`.

4. Start the non-root `php:8.3-cli-alpine3.21` service in detached mode:

```bash
docker compose up -d
```

### Configure PostgreSQL PdoStorage

1. Connect to your PostgreSQL 18 server as a database superuser.

2. Create a non-superuser role and an application database:

```sql
CREATE ROLE lms_app WITH LOGIN PASSWORD 'REPLACE_WITH_STRONG_SECRET';
CREATE DATABASE lightpath_lms OWNER lms_app;
```

3. Set the PDO environment variables in your service unit or FastCGI block:

```bash
export LMS_STORAGE_DRIVER=pdo
export LMS_PDO_DSN="pgsql:host=127.0.0.1;port=5432;dbname=lightpath_lms"
export LMS_PDO_USER="lms_app"
export LMS_PDO_PASS="REPLACE_WITH_STRONG_SECRET"
```

4. Send one HTTP request to `index.php?page=verify` to create `lms_kv_store`.

### Configure Nginx and Pre-Pull Lab Images

1. Point the Nginx `root` directive directly to the `public` directory.

2. Add a `location ~ /\.` rule that denies all access to hidden files.

3. Pass `HTTP_X_FORWARDED_PROTO` to `php8.3-fpm` for HSTS and secure cookies.

4. Omit any Nginx `Content-Security-Policy` header so PHP sends
   `Security::sendSecurityHeaders()` directly.

5. Pull the PostgreSQL 18 lab image on hosts with live student containers:

```bash
docker pull postgres:18
docker tag postgres:18 docker-pg-primary:18
```

6. Schedule the idle reaper and prune cron tasks in `/etc/cron.d/lightpath-lms`:

```cron
*/15 * * * * www-data /usr/bin/php /var/www/lightpath-training-portal/bin/lab-runner.php reap-idle 3600 --json >> /var/log/lightpath-lms/reaper.log 2>&1
30 2 * * * www-data /usr/bin/php /var/www/lightpath-training-portal/bin/lab-runner.php prune --json >> /var/log/lightpath-lms/prune.log 2>&1
```

## Verification

1. Run the verification endpoint check and confirm HTTP `200`:

```bash
curl -s -o /dev/null -w "%{http_code}\n" "http://127.0.0.1:8080/index.php?page=verify"
```

2. Run the automated PHP test suites before production traffic starts:

```bash
php tests/run_tests.php
php tests/test_functional_http.php
```

3. Sign in as administrator and open `?page=admin&tab=system`.

4. Confirm that all seven system health checks show `OK`.

## Rollback

If an error occurs after deployment or PDO migration, run this rollback:

1. Stop the updated container or PHP-FPM site:

```bash
docker compose down
```

2. Restore the last `LMS_DATA_DIR` backup or PostgreSQL dump:

```bash
pg_restore --clean --if-exists -h 127.0.0.1 -U lms_app -d lightpath_lms /var/backups/lightpath_lms.dump
```

3. Switch `LMS_STORAGE_DRIVER` back to `json` if the relational store fails.

4. Delete stale `catalog_cache_*.json` files in `LMS_DATA_DIR` and restart.

**NOTE:** After `PdoStorage` connects at startup, runtime write errors do not
fall back to JSON files.

## Related Documentation

- Reference: [Environment and Feature Flags](../../03-reference/configuration/environment-and-feature-flags.md)
- Reference: [CLI Utilities and Exit Codes](../../03-reference/cli-and-scripts/cli-utilities-and-exit-codes.md)
- Explanation: [Zero-Dependency LMS Architecture](../../04-explanation/architecture-overview/zero-dependency-lms-architecture.md)
- Explanation: [ADR-001 Zero-Dependency, Zero-CDN, and Strict CSP](../../04-explanation/design-decisions/adr-001-zero-dependency-zero-cdn-strict-csp.md)
