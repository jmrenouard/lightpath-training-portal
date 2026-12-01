"""Tests for Docker Hub publishing infrastructure, workflow, OCI labels, and sync CLI."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
SYNC_SCRIPT = ROOT / "scripts" / "sync_dockerhub_overview.py"
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "docker-publish.yml"


def test_sync_script_dry_run_crlf_and_limits(tmp_path: Path) -> None:
    """Verify sync_dockerhub_overview.py --dry-run, CRLF->LF normalization, and limits."""
    sample = tmp_path / "SAMPLE.md"
    sample.write_bytes(b"# LightPath LMS\r\n\r\nHello\r\n")

    def run(*extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SYNC_SCRIPT), "--dry-run", *extra],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )

    ok = run("--overview", str(sample))
    assert ok.returncode == 0
    assert "Dry run OK: jmrenouard/lightpath-training-portal" in ok.stdout
    assert "(83c, 23B)" in ok.stdout
    assert run("--overview", str(sample), "--description", "x" * 101).returncode != 0

    oversized = tmp_path / "OVER.md"
    oversized.write_text("a" * 25001, encoding="utf-8")
    assert run("--overview", str(oversized)).returncode != 0


def test_workflow_dockerfile_and_dockerignore() -> None:
    """Verify docker-publish.yml, Dockerfile OCI labels, and .dockerignore exclusions."""
    raw = WORKFLOW_PATH.read_text(encoding="utf-8")
    wf = yaml.safe_load(raw)
    triggers = wf.get("on", wf.get(True, {}))
    assert wf["permissions"]["contents"] == "read" and "concurrency" in wf
    assert "release" in triggers and "v*" in triggers["push"]["tags"]
    assert "sync_overview_only" in triggers["workflow_dispatch"]["inputs"]
    assert all(
        tok in raw
        for tok in (
            "DOCKERHUB_USERNAME",
            "DOCKERHUB_TOKEN",
            "linux/amd64,linux/arm64",
            "if [ -f DOCKERHUB.md ]",
            "scripts/sync_dockerhub_overview.py",
        )
    )

    df = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    for key in ("title", "description", "version", "licenses", "url", "source", "documentation", "vendor"):
        assert f"org.opencontainers.image.{key}" in df

    ignore_lines = {line.strip() for line in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()}
    assert {"site", "site_dist", "launches", ".pytest_cache"}.issubset(ignore_lines)


def test_dockerhub_overview_and_dry_run() -> None:
    """Verify DOCKERHUB.md completeness, zero CDNs/secrets, and --dry-run exit 0."""
    doc = ROOT / "DOCKERHUB.md"; txt = doc.read_text(encoding="utf-8")
    assert 8000 <= len(txt.encode("utf-8")) <= 25000
    assert all(k in txt for k in (
        "LightPath Academy v2.0.0", "LP-LMS-QUALIOPI-2026", "php:8.3-cli-alpine3.21", "linux/amd64", "linux/arm64",
        "https://lsm.lightpath.fr/", "https://github.com/jmrenouard/lightpath-training-portal", "https://www.lightpath.fr",
        *(f"LMS_{k}" for k in ("STORAGE_DRIVER", "DATA_DIR", "PDO_DSN", "PDO_USER", "PDO_PASS", "PORT", "CERT_HMAC_SECRET", "INIT_ADMIN_PASSWORD", "INIT_TRAINER_PASSWORD", "INIT_STUDENT_PASSWORD", "COURSE_ROOT", "PGSCRIPTS_ROOT", "DOCKER_FORCE_SIMULATED", "WSL_DISTRO")),
        "APP_SECRET", "self_registration", "demo_quick_login", "docker_labs", "chaos_engineering", "gamification",
        "qna_forum", "personal_notes", "flashcards_srs", "scorm_export", "cold_satisfaction_j60", "full_enterprise",
        "classroom_workshop", "exam_lockdown", "static_hosting_nodocker", "initial_admin_credentials.txt", "bin/lab-runner.php", "bin/sync-course.php",
    ))
    assert not any(c in txt.lower() for c in ("https://cdn.", "http://cdn.", "fonts.googleapis", "fonts.gstatic", "unpkg.com", "jsdelivr.net", "cdnjs.cloudflare.com", "dckr_pat_", "ghp_", "begin private key"))
    res = subprocess.run([sys.executable, str(SYNC_SCRIPT), "--dry-run", "--overview", str(doc)], cwd=str(ROOT), capture_output=True, text=True, check=False)
    assert res.returncode == 0 and "Dry run OK:" in res.stdout
