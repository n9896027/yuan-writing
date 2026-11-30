# Yuan-Writing

[中文](README.md) · [Install](#install) · [Verify](#verification) · [Security](SECURITY.md) · [Skill Entry](skills/yuan-writing/SKILL.md)

A bilingual (Chinese / English) de-AI editing and structural prose refinement skill for Claude Code, Codex, Cursor, Antigravity, and compatible Agent Skills hosts.

Most humanizer prompts rely on word blacklists. In practice, unconstrained rewrites often drop numbers, alter inline code identifiers, inflate tentative claims into certainties, or flatten legitimate analytical contrasts. `yuan-writing` pairs progressive Markdown rules with zero-dependency Python 3 scripts: scan structural tells before editing, enforce register and epistemic boundaries during rewriting, and run a deterministic fidelity gate afterward.

## Capabilities and Non-Goals

### Implemented in v1.0.0

- **Six Hard Gates**: fail-closed secret blocking + prompt-injection isolation, strict fact/evidence-tier conservation, register & genuine-contrast protection, three-pass structural unslop (macro closure → paragraph transitions → syntax/lexicon), empirically falsified exemption whitelist, and minimal necessary edits.
- **Bilingual & Script-Aware**: preserves Simplified (`“”`) and Traditional (`「」` + Taiwan terminology) conventions separately; combines English AI-slop cleanup with STE80 technical clarity rules and English-to-Chinese translationese restructuring.
- **Four Adaptive Modes**:
  - **Direct Rewrite (default)**: returns clean prose ready to publish, with no self-scoring or chat wrappers;
  - **Audit Only (`audit`)**: flags passages with concrete explanations and suggested fixes without rewriting;
  - **Reversible Revision (`revise`)**: locks protected terms first and tags each edit as `【等义】` (equivalent), `【推断】` (inferred), `【删空】` (cut filler), or `【存疑】` (needs source check) for item-by-item undo;
  - **Embedded (`embedded`)**: silent prose-only output for multi-agent pipelines.
- **Zero-Dependency Local Tooling (Python 3 stdlib only, offline)**:
  - [`prose_scan.py`](skills/yuan-writing/scripts/prose_scan.py): blocks suspected secrets (exit code `2`), strips code blocks and tables, and reports A/B/F/X pattern densities with line numbers;
  - [`prose_diff.py`](skills/yuan-writing/scripts/prose_diff.py): verifies zero accidental loss or invention of numbers, inline code, fenced blocks, citations, and evidence tags; exports Markdown `<del>/<ins>` or offline side-by-side HTML diffs.

### Non-Goals

- **Not an AI authorship detector**: pattern hits are editorial signals, never proof of who wrote a document.
- **No detector-evasion guarantee**: built for human readers and factual accuracy, not adversarial detector bypass.
- **No fabricated anecdotes**: when filler removal leaves a factual gap, the skill keeps the original generality or inserts a `〔需作者补充：…〕` placeholder.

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
python3 -W error scripts/check_repository.py
python3 -W error skills/yuan-writing/evals/run_self_test.py
```

## Privacy and License

- **Offline & zero telemetry**: scripts read only the files or stdin you pass on the command line and make no network calls.
- Released under the [MIT License](LICENSE). See [SECURITY.md](SECURITY.md) for threat boundaries and reporting.
