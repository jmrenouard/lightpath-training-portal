# Deep Dive: SQL Sandbox Isolation and Qualiopi Integrity

Architectural analysis of the multi-layer PostgreSQL 18 SQL sandbox
(`LabSqlRunner`, `DockerManager`, `SakilaSeeder`) and the integrity guarantees
underlying Qualiopi scoring, certificates, and audit hash chaining
(`Gamification`, `LmsCatalog`, `JsonStorage`, `Security`).

## 1. Multi-Layer PostgreSQL 18 SQL Sandbox Isolation

Executing arbitrary learner SQL against live PostgreSQL 18 containers creates
two competing goals. Learners need realistic DDL, DML, CTE, PL/pgSQL
`DO $$ ... $$` blocks, and diagnostics (`pg_stat_activity`, `pageinspect`).

At the same time, the host OS, peer containers, and query workers require
protection from privilege escalation, server filesystem reads, and resource
exhaustion.

```mermaid
flowchart TD
    IN["Learner SQL Input (api_run_sql)"] --> LEX["LabSqlRunner::stripCommentsAndLiterals()"]
    LEX -->|"outside_quotes"| BK{"Interactive psql Backslash?"}
    BK -->|"Yes"| BLK1["Reject (blocked)"]
    BK -->|"No"| TO{"Timeout or OS/FS Guard (raw + comments_stripped)?"}
    TO -->|"Yes"| BLK2["Reject (blocked)"]
    TO -->|"No"| PRIV{"Role Escalation Guard (!trustedOracle)?"}
    PRIV -->|"Yes"| BLK3["Reject (blocked)"]
    PRIV -->|"No"| B64["Base64 Encode -> psql -X -U lms_student + PGOPTIONS Timeouts"]
    B64 --> CONT["lp_pg18_user_{id} (1 CPU, 1 GiB RAM, 256 PIDs)"]
```

![1. Multi-Layer PostgreSQL 18 SQL Sandbox Isolation diagram 1](../../assets/diagrams/04-explanation-deep-dives-sql-sandbox-and-qualiopi-integrity-d1.png)

### Single-Pass Lexical Scanning (`stripCommentsAndLiterals`)

Naive regular expressions on raw SQL fail in opposite ways. They false-positive
on harmless strings inside `DO $$ ... $$` blocks (such as `\n`), yet miss
attacks hidden inside nested comments (`/* /* */ */`) or dynamic `EXECUTE`.

`LabSqlRunner::stripCommentsAndLiterals()` solves both failure modes in one
linear scan and builds two distinct views of the input:

- **`outside_quotes`:** Strips `--` line comments, nested `/* ... */` block
  comments, single-quoted literals (`'...'`, `E'...'`), and dollar-quoted
  blocks (`$$...$$`, `$tag$...$tag$`). Interactive `psql` backslash commands
  (`\!`, `\copy`, `\i`, `\c`, `\watch`, `\gexec`, `\lo_*`) run against
  `outside_quotes` only, avoiding false positives in PL/pgSQL literals.
- **`comments_stripped`:** Strips SQL comments while keeping literal bodies.
  Timeout tampering, OS execution, filesystem calls, and role escalation are
  checked on both raw SQL and `comments_stripped` to block nested `EXECUTE`
  bypasses.

### Least-Privilege Database Role and Cgroup Containment

System validation (`api_validate_lab`, `api_run_oracle`, `api_run_lab_solution`)
runs with `$trustedOracle = true` as `postgres`.

Interactive learner SQL runs as `lms_student` (`SakilaSeeder::SANDBOX_ROLE`).
Execution uses `PGOPTIONS="-c statement_timeout=15000 -c lock_timeout=10000"`
and an `18.0`-second PHP `proc_open()` deadline:

| Isolation Layer | Enforcement Mechanism | Concrete Bound / Privilege |
| :--- | :--- | :--- |
| **PostgreSQL Role** | `SakilaSeeder::getSandboxRoleSql()` | `NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS`; `REVOKE pg_execute_server_program, pg_read_server_files, pg_write_server_files`; `GRANT pg_read_all_stats` |
| **Statement / Lock Timeout** | `PGOPTIONS` + `execCommandWithTimeout()` | `statement_timeout = 15000` ms, `lock_timeout = 10000` ms, process kill at `18.0` s (`taskkill /F /T` on Windows, `SIGKILL` on Unix) |
| **Tenant Routing** | `DockerManager::resolveTargetContainer()` | `$allowSharedFallback = false` for students; blocks fallback to shared `pg_formation_primary` |
| **Container Cgroup** | `DockerManager::startUserContainer()` | `--memory=1g --cpus=1.0 --shm-size=512m --pids-limit=256 --security-opt=no-new-privileges` |

## 2. Deterministic Scoring, Gamification, and Qualiopi Integrity

Qualiopi compliance requires reproducible scoring, verifiable attendance
records, and tamper-evident audit logs across both JSON and PDO persistence
modes.

### XP Accumulation and Assessment Threshold Model

In `Gamification::computeUserBadgesAndXp()`, a learner experience score $X$
derives deterministically from verified completions, quizzes, diagnostic
completion, exam success, and countersigned attendance slots:

$$
X = 100 M_c + 150 L_c + 50 Q_c
+ 150 I_{\text{diag}} + 500 I_{\text{exam}} + 25 A_h
$$

Here is the meaning of each variable in the formula:

- $M_c$: Count of completed modules.
- $L_c$: Count of completed practical labs.
- $Q_c$: Count of recorded module quiz scores.
- $I_{\text{diag}} \in \{0, 1\}$: Initial positioning diagnostic flag.
- $I_{\text{exam}} \in \{0, 1\}$: Summative exam pass flag (`passed === true`).
- $A_h$: Count of signed half-day attendance slots.

For summative certification in `LmsCatalog::evaluateFinalExam()`, score $P$
counts $N$ questions ($N = 40$ for `postgresql-18`, $N = 10$ for
`git-basics`).

Each indicator $c_i \in \{0, 1\}$ is summed, rounded, and tested against the
$75\%$ certification gate:

$$
P = \text{round}\left(\frac{100}{N} \sum_{i=1}^{N} c_i\right),
\quad \text{passed} \iff P \ge 75
$$

For pre-training positioning in `LmsCatalog::evaluateDiagnostic()` on
`postgresql-18` ($N = 15$), the rounded score $P_{\text{diag}}$ selects the
entry track.

Scores map to `fondamentaux-sql` ($P_{\text{diag}} < 45$), `cursus-complet`
($45 \le P_{\text{diag}} < 75$), and `performance-tuning`
($P_{\text{diag}} \ge 75$).

### Tamper-Evident SHA-256 Audit Hash Chain

`JsonStorage::logAuditEvent()` and `JsonStorage::verifyAuditIntegrity()` build
an append-only cryptographic hash chain across active logs (`audit_logs`,
capped at `1,000` newest-first entries) and rotated monthly archive collections
(`audit_logs_YYYYMM`).

For each chronological entry $e_k$ ($k \ge 1$) with canonical payload $C(e_k)$
formed by removing `entry_hash`, sorting keys lexicographically
(`ksort($payload, SORT_STRING)`), and encoding unescaped JSON:

$$
\text{prev\_hash}_1 = 0^{64}, \quad \text{prev\_hash}_k = h_{k-1},
\quad h_k = \text{SHA256}\left(C(e_k)\right)
$$

When active logs exceed `1,000` entries, evicted entries migrate chronologically
into `audit_logs_YYYYMM` inside the same `mutateFile()` critical section.

Because `prev_hash` of the oldest active entry matches `entry_hash` of the
newest archived entry, `verifyAuditIntegrity(true)` validates the full
timeline.

It isolates pre-chain `legacy_unchained` records from tampering codes
(`entry_hash_mismatch`, `prev_hash_mismatch`, `invalid_genesis_prev_hash`,
`malformed_prev_hash`, `missing_hash_fields`,
`unchained_entry_after_chain_start`).

### Offline Certificate Verification and QR Generation

When a learner passes the summative exam, `JsonStorage::saveExamAttempt()`
issues a CSPRNG identifier matching `LP-<PREFIX>-CERT-<uid>-<8HEX>` (retained
across the latest `20` attempts per user and course).

Public verification at `?page=verify&code=...` renders a self-contained
$21 \times 21$ SVG matrix (`Security::renderVerificationQrSvg()`). Its data
modules derive from `hash('sha256', $certificateId . '|' . $verifyUrl, true)`,
requiring zero external image generators or remote QR APIs.

## Related Reference and Procedures

- JSON API contracts for SQL execution, oracles, and exports:
  [HTTP Routes and JSON API Specification](../../03-reference/api-and-routes/http-routes-and-json-api.md)
- SQL guard rejections and audit chain break codes:
  [Error and Alert Matrix](../../03-reference/troubleshooting-codes/error-and-alert-matrix.md)
- Incident response for Docker and SQL issues:
  [Remediate Docker Lab and Auth Incidents](../../02-how-to-guides/incident-response/remediate-docker-lab-and-auth-incidents.md)
- Audit chain verification and credential hardening:
  [Harden CSP, Credentials, and Audit Chain](../../02-how-to-guides/security/harden-csp-credentials-and-audit-chain.md)
