"""Shared Markdown spans and input checks. Offsets are Python character indices."""

from __future__ import annotations

import re
from typing import Any, NamedTuple


# 1. Credential / Secret Safety Gate (Fail-Closed, never echo matched value)
SECRET_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("PEM Private Key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("OpenAI / API Secret Key", re.compile(r"(?<![A-Za-z0-9_])sk-(?:proj-|live-)?[A-Za-z0-9_-]{20,}\b")),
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
        for label, pat in SECRET_RULES:
            m = pat.search(line)
            if m:
                if m.groups():
                    val = m.group(1).lower()
                    if val in SAFE_PLACEHOLDERS:
                        continue
                alerts.append({"line": idx, "type": label})
    return alerts


class Region(NamedTuple):
    kind: str
    start: int
    end: int


FENCE = re.compile(r"[ \t]*(`{3,}|~{3,})(.*)")
QUOTE = re.compile(r"(?:[ \t]*>[ \t]?)+")
TICKS = re.compile(r"`+")
URL = re.compile(r"""(?<![a-zA-Z0-9+.-])(?i:(?:[a-z][a-z0-9+.-]*://|www\.|mailto:))[^\s<>`"'“”‘’，。！？；：、【】（）]+""")


def url_end(text: str) -> int:
    """Strip sentence and Markdown delimiters, retaining balanced URL parentheses."""
    text = text.rstrip(".,;:!?")
    for left, right in (("[", "]"), ("(", ")")):
        extra = text.count(right) - text.count(left)
        if extra > 0:
            text = text[:len(text) - min(extra, len(text) - len(text.rstrip(right)))]
    return len(text)


def inline_regions(raw: str, start: int, end: int) -> list[Region]:
    # A code span ends at the next run of the same width, even across soft wraps.
    runs = list(TICKS.finditer(raw, start, end))
    following = {}
    next_close = {}
    for tick in reversed(runs):
        width = len(tick[0])
        if width in following:
            next_close[tick.start()] = following[width]
        following[width] = tick.end()
    result = []
    for tick in runs:
        pos = tick.start()
        if pos < start or pos not in next_close:
            continue
        if pos and raw[pos - 1] == "\\":
            continue
        start = next_close[pos]
        result.append(Region("inline_codes", pos, start))
    return result


def code_regions(raw: str) -> list[Region]:
    """Recognize matching fences, indented blocks and inline spans in source order."""
    result = []
    offset = paragraph = 0
    block_start = None
    marker = ""
    depth = block_end = 0
    for full in raw.splitlines(keepends=True):
        line = full.rstrip("\r\n")
        start = offset
        offset += len(full)
        quote = QUOTE.match(line)
        prefix = quote[0] if quote else ""
        body = line[len(prefix):]
        if block_start is not None:
            if marker and (depth == 0 or prefix.count(">") == depth):
                if depth == 0:
                    body = line
                candidate = body.strip()
                if len(candidate) >= len(marker) and not candidate.strip(marker[0]):
                    result.append(Region("code_blocks", block_start, start + len(line)))
                    block_start = None
                    paragraph = offset
                else:
                    block_end = start + len(line)
                continue
            if not marker and (body.startswith(("    ", "\t")) or not body.strip()):
                if body.strip():
                    block_end = start + len(line)
                continue
            result.append(Region("code_blocks", block_start, block_end))
            block_start = None
            paragraph = start
        opener = FENCE.fullmatch(body)
        if opener and opener[1][0] == "`" and "`" in opener[2]:
            opener = None
        indented = body.startswith(("    ", "\t")) and body.strip()
        if opener or indented or not body.strip():
            result.extend(inline_regions(raw, paragraph, start))
            paragraph = offset
            if opener or indented:
                block_start = start
                block_end = start + len(line)
                marker = opener[1] if opener else ""
                depth = prefix.count(">")
    if block_start is not None:
        result.append(Region("code_blocks", block_start, len(raw.rstrip("\r\n")) if marker else block_end))
    else:
        result.extend(inline_regions(raw, paragraph, len(raw)))
    return result
