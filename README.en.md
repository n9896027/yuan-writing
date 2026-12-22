# Yuan-Writing

[中文](README.md) · [Install](#install) · [Verify](#verification) · [Security](SECURITY.md) · [Skill Entry](skills/yuan-writing/SKILL.md)

A bilingual (Chinese / English) de-AI editing and structural prose refinement skill for Claude Code, Codex, Cursor, Antigravity, and compatible Agent Skills hosts.

Use the skill to edit a draft, flag passages without changing them (`audit`), review numbered revisions (`revise`), or return only the verified text (`embedded`). Keep technical terms, legitimate contrasts, regional conventions, and the original strength of evidence.

## Local checks

Run both tools from the repository root with Python 3.9 or newer. They use the standard library and work offline.

```bash
python3 skills/yuan-writing/scripts/prose_scan.py source.md --json
python3 skills/yuan-writing/scripts/prose_diff.py source.md revised.md --html review.html
```

[The scanner](skills/yuan-writing/scripts/prose_scan.py) reports exact matches, line and column numbers, per-line counts, and editing suggestions. It skips Markdown code blocks, inline code, quoted lines, and link targets. Naturalness scores use one decimal place, such as `8.7 / 10`. Each structural hit costs 0.8 points and each wording or punctuation hit costs 0.5. For texts over 1,000 units, divide the penalty by the number of thousands of units. Count one unit per Chinese character or English word. A clean or empty sample scores `10.0 / 10`. The score is an editing aid and cannot establish authorship.

**Run [the verifier](skills/yuan-writing/scripts/prose_diff.py) before delivering every revision.** Compare the original snapshot with the complete draft. The verifier checks the order and frequency of numbers, dates, ranges, money, percentages, versions, code, common commands, flags, paths, URLs, citations, evidence labels, and negative or restrictive expressions. Facts inside quotes remain subject to verification. Use backticks for complex commands or identifiers. Check the scope of negation, factual attribution, and causality manually.

Verification is strict by default. `--strict` remains compatible. Exit `0` allows delivery, `1` indicates unapproved changes or substantial shortening, and `2` stops processing on invalid input, suspected secrets, or file errors. Use `--json` for machine-readable differences or `--out review.md` for a Markdown comparison.

Only use `--allowlist corrections.json` for corrections the author has approved. Each entry permits exactly one literal difference. Use `null` for the missing side of an insertion or deletion. Add one-based line or column fields from `differences` for ambiguous matches. Unused or repeated approvals stop verification.

```json
{"allow": [{"kind": "numbers", "before": "3%", "after": "4%", "reason": "Author verified the source table"}]}
```

## Install

### Skills CLI (Claude Code, Codex, Cursor, Antigravity, etc.)

```bash
npx skills add n9896027/yuan-writing -g
```

### Claude Code Plugin

```text
/plugin marketplace add n9896027/yuan-writing
/plugin install yuan-writing@yuan-writing
```

### Manual / Codex Copy

```bash
git clone https://github.com/n9896027/yuan-writing.git
cp -R yuan-writing/skills/yuan-writing "${CODEX_HOME:-$HOME/.codex}/skills/"
```

## Verification

Requires Python 3.9+ (standard library only, no network access):

```bash
python3 -W error -m unittest discover -s tests -v
python3 -W error scripts/check_repository.py
python3 -W error skills/yuan-writing/evals/run_self_test.py
```

## Privacy and License

- **Offline & zero telemetry**: scripts read only the files or stdin you pass on the command line and make no network calls.
- Released under the [MIT License](LICENSE). See [SECURITY.md](SECURITY.md) for threat boundaries and reporting.
