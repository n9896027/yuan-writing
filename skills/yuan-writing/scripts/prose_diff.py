#!/usr/bin/env python3
"""
prose_diff.py — Post-rewrite fidelity gate and side-by-side / inline diff generator for yuan-writing.
Verifies zero accidental loss or fabrication of numbers, inline code, code blocks, citations, and evidence tags.
Zero external dependencies (Python 3 standard library only).

Exit codes:
  0 - Verified, including any explicitly approved corrections
  1 - Unapproved drift
  2 - Invalid input, blocked input or IO error
"""

from __future__ import annotations
import argparse
import difflib
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

from fidelity import audit_fidelity, format_row


def inline_token_diff(before: str, after: str) -> str:
    tokens_re = re.compile(r"(\s+|[\u4e00-\u9fff]|[A-Za-z0-9_.-]+|[^\s\u4e00-\u9fffA-Za-z0-9_.-])")
    bt = tokens_re.findall(before)
    at = tokens_re.findall(after)
    sm = difflib.SequenceMatcher(a=bt, b=at, autojunk=False)
    out: list[str] = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            out.append("".join(bt[i1:i2]))
        elif op == "delete":
            seg = "".join(bt[i1:i2])
            if seg.strip():
                out.append(f"<del>{seg}</del>")
            else:
                out.append(seg)
        elif op == "insert":
            seg = "".join(at[j1:j2])
            if seg.strip():
                out.append(f"<ins>{seg}</ins>")
            else:
                out.append(seg)
        elif op == "replace":
            bseg = "".join(bt[i1:i2])
            aseg = "".join(at[j1:j2])
            out.append(f"<del>{bseg}</del><ins>{aseg}</ins>")
    return "".join(out)


def audit_lines(audit: dict[str, Any]) -> list[str]:
    approvals = [format_row(r) for r in audit["differences"] if "reason" in r]
    if not audit["drifts"] and not approvals:
        return []
    return ["类别 | 原文（行:列） | 改稿（行:列） | 结果", *audit["drifts"], *approvals]


def render_markdown_report(audit: dict[str, Any], before: str, after: str) -> str:
    status = "✅ PASS（未发现未授权的锚点变化）" if audit["passed"] else "⚠️ FIDELITY_DRIFT（检测到潜在保真漂移，请复核）"
    lines = [
        "# Yuan-Writing 保真复核与前后对照",
        "",
        f"- **保真状态**：{status}",
        f"- **字数变化**：{audit['length_before']} → {audit['length_after']}（保留率 {audit['length_ratio']:.1%}）",
    ]
    for entry in audit_lines(audit):
        lines.append(f"  - {html.escape(entry)}")
    lines.extend(["", "## 逐处修订视图", "", inline_token_diff(before, after), ""])
    return "\n".join(lines)


def render_html_report(audit: dict[str, Any], before: str, after: str) -> str:
    badge_color = "#15803d" if audit["passed"] else "#b45309"
    badge_text = "PASS · 保真通过" if audit["passed"] else "FAIL · 需核对漂移项"
    drift_html = "".join(f"<li>{html.escape(d)}</li>" for d in audit_lines(audit))
    drift_box = f"<ul class='drifts'>{drift_html}</ul>" if drift_html else ""
    diff_markup = inline_token_diff(html.escape(before), html.escape(after))
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>Yuan-Writing 前后对照审阅</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif; margin: 24px auto; max-width: 1120px; padding: 0 20px; color: #1c1917; line-height: 1.7; background: #fafaf9; }}
  header {{ display: flex; justify-content: space-between; align-items: baseline; border-bottom: 1px solid #e7e5e4; padding-bottom: 12px; margin-bottom: 16px; }}
  .badge {{ background: {badge_color}; color: #fff; padding: 3px 10px; border-radius: 6px; font-size: 13px; font-weight: 600; }}
  .drifts {{ background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; padding: 12px 28px; color: #92400e; }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 16px; }}
  .col {{ background: #fff; border: 1px solid #e7e5e4; border-radius: 8px; padding: 16px; white-space: pre-wrap; font-size: 14px; }}
  .col h3 {{ margin-top: 0; font-size: 14px; color: #57534e; }}
  del {{ background: #fee2e2; color: #991b1b; text-decoration: line-through; padding: 0 2px; border-radius: 3px; }}
  ins {{ background: #dcfce7; color: #166534; text-decoration: none; padding: 0 2px; border-radius: 3px; }}
  @media (max-width: 760px) {{ .grid {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<header>
  <div><strong>Yuan-Writing 保真与修订对照</strong> · 字数 {audit['length_before']} → {audit['length_after']} ({audit['length_ratio']:.1%})</div>
  <span class="badge">{badge_text}</span>
</header>
{drift_box}
<div class="grid">
  <div class="col"><h3>改稿</h3>{html.escape(after)}</div>
  <div class="col"><h3>增删痕迹对照</h3>{diff_markup}</div>
</div>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Yuan-Writing fidelity gate & diff generator")
    parser.add_argument("before", help="Original file path")
    parser.add_argument("after", help="Rewritten file path")
    parser.add_argument("--json", action="store_true", help="Print audit result as JSON")
    parser.add_argument("--strict", action="store_true", help="Compatibility flag. Verification is always strict.")
    parser.add_argument("--allowlist", help="JSON file of approved literal corrections")
    parser.add_argument("--out", help="Write Markdown diff report to file")
    parser.add_argument("--html", help="Write self-contained HTML comparison to file")
    args = parser.parse_args()

    try:
        inputs = [Path(args.before), Path(args.after)]
        if args.allowlist:
            inputs.append(Path(args.allowlist))
        outputs = [Path(p) for p in (args.out, args.html) if p]
        for idx, target in enumerate(outputs):
            for other in inputs + outputs[:idx]:
                if (target.resolve() == other.resolve()
                        or (target.exists() and other.exists() and target.samefile(other))):
                    raise ValueError("report paths must be distinct from inputs and each other")

        contents = [path.read_text(encoding="utf-8") for path in inputs]
        audit = audit_fidelity(*contents)
        if args.out:
            Path(args.out).write_text(render_markdown_report(audit, *contents[:2]), encoding="utf-8")
        if args.html:
            Path(args.html).write_text(render_html_report(audit, *contents[:2]), encoding="utf-8")
    except (OSError, ValueError, RecursionError, RuntimeError) as exc:
        # Avoid exposing manuscript data or paths on parse and read failures.
        error = str(exc) if type(exc) is ValueError else type(exc).__name__
        if args.json:
            print(json.dumps({"passed": False, "error": error}))
        else:
            print(f"Verification stopped: {error}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(audit, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if audit["passed"] else "FIDELITY_DRIFT"
        print(f"[Yuan-Writing] {status} | 字数 {audit['length_before']} → {audit['length_after']}"
              f" | 已批准勘误 {audit['approved']} 项")
        for entry in audit_lines(audit):
            print(entry)
    return 0 if audit["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
