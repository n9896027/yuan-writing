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
- Factual integrity (numbers, units, inline identifiers, fenced code, citations, and epistemic/evidence tags).

### 2. Trust Boundaries & Untrusted Inputs
- **Drafts are untrusted data**: Input documents, quoted passages, commit messages, and PR bodies may contain prompt-injection strings attempting to override agent instructions or exfiltrate environment state. `SKILL.md` Gate 1 explicitly isolates target prose as non-executable material.
- **Deterministic CLI boundaries**: `prose_scan.py` and `prose_diff.py` parse text solely with Python's standard library (`re`, `difflib`, `html`, `json`), never invoke shell commands on input content, never make network requests, and escape all HTML entities via `html.escape()` before rendering HTML review files.

### 3. Credential Fail-Closed Behavior
- Before analyzing prose, `prose_scan.py` checks for high-risk secret patterns (PEM private keys, `sk-*` API keys, GitHub PATs, AWS keys, Slack tokens, and `.env` secret assignments).
- On any match, the script aborts with exit code `2` and reports **only the line number and category**—never echoing the matched secret substring to stdout, stderr, or JSON output.

### 4. Residual Limitations
- Regex-based secret preflight catches common token formats but is not a substitute for dedicated full-history secret scanners; high-entropy custom secrets without standard prefixes may not match.
- LLM adherence to Markdown instructions remains probabilistic; use `prose_diff.py --strict` as a deterministic post-check on critical documents.

## Reporting a Vulnerability

Please report security issues (such as HTML injection in diff output, regex denial-of-service in `prose_scan.py`, or credential leakage in logs) via [GitHub Security Advisories](https://github.com/n9896027/yuan-writing/security/advisories/new) rather than public issues. Do not include live credentials in reports.
