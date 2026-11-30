# Changelog

All notable changes to `yuan-writing` are documented in this file.

## [1.0.0] - 2026-11-30

### Added
- Core `yuan-writing` Agent Skill (`skills/yuan-writing/SKILL.md`) with progressive disclosure and six priority-ordered hard gates.
- Modular reference guides:
  - `references/zh-patterns.md` (Simplified/Traditional Chinese split conventions, A/B structural & syntactic tells, X-tier empirically falsified whitelist);
  - `references/en-bilingual.md` (English AI-slop catalog, STE80 technical clarity subset, EN-ZH translationese decoupling);
  - `references/registers-and-yuan-voice.md` (5 register routes + opt-in Yuan analytical voice profile);
  - `references/revision-protocol.md` (reversible item-numbered revision workflow).
- Zero-dependency Python 3 CLI utilities:
  - `scripts/prose_scan.py` (fail-closed credential check, code/table stripping, bilingual A/B/F/X diagnostics);
  - `scripts/prose_diff.py` (strict number/code/citation/evidence-tag fidelity gate, Markdown `<del>/<ins>` & self-contained HTML side-by-side diff).
- 26-case bidirectional regression suite (`evals/cases.json` + `evals/run_self_test.py`) and repository integrity checker (`scripts/check_repository.py`).
- Multi-host plugin manifests for Claude Code (`.claude-plugin/`), Codex (`.codex-plugin/` & `agents/openai.yaml`), and Skills CLI.
