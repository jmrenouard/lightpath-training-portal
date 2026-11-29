#!/usr/bin/env python3
"""Render column-0 Mermaid blocks offline to PNG and embed links below fences."""

from __future__ import annotations

import argparse
import http.server
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

try:
    from PIL import Image, ImageChops
except ImportError:
    Image = None  # type: ignore[assignment]
    ImageChops = None  # type: ignore[assignment]

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
PADDING_PX = 24
SKIP_DIR_NAMES = frozenset({"internal", "assets"})
SKIP_FILENAMES = frozenset({"action_logbook.md", "rca_register.md"})

MERMAID_OPEN_RE = re.compile(r"^```mermaid(?:\s.*)?$")
MERMAID_CLOSE_RE = re.compile(r"^```\s*$")
OTHER_FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*$")
IMAGE_LINE_RE = re.compile(r"^\s*!\[([^\]]*)\]\(([^)\n]+)\)\s*$")
EXTERNAL_SCHEME_RE = re.compile(r"^(?:https?|mailto|ftp|tel|data):", re.IGNORECASE)


@dataclass(frozen=True)
class MermaidBlock:
    """Represents one extracted column-0 Mermaid fenced block."""

    md_file: Path
    index: int
    start_line: int
    end_line: int
    code: str
    caption: str


def verify_png_magic(png_path: Path) -> bool:
    """Return True when png_path exists and starts with PNG magic bytes."""
    if not png_path.is_file():
        return False
    try:
        with png_path.open("rb") as handle:
            return handle.read(len(PNG_MAGIC)) == PNG_MAGIC
    except OSError:
        return False


def iter_markdown_files(docs_dir: Path) -> list[Path]:
    """Return sorted Markdown files under docs_dir, skipping internal/ and assets/."""
    md_files: list[Path] = []
    for path in sorted(docs_dir.rglob("*.md")):
        rel_parts = [part.lower() for part in path.relative_to(docs_dir).parts]
        if any(part in SKIP_DIR_NAMES for part in rel_parts[:-1]):
            continue
        if path.name.lower() in SKIP_FILENAMES:
            continue
        md_files.append(path)
    return md_files


def _slugify_segment(text: str) -> str:
    """Normalize a path segment into a lowercase ASCII hyphenated slug."""
    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    return slug


def build_diagram_slug(md_file: Path, docs_dir: Path, diagram_index: int) -> str:
    """Build deterministic PNG filename <rel-stem>-d<N>.png relative to docs_dir."""
    rel = md_file.relative_to(docs_dir).with_suffix("")
    parts = [_slugify_segment(part) for part in rel.parts]
    stem_slug = "-".join(part for part in parts if part) or "document"
    return f"{stem_slug}-d{diagram_index}.png"


def extract_mermaid_blocks(md_file: Path, text: str) -> list[MermaidBlock]:
    """Extract all top-level column-0 ```mermaid blocks from Markdown text."""
    blocks: list[MermaidBlock] = []
    lines = text.splitlines()
    outer_char: str | None = None
    outer_len = 0
    in_mermaid = False
    mermaid_start = 0
    mermaid_lines: list[str] = []
    last_heading = ""
    diagram_index = 0

    for lineno, raw_line in enumerate(lines, start=1):
        if in_mermaid:
            if MERMAID_CLOSE_RE.match(raw_line):
                diagram_index += 1
                caption = (
                    f"{last_heading} diagram {diagram_index}"
                    if last_heading
                    else f"Diagram {diagram_index}"
                )
                blocks.append(
                    MermaidBlock(
                        md_file=md_file,
                        index=diagram_index,
                        start_line=mermaid_start,
                        end_line=lineno,
                        code="\n".join(mermaid_lines).strip() + "\n",
                        caption=caption,
                    )
                )
                in_mermaid = False
                mermaid_lines = []
            else:
                mermaid_lines.append(raw_line)
            continue

        if outer_char is not None:
            if re.match(rf"^\s*{re.escape(outer_char)}{{{outer_len},}}\s*$", raw_line):
                outer_char = None
                outer_len = 0
            continue

        if MERMAID_OPEN_RE.match(raw_line):
            in_mermaid = True
            mermaid_start = lineno
            mermaid_lines = []
            continue

        fence_match = OTHER_FENCE_OPEN_RE.match(raw_line)
        if fence_match:
            marker = fence_match.group(1)
            outer_char = marker[0]
            outer_len = len(marker)
            continue

        heading_match = HEADING_RE.match(raw_line)
        if heading_match:
            last_heading = re.sub(r"[`*_]", "", heading_match.group(1)).strip()

    return blocks


def find_browser_executable() -> Path | None:
    """Locate local Chrome, Edge, or Chromium binary without external downloads."""
    fixed_candidates = [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    ]
    for candidate in fixed_candidates:
        if candidate.is_file():
            return candidate

    for cmd_name in ("chrome", "google-chrome", "chromium", "chromium-browser", "msedge"):
        found = shutil.which(cmd_name)
        if found:
            return Path(found)
    return None


def find_mermaid_js(docs_dir: Path, explicit_path: Path | None = None) -> Path | None:
    """Locate local mermaid.min.js without using external CDNs."""
    if explicit_path is not None:
        resolved = explicit_path.resolve()
        return resolved if resolved.is_file() else None

    env_path = os.environ.get("MERMAID_JS")
    candidates: list[Path] = []
    if env_path:
        candidates.append(Path(env_path))

    skill_root = Path(__file__).resolve().parent.parent
    candidates.extend(
        [
            docs_dir / "assets" / "js" / "mermaid.min.js",
            docs_dir.parent / "public" / "assets" / "js" / "mermaid.min.js",
            docs_dir.parent / "assets" / "js" / "mermaid.min.js",
            skill_root / "assets" / "js" / "mermaid.min.js",
        ]
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return None


def _build_render_html(diagram_code: str) -> str:
    """Build self-contained offline HTML that renders one Mermaid diagram."""
    escaped_code = json.dumps(diagram_code)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Mermaid Render</title>
</head>
<body style="margin:0;padding:0;background:#ffffff;">
  <div id="diagram-container" style="display:inline-block;padding:16px;background:#ffffff;"></div>
  <script src="/mermaid.min.js"></script>
  <script>
  (async () => {{
    const setError = (msg) => {{
      document.body.setAttribute('data-mermaid-status', 'error');
      document.body.setAttribute('data-mermaid-error', String(msg || 'unknown error'));
    }};
    try {{
      if (typeof mermaid === 'undefined') {{
        setError('mermaid global is undefined');
        return;
      }}
      mermaid.initialize({{ startOnLoad: false, theme: 'default', securityLevel: 'loose' }});
      const source = {escaped_code};
      let svgText = '';
      const result = mermaid.render('mmd-svg', source);
      if (result && typeof result.then === 'function') {{
        const resolved = await result;
        svgText = typeof resolved === 'string' ? resolved : (resolved && resolved.svg) || '';
      }} else if (typeof result === 'string') {{
        svgText = result;
      }} else if (result && typeof result.svg === 'string') {{
        svgText = result.svg;
      }}
      const container = document.getElementById('diagram-container');
      container.innerHTML = svgText;
      const svgEl = container.querySelector('svg');
      if (!svgEl) {{
        setError('No SVG element produced');
        return;
      }}
      if (svgEl.querySelector('.error-icon') || /syntax error in text/i.test(container.textContent || '')) {{
        setError('Mermaid syntax parse error');
        return;
      }}
      const rect = svgEl.getBoundingClientRect();
      document.body.setAttribute('data-mermaid-width', String(Math.ceil(rect.width || 0)));
      document.body.setAttribute('data-mermaid-height', String(Math.ceil(rect.height || 0)));
      document.body.setAttribute('data-mermaid-status', 'ok');
    }} catch (err) {{
      setError(err && err.message ? err.message : String(err));
    }}
  }})();
  </script>
</body>
</html>
"""


def _crop_and_pad_png(raw_png: Path, output_png: Path, padding: int = PADDING_PX) -> None:
    """Auto-crop white margins and add uniform white padding around the rendered diagram."""
    if Image is None or ImageChops is None:
        raise RuntimeError("Pillow (PIL) is required to crop and pad rendered PNGs.")

    with Image.open(raw_png) as opened:
        rgb = opened.convert("RGB")
        bg = Image.new("RGB", rgb.size, (255, 255, 255))
        diff = ImageChops.difference(rgb, bg)
        bbox = diff.getbbox()
        if bbox is None:
            raise RuntimeError("Rendered screenshot is completely blank.")
        cropped = rgb.crop(bbox)
        canvas = Image.new(
            "RGB",
            (cropped.width + padding * 2, cropped.height + padding * 2),
            (255, 255, 255),
        )
        canvas.paste(cropped, (padding, padding))
        output_png.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(output_png, format="PNG")


class _QuietHTTPHandler(http.server.SimpleHTTPRequestHandler):
    """Serve temporary local render files silently on loopback."""

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def _start_local_server(serve_dir: Path) -> tuple[http.server.ThreadingHTTPServer, int]:
    """Start an ephemeral loopback HTTP server to avoid file:// CORS restrictions."""
    handler = lambda *a, **kw: _QuietHTTPHandler(*a, directory=str(serve_dir), **kw)  # noqa: E731
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def render_blocks_offline(
    blocks_with_targets: list[tuple[MermaidBlock, Path]],
    mermaid_js_path: Path,
    browser_path: Path,
) -> None:
    """Render each Mermaid block offline via local loopback HTTP server and headless browser."""
    if not blocks_with_targets:
        return
    if Image is None or ImageChops is None:
        raise RuntimeError("Pillow (PIL) is required for PNG auto-cropping.")

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        shutil.copyfile(mermaid_js_path, tmp_path / "mermaid.min.js")
        server, port = _start_local_server(tmp_path)
        try:
            for idx, (block, output_png) in enumerate(blocks_with_targets, start=1):
                html_name = f"diagram_{idx}.html"
                (tmp_path / html_name).write_text(
                    _build_render_html(block.code),
                    encoding="utf-8",
                )
                url = f"http://127.0.0.1:{port}/{html_name}"
                dom_proc = subprocess.run(
                    [
                        str(browser_path),
                        "--headless=new",
                        "--disable-gpu",
                        "--no-sandbox",
                        "--virtual-time-budget=4000",
                        "--dump-dom",
                        url,
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=30,
                )
                if dom_proc.returncode != 0:
                    raise RuntimeError(
                        f"Headless browser DOM check failed for {block.md_file}:{block.start_line}: {dom_proc.stderr}"
                    )
                dom = dom_proc.stdout
                if 'data-mermaid-status="ok"' not in dom or "<svg" not in dom:
                    err_match = re.search(r'data-mermaid-error="([^"]*)"', dom)
                    err_detail = err_match.group(1) if err_match else "unknown Mermaid render failure"
                    raise RuntimeError(
                        f"Mermaid render error at {block.md_file}:{block.start_line}: {err_detail}"
                    )

                w_match = re.search(r'data-mermaid-width="(\d+)"', dom)
                h_match = re.search(r'data-mermaid-height="(\d+)"', dom)
                svg_w = int(w_match.group(1)) if w_match else 1200
                svg_h = int(h_match.group(1)) if h_match else 900
                win_w = max(1600, min(4096, math.ceil(svg_w) + 96))
                win_h = max(1200, min(4096, math.ceil(svg_h) + 96))

                raw_png = tmp_path / f"raw_{idx}.png"
                shot_proc = subprocess.run(
                    [
                        str(browser_path),
                        "--headless=new",
                        "--disable-gpu",
                        "--no-sandbox",
                        "--hide-scrollbars",
                        "--virtual-time-budget=4000",
                        f"--window-size={win_w},{win_h}",
                        f"--screenshot={raw_png}",
                        url,
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=30,
                )
                if shot_proc.returncode != 0 or not raw_png.is_file():
                    raise RuntimeError(
                        f"Headless browser screenshot failed for {block.md_file}:{block.start_line}: {shot_proc.stderr}"
                    )
                _crop_and_pad_png(raw_png, output_png, padding=PADDING_PX)
                if not verify_png_magic(output_png):
                    raise RuntimeError(f"Generated file failed PNG magic check: {output_png}")
        finally:
            server.shutdown()
            server.server_close()


def _normalize_image_target(raw_target: str) -> str:
    """Extract normalized relative path from a Markdown image destination."""
    target = raw_target.strip()
    if not target:
        return ""
    if target.startswith("<") and ">" in target:
        target = target[1 : target.find(">")].strip()
    else:
        target = target.split()[0]
    if EXTERNAL_SCHEME_RE.match(target) or target.startswith("//"):
        return ""
    target = target.split("#", 1)[0].split("?", 1)[0]
    return unquote(target.strip())


def _find_following_image_line(lines: list[str], end_line: int) -> int | None:
    """Return 0-based index of the first non-blank line after end_line if it is a PNG image."""
    probe = end_line
    while probe < len(lines) and not lines[probe].strip():
        probe += 1
    if probe < len(lines) and IMAGE_LINE_RE.match(lines[probe]):
        return probe
    return None


def embed_png_links(
    md_file: Path,
    blocks_with_targets: list[tuple[MermaidBlock, Path]],
) -> bool:
    """Insert or update ![Caption](rel-path.png) directly below each Mermaid closing fence."""
    if not blocks_with_targets:
        return False

    original = md_file.read_text(encoding="utf-8")
    had_trailing_nl = original.endswith("\n")
    lines = original.splitlines()

    for block, png_path in sorted(
        blocks_with_targets,
        key=lambda item: item[0].start_line,
        reverse=True,
    ):
        rel_path = Path(os.path.relpath(png_path, start=md_file.parent)).as_posix()
        probe = _find_following_image_line(lines, block.end_line)
        if probe is not None:
            match = IMAGE_LINE_RE.match(lines[probe])
            assert match is not None
            alt_text = match.group(1).strip() or block.caption
            norm_target = _normalize_image_target(match.group(2))
            if (
                norm_target == rel_path
                or Path(norm_target).name == png_path.name
                or "diagrams/" in norm_target
            ):
                lines[probe] = f"![{alt_text}]({rel_path})"
                continue

        image_line = f"![{block.caption}]({rel_path})"
        insert_pos = block.end_line
        lines.insert(insert_pos, "")
        lines.insert(insert_pos + 1, image_line)
        if insert_pos + 2 < len(lines) and lines[insert_pos + 2].strip():
            lines.insert(insert_pos + 2, "")

    updated = "\n".join(lines) + ("\n" if had_trailing_nl or lines else "")
    if updated == original:
        return False
    md_file.write_text(updated, encoding="utf-8")
    return True


def check_embedded_mermaid_pngs(
    docs_dir: Path,
    md_files: list[Path] | None = None,
) -> list[tuple[Path, int, str]]:
    """Verify every column-0 Mermaid block has a valid embedded relative PNG on disk."""
    files = iter_markdown_files(docs_dir) if md_files is None else md_files
    issues: list[tuple[Path, int, str]] = []

    for md_file in files:
        text = md_file.read_text(encoding="utf-8")
        blocks = extract_mermaid_blocks(md_file, text)
        if not blocks:
            continue
        lines = text.splitlines()
        for block in blocks:
            img_idx = _find_following_image_line(lines, block.end_line)
            if img_idx is None:
                issues.append(
                    (
                        md_file,
                        block.end_line,
                        f"Mermaid block #{block.index} lacks an embedded relative .png link below its closing fence.",
                    )
                )
                continue

            match = IMAGE_LINE_RE.match(lines[img_idx])
            assert match is not None
            norm_target = _normalize_image_target(match.group(2))
            if not norm_target or norm_target.startswith("/") or Path(norm_target).suffix.lower() != ".png":
                issues.append(
                    (
                        md_file,
                        img_idx + 1,
                        f"Mermaid block #{block.index} image link '{match.group(2).strip()}' must be a relative .png path.",
                    )
                )
                continue

            resolved = (md_file.parent / norm_target).resolve()
            if not resolved.is_file():
                issues.append(
                    (
                        md_file,
                        img_idx + 1,
                        f"Embedded Mermaid PNG not found on disk: {resolved}",
                    )
                )
                continue

            if not verify_png_magic(resolved):
                issues.append(
                    (
                        md_file,
                        img_idx + 1,
                        f"Embedded Mermaid PNG failed PNG magic-byte verification: {resolved}",
                    )
                )

    return issues


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Render column-0 Mermaid blocks offline to PNG and optionally embed or check links."
    )
    parser.add_argument("docs_dir", type=Path, help="Path to the docs/ directory.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Target directory for rendered PNGs (default: <docs_dir>/assets/diagrams).",
    )
    parser.add_argument(
        "--mermaid-js",
        type=Path,
        default=None,
        help="Path to local mermaid.min.js for offline rendering.",
    )
    parser.add_argument(
        "--embed",
        action="store_true",
        help="Insert or update ![Caption](rel-path.png) directly below each closing Mermaid fence.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify every Mermaid block has a valid embedded PNG on disk without rendering.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    if (
        getattr(sys.stdout, "encoding", None)
        and sys.stdout.encoding.lower() not in ("utf-8", "utf8")
        and hasattr(sys.stdout, "reconfigure")
    ):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    args = parse_args(argv)
    docs_dir = args.docs_dir.resolve()
    if not docs_dir.is_dir():
        print(f"[ERROR] Documentation directory does not exist: {docs_dir}", file=sys.stderr)
        return 1

    md_files = iter_markdown_files(docs_dir)

    if args.check:
        issues = check_embedded_mermaid_pngs(docs_dir, md_files)
        for md_file, lineno, msg in issues:
            print(f"[ERROR] {md_file}:{lineno}: {msg}")
        print(f"Mermaid PNG check: {len(issues)} issue(s) across {len(md_files)} markdown file(s).")
        return 1 if issues else 0

    output_dir = (args.output_dir if args.output_dir is not None else docs_dir / "assets" / "diagrams").resolve()

    all_blocks_by_file: dict[Path, list[tuple[MermaidBlock, Path]]] = {}
    flat_blocks: list[tuple[MermaidBlock, Path]] = []
    for md_file in md_files:
        text = md_file.read_text(encoding="utf-8")
        blocks = extract_mermaid_blocks(md_file, text)
        if not blocks:
            continue
        pairs = [
            (block, output_dir / build_diagram_slug(md_file, docs_dir, block.index))
            for block in blocks
        ]
        all_blocks_by_file[md_file] = pairs
        flat_blocks.extend(pairs)

    if not flat_blocks:
        print("No column-0 Mermaid blocks found.")
        return 0

    mermaid_js_path = find_mermaid_js(docs_dir, args.mermaid_js)
    if mermaid_js_path is None:
        print(
            "[ERROR] Local mermaid.min.js not found. Pass --mermaid-js <path> for offline rendering.",
            file=sys.stderr,
        )
        return 1

    browser_path = find_browser_executable()
    if browser_path is None:
        print(
            "[ERROR] No local headless Chromium/Chrome/Edge executable found.",
            file=sys.stderr,
        )
        return 1

    try:
        render_blocks_offline(flat_blocks, mermaid_js_path=mermaid_js_path, browser_path=browser_path)
    except Exception as exc:  # noqa: BLE001
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    embedded_count = 0
    if args.embed:
        for md_file, pairs in all_blocks_by_file.items():
            if embed_png_links(md_file, pairs):
                embedded_count += 1

    print(
        f"Rendered {len(flat_blocks)} Mermaid diagram(s) to {output_dir}"
        + (f" (updated {embedded_count} markdown file(s))." if args.embed else ".")
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
