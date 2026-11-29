---
title: LightPath Training Portal
description: PHP 8.3 Qualiopi LMS with PostgreSQL 18 Docker labs.
hide: [navigation, toc]
---

<div class="lms-hero">
  <img src="assets/header-banner.svg" alt="LightPath Training Portal Banner" />
</div>

# LightPath Training Portal — PHP 8.3 Qualiopi LMS and Docker Labs

**LightPath Training Portal** (`LightPath Academy v2.0.0`, Ref.
`LP-LMS-QUALIOPI-2026`) is a zero-dependency PHP `>= 8.3` Learning Management
System.

The platform supports hands-on technical certifications, isolated PostgreSQL 18
Docker sandboxes, Git-native Markdown Studio courses, and Qualiopi compliance.

Published documentation lives at
[https://lsm.lightpath.fr/](https://lsm.lightpath.fr/).

<div class="lms-metrics">

  <div class="lms-metric">
    <span class="lms-metric-value">PHP >= 8.3</span>
    <span class="lms-metric-label">Zero Vendor Deps · JSON or PDO</span>
  </div>

  <div class="lms-metric">
    <span class="lms-metric-value">Per-User PG18</span>
    <span class="lms-metric-label">Docker Sandboxes · Sakila + pgbench</span>
  </div>

  <div class="lms-metric">
    <span class="lms-metric-value">Strict CSP</span>
    <span class="lms-metric-label">style-src 'self' · Zero CDNs</span>
  </div>

  <div class="lms-metric">
    <span class="lms-metric-value">Qualiopi 7-Pillar</span>
    <span class="lms-metric-label">Attendance, Exams and SVG QR</span>
  </div>

</div>

<div class="lms-actions" markdown>
[Start Tutorials](01-tutorials/index.md){ .md-button .md-button--primary }
[Browse How-To Guides](02-how-to-guides/index.md){ .md-button }

[Inspect Reference](03-reference/index.md){ .md-button }
[Read Explanation](04-explanation/index.md){ .md-button }
</div>

---

## Platform Preview

The learner cockpit combines course navigation, interactive SQL workbenches,
and live certification tracking in a self-hosted interface.

![LightPath Learner Dashboard](assets/screenshots/02-learner-dashboard.png)

---

## Documentation Matrix (Action × Cognition)

LightPath Training Portal organizes documentation across four sections. Each
page serves one clear purpose without mixing genres:

| | **Practical (Action)** | **Theoretical (Cognition)** |
| :--- | :--- | :--- |
| **Acquisition (Study)** | [**1. Tutorials (`01-tutorials/`)**](01-tutorials/index.md)<br/>Guided isolated sandboxes for local boot, Docker PG18 labs, and custom course packs | [**4. Explanation (`04-explanation/`)**](04-explanation/index.md)<br/>Zero-dependency architecture, SQL sandbox & Qualiopi integrity, and ADRs |
| **Application (Work)** | [**2. How-To Guides (`02-how-to-guides/`)**](02-how-to-guides/index.md)<br/>Goal-oriented deployment, cohort/Qualiopi, incident, and CSP SOPs | [**3. Reference (`03-reference/`)**](03-reference/index.md)<br/>Exhaustive env vars, 10 feature flags, HTTP/JSON routes, CLI scripts, and alert matrices |

---

## Explore Documentation by Section

<div class="grid cards" markdown>

-   :material-school-outline:{ .lg .middle }
    **1. Tutorials (`01-tutorials/`)**

    ---

    *Practical · Study / Acquisition* — Follow reproducible sandboxes to boot
    the portal, run your first PostgreSQL 18 lab, and author a course pack.

    - [Tutorials Index](01-tutorials/index.md)
    - [Tutorial 1: Local Quickstart Sandbox](01-tutorials/01-local-quickstart-sandbox.md)
    - [Tutorial 2: Docker PG18 Lab](01-tutorials/02-first-docker-pg18-lab.md)
    - [Tutorial 3: Author Course Pack](01-tutorials/03-author-custom-course-pack.md)

-   :material-wrench-outline:{ .lg .middle }
    **2. How-To Guides (`02-how-to-guides/`)**

    ---

    *Practical · Work / Application* — Run strict procedural runbooks for
    deployment, Qualiopi exports, feature flags, incidents, and CSP security.

    - [How-To Guides Index](02-how-to-guides/index.md)
    - [Deploy Portal with Docker & PDO](02-how-to-guides/deployment/deploy-portal-docker-and-pdo.md)
    - [Manage Cohorts & Qualiopi Exports](02-how-to-guides/operations/manage-cohorts-and-qualiopi-exports.md)
    - [Configure Feature Flags & Courses](02-how-to-guides/operations/configure-feature-flags-and-courses.md)
    - [Remediate Docker Lab & Auth Incidents](02-how-to-guides/incident-response/remediate-docker-lab-and-auth-incidents.md)
    - [Harden CSP, Credentials & Audit Chain](02-how-to-guides/security/harden-csp-credentials-and-audit-chain.md)

-   :material-table-search:{ .lg .middle }
    **3. Reference (`03-reference/`)**

    ---

    *Theoretical · Work / Application* — Look up environment variables,
    feature flags, profiles, HTTP/JSON routes, CLI scripts, and alert codes.

    - [Reference Index](03-reference/index.md)
    - [Environment & Feature Flags](03-reference/configuration/environment-and-feature-flags.md)
    - [HTTP Routes & JSON API](03-reference/api-and-routes/http-routes-and-json-api.md)
    - [CLI Utilities & Exit Codes](03-reference/cli-and-scripts/cli-utilities-and-exit-codes.md)
    - [Error & Alert Matrix](03-reference/troubleshooting-codes/error-and-alert-matrix.md)

-   :material-lightbulb-outline:{ .lg .middle }
    **4. Explanation (`04-explanation/`)**

    ---

    *Theoretical · Study / Acquisition* — Study the zero-dependency topology,
    SQL sandbox and Qualiopi guarantees, and Architecture Decision Records.

    - [Explanation Index](04-explanation/index.md)
    - [Zero-Dependency LMS Architecture](04-explanation/architecture-overview/zero-dependency-lms-architecture.md)
    - [ADR-001: Zero-Dependency & Strict CSP](04-explanation/design-decisions/adr-001-zero-dependency-zero-cdn-strict-csp.md)
    - [ADR-002: Versioned MkDocs Publishing](04-explanation/design-decisions/adr-002-versioned-diataxis-mkdocs-publishing.md)
    - [SQL Sandbox & Qualiopi Integrity](04-explanation/deep-dives/sql-sandbox-and-qualiopi-integrity.md)

-   :material-book-open-variant:{ .lg .middle }
    **Deep-Dive Engineering Guides**

    ---

    Read the full handbooks for course authoring, Docker orchestration, trainer
    cockpits, operations, testing, APIs, security, Moodle parity, and audits.

    - [Course-Pack Authoring (`COURSE_PACK_GUIDE.md`)](COURSE_PACK_GUIDE.md)
    - [Docker Classroom Labs (`DOCKER_LABS_GUIDE.md`)](DOCKER_LABS_GUIDE.md)
    - [Admin and Trainer Guide](ADMIN_AND_TRAINER_GUIDE.md)
    - [Deployment and Operations](DEPLOYMENT_AND_OPERATIONS.md)
    - [Developer and Testing Guide](DEVELOPER_AND_TESTING_GUIDE.md)
    - [API and Route Reference (`API_REFERENCE.md`)](API_REFERENCE.md)
    - [System Architecture (`ARCHITECTURE.md`)](ARCHITECTURE.md)
    - [Security Architecture (`SECURITY.md`)](SECURITY.md)
    - [Moodle Comparison (`MOODLE_COMPARISON.md`)](MOODLE_COMPARISON.md)
    - [Quality Audit Ponytail](QUALITY_AUDIT_PONYTAIL.md)

-   :material-history:{ .lg .middle }
    **Releases & Governance**

    ---

    Track versioned releases, contributor rules, living action logs, root-cause
    analyses, and the live portal at
    [lsm.lightpath.fr](https://lsm.lightpath.fr/).

    - [Technical Overview (`README.md`)](../README.md)
    - [Changelog (`CHANGELOG.md`)](../CHANGELOG.md)
    - [Contributing Guide (`CONTRIBUTING.md`)](../CONTRIBUTING.md)
    - [Project Context (`PROJECT-CONTEXT.md`)](../PROJECT-CONTEXT.md)
    - [Security Disclosure Policy (`SECURITY.md`)](../SECURITY.md)
    - [Action Logbook (`ACTION_LOGBOOK.md`)](ACTION_LOGBOOK.md)
    - [RCA Register (`RCA_REGISTER.md`)](RCA_REGISTER.md)

</div>
