#!/usr/bin/env python3
"""
check_repository.py — Repository-wide integrity, version sync, CI hardening, XSS escape,
and local-path privacy verifier for yuan-writing.
Zero external dependencies (Python 3 standard library only).
"""

from __future__ import annotations
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_ROOT = ROOT / "skills" / "yuan-writing"

EXPECTED_TOP_FILES = [
    "README.md",
    "README.en.md",
    "LICENSE",
    "SECURITY.md",
    "CHANGELOG.md",
    ".gitignore",
    ".claude-plugin/plugin.json",
    ".claude-plugin/marketplace.json",
    ".codex-plugin/plugin.json",
    ".github/dependabot.yml",
    ".github/workflows/verify.yml",
    "skills/yuan-writing/SKILL.md",
    "tests/test_yuan_writing.py",
    "tests/test_scan.py",
    "tests/test_fidelity.py",
]

MD_LINK_RE = re.compile(r"\]\((?!https?://|mailto:|#)([^)#\s]+)(?:#[^)\s]*)?\)")
USES_RE = re.compile(r"^\s*-?\s*uses:\s*([^\s#]+)", re.MULTILINE)
PINNED_SHA_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}$")
PRIVATE_PATH_RE = re.compile(r"/(?:Users|home)/[\w.-]+|[A-Za-z]:[\\/]Users[\\/][\w.-]+|~/\.mirasim")
LEGACY_SCORE_RE = re.compile(
    r"(?:五星|五分|百分|100分|5分|5星)制|[\u2605\u2606\u2b50]{2,}|"
    r"\b\d+(?:\.\d+)?\s*/\s*(?:5|100)(?![\d./%-])|"
    r"(?i:\b(?:five|5)[- ]star (?:scale|score|rating)\b)"
)


def check_files_and_links() -> list[str]:
    errs: list[str] = []
    for rel in EXPECTED_TOP_FILES:
        if not (ROOT / rel).exists():
            errs.append(f"Missing file: {rel}")

    for md in ROOT.rglob("*.md"):
        txt = md.read_text(encoding="utf-8")
        # Strip fenced code blocks before checking links
        txt_no_code = re.sub(r"(?ms)^[ \t]*`{3,}.*?^[ \t]*`{3,}", "", txt)
        for m in MD_LINK_RE.finditer(txt_no_code):
            target = (md.parent / m.group(1)).resolve()
            if not target.exists():
                errs.append(f"Broken relative link in {md.relative_to(ROOT)}: {m.group(1)}")
    return errs


def check_version_consistency() -> list[str]:
    errs: list[str] = []
    skill_txt = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
    m = re.search(r'^\s*version:\s*"([^"]+)"', skill_txt, re.MULTILINE)
    if not m:
        return ["Cannot parse version from skills/yuan-writing/SKILL.md"]
    ver = m.group(1)

    c_plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    c_market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
    x_plugin = json.loads((ROOT / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")

    if c_plugin.get("version") != ver:
        errs.append(f".claude-plugin/plugin.json version {c_plugin.get('version')} != {ver}")
    if c_market.get("plugins", [{}])[0].get("version") != ver:
        errs.append(f".claude-plugin/marketplace.json plugin version != {ver}")
    if x_plugin.get("version") != ver:
        errs.append(f".codex-plugin/plugin.json version {x_plugin.get('version')} != {ver}")
    if f"## [{ver}]" not in changelog:
        errs.append(f"CHANGELOG.md missing section for [{ver}]")
    return errs


def check_workflow_hardening_and_privacy() -> list[str]:
    errs: list[str] = []
    wf = (ROOT / ".github/workflows/verify.yml").read_text(encoding="utf-8")
    if "permissions:\n  contents: read" not in wf:
        errs.append("verify.yml must declare minimal top-level 'permissions: contents: read'")
    if "persist-credentials: false" not in wf:
        errs.append("verify.yml checkout must set 'persist-credentials: false'")
    for m in USES_RE.finditer(wf):
        ref = m.group(1)
        if not PINNED_SHA_RE.match(ref):
            errs.append(f"Unpinned GitHub Action reference in verify.yml: {ref}")

    # Read only regular repository text, excluding local settings and generated caches.
    for path in ROOT.rglob("*"):
        if {".git", ".pytest_cache", "__pycache__"}.intersection(path.parts):
            continue
        if path.is_symlink() or path.name.startswith(".env") or not path.is_file():
            continue
        if path.resolve() == Path(__file__).resolve():
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        pm = PRIVATE_PATH_RE.search(content)
        if pm:
            errs.append(f"Private machine path leaked in {path.relative_to(ROOT)}")
        if LEGACY_SCORE_RE.search(content):
            errs.append(f"Obsolete score format in {path.relative_to(ROOT)}")
    return errs


def check_html_xss_escaping() -> list[str]:
    diff_py = SKILL_ROOT / "scripts" / "prose_diff.py"
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        b = tmp / "b.md"
        a = tmp / "a.md"
        out = tmp / "out.html"
        payload = "<script>alert('xss')</script>"
        b.write_text(f"原本测试 {payload}", encoding="utf-8")
        a.write_text(f"改后测试 {payload}", encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(diff_py), str(b), str(a), "--html", str(out)],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            return [f"prose_diff.py failed during XSS check: {proc.stderr}"]
        html_txt = out.read_text(encoding="utf-8")
        if payload in html_txt:
            return ["CRITICAL: Unescaped <script> tag in HTML diff output!"]
    return []


def main() -> int:
    errors = (
        check_files_and_links()
        + check_version_consistency()
        + check_workflow_hardening_and_privacy()
        + check_html_xss_escaping()
    )
    if errors:
        print("=== Repository Check FAILED ===")
        for e in errors:
            print(f"  ❌ {e}")
        return 1
    print("=== Repository Check PASSED ===")
    print("  ✅ Top-level structure, relative Markdown links, and plugin manifests verified")
    print("  ✅ GitHub Actions least-privilege & 40-char SHA pinning verified")
    print("  ✅ Path privacy, score conventions and HTML escaping verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
