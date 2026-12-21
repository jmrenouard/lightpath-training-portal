# RCA Register — Errors, Technical Dead-Ends, Approximations & Unimplemented Ideas

> **Governance Rule ([`PROJECT-CONTEXT.md`](../PROJECT-CONTEXT.md) & [`CONTRIBUTING.md`](../CONTRIBUTING.md))**:
> This register guarantees full engineering traceability for the **LightPath Training Portal** project (strictly in English). Historical `v1.x`–`v2.0.0` engineering notes reside in `docs/internal/`. This register **MUST be systematically updated on every request, every change, and every result** across its four sections (paired with [`ACTION_LOGBOOK.md`](ACTION_LOGBOOK.md)):
> 1. **Errors & Bugs Encountered (Root Cause Analysis — `RCA-XXX`)**
> 2. **Technical Dead-Ends & Abandoned Leads (`IMP-XXX`)**
> 3. **Current Approximations & Simplifying Assumptions (`APP-XXX`)**
> 4. **Unimplemented Ideas & Future Roadmap (`IDEA-XXX`)**

---

## 1. Errors & Bugs Encountered (Root Cause Analysis — `RCA`)

### RCA-001 — Non-Index Directory Links in `docs/MOODLE_COMPARISON.md:53` Caught by `diataxis_check.py` (`Issue #49`)

- **Date / Linked Action**: `2026-11-23` (`ACT-005` / Issue `#49`)
- **Observed Symptom**:
  - Validating `docs/` with `diataxis_check.py --strict` reported two broken relative links on line 53 of [`docs/MOODLE_COMPARISON.md`](MOODLE_COMPARISON.md): `[examples/demo-course/](../examples/demo-course/)` and `[examples/git-basics-course/](../examples/git-basics-course/)`.
- **Root Cause Analysis (5 Whys)**:
  1. *Why did `diataxis_check.py` flag links targeting real directories on disk?* Because `check_relative_links()` only treats a directory link as valid when `<dir>/index.md` exists (`resolved.is_dir() and (resolved / "index.md").is_file()`), matching MkDocs directory URL resolution.
  2. *Why did `examples/demo-course/` and `examples/git-basics-course/` lack `index.md`?* Because both directories are standalone MIT course-pack fixtures at repository root rather than MkDocs documentation sections.
  3. *Why did earlier PHP checks miss this?* Because `tests/run_tests.php` Section 27 verified text tokens (`FEAT-01`..`FEAT-20`) and CDN/vendor absence without walking relative Markdown links across `docs/**/*.md`.
- **Applied Change / Fix**:
  - [`docs/MOODLE_COMPARISON.md`](MOODLE_COMPARISON.md): Replaced the two non-index directory links on line 53 with inline code paths `` `examples/demo-course/` `` and `` `examples/git-basics-course/` `` while preserving all `FEAT-01`..`FEAT-20` items and remaining lines intact.
  - [`scripts/mkdocs_hooks.py`](../scripts/mkdocs_hooks.py) & [`tests/test_diataxis_documentation.py`](../tests/test_diataxis_documentation.py): Added GitHub `blob/`/`tree/` rewriting for non-docs repository links and automated relative-link checking across `docs/**/*.md` (`test_zero_broken_relative_links_across_all_docs`).
- **Result & Non-Regression Test**:
  - `diataxis_check.py docs --strict --check-ste --lang en` and `tests/test_diataxis_documentation.py` enforce zero broken relative links across all Markdown files under `docs/`.

---

### RCA-002 — Subdomain Mismatch Between `lms.lightpath.fr` and IONOS `lsm.lightpath.fr` After Direct `main` Commit `78829dc` (`Issue #51`)

- **Date / Linked Action**: `2026-11-23` (`ACT-006` / Issue `#51`)
- **Observed Symptom**:
  - After commit `78829dc` updated `.github/workflows/docs-publish.yml` (`--base-url` and smoke checks) to `https://lsm.lightpath.fr`, both `Documentation CI` (run `45264089408`) and `Publish Documentation (MkDocs Material)` (run `45264089558`) failed in `tests/test_mkdocs_publishing.py::test_docs_publish_workflow_security_and_ionos_contract` expecting `https://lms.lightpath.fr`. Meanwhile, DNS resolved `lsm.lightpath.fr` (`A 217.160.0.252`, `AAAA 2001:8d8:100f:f000::243`) whereas `IONOS_REMOTE_PATH` still uploaded to `lms.lightpath.fr/`, returning HTTP `404` on `https://lsm.lightpath.fr/`.
- **Root Cause Analysis (5 Whys)**:
  1. *Why did `docs-publish.yml` fail CI and return HTTP `404` on `https://lsm.lightpath.fr/`?* Because commit `78829dc` changed only part of `.github/workflows/docs-publish.yml` directly on `main`, leaving line `185`, `mkdocs.yml`, `scripts/build_versioned_docs.py`, portal docs, `tests/test_diataxis_documentation.py`, `tests/test_mkdocs_publishing.py`, and GitHub secret `IONOS_REMOTE_PATH` pointing to `lms.lightpath.fr`.
  2. *Why did the initial provisioning target `lms.lightpath.fr`?* Because the initial brief specified `lms.lightpath.fr` while the active DNS and IONOS hosting directory was provisioned as `lsm.lightpath.fr`.
- **Applied Change / Fix**:
  - Updated GitHub repository secret `IONOS_REMOTE_PATH` to `lsm.lightpath.fr`.
  - Aligned `.github/workflows/docs-publish.yml`, `mkdocs.yml`, `scripts/build_versioned_docs.py`, `README.md`, `docs/index.md`, `docs/03-reference/*`, `docs/04-explanation/design-decisions/adr-002-versioned-diataxis-mkdocs-publishing.md`, `docs/ACTION_LOGBOOK.md`, `docs/RCA_REGISTER.md`, `tests/test_diataxis_documentation.py`, and `tests/test_mkdocs_publishing.py` consistently to `https://lsm.lightpath.fr`.
- **Result & Non-Regression Test**:
  - Verified locally (`diataxis_check.py`, `pytest`, `mkdocs build --strict`, `tests/run_tests.php`, `tests/test_coverage_audit.php`) and confirmed domain alignment (`lsm.lightpath.fr`), while live IONOS `deploy-ionos` verification requires `RCA-003` remediation.

---

### RCA-003 — Live `https://lsm.lightpath.fr/` HTTP 404 After PR `#52` (`Issue #53`, `#57`, `#59`)

- **Date / Linked Action**: `2026-11-24` (`ACT-007`), `2026-11-28` (`ACT-009`), resolved `2026-11-29` (`ACT-010` / Issue `#59`)
- **Observed Symptom**: Live `curl -sI https://lsm.lightpath.fr/` initially returned `HTTP 404` (`837` bytes) while `secrets.IONOS_REMOTE_PATH` targeted `lsm.ligthpath.fr` (`gt` inversion) instead of the active IONOS vhost folder `lsm.lightpath.fr`.
- **Root Cause**: The active IONOS Apache vhost for `lsm.lightpath.fr` binds to `/lsm.lightpath.fr` (`217.160.0.252`), whereas `/lsm.ligthpath.fr` was an unmapped typo folder.
- **Applied Change / Fix**: Operator removed `/lsm.ligthpath.fr` on IONOS SFTP, confirmed live `HTTP 302`/`200` with `.htaccess` security headers on `https://lsm.lightpath.fr/`, and `secrets.IONOS_REMOTE_PATH` was restored to `lsm.lightpath.fr`.

---

### RCA-004 — Tutorial Fences & Tree, How-To STE & `sync-course.php --help` (`Issue #53`)

- **Date / Linked Action**: `2026-11-24` (`ACT-007` / Issue `#53`)
- **Observed Symptom**: `audit_helpers.py` failed on Tutorial 3 (`ascii_diagrams=1`), `ste_check.py` failed on `02-how-to-guides/index.md` (`5` errors), Tutorials `01`–`02` lacked Mermaid diagrams, and `bin/sync-course.php --help` wrote `storage/courses/--help/manifest.json`.
- **Applied Fix**: Converted Tutorial 3 tree to column-0 `mermaid`, upgraded nested Markdown examples to 4-backtick fences, added Mermaid flowcharts to Tutorials `01`–`02`, fixed `02-how-to-guides/index.md` (`0` STE errors), and added `--help` exit in `bin/sync-course.php` (regression tests follow in PR 2).

---

### RCA-005 — Broken `<img>` Fallback on `v2.0.0/index.html` & `WinError 32` Lock (`Issue #61`)

- **Date / Linked Action**: `2026-11-29` (`ACT-011` / Issue `#61`)
- **Observed Symptom**: Live `https://lsm.lightpath.fr/v2.0.0/` rendered a broken image fallback targeting `overview/` and local `build_versioned_docs.py` failed with `WinError 32` on Dropbox-synced `site_dist/`.
- **Applied Fix**: Added `docs/assets/screenshots/02-learner-dashboard.png` to `FALLBACK_OVERLAY_FILES`, skipped image extensions in the `index.md` historical fallback (`scripts/mkdocs_hooks.py`), added `_rmtree_with_retry()` (`scripts/build_versioned_docs.py`), and added regression tests in `tests/test_mkdocs_publishing.py`.

---

### RCA-006 — Vulnerable `@playwright/mcp` `^0.0.28` Semver Constraint Flagged by Dependabot Alert `#1` (`CVE-2025-9611`, Issue `#71`)

- **Date / Linked Action**: `2026-12-20` (`ACT-016` / Issue `#71`)
- **Observed Symptom**:
  - GitHub Dependabot alert `#1` (`HIGH`, `GHSA-6fg3-hvw7-2fwq` / `CVE-2025-9611`) reported `package.json` `devDependencies.@playwright/mcp` pinned to `^0.0.28`, which resolves to `< 0.0.40` and lacks `Origin` header validation against DNS rebinding attacks.
- **Root Cause Analysis (5 Whys)**:
  1. *Why did `@playwright/mcp` resolve below `0.0.40`?* Because npm caret constraints on `0.0.x` (`^0.0.28`) lock strictly to `>=0.0.28 <0.0.29`.
  2. *Why did static CI checks miss the outdated constraint?* Because `tests/run_tests.php` Section 25 verified `package.json` presence and `composer.json` PHP constraint (`>=8.3`) without checking the `@playwright/mcp` minimum version floor.
- **Applied Change / Fix**:
  - [`package.json`](../package.json): Upgraded `devDependencies.@playwright/mcp` from `^0.0.28` to `^0.0.88` (npm `latest`, patched `>= 0.0.40`).
  - [`tests/run_tests.php`](../tests/run_tests.php): Added a Section 25 regression assertion enforcing `@playwright/mcp >= 0.0.40` in `package.json`.
- **Result & Non-Regression Test**:
  - Verified with `php tests/run_tests.php` (`746/746`), `php tests/test_coverage_audit.php` (`211/211`), `tests/test_adversarial_b1..b5.php` (`344/344`), `php tests/test_functional_http.php` (`405/405`), `node --check`, `pytest` (`30/30`), and `mkdocs build --strict`.

---

### RCA-007 — Missing Root Crawl Files, Overlong Homepage `<title>`, and Indexable Legacy Trees on `lsm.lightpath.fr` (`Issue #73`)

- **Date / Linked Action**: `2026-12-21` (`ACT-017` / Issue `#73`)
- **Observed Symptom**:
  - `https://lsm.lightpath.fr/` returned `404` on `/robots.txt`, `/sitemap.xml`, and `/llms.txt`, emitted a `67`-char homepage `<title>` (`LightPath Training Portal - LightPath Training Portal Documentation`), lacked OpenGraph/Twitter/JSON-LD metadata, and left `/v2.0.0/` and `/main/` indexable without `X-Robots-Tag`.
- **Root Cause Analysis**:
  - `scripts/build_versioned_docs.py` generated only per-version sitemaps and `.htaccess` redirects without root crawl manifests or `X-Robots-Tag` rules, and `mkdocs.yml` lacked an `overrides/main.html` template override for homepage title length, social metadata, JSON-LD, and parameterized `CF_BEACON_TOKEN`.
- **Applied Change / Fix**:
  - Added root `robots.txt`, `sitemap.xml` (`<sitemapindex>`), `llms.txt`, `BingSiteAuth.xml`, root `Cache-Control`, and `X-Robots-Tag: noindex, follow` on `/main/`, `/dev/`, `/master/`, and superseded release dirs in `scripts/build_versioned_docs.py`; added `overrides/main.html` and `on_page_context()` in `scripts/mkdocs_hooks.py`.
- **Result & Non-Regression Test**:
  - Verified in `tests/test_mkdocs_publishing.py` (`test_build_versioned_docs_end_to_end_worktree_and_v200`, `test_mkdocs_hooks_seo_and_cf_beacon_parameterization`), `mkdocs build --strict`, and live HTTP/HTML checks.

---

### RCA-008 — Missing Cloudflare Web Analytics Beacon on Live `lsm.lightpath.fr` After PR `#74` (`Issue #75`)

- **Date / Linked Action**: `2026-12-21` (`ACT-018` / Issue `#75`)
- **Observed Symptom**:
  - Live `https://lsm.lightpath.fr/` (`v2.0.0` / `latest`) rendered SEO metadata from `overrides/main.html` after PR `#74` without emitting `<script defer src="https://static.cloudflareinsights.com/beacon.min.js" ...>`.
- **Root Cause Analysis (5 Whys)**:
  1. *Why was the Cloudflare beacon script omitted from rendered HTML?* Because `scripts/mkdocs_hooks.py` defined `DEFAULT_CF_BEACON_TOKEN = ""` and `.github/workflows/docs-publish.yml` ran `build_versioned_docs.py` without `CF_BEACON_TOKEN` set in the workflow environment.
  2. *Why did initial tests miss the missing default?* Because `test_mkdocs_hooks_seo_and_cf_beacon_parameterization` and `test_build_versioned_docs_end_to_end_worktree_and_v200` asserted `""` and absent `cloudflareinsights.com` when `CF_BEACON_TOKEN` was unset.
- **Applied Change / Fix**:
  - [`scripts/mkdocs_hooks.py`](../scripts/mkdocs_hooks.py): Set `DEFAULT_CF_BEACON_TOKEN = "f8f140f8e8534ebb825cd8c0073fc424"` while preserving `_resolve_cf_beacon_token()` validation (`CF_BEACON_TOKEN` env override, `CF_BEACON_TOKEN=""` disabling, and invalid token rejection).
  - [`tests/test_mkdocs_publishing.py`](../tests/test_mkdocs_publishing.py): Updated `test_build_versioned_docs_end_to_end_worktree_and_v200` and `test_mkdocs_hooks_seo_and_cf_beacon_parameterization` to verify the default token on `v2.0.0`/`main` HTML and all four `CF_BEACON_TOKEN` branches (`unset`, valid override, `""`, invalid).
- **Result & Non-Regression Test**:
  - Verified with `pytest tests/test_diataxis_documentation.py tests/test_mkdocs_publishing.py`, `mkdocs build --strict`, `php tests/run_tests.php`, and `php tests/test_coverage_audit.php`.

---

## 2. Technical Dead-Ends & Abandoned Leads (`IMP`)

### IMP-001 — Pushing `.github/workflows/*.yml` Over HTTPS `gho_` OAuth Credentials

- **Context**: Configuring the Git `origin` remote during Issue `#49` (`ACT-005`) before authoring `.github/workflows/docs-ci.yml` and `.github/workflows/docs-publish.yml`.
- **Why It Is a Dead-End**:
  - GitHub CLI (`gh auth login`) HTTPS credential helpers rely on OAuth tokens (`gho_*`) scoped to `repo`, `gist`, `read:org`, and `user`, which omit the `workflow` scope. Pushing any commit touching `.github/workflows/*.yml` over HTTPS is rejected by GitHub (`refusing to allow an OAuth App to create or update workflow ... without workflow scope`).
- **Adopted Decision**:
  - Switched `origin` strictly to SSH (`git remote set-url origin git@github.com:jmrenouard/lightpath-training-portal.git`) and verified key authentication via `ssh -T git@github.com`, enabling deterministic pushes for both application code and GitHub Actions workflow definitions.

---

## 3. Current Approximations & Simplifying Assumptions (`APP`)

### APP-001 — Immutable `v2.0.0` Git Tag Overlay & Historical Quadrant Fallback Routing (`scripts/build_versioned_docs.py` & `scripts/mkdocs_hooks.py`)

- **Status**: Active — Verified Required (`2026-12-07`)
- **Target Scope**: [`scripts/build_versioned_docs.py`](../scripts/build_versioned_docs.py), [`scripts/mkdocs_hooks.py`](../scripts/mkdocs_hooks.py), [`mkdocs.yml`](../mkdocs.yml).
- **Nature of the Approximation**:
  - The immutable `v2.0.0` release tag predates `mkdocs.yml`, [`docs/index.md`](index.md), the four Diátaxis quadrant directories (`01-tutorials/`..`04-explanation/`), [`docs/MOODLE_COMPARISON.md`](MOODLE_COMPARISON.md), [`docs/ACTION_LOGBOOK.md`](ACTION_LOGBOOK.md), and [`docs/RCA_REGISTER.md`](RCA_REGISTER.md). Instead of mutating the `v2.0.0` Git tag, [`scripts/build_versioned_docs.py`](../scripts/build_versioned_docs.py) unpacks `v2.0.0` via `git archive` and overlays current [`mkdocs.yml`](../mkdocs.yml), [`scripts/mkdocs_hooks.py`](../scripts/mkdocs_hooks.py), `docs/stylesheets/extra.css`, `docs/javascripts/katex.js`, and fallback portal assets (`docs/index.md`, `docs/assets/*.svg`, `docs/assets/screenshots/02-learner-dashboard.png`). [`scripts/mkdocs_hooks.py`](../scripts/mkdocs_hooks.py) prunes missing `nav:` entries and routes missing quadrant links via `QUADRANT_HISTORICAL_FALLBACKS` (`01-tutorials` -> `COURSE_PACK_GUIDE.md`, `02-how-to-guides` -> `DEPLOYMENT_AND_OPERATIONS.md`, `03-reference` -> `API_REFERENCE.md`, `04-explanation` -> `ARCHITECTURE.md`) and missing root portal guides to `overview.md` (`CHANGELOG.md` for `RELEASE_NOTES_*`).
- **Verification (`2026-12-07`)**:
  - `git tag --list` returns `v2.0.0` only; no post-Issue `#49` release tags exist, and `v2.0.0` remains the active `latest` release.
  - Fallback routing in [`scripts/mkdocs_hooks.py`](../scripts/mkdocs_hooks.py) (`QUADRANT_HISTORICAL_FALLBACKS`, `VIRTUAL_DOCS`, and the `index.md` root guide fallback) and `FALLBACK_OVERLAY_FILES` in [`scripts/build_versioned_docs.py`](../scripts/build_versioned_docs.py) are already strictly scoped to pre-Diátaxis snapshots where target quadrant directories or files are absent.
  - Legacy `v2.0.0` overlay and fallback support remains required until `v2.0.0` is superseded and retired.
- **Justification & Impact**:
  - Preserves cryptographic immutability of `v2.0.0` while publishing a unified `mike` version switcher (`versions.json` covering `latest` -> `v2.0.0`, `dev` -> `main`, and future `v*` tags) under `mkdocs build --strict`.
- **Removal Condition**:
  - Releases tagged after Issue `#49` ship native `mkdocs.yml` and complete 4-quadrant Diátaxis trees, restricting fallback routing solely to legacy `v2.0.0` until `v2.0.0` is superseded and retired.

---

### APP-002 — Smart DNS-Guarded HTTPS Smoke Verification in `.github/workflows/docs-publish.yml`

- **Status**: Resolved / Retired (`2026-12-07`)
- **Target Scope**: [`.github/workflows/docs-publish.yml`](../.github/workflows/docs-publish.yml) (`deploy-ionos` job).
- **Nature of the Approximation**:
  - Historically, after `wlixcc/SFTP-Deploy-Action` uploaded `site_dist/` and `.htaccess` to IONOS (`IONOS_REMOTE_PATH = lsm.lightpath.fr`), the post-deploy verification step tested `getent hosts lsm.lightpath.fr` before running `curl` checks against `https://lsm.lightpath.fr` and logged a `::warning::` annotation instead of failing when DNS did not resolve.
- **Justification & Impact**:
  - Enabled automated SFTP deployment to IONOS while DNS and vhost provisioning were pending (`RCA-002`, `RCA-003`).
- **Resolution (`2026-12-07`)**:
  - Removed the `getent hosts lsm.lightpath.fr` DNS-skip branch and `::warning::` fallback from [`.github/workflows/docs-publish.yml`](../.github/workflows/docs-publish.yml), enforcing mandatory live `200`/`302` HTTPS smoke checks across `https://lsm.lightpath.fr/` (`versions.json`, `/latest/`, `/main/`) and completing `IDEA-001`.
  - Aligned [`error-and-alert-matrix.md`](03-reference/troubleshooting-codes/error-and-alert-matrix.md) (`DOCS-HTTPS-01`) and [`adr-002-versioned-diataxis-mkdocs-publishing.md`](04-explanation/design-decisions/adr-002-versioned-diataxis-mkdocs-publishing.md).

---

### APP-003 — Runtime unpkg Mermaid CDN Bundle in Material for MkDocs (`mkdocs-material`)

- **Status**: Active (`2026-12-07`)
- **Target Scope**: [`mkdocs.yml`](../mkdocs.yml), built Material for MkDocs JS bundle.
- **Nature of the Approximation**:
  - While Google Fonts (`theme.font: false`) and KaTeX (`docs/vendor/katex/`) are now fully self-hosted, Material for MkDocs still loads Mermaid dynamically from the unpkg Mermaid CDN (`mermaid@11`) at runtime when a documentation page contains a `mermaid` fence.
- **Justification & Impact**:
  - Preserves built-in Material Mermaid rendering with zero custom theme overrides; static PNG diagrams rendered in `docs/assets/diagrams/` remain available on disk as an offline visual fallback.
- **Removal Condition**:
  - Vendor the Mermaid browser bundle locally under `docs/vendor/mermaid/` and configure Material's Mermaid loader or a local initialization script to load it without external network requests.

---

## 4. Unimplemented Ideas & Future Roadmap (`IDEA`)

All 20 strategic LMS capabilities benchmarked against Moodle `4.5 LTS` / `5.0` (`FEAT-01` through `FEAT-20`) are tracked with full acceptance criteria in [`ACTION_LOGBOOK.md`](ACTION_LOGBOOK.md) and analyzed in [`MOODLE_COMPARISON.md`](MOODLE_COMPARISON.md):

| Priority / Target | Scope | Canonical IDs | Authoritative Specification |
| :--- | :---: | :--- | :--- |
| **`P0` (`v2.1`)** | Global OSS Adoption, `FR`/`EN` i18n, Visual Identity (`1280x640` Hero) & Self-Service Auth | `FEAT-01`..`FEAT-03` | [`ACTION_LOGBOOK.md`](ACTION_LOGBOOK.md) · [`MOODLE_COMPARISON.md`](MOODLE_COMPARISON.md) |
| **`P1` (`v2.2`)** | Rich Question Bank, Assignments, Weighted Gradebook, Prerequisites & Multi-Session Cohorts | `FEAT-04`..`FEAT-08` | [`ACTION_LOGBOOK.md`](ACTION_LOGBOOK.md) · [`MOODLE_COMPARISON.md`](MOODLE_COMPARISON.md) |
| **`P2` (`v2.3`)** | Enterprise SSO (`OIDC`/`SAML2`/`LDAP`/TOTP), `.lpcourse.zip`, SCORM/H5P/`xAPI`, LTI 1.3, Open Badges v3.0, Notifications & REST API | `FEAT-09`..`FEAT-15` | [`ACTION_LOGBOOK.md`](ACTION_LOGBOOK.md) · [`MOODLE_COMPARISON.md`](MOODLE_COMPARISON.md) |
| **`P3` (`v2.4+`)** | Peer Workshops & Polls, Cross-Course Competencies (`CBE`), Psychometric Analytics, Opt-In Local AI Coach & Event Hooks | `FEAT-16`..`FEAT-20` | [`ACTION_LOGBOOK.md`](ACTION_LOGBOOK.md) · [`MOODLE_COMPARISON.md`](MOODLE_COMPARISON.md) |

Additional documentation-portal follow-ups linked to Issue `#49`:

| ID | Target Release | Priority | Status | Title | Target Area | Description & Expected Value |
| :--- | :---: | :---: | :---: | :--- | :--- | :--- |
| **IDEA-001** | `v2.1` | High | Completed (`2026-12-07`) | **Enforce Unconditional Live HTTPS Smoke Checks on `lsm.lightpath.fr`** | [`.github/workflows/docs-publish.yml`](../.github/workflows/docs-publish.yml) | Retired `APP-002` DNS-skip fallback in `.github/workflows/docs-publish.yml` and enforced mandatory `200`/`302` HTTPS smoke checks across `/`, `versions.json`, `/latest/`, and `/main/`. |
| **IDEA-002** | `v2.1` | Medium | Planned | **Bilingual French Diátaxis Documentation Mirror (`01-tutoriels/`..`04-explications/`)** | `docs/` & [`mkdocs.yml`](../mkdocs.yml) | Pair with `FEAT-01` (`FR`/`EN` i18n) to expose an ASD-STF100-verified French documentation mirror alongside the English portal. |
