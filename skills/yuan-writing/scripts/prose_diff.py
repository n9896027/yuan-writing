#!/usr/bin/env python3
"""
prose_diff.py — Post-rewrite fidelity gate and side-by-side / inline diff generator for yuan-writing.
Verifies zero accidental loss or fabrication of numbers, inline code, code blocks, citations, and evidence tags.
Zero external dependencies (Python 3 standard library only).

Exit codes:
  0 - Completed (and no drift when --strict is set)
  1 - Fidelity drift detected under --strict, or IO error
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

FENCE_BLOCK_RE = re.compile(r"(?ms)^[ \t]*(?:`{3,}|~{3,}).*?^[ \t]*(?:`{3,}|~{3,})[ \t]*$")
INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
CITATION_RE = re.compile(r"\[(?:\d+(?:\s*[-,，]\s*\d+)*)\]|\barXiv:\d{4}\.\d{4,5}\b")
EVIDENCE_TAG_RE = re.compile(r"【(?:个人经验|观察|可验证证据|工作假说|项目事实)】|\b(?:local-runtime|production|staging)\b")
NUMBER_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:v?\d+(?:\.\d+)+(?:-[A-Za-z0-9._-]+)?|\d{1,3}(?:,\d{3})+(?:\.\d+)?%?|\d+(?:\.\d+)?(?:\s*(?:%|℃|ms|s|min|h|GB|MB|KB|px|倍|个百分点))?)(?![A-Za-z0-9_])"
)


def strip_fences(text: str) -> tuple[str, list[str]]:
    blocks = [m.group(0).strip() for m in FENCE_BLOCK_RE.finditer(text)]
    stripped = FENCE_BLOCK_RE.sub("", text)
    return stripped, blocks


def extract_Protected_tokens(text: str) -> dict[str, list[str]]:
    no_fence, blocks = strip_fences(text)
    inline_codes = sorted(set(INLINE_CODE_RE.findall(no_fence)))
    prose_with_code_text = no_fence.replace("`", " ")
    prose = INLINE_CODE_RE.sub(" ", no_fence)
    # Remove markdown heading numbers like "1." at start of line from strict number check
    prose_no_list = re.sub(r"(?m)^[ \t]*\d+[.)、]\s+", "", prose_with_code_text)
    numbers = sorted(set(m.group(0).strip() for m in NUMBER_TOKEN_RE.finditer(prose_no_list)))
    citations = sorted(set(CITATION_RE.findall(prose_with_code_text)))
    evidence_tags = sorted(set(EVIDENCE_TAG_RE.findall(no_fence)))
    return {
        "code_blocks": blocks,
        "inline_codes": inline_codes,
        "numbers": numbers,
        "citations": citations,
        "evidence_tags": evidence_tags,
    }


def audit_fidelity(before: str, after: str) -> dict[str, Any]:
    b = extract_Protected_tokens(before)
    a = extract_Protected_tokens(after)

    missing_numbers = [x for x in b["numbers"] if x not in a["numbers"]]
    added_numbers = [x for x in a["numbers"] if x not in b["numbers"]]
    missing_inline = [x for x in b["inline_codes"] if x not in a["inline_codes"]]
    missing_citations = [x for x in b["citations"] if x not in a["citations"]]
    missing_evidence = [x for x in b["evidence_tags"] if x not in a["evidence_tags"]]
    code_blocks_intact = b["code_blocks"] == a["code_blocks"]

    len_before = max(len(before.strip()), 1)
    len_after = len(after.strip())
    length_ratio = round(len_after / len_before, 3)

    drifts: list[str] = []
    if not code_blocks_intact:
        drifts.append(f"代码块发生变动（原 {len(b['code_blocks'])} 块 vs 新 {len(a['code_blocks'])} 块，或内容不等）")
    if missing_inline:
        drifts.append(f"丢失行内代码标识符: {', '.join(missing_inline[:10])}")
    if missing_numbers:
        drifts.append(f"丢失数字/量纲: {', '.join(missing_numbers[:12])}")
    if added_numbers:
        drifts.append(f"新增原文未见数字（核查是否脑补）: {', '.join(added_numbers[:12])}")
    if missing_citations:
        drifts.append(f"丢失文献/引用标号: {', '.join(missing_citations)}")
    if missing_evidence:
        drifts.append(f"丢失证据分层标签: {', '.join(missing_evidence)}")
    if len_before >= 600 and length_ratio < 0.55:
        drifts.append(f"篇幅大幅缩水（保留率 {length_ratio:.0%} < 55%，核查是否误做摘要）")

    return {
        "passed": len(drifts) == 0,
        "length_before": len_before,
        "length_after": len_after,
        "length_ratio": length_ratio,
        "drifts": drifts,
        "details": {
            "code_blocks_intact": code_blocks_intact,
            "missing_inline_codes": missing_inline,
            "missing_numbers": missing_numbers,
            "added_numbers": added_numbers,
            "missing_citations": missing_citations,
            "missing_evidence_tags": missing_evidence,
        },
    }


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


def render_markdown_report(audit: dict[str, Any], before: str, after: str) -> str:
    status = "✅ PASS（硬核事实、代码与引用零漂移）" if audit["passed"] else "⚠️ FIDELITY_DRIFT（检测到潜在保真漂移，请复核）"
    lines = [
        "# Yuan-Writing 保真复核与前后对照",
        "",
        f"- **保真状态**：{status}",
        f"- **字数变化**：{audit['length_before']} → {audit['length_after']}（保留率 {audit['length_ratio']:.1%}）",
    ]
    if audit["drifts"]:
        lines.append("- **漂移告警**：")
        for d in audit["drifts"]:
            lines.append(f"  - {d}")
    lines.extend(["", "## 逐处修订视图", "", inline_token_diff(before, after), ""])
    return "\n".join(lines)


def render_html_report(audit: dict[str, Any], before: str, after: str) -> str:
    badge_color = "#15803d" if audit["passed"] else "#b45309"
    badge_text = "PASS · 保真通过" if audit["passed"] else "WARN · 需人工核对漂移项"
    drift_html = "".join(f"<li>{html.escape(d)}</li>" for d in audit["drifts"])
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
  <div class="col"><h3>改后定稿（可直接复制）</h3>{html.escape(after)}</div>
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
    parser.add_argument("--strict", action="store_true", help="Exit 1 if any fidelity drift is detected")
    parser.add_argument("--out", help="Write Markdown diff report to file")
    parser.add_argument("--html", help="Write self-contained HTML comparison to file")
    args = parser.parse_args()

    try:
        before_txt = Path(args.before).read_text(encoding="utf-8")
        after_txt = Path(args.after).read_text(encoding="utf-8")
    except Exception as exc:
        print(f"Error reading files: {exc}", file=sys.stderr)
        return 1

    audit = audit_fidelity(before_txt, after_txt)

    if args.out:
        Path(args.out).write_text(render_markdown_report(audit, before_txt, after_txt), encoding="utf-8")
    if args.html:
        Path(args.html).write_text(render_html_report(audit, before_txt, after_txt), encoding="utf-8")

    if args.json:
        print(json.dumps(audit, ensure_ascii=False, indent=2))
    else:
        status = "✅ PASS" if audit["passed"] else "⚠️ FIDELITY_DRIFT"
        print(f"[Yuan-Writing Fidelity Gate] {status} | 字数 {audit['length_before']} -> {audit['length_after']} ({audit['length_ratio']:.1%})")
        for d in audit["drifts"]:
            print(f"  - {d}")

    return 1 if (args.strict and not audit["passed"]) else 0


if __name__ == "__main__":
    sys.exit(main())
