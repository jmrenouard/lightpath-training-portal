"""Sync a Markdown overview to Docker Hub via the v2 REST API."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = "https://hub.docker.com/v2"
DESC = "Zero-dependency PHP 8.3 LMS with per-learner PG18 Docker labs, Qualiopi & SCORM 1.2"


def api_json(
    method: str, url: str, body: dict[str, object] | None = None, token: str = ""
) -> tuple[int, dict[str, object]]:
    """Send JSON HTTP request and return `(status_code, body)`."""
    hdr = {"Accept": "application/json"}
    raw = json.dumps(body).encode("utf-8") if body is not None else None
    if raw is not None:
        hdr["Content-Type"] = "application/json"
    if token:
        hdr["Authorization"] = f"JWT {token}"
    req = urllib.request.Request(url, data=raw, headers=hdr, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        s = exc.read().decode("utf-8", errors="replace")
        return exc.code, json.loads(s) if s.startswith("{") else {"detail": s}


def main(argv: list[str] | None = None) -> int:
    """Validate overview limits and push to Docker Hub."""
    p = argparse.ArgumentParser()
    p.add_argument("--repo", default="jmrenouard/lightpath-training-portal")
    p.add_argument("--overview", default="DOCKERHUB.md")
    p.add_argument("--description", default=DESC)
    p.add_argument("--create-if-missing", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)

    if a.repo.count("/") != 1 or len(a.description) > 100 or not Path(a.overview).is_file():
        print("Error: invalid --repo, --description > 100, or missing overview.", file=sys.stderr)
        return 1
    # Normalize CRLF -> LF so Windows line endings match Docker Hub's stored overview bytes.
    txt = Path(a.overview).read_text(encoding="utf-8").replace("\r\n", "\n")
    nb = len(txt.encode("utf-8"))
    if nb > 25000:
        print(f"Error: overview {nb}B exceeds 25000B.", file=sys.stderr)
        return 1
    if a.dry_run:
        print(f"Dry run OK: {a.repo} ({len(a.description)}c, {nb}B)")
        return 0

    user, pw = os.getenv("DOCKERHUB_USERNAME", "").strip(), os.getenv("DOCKERHUB_TOKEN", "").strip()
    if not user or not pw:
        print("Error: missing DOCKERHUB_USERNAME or DOCKERHUB_TOKEN.", file=sys.stderr)
        return 1
    st, d = api_json("POST", f"{API}/users/login/", {"username": user, "password": pw})
    jwt = str(d.get("token", ""))
    if st != 200 or not jwt:
        print(f"Error: login failed ({st}).", file=sys.stderr)
        return 1

    url = f"{API}/repositories/{a.repo}/"
    st = api_json("GET", url, token=jwt)[0]
    if st == 404 and a.create_if_missing:
        ns, nm = a.repo.split("/", 1)
        st = api_json(
            "POST",
            f"{API}/repositories/",
            {"namespace": ns, "name": nm, "is_private": False, "description": a.description},
            token=jwt,
        )[0]
    if st not in (200, 201) or api_json("PATCH", url, {"description": a.description, "full_description": txt}, token=jwt)[0] != 200:
        print("Error: repository overview sync failed.", file=sys.stderr)
        return 1
    vst, v = api_json("GET", url, token=jwt)
    rb = len(str(v.get("full_description", "")).replace("\r\n", "\n").encode("utf-8"))
    if vst != 200 or rb != nb:
        print(f"Error: verify mismatch ({vst}, {rb}B != {nb}B).", file=sys.stderr)
        return 1
    print(f"Synced {a.repo} ({rb}B).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
