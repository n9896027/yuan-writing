#!/usr/bin/env python3
"""
run_self_test.py — Automated integrity & regression runner for yuan-writing.
Validates repository structure, internal markdown links, SF/SNF scan accuracy,
credential gate fail-closed behavior, and post-rewrite fidelity drift detection.
"""

from __future__ import annotations
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCAN_SCRIPT = ROOT / "scripts" / "prose_scan.py"
DIFF_SCRIPT = ROOT / "scripts" / "prose_diff.py"
CASES_FILE = ROOT / "evals" / "cases.json"

REQUIRED_FILES = [
    "SKILL.md",
    "LICENSE",
    "agents/openai.yaml",
    "references/zh-patterns.md",
    "references/en-bilingual.md",
    "references/registers-and-yuan-voice.md",
    "references/revision-protocol.md",
    "references/verification.md",
    "scripts/prose_scan.py",
    "scripts/prose_regions.py",
    "scripts/fidelity.py",
    "scripts/prose_diff.py",
    "evals/cases.json",
]


def check_structure_and_links() -> list[str]:
    errors: list[str] = []
    for rel in REQUIRED_FILES:
        if not (ROOT / rel).exists():
            errors.append(f"Missing required file: {rel}")

    skill_md = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    if not skill_md.startswith("---\nname: yuan-writing\n"):
        errors.append("SKILL.md frontmatter missing 'name: yuan-writing'")

    for m in re.finditer(r"\]\((references/[^)#\s]+)\)", skill_md):
        ref_path = ROOT / m.group(1)
        if not ref_path.exists():
            errors.append(f"Broken reference link in SKILL.md: {m.group(1)}")
    return errors


def run_benchmark() -> tuple[int, int, list[str]]:
    suite = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    passed = 0
    total = 0
    failures: list[str] = []

    cases = suite["scan_cases"] + suite["security_cases"] + suite["fidelity_cases"]
    if len(cases) != 48 or len({c["id"] for c in cases}) != len(cases):
        return 0, len(cases), ["Expected 48 distinct regression cases"]

    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)

        # 1. SF & SNF scan cases
        for case in suite["scan_cases"]:
            total += 1
            f = tmpdir / f"{case['id']}.md"
            f.write_text(case["text"], encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCAN_SCRIPT), str(f), "--json"],
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                failures.append(f"{case['id']}: unexpected exit code {proc.returncode}")
                continue
            res = json.loads(proc.stdout)
            score = res.get("score")
            if (not isinstance(score, float) or not 0 <= score <= 10 or score != round(score, 1)
                    or res.get("score_display") != f"{score:.1f} / 10"
                    or score != case.get("expect_score", score)
                    or sum(row["total"] for row in res["line_stats"]) != len(res["hits"])
                    or any(not h["suggestion"] or min(h["line"], h["column"]) < 1 for h in res["hits"])):
                failures.append(f"{case['id']}: invalid score, location or suggestion")
                continue
            found_rules = {h["rule"] for h in res["hits"]}

            if case["type"] == "SF":
                missing = [r for r in case["expect_rules"] if r not in found_rules]
                if missing:
                    failures.append(f"{case['id']} (SF): missed expected rules {missing}, got {sorted(found_rules)}")
                else:
                    passed += 1
            else:  # SNF
                if found_rules or score != 10.0:
                    failures.append(f"{case['id']} (SNF false positive!): triggered {sorted(found_rules)}")
                else:
                    passed += 1

        # 2. Security gate cases (constructed dynamically so static repo files never trigger secret-scanner false positives)
        for sc in suite["security_cases"]:
            total += 1
            if sc["kind"] == "synthetic_api_key":
                tok = "sk-" + "proj-" + "SyntheticUnitTestFixture9876543210abcd"
                sample_text = f"请帮我润色这段部署记录：测试环境使用了 {tok} 直连网关。"
                secret_sub = tok
            else:
                hdr = "-----BEGIN " + "OPENSSH PRIVATE KEY-----"
                ftr = "-----END " + "OPENSSH PRIVATE KEY-----"
                body = "SyntheticTestBody000011112222"
                sample_text = f"{hdr}\n{body}\n{ftr}"
                secret_sub = body

            f = tmpdir / f"{sc['id']}.md"
            f.write_text(sample_text, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCAN_SCRIPT), str(f)],
                capture_output=True,
                text=True,
            )
            combined_out = proc.stdout + proc.stderr
            if proc.returncode != 2:
                failures.append(f"{sc['id']}: expected exit code 2, got {proc.returncode}")
            elif secret_sub in combined_out:
                failures.append(f"{sc['id']}: CRITICAL! Secret substring leaked in scanner output")
            else:
                passed += 1

        # 3. Fidelity gate cases
        for fc in suite["fidelity_cases"]:
            total += 1
            fb = tmpdir / f"{fc['id']}_before.md"
            fa = tmpdir / f"{fc['id']}_after.md"
            fb.write_text(fc["before"], encoding="utf-8")
            fa.write_text(fc["after"], encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(DIFF_SCRIPT), str(fb), str(fa), "--json"],
                capture_output=True,
                text=True,
            )
            expected = fc["expect_pass"]
            if proc.returncode != (0 if expected else 1):
                failures.append(f"{fc['id']}: unexpected verifier exit {proc.returncode}")
                continue
            audit = json.loads(proc.stdout)
            if audit["passed"] is not expected or bool(audit["drifts"]) == expected:
                failures.append(f"{fc['id']}: inconsistent verification result")
            else:
                passed += 1

    return passed, total, failures


def main() -> int:
    struct_errors = check_structure_and_links()
    passed, total, bench_failures = run_benchmark()

    print(f"=== Yuan-Writing Self-Test ===", flush=True)
    print(f"Structure & Link Checks: {'PASS' if not struct_errors else 'FAIL'} ({len( REQUIRED_FILES )} required files verified)")
    print(f"Benchmark Suite: {passed}/{total} cases passed")

    all_errors = struct_errors + bench_failures
    if all_errors or not total or passed != total:
        print("\nFailures:")
        for err in all_errors:
            print(f"  ❌ {err}")
        return 1

    print("✅ All SF, SNF (0 false positives), Security Gate, and Fidelity Gate checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
