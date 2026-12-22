"""Literal, ordered fact anchors for prose_diff. No command or link is executed."""

from __future__ import annotations

import difflib
import json
import re
from bisect import bisect_right
from collections import Counter
from typing import Any, NamedTuple

from prose_regions import URL, check_secrets, code_regions, url_end


# Keep the whole expression: a sign, currency, separator or unit can change
# the meaning even when every individual digit survives.
VERSION = r"(?:[vV]\d+(?:\.\d+)*|\d+(?:\.\d+){2,})(?:[-+][a-zA-Z0-9]+(?:[._+-][a-zA-Z0-9]+)*)?"
CURRENCY = r"(?:US\$|HK\$|NT\$|[$€£¥￥₹₩₽]|USD|RMB|CNY|EUR|GBP|JPY|CAD|AUD|HKD|TWD|INR)"
UNIT = (
    r"(?:°[CF]|[%％‰℃°]|个百分点|個百分點|基点|個基點|倍|次|人|台|件|天|小时|分钟|秒|毫秒|"
    r"(?:万亿|万|亿|萬|億|千|百)?(?:美元|港元|元|人民币|人民幣|日元|欧元)|万亿|万|亿|萬|億|"
    r"(?i:percent(?:age points?)?|million|billion|trillion|hours?|days?|weeks?|months?|years?|dollars?|bps?|pp|ms|µs|μs|ns|min|hrs?|kg|km|cm|mm|"
    r"mib|gib|kib|kHz|MHz|GHz|hz|[kmgt]?b(?:/s|ps)?|px|fps|rpm|sec|[smhdkgxt]))(?![A-Za-z])"
)
DATE = (
    r"(?:\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?|"
    r"\d{4}-\d{1,2}-\d{1,2}(?![\d.]\d)|\d{4}/\d{1,2}/\d{1,2}|"
    r"\d{1,2}/\d{1,2}/\d{2,4}|\d{1,2}-\d{1,2}-\d{4}|"
    r"\d{4}年(?:\d{1,2}月(?:\d{1,2}[日号]?)?)?|\d{1,2}月(?:\d{1,2}[日号]?)?|\d{1,2}日|"
    r"\d{1,2}:\d{2}(?::\d{2})?(?:[ \t]?(?:AM|PM|UTC|Z))?)"
)
MONTH = r"(?i:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
EN_DATE = rf"(?a:\b(?:{MONTH}\s+\d{{1,2}}(?:,\s*\d{{4}})?|\d{{1,2}}\s+{MONTH}(?:\s+\d{{4}})?)\b)"
DECIMAL = r"(?:(?:\d{1,3}(?:[,，]\d{3})+|\d+)(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?"
QUANTITY = (
    rf"(?:[+−±-][ \t]*)?(?:{CURRENCY}[ \t]*)?(?:[+−±-][ \t]*)?{DECIMAL}"
    rf"(?:[ \t]*{UNIT})?(?:[ \t]*{CURRENCY}(?![A-Za-z]))?"
)
VALUE = rf"(?:{EN_DATE}|{DATE}|{QUANTITY})"
NUMBER = rf"(?:(?:<=|>=|[<>≤≥≈~])[ \t]*)?{VALUE}(?:[ \t]*(?:[-~～–—至到]|(?i:to\b))[ \t]*{VALUE})?"
CITATION = (
    r"\[(?:\d+(?:\s*[-,，–;；]\s*\d+)*|[\^@][^\]\n]+)\]|"
    r"\[[A-Za-z][\w:.-]*\](?![\[(])|(?<=\])\[[^\]\n]+\]|"
    r"【\d+(?:[-,，–]\d+)*】|\\(?:cite[pt]?|ref|eqref)\{[^}\n]+\}|"
    r"(?i:arxiv:\d{4}\.\d{4,5}(?:v\d+)?|(?:doi:\s*)?10\.\d{4,9}/[\w./()-]+)|"
    r"(?<![A-Za-z0-9_])#[\w.-]+|(?<=\]\()(?![a-zA-Z]+://)[^\s)]+"
)
PATH = (
    r"(?:(?:[A-Za-z]:[\\/]|~?/|\.{1,2}[\\/]|(?<![a-zA-Z0-9_])[A-Za-z_][A-Za-z0-9_.-]*[\\/])"
    r"""[^\s`<>"'，。；：、！？（）【】\[\](),;]+|"""
    r"(?a:(?<![\w.-])[\w.-]+\.(?:py|js|ts|sh|go|rs|java|md|txt|json|ya?ml|toml|csv|xml|html|css|sql|conf|ini|log|pdf|png|zip)\b))"
)
FLAG_VALUE = r"""(?:"[^"\n]*"|'[^'\n]*'|[^\s`，。；：、！？（）,;)\]]+)"""
FLAG = (
    r"(?<![a-zA-Z0-9_-])(?:"
    rf"(?:--(?:mode|format|output|input|config|env|target|profile|port|path|host|url|region)|-[ofcp])[ \t]+(?!-){FLAG_VALUE}|"
    rf"--?[A-Za-z][A-Za-z0-9_.-]*(?:={FLAG_VALUE})?)"
)
# Unquoted commands have no unambiguous endpoint. Keep their arguments up
# to a prose boundary. Use backticks for arbitrary tools and shell syntax.
TOOL = (
    r"(?a:\b(?:git|gh|python[23]?|pip[3]?|pytest|npm|npx|yarn|pnpm|node|deno|cargo|"
    r"go(?=\s+(?:test|run|build|install|mod|get|fmt)\b)|make(?=\s+(?:test|build|install|clean|all)\b)|"
    r"docker(?:-compose)?|kubectl|helm|curl|wget|brew|bash|sh|sudo|systemctl|terraform|"
    r"rsync|ssh|tar|grep|chmod|mkdir|cp|mv|rm|[a-zA-Z][\w.-]*ctl)\b)"
)
ARG = r"""(?:[A-Za-z0-9_./~$:=@+%?&#-]+(?<!\.)|"[^"\n]*"|'[^'\n]*')"""
COMMAND = (
    rf"(?:{TOOL}|(?:(?i:(?<=run ))|(?<=执行)|(?<=运行)|(?m:^))"
    r"(?a:(?!(?:use|see|with|pass|run|add|set|read|keep|never|not|only|no)\b)[a-z][\w.-]*(?=[ \t]+(?:[\w.-]+[ \t]+)?--[a-zA-Z])))"
    rf"[ \t]+{ARG}(?:[ \t]+(?!(?ai:and|then|before|after|when|to|for|in|on|if|or)\b){ARG})*"
)
IDENTIFIER = (
    r"(?a:\b[A-Za-z_][\w.]*\(\)|\b[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+\b|\b(?:[A-Za-z]\w*_\w+|[a-z]+[A-Z]\w*|[A-Za-z]+\d+\w*)\b)"
)
POLARITY = (
    r"(?:并非|并不|不再|不|非|未)(?=严禁|嚴禁|禁止|仅限|僅限|不得|不|限制)|不再|不得不|不建议|不建議|不推荐|不推薦|严禁|嚴禁|禁止|不得|不允许|不允許|不应当?|不應當?|"
    r"不可(?!否认的是)(?:以)?|不能|不要|无需|無需|不必|绝不|絕不|从不|從不|切勿|请勿|請勿|勿|拒绝|"
    r"不支持|不需要|不包含|不适用|无权|未授权|不提供|不接受|不准|杜绝|避免|不会|不會|未能|尚未|暂未|未曾|未通过|未经|没有|沒有|并非|並非|不超过|不少于|"
    r"不(?:是(?=禁止|严禁|仅限)|删除|上传|启用|关闭|执行|使用|修改|公开|发布|可用|保存|运行|生效|开放)|"
    r"仅限于?|仅当|仅支持|仅适用|只适用|僅限於?|只限于?|仅允许|仅在|只允许|只能|仅可|只可|仅供|仅|僅|"
    r"(?ai:\b(?:must\s+not|shall\s+not|should\s+not|may\s+not|do(?:es)?\s+not|"
    r"can\s+not|cannot|(?:must|should|would|could|do|does|did|is|are|was|were|wo|ca)n['’]t|"
    r"never|no|not(?!\s+(?:only|just|merely)\b)|(?<!not )only|without|unless|forbidden|prohibited|"
    r"limited\s+to|restricted\s+to|avoid)\b)"
)
EVIDENCE = r"【(?:个人经验|观察|可验证证据|工作假说|项目事实)】|(?a:\b(?:static|mock|local-runtime|production|staging)\b)"

# One occurrence has one owner. A URL change, for example, cannot also
# consume a waiver for a number which happens to occur inside that URL.
RULES = {
    "urls": URL.pattern,
    "citations": CITATION,
    "evidence_tags": EVIDENCE,
    "numbers": rf"(?:{VERSION}(?![A-Za-z0-9])|{NUMBER})",
    "flags": FLAG,
    "commands": COMMAND,
    "paths": PATH,
    "identifiers": IDENTIFIER,
    "polarity": POLARITY,
}
TOKEN = re.compile("|".join(f"(?P<{kind}>{pattern})" for kind, pattern in RULES.items()))
KINDS = (*RULES, "code_blocks", "inline_codes")


class Anchor(NamedTuple):
    kind: str
    value: str
    line: int
    column: int

    @property
    def key(self):
        return self.kind, self.value


def anchors(text: str) -> list[Anchor]:
    lines = [0] + [m.end() for m in re.finditer("\n", text)]
    result = []

    def emit(kind, value, start):
        row = bisect_right(lines, start)
        result.append(Anchor(kind, value, row, start - lines[row - 1] + 1))

    def prose(start, end):
        for m in TOKEN.finditer(text, start, end):
            kind, value = m.lastgroup, m[0]
            if kind == "urls":
                value = value[:url_end(value)]
            if kind in {"paths", "flags", "citations", "commands"}:
                value = value.rstrip(".,;:!?")
            emit(kind, value, m.start())

    cursor = 0
    for kind, start, end in code_regions(text):
        prose(cursor, start)
        value = text[start:end]
        if kind == "inline_codes":
            value = value.strip("`")
            # Existing workflow allows putting a literal version in backticks.
            if re.fullmatch(VERSION, value):
                kind = "numbers"
        emit(kind, value, start)
        cursor = end
    prose(cursor, len(text))
    return result


def differences(old: list[Anchor], new: list[Anchor]) -> list[dict[str, Any]]:
    """Compare sequences including duplicates, with stable, one-based locations."""
    rows = []

    def add(a, b):
        rows.append({
            "kind": (a or b).kind,
            "before": a.value if a else None, "after": b.value if b else None,
            "before_line": a.line if a else None, "before_column": a.column if a else None,
            "after_line": b.line if b else None, "after_column": b.column if b else None,
        })

    # For like-for-like runs, pair occurrences by position. A longest-match
    # alignment could otherwise move a correction to a later duplicate.
    if len(old) == len(new) and all(a.kind == b.kind for a, b in zip(old, new)):
        for a, b in zip(old, new):
            if a.value != b.value:
                add(a, b)
        return rows
    matcher = difflib.SequenceMatcher(None, [a.key for a in old], [b.key for b in new], autojunk=False)
    for op, i, stop_i, j, stop_j in matcher.get_opcodes():
        if op == "equal":
            continue
        while i < stop_i and j < stop_j and old[i].kind == new[j].kind:
            add(old[i], new[j])
            i += 1
            j += 1
        for a in old[i:stop_i]:
            add(a, None)
        for b in new[j:stop_j]:
            add(None, b)
    return rows


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def parse_allowlist(raw: str) -> list[dict[str, Any]]:
    data = json.loads(raw, object_pairs_hook=unique_keys)
    if not isinstance(data, dict) or set(data) != {"allow"} or not isinstance(data["allow"], list):
        raise ValueError('expected {"allow": [...]}')
    required = {"kind", "before", "after", "reason"}
    locations = {"before_line", "after_line", "before_column", "after_column"}
    for n, item in enumerate(data["allow"], 1):
        if (not isinstance(item, dict) or not required <= item.keys()
                or item.keys() - required - locations or item["kind"] not in KINDS
                or not isinstance(item["reason"], str) or not item["reason"].strip()
                or item["before"] == item["after"]):
            raise ValueError(f"invalid allow entry {n}")
        for side in ("before", "after"):
            value = item[side]
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(f"expected literal text or null at entry {n}")
        for field in locations & item.keys():
            if type(item[field]) is not int or item[field] < 1:
                raise ValueError(f"expected positive location at entry {n}")
        for value in item.values():
            if isinstance(value, str):
                value.encode("utf-8")
                if check_secrets(value):
                    raise ValueError("blocked sensitive input")
    return data["allow"]


def reconcile(rows, allow):
    """An approved correction applies to exactly one occurrence, never a category."""
    for n, approval in enumerate(allow, 1):
        matches = [row for row in rows
                   if all(row.get(k) == v for k, v in approval.items() if k != "reason")]
        if len(matches) != 1 or "reason" in matches[0]:
            raise ValueError(f"unused, ambiguous or repeated allow entry {n}")
        matches[0]["reason"] = approval["reason"]


def format_row(row):
    def cell(side):
        if row[side] is None:
            return "∅"
        location = f"L{row[side + '_line']}:{row[side + '_column']}"
        return location + " " + json.dumps(row[side], ensure_ascii=False)

    note = "APPROVED " + json.dumps(row["reason"], ensure_ascii=False) if "reason" in row else "DRIFT"
    return f"{row['kind']} | {cell('before')} | {cell('after')} | {note}"


def audit_fidelity(before: str, after: str, allowlist: str = '{"allow": []}') -> dict[str, Any]:
    if any(check_secrets(text) for text in (before, after, allowlist)):
        raise ValueError("blocked sensitive input")
    old, new = anchors(before), anchors(after)
    rows = differences(old, new)
    reconcile(rows, parse_allowlist(allowlist))
    drifts = [format_row(row) for row in rows if "reason" not in row]
    len_before, len_after = len(before.strip()), len(after.strip())
    ratio = len_after / max(len_before, 1)
    if len_before >= 600 and ratio < 0.55:
        drifts.append(f"篇幅保留率 {ratio:.1%} 低于 55%，请核查是否误做摘要。")

    # Preserve the earlier JSON fields, now with occurrence counts.
    details = {"code_blocks_intact": not any(r["kind"] == "code_blocks" for r in rows)}
    old_counts, new_counts = Counter(a.key for a in old), Counter(a.key for a in new)
    for prefix, delta in (("missing", old_counts - new_counts), ("added", new_counts - old_counts)):
        for kind in KINDS:
            details[f"{prefix}_{kind}"] = [v for (k, v) in delta.elements() if k == kind]
    return {
        "passed": not drifts, "length_before": len_before, "length_after": len_after,
        "length_ratio": round(ratio, 3), "drifts": drifts, "details": details,
        "differences": rows, "approved": sum("reason" in row for row in rows),
    }
