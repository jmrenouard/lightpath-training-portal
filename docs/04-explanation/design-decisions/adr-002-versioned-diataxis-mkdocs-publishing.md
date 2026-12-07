# ADR-002: Versioned MkDocs Material Publishing

| Attribute | Value |
| :--- | :--- |
| **Status** | Accepted |
| **Date** | `2026-11-23` |
| **Deciders** | LightPath Architecture Engineering |
| **Supersedes** | None |

## Context

`lightpath-training-portal` previously shipped flat root Markdown files
(`docs/*.md`) without separation between tutorials, runbooks, reference tables,
and architectural rationale.

Publishing those files on `https://lsm.lightpath.fr/` introduced four distinct
constraints:

1. **Genre Separation and Procedural Clarity:** Mixing architectural prose with
   incident commands slows operators under pressure. Operational guides require
   strict imperatives validated automatically.
2. **Immutable Historical Release Tags:** Historical Git tags such as `v2.0.0`
   predate the 4-section documentation tree. Rewriting released tags breaks Git
   provenance, while broken navigation degrades reader trust.
3. **Zero-CDN Repository Policy:** `tests/test_coverage_audit.php` enforces zero
   external CDN hostnames across `docs/`, `templates/`, and `public/`. Math and
   rendering tools must not embed CDN URLs inside `docs/`.
4. **Sensitive File Isolation:** Private engineering logs (`docs/internal/`),
   vault artifacts, `.env*` files, and runtime credentials must never reach the
   static site deployed to IONOS via SFTP.

## Architecture Overview

```mermaid
flowchart LR
    SRC["Repo Tree (main + Git Tags vX.Y.Z)"] -->|"git archive + Overlay"| BLD["scripts/build_versioned_docs.py"]
    BLD -->|"Overlay Config, Hooks & Styles"| HOOKS["scripts/mkdocs_hooks.py"]
    HOOKS -->|"Prune Nav + Fallbacks + Rewrite Links"| MKDOCS["mkdocs build --strict"]
    MKDOCS -->|"assert_no_private_files()"| DIST["site_dist/ (/main/, /vX.Y.Z/, versions.json, .htaccess)"]
    DIST -->|"SFTP Deploy (GitHub Actions)"| IONOS["IONOS Apache Hosting (lsm.lightpath.fr)"]
```

![Architecture Overview diagram 1](../../assets/diagrams/04-explanation-design-decisions-adr-002-versioned-diataxis-mkdocs-publishing-d1.png)

The publishing pipeline splits responsibilities across root config, build-time
Python hooks, and multi-version static packaging:

- **4-Section Documentation Tree:** Content divides into `docs/01-tutorials/`,
  `docs/02-how-to-guides/` (enforcing strict procedural rules via
  `ste_check.py`), `docs/03-reference/`, and `docs/04-explanation/`, rooted at
  `docs/index.md`.
- **Root-Only Math Asset Declaration:** External KaTeX stylesheets and runtime
  scripts for `pymdownx.arithmatex` live only in root `mkdocs.yml`. This keeps
  `docs/javascripts/katex.js`, `docs/stylesheets/extra.css`, and all `docs/`
  Markdown files free of CDN hostnames.
- **Tag Overlay and Historical Fallback Routing:**
  `scripts/build_versioned_docs.py` extracts each semver tag via `git archive`,
  overlays `ALWAYS_OVERLAY_FILES`, and runs `python -m mkdocs build --strict`.
  Inside `scripts/mkdocs_hooks.py`, `QUADRANT_HISTORICAL_FALLBACKS` maps
  missing section paths on older tags to legacy handbooks or `overview.md`.
- **Apache Version Routing and Privacy Gate:**
  `scripts/build_versioned_docs.py` writes `versions.json`, `.htaccess` (HTTPS
  `301`, security headers, `ErrorDocument 404`, and `302` redirects for `/`,
  `/latest/...`, `/dev/...`), HTML redirect fallbacks, and runs
  `assert_no_private_files()` before SFTP upload.

## Options Considered and Trade-Offs

| Option | Historical Tag Fidelity | Hosting Simplicity (IONOS) | Governance & Security Enforcement | Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **Option A: 4-Section Tree + `scripts/build_versioned_docs.py` Archive Overlay + Apache `.htaccess`** | High (immutable Git tags built unmodified via overlay + fallback routing) | High (pure static SFTP bundle, zero server runtime) | Automated via strict structure/STE checks, `pytest`, and `assert_no_private_files()` | **Selected** |
| **Option B: `mike deploy` Directly onto `gh-pages` Only** | Medium (requires mutating `gh-pages` branch and loses IONOS custom hosting control) | Low for IONOS Apache vhost | Requires custom wrappers to inject `.htaccess` and privacy checks | Rejected |
| **Option C: Unversioned Single-Branch MkDocs Build** | None (historical releases overwritten on every merge) | High | Lacks version selector and immutable tag snapshots | Rejected |

## Decision

Adopt Option A as the standard documentation architecture and publishing
pipeline:

- Partition documentation across the four core sections (`01-tutorials/`,
  `02-how-to-guides/`, `03-reference/`, `04-explanation/`) while keeping deep
  handbooks and virtual root documents (`README.md`, `CHANGELOG.md`,
  `CONTRIBUTING.md`, `PROJECT-CONTEXT.md`, `SECURITY.md`).
- Gate pull requests with `docs-ci.yml` (`pytest` suites plus
  `mkdocs build --strict`) and deploy multi-version bundles on `main` pushes and
  GitHub releases via `docs-publish.yml`.
- Keep internal engineering notes (`docs/internal/**`) excluded via
  `exclude_docs` and rewritten to GitHub repository URLs if referenced.

## Consequences

### Positive

- Operators receive concise, verified procedural runbooks under
  `docs/02-how-to-guides/` linked bidirectionally to reference tables and ADRs.
- Historical tags such as `v2.0.0` remain immutable in Git while rendering
  cleanly under the Material theme and version selector.
- Every build enforces zero private file leaks and zero CDN strings in `docs/`.

### Negative and Operational Risks

- Adding files to `docs/` requires updating the explicit `nav:` list in
  `mkdocs.yml`, though `prune_nav_for_existing_files()` handles older tags
  safely.
- Live HTTPS smoke checks in `docs-publish.yml` unconditionally verify
  `200`/`302` responses on `https://lsm.lightpath.fr/` (`versions.json`,
  `/latest/`, `/main/`) and fail the deploy job on DNS, TLS, or routing
  errors.

## Related Reference and Procedures

- Build script CLI flags, overlay constants, and test exit codes:
  [CLI Utilities and Exit Codes](../../03-reference/cli-and-scripts/cli-utilities-and-exit-codes.md)
- Documentation environment variables (`LMS_DOCS_REF`, `LMS_DOCS_SITE_URL`):
  [Environment Variables and Feature Flags](../../03-reference/configuration/environment-and-feature-flags.md)
- Feature flag and course configuration guide:
  [Configure Feature Flags and Courses](../../02-how-to-guides/operations/configure-feature-flags-and-courses.md)
- Portal and hosting deployment guide:
  [Deploy Portal with Docker and PDO](../../02-how-to-guides/deployment/deploy-portal-docker-and-pdo.md)
