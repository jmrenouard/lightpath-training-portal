# Course-Pack Authoring and Sync Guide

> **Scope:** Covers [config/courses.php](../config/courses.php) course
> registration and directory conventions. Also documents Markdown/Quiz parsing,
> 7-pillar labs, Mermaid/Slide caching, and packaging CLI tools.

![Interactive Module Reader](assets/screenshots/03-module-reader.png)

---

## 1. Declarative Course Registry

The portal registers courses declaratively in
[config/courses.php](../config/courses.php). At runtime, it merges optional
custom courses stored in `custom_courses.json` (`toggleCustomCourse`,
`deleteCustomCourse`).

```mermaid
flowchart LR
    SRC["Course Pack (01..05 + pgscripts + assets)"] -->|"sync-course.php"| MAN["storage/courses/{slug}/manifest.json"]
    SRC -->|"CourseRepository::loadCourse"| CAT["storage/data/catalog_cache_{slug}.json"]
    SRC -->|"MarkdownParser"| CACHE["storage/data/parsed_cache/*.json"]
    SRC -->|"export_slides_cache.py"| SLIDE["public/assets/slides_cache/{id}/slide_*.png"]
    CACHE --> READER["Interactive Module and Lab Reader"]
    SLIDE --> READER
```

![Course Registry diagram](assets/diagrams/course-pack-guide-d1.png)

### Per-Course Feature Overrides (`FeatureManager`)

[config/features.php](../config/features.php) defines 10 global flags and 4
deployment profiles (`full_enterprise`, `classroom_workshop`, `exam_lockdown`,
`static_hosting_nodocker`).

Administrators override flags per course slug using
`FeatureManager::setCourseOverrides()`, `clearCourseOverrides()`, and
`isEnabledForCourse()`:

- Disable `docker_labs` on theory courses alongside PostgreSQL 18, which
  automatically disables dependent `chaos_engineering` via
  `'requires' => ['docker_labs']`.
- Toggle `personal_notes` and `flashcards_srs` per curriculum in
  **Administration -> Système** (`action=admin_save_course_features`).
- Export or import full flag snapshots as JSON using `exportConfigJson()` and
  `importConfigJson()`.

### Track Schema (`config/courses.php`)

Each course entry defines top-level metadata (`slug`, `title`, `subtitle`,
`duration`, `level`, `icon`, `docker_enabled`, `source_root`, `pgscripts_root`,
`description`) and an ordered `tracks` map:

- **`'cursus-complet'`:** Modules `01`–`20` (`JOUR 1`..`JOUR 5`, 35h–42h).
- **`'performance-tuning'`:** Modules `21`–`25` (`ÉTAPE 1`..`ÉTAPE 3`).
- **`'ingenierie-specialisee'`:** Modules `26`–`29` (`VOLET 1`..`VOLET 2`).
- **`'fondamentaux-sql'`:** Modules `sql_01`–`sql_05` (`SOCLE 1`..`SOCLE 2`).

Track keys use normalized `'module_filter'` arrays. `CourseRepository` and
templates also support legacy `'module_Filter'` fallback keys.

---

## 2. Canonical Course-Pack Directory Layout

When `source_root` points to a course directory (`../training_postgresql`),
[CourseRepository.php](../src/Course/CourseRepository.php) scans deterministic
subdirectories:

| Directory | Contents and Discovery Pattern |
| :--- | :--- |
| `01_programme_et_referentiel/` | Qualiopi syllabus, evaluation grids, trainer guides (`referentiel` index) |
| `03_supports_de_cours/` | Module Markdown (`module_XX_*.md`, `module_sql_XX_*.md`), `.pptx`, `_slides.pdf` |
| `04_ateliers_et_tp/` | Practical lab Markdown guides (`lab_XX_*.md`, `lab_sql_XX_*.md`) |
| `05_cheatsheets/` | Printable reference cheatsheets (`69` items in PG18 pack) |
| `pgexamples/` | Multi-language PostgreSQL client examples (`Python`, `Go`, `PHP`) |
| `pgscripts/` | Pure-Python DBA diagnostic and benchmark toolkit (`35` scripts, `README.md`, `README_fr.md`) |
| `video_engine/output/` | Module MP4 video lessons (HTTP `206` streaming) and `.md` transcripts |
| `assets/` | Self-hosted diagrams, logos, and `assets/mermaid_cache/mermaid_<hash>.png` |

---

## 3. Markdown Course Authoring Rules

[MarkdownParser.php](../src/Course/MarkdownParser.php) compiles Markdown on
demand and caches parsed objects inside `storage/data/parsed_cache/`.

### Supported Extensions and Directives

- **GitHub Callout Alerts:** Render into styled `.lms-callout-*` cards:
  - `[!IMPORTANT]` maps to `Important — Exigence Critique`.
  - `[!WARNING]` maps to `Attention — Point de Vigilance`.
  - `[!CAUTION]` maps to `Précaution Majeure en Production`.
  - `[!TIP]` maps to `Astuce & Bonne Pratique DBA`.
  - `[!NOTE]` maps to `Information Technique`.
- **Inline SQL Workbench Injection:** Code fences tagged `sql` expose an
  *"Exécuter dans le Lab"* button carrying UTF-8 Base64 payloads decoded in
  `public/assets/js/app.js` using `TextDecoder`.
- **Quiz QCM Extraction:** `MarkdownParser::extractQuizQuestions()` extracts
  quiz blocks from each module so `api_submit_quiz` grades answers server-side.
- **Inline HTML Preview CSP Isolation:** Standalone `.html` course files
  streamed inside iframes (`?action=course_asset` and
  `DownloadController::streamFile()`) emit
  `Security::sendStandaloneDocumentCspHeader()`. Main portal routes enforce
  strict `style-src 'self'` (`P1-6` resolved).

### Mermaid Diagrams (`renderMermaidBlock`)

1. Normalize whitespace and compute
   `substr(hash('sha256', $normalized), 0, 16)`.
2. Serve pre-rendered Retina 2x PNG from
   `$sourceRoot/assets/mermaid_cache/mermaid_<hash>.png` via `resolveAssetUrl()`
   or `?action=course_asset`.
3. Fall back to local `public/assets/mermaid.min.js` SVG rendering when no PNG
   cache matches (zero external CDNs).
4. Quote Mermaid node labels that contain parentheses or brackets, such as
   `id["Node (Detail)"]`, to keep parsing valid.

### LaTeX Math Integrity Policy

Follow these five rules whenever technical formulas appear in Markdown:

1. Place display math `$$` at **column 0** (never indented inside lists) with
   blank lines before and after.
2. Use standard built-in operators (`\arg\max`, `\arg\min`, and `\text{...}`).
   Never emit custom operator macros blocked by MathJax or KaTeX.
3. Preserve all subscript underscores (`_`) and superscript asterisks (`*`)
   with explicit indices (`\sum_{i=1}^n`).
4. Keep inline math tight (`$x$`, never `$ x $`) and escape prose currency or
   shell `$` signs (`\$100` or backticks).
5. Keep math spans unmodified across edits.

---

## 4. Authoring 7-Pillar Qualiopi Labs

Every lab in `04_ateliers_et_tp/` follows LightPath's **7 Qualiopi Pillars**:

1. **Metadata and Bloom Level:** Lab ID, timed duration, cognitive objective.
2. **Prerequisites and Idempotent Setup:** Target instance and seed baseline.
3. **Real-World Production Scenario:** E-commerce, banking, logistics, or
   Sakila/Pagila workflows (no trivial `foo/bar` tables).
4. **Step-by-Step Instructions:** Clear boundaries (`Bash`, `psql`, `Python`).
5. **Expected Outputs and Plans:** Console outputs and `EXPLAIN` plans.
6. **Automated Validation Oracle:** Deterministic SQL/DO block confirming pass
   (`VALIDATION_OK` or boolean result).
7. **Solution and REX Debriefing:** Production insights and DBA field notes.

### How `MarkdownParser::splitLabEnonceAndCorrige()` Works

- **Challenge Spoilers:** Solution blocks preceded by bulleted markers
  (`**Requête Solution :**`, `**Commandes Solutions :**`,
  `**Solutions Analytiques :**`, `**Corrigés Techniques :**`,
  `**Corrigés SQL :**`) wrap in `<details>` elements and group in the Corrigé
  tab.
- **Section Split:** The parser splits **Énoncé** and **Corrigé** at the first
  `H2` matching `## Corrigé`, `## Commande de Validation`,
  `## Script de Validation`, `## Validation Automatisée`, or `## Solution`. It
  keeps `"🌟 Pour Aller Plus Loin"` inside **Énoncé**.
- **Trainer Solution Lock:** When `lock_solutions` is active (or via
  `exam_lockdown` / `lecture` preset), [public/index.php](../public/index.php),
  `LabApiController`, and `LearnerController` strip Corrigé tabs and block
  `api_run_lab_solution` for non-staff learners.
- **34-Lab Readiness and Workbench:**
  - `LabSqlRunner::checkLabReadiness()` (`api_lab_readiness` or
    `php bin/lab-runner.php readiness <uid> <lab_id>`) maps labs `01..29` and
    `sql_01..sql_05` to their target DB, extensions, and `getLabOracles()`.
  - Learners also use savepoints (`api_lab_savepoint`), bounded `pgbench`
    (`api_lab_pgbench`), PG18 diagnostics (`api_lab_pg_diag`), and `Ctrl+Enter`
    SQL runs.

---

## 5. Slide Export and Course Packaging CLIs

### Export Studio 16:9 Slide Caches (`bin/export_slides_cache.py`)

Run the exporter to generate `135` DPI PNGs in
`public/assets/slides_cache/<module_id>/slide_001.png..slide_NNN.png` plus
`manifest.json`:

```bash
python bin/export_slides_cache.py
```

The script aligns PDF slide text metadata 1:1 with PowerPoint speaker notes.
Slides carry `title`, `objectives`, `concept`, `summary`, `quiz`, or `lab`
types.

[MarkdownParser::parseModuleFile()](../src/Course/MarkdownParser.php) reads
`$manifestMtime` on `manifest.json` so updated slide decks invalidate module
caches automatically.

### Sync and Package Course Metadata (`bin/sync-course.php`)

```bash
php bin/sync-course.php <course-slug> <source-directory>
```

The script sanitizes `<course-slug>` with
`preg_replace('/[^a-zA-Z0-9_\-]/', '', ...)` (default `postgresql-18`), checks
`<source-directory>`, and writes `storage/courses/<slug>/manifest.json`.

### Catalog Cache Invalidation

- `CourseRepository::computeCatalogFingerprint()` hashes directory and file
  modification times under fingerprint prefix `v8_rca164`.
- Administrators run `CourseRepository::clearCatalogCache(): int` from
  **Administration -> Système** (`action=admin_clear_cache`) to flush
  `catalog_cache_*.json` files and record the deleted count in the audit log.
