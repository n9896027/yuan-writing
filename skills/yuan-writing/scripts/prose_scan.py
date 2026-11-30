#!/usr/bin/env python3
"""
prose_scan.py — Deterministic bilingual (ZH/EN) AI-writing pattern scanner for yuan-writing.
Zero external dependencies (Python 3 standard library only).

Exit codes:
  0 - Scan completed cleanly
  2 - Blocked by credential / secret safety gate (Fail-Closed)
  1 - Usage or file read error
"""

from __future__ import annotations
import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

# 1. Credential / Secret Safety Gate (Fail-Closed, never echo matched value)
SECRET_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("PEM Private Key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("OpenAI / API Secret Key", re.compile(r"\bsk-(?:proj-|live-)?[A-Za-z0-9_-]{20,}\b")),
    ("GitHub Token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{24,}\b|\bgithub_pat_[A-Za-z0-9_]{24,}\b")),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Slack Token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b")),
    (
        "Env Secret Assignment",
        re.compile(
            r"(?im)^[ \t]*(?:export[ \t]+)?(?:[A-Z0-9_]*(?:API_KEY|SECRET|ACCESS_TOKEN|PRIVATE_KEY|PASSWORD))[ \t]*=[ \t]*['\"]?([A-Za-z0-9/+._=-]{16,})['\"]?"
        ),
    ),
]
SAFE_PLACEHOLDERS = {"redacted", "example", "your_api_key", "your_token", "changeme", "placeholder", "xxxxxxxx"}


def check_secrets(raw_text: str) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    for idx, line in enumerate(raw_text.splitlines(), start=1):
        low = line.lower()
        if "[redacted]" in low or "example" in low or "xxx" in low:
            continue
        for label, pat in SECRET_RULES:
            m = pat.search(line)
            if m:
                if m.groups():
                    val = m.group(1).lower()
                    if any(p in val for p in SAFE_PLACEHOLDERS):
                        continue
                alerts.append({"line": idx, "type": label})
    return alerts


# 2. Strip non-prose regions while preserving line numbers
FENCE_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})")
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
URL_RE = re.compile(r"https?://[^\s)>\]\"']+")
MD_LINK_TARGET_RE = re.compile(r"\]\([^)\n]+\)")


def extract_prose_lines(raw_text: str) -> list[tuple[int, str]]:
    lines = raw_text.splitlines()
    out: list[tuple[int, str]] = []
    in_fence = False
    fence_marker = ""
    in_frontmatter = False

    for idx, line in enumerate(lines, start=1):
        if idx == 1 and line.strip() == "---":
            in_frontmatter = True
            continue
        if in_frontmatter:
            if line.strip() in ("---", "..."):
                in_frontmatter = False
            continue

        fm = FENCE_RE.match(line)
        if fm:
            marker = fm.group(2)[0]
            if not in_fence:
                in_fence = True
                fence_marker = marker
            elif marker == fence_marker:
                in_fence = False
                fence_marker = ""
            continue
        if in_fence:
            continue

        stripped = line.strip()
        if not stripped:
            out.append((idx, ""))
            continue
        # Skip markdown table rows & pure HTML comments / tags
        if stripped.startswith("|") and stripped.endswith("|"):
            continue
        if stripped.startswith("<!--") and stripped.endswith("-->"):
            continue

        cleaned = INLINE_CODE_RE.sub(" CODE_SPAN ", line)
        cleaned = MD_LINK_TARGET_RE.sub("]", cleaned)
        cleaned = URL_RE.sub(" URL_REF ", cleaned)
        out.append((idx, cleaned))
    return out


# 3. Pattern Catalog (A: High-signal structural, B: Syntax/Lexicon, F: Distributional fingerprints)
PATTERNS_A: list[tuple[str, str, re.Pattern[str], str]] = [
    (
        "A1_staged_contrast",
        "翻案/伪二元对立壳（核对是否排除真实误解，纯抬咖则直述）",
        re.compile(
            r"(?:这|它)?(?:不仅仅|不只|不仅)是[^，。！？\n]{1,28}[，,]\s*(?:更|而且?且?)是|"
            r"(?:真正[^，。！？\n]{0,10}的)?不是[^，。！？\n]{1,24}[，,]\s*而是|"
            r"并非[^，。！？\n]{1,24}[，,]\s*而是|"
            r"与其说[^，。！？\n]{1,24}[，,]\s*不如说|"
            r"你以为[^，。！？\n]{1,24}[，,]\s*其实|"
            r"(?i:\b(?:it['’]s|this is)\s+not\s+(?:just|merely|only)\s+[^,.;!\n]{2,40},\s*(?:it['’]s|but)\b)"
        ),
        "A",
    ),
    (
        "A2_conclusion_colon",
        "自我宣告式结论提示冒号（删提示壳直述，引出列表除外）",
        re.compile(
            r"(?:一句话总结|说白了就是|核心(?:结论|原因|逻辑|问题)?(?:只有一[点个]|在于|是)|关键(?:在于|是)|底层逻辑(?:在于|是)|答案(?:其实)?很简单|重点来了)[：:]|"
            r"(?i:\b(?:here['’]s the thing|the bottom line is|at its core)\s*:)"
        ),
        "A",
    ),
    (
        "A3_macro_framing",
        "时代大帽开场 / 升华祝愿与客服收尾",
        re.compile(
            r"在(?:当今|如今)[^，。！？\n]{0,16}(?:飞速|高速|瞬息万变|日新月异|不断发展)[^，。！？\n]{0,12}(?:时代|背景下|今天)|"
            r"随着[^，。！？\n]{2,18}的(?:飞速发展|不断深入|席卷而来|蓬勃发展)|"
            r"(?:总而言之|综上所述)[，,]?\s*(?:让我们)?(?:拭目以待|共同期待|未来可期)|"
            r"本质上是一场[^，。！？\n]{2,16}的修行|"
            r"希望(?:这|以上内容)对(?:你|您)有(?:所)?帮助|"
            r"(?i:\b(?:in today['’]s fast-paced|let['’]s dive in|i hope this helps|let that sink in|marks a pivotal moment)\b)"
        ),
        "A",
    ),
    (
        "A5_canned_drama",
        "罐头戏剧反应镜头（非作者亲历细节则删除）",
        re.compile(r"空气(?:仿佛)?凝固了|手指悬在[^，。！？\n]{1,10}迟迟没有|嘴角泛起一丝苦笑|倒吸一口凉气"),
        "A",
    ),
]

PATTERNS_B: list[tuple[str, str, re.Pattern[str], str]] = [
    (
        "B1_stacked_de",
        "多层“的”字长定语（≥16字修饰同一名词且含≥2个“的”，建议拆分为短分句）",
        re.compile(r"(?:[\u4e00-\u9fffA-Za-z0-9]{2,}的){2,}[\u4e00-\u9fff]{2,}"),
        "B",
    ),
    (
        "B2_dummy_verb",
        "虚化万能动词（进行/加以/予以 + 名词化双音节动词）",
        re.compile(r"(?:对[^\s，。！？；：]{1,14})?(?:进行了?|加以|予以)[\u4e00-\u9fff]{2}(?![\u4e00-\u9fff])|完成了?对[^\s，。！？；：]{1,14}的[\u4e00-\u9fff]{2}"),
        "B",
    ),
    (
        "B3_topic_shell",
        "重叠前置话题壳（对于…来说/而言、在…视角下）",
        re.compile(r"(?:对于|就)[^，。！？\n]{2,16}(?:来说|而言)[，,]|站在[^，。！？\n]{2,14}的(?:视角|维度)(?:来看|下)[，,]"),
        "B",
    ),
    (
        "B4_buzzwords_zh",
        "高频空泛包装词（核对是否有具体指代；闭环反馈/控制自动豁免）",
        re.compile(
            r"赋能|抓手|组合拳|心智|质效双升|全链路|稳稳(?:接住|兜住)|掰开揉碎|质的跃迁|降本增效|深耕|拉齐颗粒度|"
            r"闭环(?!反馈|控制|系统|增益|回路|调节)"
        ),
        "B",
    ),
    (
        "B5_slop_words_en",
        "英文高频 AI 套话词（delve / tapestry / testament / underscoring 等）",
        re.compile(
            r"(?i:\b(?:delve|delves|delving|tapestry|testament|groundbreaking|pivotal|underscoring|showcasing|spearhead|spearheading|paradigm shift|seamless|seamlessly)\b)|"
            r"(?i:\b(?:serves as a|stands as a|boasts a)\b)"
        ),
        "B",
    ),
    (
        "B6_dense_dunhao",
        "单分句密集顿号并列（≥3个顿号，即≥4项同类堆砌）",
        re.compile(r"[^，。！？；\n]*、[^，。！？；\n]*、[^，。！？；\n]*、[^，。！？；\n]*"),
        "B",
    ),
]

PARA_CONNECTOR_RE = re.compile(
    r"^(?:此外|与此同时|更重要的是|不仅如此|从这个角度(?:来看|看)|这也(?:解释了|说明|意味着)|不可否认(?:的是)?|值得注意的是|需要指出的是|换句话说|更进一步(?:说|看)?|"
    r"(?i:furthermore|moreover|additionally|consequently|importantly|notably))[，,\s]"
)
SENT_SPLIT_RE = re.compile(r"(?<=[。！？!?；;])\s*")


CLAUSE_VERB_BREAK_RE = re.compile(r"写成|变成|当成|当作|转移成|视为|看作|改回|改为|换成|是|有|在于|导致|引起")


def is_false_positive_contrast(snippet: str, line: str) -> bool:
    # Exempt concise epistemic / taxonomic exclusions and factual stage contrasts
    if "阶段，而不是" in line or "阶段,而不是" in line:
        return True
    if re.search(r"不是(?:诊断量表|心理或医疗建议|AI 检测程序)[，,]\s*而是", line):
        return True
    return False


def is_false_positive_stacked_de(matched: str) -> bool:
    # Split by '的' — if middle segment contains a main predicate verb, the two '的' modify different nouns (subject/object)
    parts = matched.split("的")
    for mid in parts[1:-1]:
        if CLAUSE_VERB_BREAK_RE.search(mid):
            return True
    return False


def scan_text(raw_text: str) -> dict[str, Any]:
    secrets = check_secrets(raw_text)
    if secrets:
        return {"status": "blocked_secret", "secrets": secrets}

    prose_lines = extract_prose_lines(raw_text)
    prose_only = "\n".join(text for _, text in prose_lines)
    cjk_chars = len(re.findall(r"[\u4e00-\u9fff]", prose_only))
    en_words = len(re.findall(r"\b[A-Za-z]{2,}\b", prose_only))
    effective_units = max(cjk_chars + en_words, 1)

    hits: list[dict[str, Any]] = []

    for line_no, text in prose_lines:
        stripped = text.strip()
        if not stripped or stripped.startswith("#"):
            continue
        for rule_id, desc, pat, tier in PATTERNS_A + PATTERNS_B:
            for m in pat.finditer(text):
                matched = m.group(0)
                if rule_id == "B1_stacked_de" and (len(matched) < 16 or is_false_positive_stacked_de(matched)):
                    continue
                if rule_id == "A1_staged_contrast" and is_false_positive_contrast(matched, text):
                    continue
                hits.append(
                    {
                        "tier": tier,
                        "rule": rule_id,
                        "description": desc,
                        "line": line_no,
                        "match": matched[:80],
                        "context": stripped[:120],
                    }
                )

    # Paragraph-level connector chain analysis
    paragraphs: list[tuple[int, str]] = []
    cur_lines: list[str] = []
    cur_start = 1
    for line_no, text in prose_lines:
        s = text.strip()
        if not s:
            if cur_lines:
                paragraphs.append((cur_start, " ".join(cur_lines)))
                cur_lines = []
            continue
        if s.startswith(("#", "- ", "* ", "> ")) or re.match(r"^\d+\.\s", s):
            if cur_lines:
                paragraphs.append((cur_start, " ".join(cur_lines)))
                cur_lines = []
            continue
        if not cur_lines:
            cur_start = line_no
        cur_lines.append(s)
    if cur_lines:
        paragraphs.append((cur_start, " ".join(cur_lines)))

    max_chain = 0
    cur_chain = 0
    chain_start_line = 0
    tmp_start = 0
    for p_line, p_text in paragraphs:
        if PARA_CONNECTOR_RE.search(p_text):
            if cur_chain == 0:
                tmp_start = p_line
            cur_chain += 1
            if cur_chain > max_chain:
                max_chain = cur_chain
                chain_start_line = tmp_start
        else:
            cur_chain = 0

    if max_chain >= 3:
        hits.append(
            {
                "tier": "A",
                "rule": "A4_connector_chain",
                "description": f"连续 {max_chain} 段使用显式路标词开头（建议抽掉自明过渡壳）",
                "line": chain_start_line,
                "match": f"连续 {max_chain} 段路标承接",
                "context": f"自第 {chain_start_line} 行起连续段首过渡",
            }
        )

    # Fingerprint metrics (F tier)
    dash_count = len(re.findall(r"——|—", prose_only))
    dash_per_1k = round(dash_count * 1000.0 / effective_units, 2)

    # Isomorphic 3-sentence runs (near-identical length & comma count)
    iso_triads = 0
    for p_line, p_text in paragraphs:
        sents = [s.strip() for s in SENT_SPLIT_RE.split(p_text) if len(s.strip()) >= 8]
        for i in range(len(sents) - 2):
            lens = [len(sents[i]), len(sents[i + 1]), len(sents[i + 2])]
            commas = [sents[i].count("，") + sents[i].count(","), sents[i + 1].count("，") + sents[i + 1].count(","), sents[i + 2].count("，") + sents[i + 2].count(",")]
            if max(lens) - min(lens) <= 4 and len(set(commas)) == 1 and commas[0] >= 1:
                iso_triads += 1

    # Straight quote in Chinese prose check
    zh_straight_quotes = len(re.findall(r'[\u4e00-\u9fff]"[^"\n]{1,40}"[\u4e00-\u9fff，。！？]', prose_only))

    # X-tier exempt observations (informational, NOT counted as defects)
    exempt_info = {
        "numbered_headings": sum(1 for _, t in prose_lines if re.match(r"^#{1,4}\s*(?:[一二三四五六七八九十]+、|\d+[.、])", t.strip())),
        "questions_in_prose": len(re.findall(r"[？?]", prose_only)),
        "rephrase_markers": len(re.findall(r"这意味着|换句话说", prose_only)),
    }

    tier_a_count = sum(1 for h in hits if h["tier"] == "A")
    tier_b_count = sum(1 for h in hits if h["tier"] == "B")

    return {
        "status": "ok",
        "stats": {
            "cjk_chars": cjk_chars,
            "en_words": en_words,
            "paragraphs": len(paragraphs),
            "tier_a_hits": tier_a_count,
            "tier_b_hits": tier_b_count,
            "density_per_1k": round((tier_a_count + tier_b_count) * 1000.0 / effective_units, 2),
        },
        "fingerprints": {
            "dash_count": dash_count,
            "dash_per_1k": dash_per_1k,
            "dash_advisory": "high (>2.0/1k, check decorative dashes)" if dash_per_1k > 2.0 and dash_count >= 3 else "normal",
            "isomorphic_triads": iso_triads,
            "zh_straight_quotes": zh_straight_quotes,
            "max_para_connector_chain": max_chain,
        },
        "exempt_x_tier": exempt_info,
        "hits": hits,
    }


def format_human_report(path_label: str, res: dict[str, Any], max_hits: int) -> str:
    if res["status"] == "blocked_secret":
        lines = [f"🛑 [SECURITY GATE BLOCKED] {path_label}"]
        for s in res["secrets"]:
            lines.append(f"  - 第 {s['line']} 行检测到疑似敏感凭据（{s['type']}）。按 Fail-Closed 规则已中止，请替换为 [REDACTED] 后重试。")
        return "\n".join(lines)

    st = res["stats"]
    fp = res["fingerprints"]
    ex = res["exempt_x_tier"]
    lines = [
        f"=== Yuan-Writing 定量扫描报告: {path_label} ===",
        f"规模: 汉字 {st['cjk_chars']} | 英文词 {st['en_words']} | 正文段落 {st['paragraphs']}",
        f"命中: A级(结构病灶) {st['tier_a_hits']} 处 | B级(句法/包装) {st['tier_b_hits']} 处 | 综合密度 {st['density_per_1k']}/千字",
        f"指纹(F级): 破折号 {fp['dash_count']} 处 ({fp['dash_per_1k']}/千字, {fp['dash_advisory']}) | 同构三连句 {fp['isomorphic_triads']} 组 | 段首承接最长连环 {fp['max_para_connector_chain']} 段 | 中文直引号混用 {fp['zh_straight_quotes']} 处",
        f"免改区(X级，正常保留): 序数小标题 {ex['numbered_headings']} | 正文设问 {ex['questions_in_prose']} | 重述标记 {ex['rephrase_markers']}",
    ]
    if not res["hits"]:
        lines.append("\n✅ 未检出明显 A/B 级模板病灶（若原文已通顺，建议原样保留）。")
    else:
        lines.append(f"\n--- 定位明细（前 {min(len(res['hits']), max_hits)}/{len(res['hits'])} 处）---")
        for idx, h in enumerate(res["hits"][:max_hits], start=1):
            lines.append(f"{idx:2d}. [{h['tier']}][{h['rule']}] 第 {h['line']} 行: 「{h['match']}」 — {h['description']}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Yuan-Writing bilingual AI-tell scanner")
    parser.add_argument("file", help="Path to markdown/text file (use '-' for stdin)")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    parser.add_argument("--max-hits", type=int, default=25, help="Max hit items in human report")
    args = parser.parse_args()

    try:
        if args.file == "-":
            raw = sys.stdin.read()
            label = "<stdin>"
        else:
            p = Path(args.file)
            raw = p.read_text(encoding="utf-8")
            label = str(p)
    except Exception as exc:
        print(f"Error reading input: {exc}", file=sys.stderr)
        return 1

    res = scan_text(raw)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(format_human_report(label, res, args.max_hits))

    return 2 if res["status"] == "blocked_secret" else 0


if __name__ == "__main__":
    sys.exit(main())
