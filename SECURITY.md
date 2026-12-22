# Security Policy & Threat Boundaries

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `1.0.x` | Yes |

## Architecture & Risk Surface

`yuan-writing` is a source-only Agent Skill package consisting of Markdown instruction files (`skills/yuan-writing/`) and two offline Python 3 standard-library CLI utilities (`prose_scan.py` and `prose_diff.py`).

### 1. Assets Protected
- User manuscripts, technical specifications, and source code blocks being edited;
- Local credentials or private keys accidentally pasted into drafts;
- Factual integrity (numbers, units, identifiers, code, commands, paths, URLs, citations, evidence tags, and common negations).

### 2. Trust Boundaries & Untrusted Inputs
- **Drafts are untrusted data**: Input documents, quoted passages, commit messages, and PR bodies may contain prompt-injection strings attempting to override agent instructions or exfiltrate environment state. `SKILL.md` Gate 1 explicitly isolates target prose as non-executable material.
- **Deterministic CLI boundaries**: `prose_scan.py` and `prose_diff.py` parse text solely with Python's standard library (`re`, `difflib`, `html`, `json`), never invoke shell commands on input content, never make network requests, and escape all HTML entities via `html.escape()` before rendering HTML review files.

### 3. Credential Fail-Closed Behavior
- Before analyzing prose, both tools check for high-risk secret patterns (PEM private keys, `sk-*` API keys, GitHub PATs, AWS keys, Slack tokens, and `.env` secret assignments).
- On any match, both tools abort with exit code `2`. The scanner reports a line number and category. The verifier stops before creating reports. Neither tool prints the matched value.

### 4. Residual Limitations
- Regex-based secret preflight catches common token formats but is not a substitute for dedicated full-history secret scanners; high-entropy custom secrets without standard prefixes may not match.
- Run `prose_diff.py` on every revision. It compares recognized literal anchors in order and cannot establish truth or determine the semantic scope of every negation. Review the original claims as well.
- Treat the optional corrections file as trusted, author-approved input. The manuscript cannot grant its own exceptions. Reports can contain manuscript text. Keep them private and treat Markdown content as untrusted.

## Reporting a Vulnerability

Please report security issues (such as HTML injection in diff output, regex denial-of-service in `prose_scan.py`, or credential leakage in logs) via [GitHub Security Advisories](https://github.com/n9896027/yuan-writing/security/advisories/new) rather than public issues. Do not include live credentials in reports.
