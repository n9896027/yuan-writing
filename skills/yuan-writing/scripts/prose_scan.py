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

from prose_regions import URL, check_secrets, code_regions, url_end

# Keep the source width, but never let a rule match across a protected span.
MASK = "\0"
NON_PROSE = re.compile(
    r"(?m)^(?:[ \t]*>.*|[ \t]*\|.*\|[ \t]*|[ \t]*\[[^\]\n]+\]:[^\n]*)$"
    r"|<!--[\s\S]*?-->|(?i:<(blockquote|pre|code)\b[^>]*>[\s\S]*?</\1\s*>)"
    r"|\]\((?:[^()\n]|\([^()\n]*\))*\)"
)
FRONTMATTER = re.compile(r"\A---[ \t]*\n(?s:.*?)(?m:^(?:---|\.\.\.)[ \t]*$)")


def masked(value: str) -> str:
    return re.sub(r"[^\r\n]", MASK, value)


def extract_prose_lines(raw_text: str) -> list[tuple[int, str]]:
    parts = []
    start = 0
    for _, left, right in code_regions(raw_text):
        parts.extend((raw_text[start:left], masked(raw_text[left:right])))
        start = right
    parts.append(raw_text[start:])
    text = FRONTMATTER.sub(lambda m: masked(m[0]), "".join(parts))
    text = NON_PROSE.sub(lambda m: masked(m[0]), text)
    text = URL.sub(lambda m: MASK * url_end(m[0]) + m[0][url_end(m[0]):], text)
    return list(enumerate(text.splitlines(), 1))


# 3. Pattern Catalog (A: High-signal structural, B: Syntax/Lexicon, F: Distributional fingerprints)
PATTERNS_A: list[tuple[str, str, re.Pattern[str], str]] = [
    (
        "A1_staged_contrast",
        "翻案/伪二元对立壳（核对是否排除真实误解，纯抬咖则直述）",
        re.compile(
            r"(?:这|它)?(?:不仅仅|不只|不仅)是[^，。！？\n]{1,28}[，,]\s*(?:更|而且?)是|"
            r"(?:真正[^，。！？\n]{0,10}的)?不是[^，。！？\n]{1,24}[，,]\s*而是|"
            r"并非[^，。！？\n]{1,24}[，,]\s*而是|"
            r"与其说[^，。！？\n]{1,24}[，,]\s*不如说|"
            r"你以为[^，。！？\n]{1,24}[，,]\s*其实|"
            r"(?ai:\b(?:it['’]s|this is)\s+not\s+(?:just|merely|only)\s+[^,.;!—\n]{2,40}(?:,|—)\s*(?:it['’]s|but)\b)"
        ),
        "A",
    ),
    (
        "A2_conclusion_colon",
        "自我宣告式结论提示冒号（删提示壳直述，引出列表除外）",
        re.compile(
            r"(?:一句话总结|说白了就是|核心(?:结论|原因|逻辑|问题)?(?:只有一[点个]|在于|是)|关键(?:在于|是)|底层逻辑(?:在于|是)|答案(?:其实)?很简单|重点来了)[：:]|"
            r"(?ai:\b(?:here['’]s the thing|the bottom line is|at its core)\s*:)"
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
            r"在这个[^，。！？\n]{0,16}(?:日新月异|瞬息万变|充满挑战)[^，。！？\n]{0,12}时代|"
            r"随着[^，。！？\n]{1,16}(?:快速发展|浪潮的席卷)|让我们(?:一起|共同)?(?:携手|拭目以待|展望未来)|"
            r"希望(?:这|以上内容)对(?:你|您)有(?:所)?帮助|"
            r"(?ai:\b(?:in today['’]s (?:fast[- ]paced|ever[- ](?:evolving|changing)|rapidly (?:evolving|changing))|in the (?:ever[- ](?:changing|evolving) )?realm of|in an era (?:of|where)|great question(?=!)|it(?: is|['’]s) (?:important|worth|crucial) (?:to (?:note|mention)|noting) that|let['’]s (?:dive (?:in|into)|embark on)|i hope this helps|let that sink in|marks a pivotal moment)\b)"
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
        re.compile(r"[\u4e00-\u9fffA-Za-z0-9]+"),
        "B",
    ),
    (
        "B2_dummy_verb",
        "虚化万能动词（进行/加以/予以 + 名词化双音节动词）",
        re.compile(r"(?:对[^\s，。！？；：]{1,14})?(?:进行了?|加以|予以)(?:全面|深入|进一步|系统性)?[\u4e00-\u9fff]{2}(?![\u4e00-\u9fff])|完成了?对[^\s，。！？；：]{1,14}的[\u4e00-\u9fff]{2}"),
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
            r"赋能|賦能|抓手|组合拳|(?<!心理)心智(?!模型|发育|障碍)|至关重要|至關重要|无缝衔接|重塑格局|注入新动能|全方位助力|质效双升|全链路|稳稳(?:接住|兜住)|掰开揉碎|质的跃迁|降本增效|深耕|拉齐颗粒度|"
            r"闭环(?!反馈|控制|系统|增益|回路|调节)"
        ),
        "B",
    ),
    (
        "B5_slop_words_en",
        "英文高频 AI 套话词（delve / tapestry / testament / underscoring 等）",
        re.compile(
            r"(?ai:\b(?:delve|delves|delving|tapestry|testament|groundbreaking|pivotal|underscoring|showcasing|spearhead|spearheading|paradigm shift|seamless|seamlessly)\b)|"
            r"(?ai:\b(?:game[- ]chang(?:er|ing)|unlock (?:the )?(?:full )?potential|unleash the power of|"
            r"leverage the power of|navigate the complexities of|in the ever[- ]evolving landscape|"
            r"at the end of the day|a beacon of|plays? a (?:crucial|vital) role|cutting[- ]edge|"
            r"serves as a|stands as a|boasts a)\b)"
        ),
        "B",
    ),
    (
        "B6_dense_dunhao",
        "单分句密集顿号并列（≥3个顿号，即≥4项同类堆砌）",
        re.compile(r"[^，。！？；\n]+"),
        "B",
    ),
    (
        "B7_translationese",
        "直译结构或冗余引导语",
        re.compile(
            r"是由[^，。？！；\n]{1,28}所(?:导致|造成|引起|引发)的|"
            r"在(?:不|没有|无需)[^，。？！；\n]{1,22}的情况下|"
            r"随着[^，。？！；\n]{1,16}的变化而变化|(?:设备|系统|工具|平台)们|"
            r"(?:值得(?:注意|一提)|需要(?:指出|强调|注意)|不可否认)的是|"
            r"毋庸置疑(?:的是)?|众所周知|不难发现|"
            r"(?ai:\b(?:due to the fact that|in order to|for the purpose of)\b)"
        ),
        "B",
    ),
]

CONNECTOR = re.compile(
    r"(?:此外|再者|与此同时|更重要的是|不仅如此|除此之外|最后但同样重要的是|"
    r"从这个角度(?:来看|看)|这也(?:解释了|说明|意味着)|不可否认(?:的是)?|值得注意的是|"
    r"需要指出的是|换句话说|更进一步(?:说|看)?|综上所述|总而言之|总的来说|"
    r"(?i:furthermore|moreover|additionally|consequently|importantly|notably|in conclusion|in addition))"
    r"(?=[，,\s：:])"
)
SENT_SPLIT_RE = re.compile(r"(?<=[。！？!?；;])\s*|(?<=\.)\s+")
DASH = re.compile("——|—")
SUGGESTIONS = {
    "A1_staged_contrast": "若没有真实误解需要澄清，直接写出判断和依据。",
    "A2_conclusion_colon": "删掉预告，保留结论。引出清单时可保留提示。",
    "A3_macro_framing": "从具体问题写起，结尾停在最后一个有用事实。",
    "A4_connector_chain": "试删连续句首的过渡词，只保留表达因果或转折所需的词。",
    "A5_canned_drama": "请核对原稿是否有这段经历，缺少依据时删去。",
    "B1_stacked_de": "先写中心名词，把修饰内容拆成分句。",
    "B2_dummy_verb": "让动作直接作谓语，保留原文时态。",
    "B3_topic_shell": "让讨论对象直接作主语。",
    "B4_buzzwords_zh": "写清谁做了什么，保留有明确定义的术语。",
    "B5_slop_words_en": "Use a concrete verb or state a measurable result. Keep literal uses.",
    "B6_dense_dunhao": "合并同义项，独立步骤可分行列出。",
    "B7_translationese": "去掉空泛提示，直接说明条件、动作或原因。",
    "B8_dash_cluster": "保留必要的插入说明，其余用句号或逗号分开。",
}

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
    if len(parts) < 3 or any(len(part) < 2 for part in parts):
        return True
    for mid in parts[1:-1]:
        if CLAUSE_VERB_BREAK_RE.search(mid):
            return True
    return False


def scan_text(raw_text: str) -> dict[str, Any]:
    secrets = check_secrets(raw_text)
    if secrets:
        return {"status": "blocked_secret", "secrets": secrets}

    prose_lines = extract_prose_lines(raw_text)
    prose_only = "\n".join(t.replace(MASK, " ") for _, t in prose_lines if not t.lstrip().startswith("#"))
    cjk_chars = len(re.findall(r"[\u4e00-\u9fff]", prose_only))
    en_words = len(re.findall(r"(?a:\b[A-Za-z]+\b)", prose_only))
    effective_units = max(cjk_chars + en_words, 1)
    hits: list[dict[str, Any]] = []

    def record(rule: str, desc: str, line: int, start: int, value: str) -> None:
        context = prose_lines[line - 1][1][max(0, start - 30):start + 90]
        hits.append({
            "tier": rule[0], "rule": rule, "description": desc,
            "line": line, "column": start + 1, "match": value,
            "context": context.replace(MASK, " ").strip(),
            "suggestion": SUGGESTIONS[rule],
        })

    paragraphs = []
    new_para = True
    connectors = []
    positions = set()
    max_chain = max_sentence_chain = 0
    dashes = []
    clusters = set()

    def extend_chain(chain, line, col, word):
        chain.append((line, col, word))
        if len(chain) < 3:
            return
        for row, pos, value in chain[-3:]:
            if (row, pos) not in positions:
                record("A4_connector_chain", "连续使用句首或段首过渡词", row, pos, value)
                positions.add((row, pos))

    para_connectors = []
    for line_no, text in prose_lines:
        stripped = text.strip()
        heading = stripped.startswith("#")
        is_list = re.match(r"(?:[-*+]|\d+\.)\s", stripped)
        if not stripped.replace(MASK, "").strip() or heading or is_list:
            new_para = True
            if stripped:
                connectors.clear()
                para_connectors.clear()
            if not is_list:
                continue
        if new_para and not is_list:
            paragraphs.append([])
            transition = CONNECTOR.match(stripped)
            if transition:
                extend_chain(para_connectors, line_no, len(text) - len(text.lstrip()), transition[0])
                max_chain = max(max_chain, len(para_connectors))
            else:
                para_connectors.clear()
            new_para = False
        if not is_list:
            paragraphs[-1].append(stripped.replace(MASK, " "))

        line_dashes = []
        for fragment in re.finditer(r"[^\0]+", text):
            part = fragment[0]
            base = fragment.start()
            for rule, desc, pat, _ in PATTERNS_A + PATTERNS_B:
                for match in pat.finditer(part):
                    value = match[0]
                    if rule == "B1_stacked_de" and (len(value) < 16 or is_false_positive_stacked_de(value)):
                        continue
                    if rule == "B6_dense_dunhao" and value.count("、") < 3:
                        continue
                    if rule == "A1_staged_contrast" and is_false_positive_contrast(value, part):
                        continue
                    record(rule, desc, line_no, base + match.start(), value)

            for dash in DASH.finditer(part):
                line_dashes.append((line_no, base + dash.start(), dash[0]))
            if re.search("—{3,}", part):
                clusters.add(line_no)

        if len(line_dashes) >= 3 or (len(line_dashes) >= 2 and re.search("[a-zA-Z]", text)
                                     and not re.search(r"[\u4e00-\u9fff]", text)):
            clusters.add(line_no)
        dashes.extend(line_dashes)

        for start in [0] + [m.end() for m in SENT_SPLIT_RE.finditer(text)]:
            content = re.compile(r"\S").search(text, start)
            if not content:
                continue
            col = content.start()
            transition = CONNECTOR.match(text, col)
            if transition:
                extend_chain(connectors, line_no, col, transition[0])
                max_sentence_chain = max(max_sentence_chain, len(connectors))
            else:
                connectors.clear()

    dash_count = len(dashes)
    dash_per_1k = round(dash_count * 1000.0 / effective_units, 2)
    dense = dash_count >= 3 and dash_count * 1000 > effective_units * 2
    for line, col, dash in dashes:
        if dense or line in clusters:
            record("B8_dash_cluster", "破折号密集", line, col, dash)

    # A transition in a chain is counted only once.
    hits = [h for h in hits if h["rule"] != "B7_translationese"
            or (h["line"], h["column"] - 1) not in positions]
    hits.sort(key=lambda hit: (hit["line"], hit["column"], hit["rule"]))
    line_stats = {}
    for hit in hits:
        counts = line_stats.setdefault(hit["line"], {"line": hit["line"], "A": 0, "B": 0, "total": 0})
        counts[hit["tier"]] += 1
        counts["total"] += 1

    # Isomorphic 3-sentence runs (near-identical length & comma count)
    iso_triads = 0
    for paragraph in paragraphs:
        p_text = " ".join(paragraph)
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

    penalty = (8 * tier_a_count + 5 * tier_b_count) / max(1, effective_units / 1000)
    score = max(0.0, 10 - round(penalty) / 10)
    return {
        "status": "ok",
        "score": score,
        "score_display": f"{score:.1f} / 10",
        "line_stats": list(line_stats.values()),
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
            "dash_advisory": "high" if dense or clusters else "normal",
            "isomorphic_triads": iso_triads,
            "zh_straight_quotes": zh_straight_quotes,
            "max_para_connector_chain": max_chain,
            "max_sentence_connector_chain": max_sentence_chain,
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

    max_hits = max(0, max_hits)
    st = res["stats"]
    fp = res["fingerprints"]
    ex = res["exempt_x_tier"]
    lines = [
        f"=== Yuan-Writing 定量扫描报告: {path_label} ===",
        f"自然度: {res['score_display']}（仅供编辑参考）",
        f"规模: 汉字 {st['cjk_chars']} | 英文词 {st['en_words']} | 正文段落 {st['paragraphs']}",
        f"命中: A级(结构病灶) {st['tier_a_hits']} 处 | B级(句法/包装) {st['tier_b_hits']} 处 | 综合密度 {st['density_per_1k']}/千字",
        f"指纹(F级): 破折号 {fp['dash_count']} 处 ({fp['dash_per_1k']}/千字, {fp['dash_advisory']}) | 同构三连句 {fp['isomorphic_triads']} 组 | 段首承接最长连环 {fp['max_para_connector_chain']} 段 | 中文直引号混用 {fp['zh_straight_quotes']} 处",
        f"免改区(X级，正常保留): 序数小标题 {ex['numbered_headings']} | 正文设问 {ex['questions_in_prose']} | 重述标记 {ex['rephrase_markers']}",
    ]
    if not res["hits"]:
        lines.append("\n✅ 未检出明显 A/B 级模板病灶（若原文已通顺，建议原样保留）。")
    else:
        lines.append("逐行命中: " + " | ".join(
            f"L{s['line']} A={s['A']} B={s['B']}" for s in res["line_stats"]
        ))
        lines.append(f"\n--- 定位明细（前 {min(len(res['hits']), max_hits)}/{len(res['hits'])} 处）---")
        for idx, h in enumerate(res["hits"][:max_hits], start=1):
            lines.append(f"{idx:2d}. [{h['tier']}][{h['rule']}] 第 {h['line']} 行第 {h['column']} 列「{h['match']}」 {h['description']}\n    建议：{h['suggestion']}")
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
