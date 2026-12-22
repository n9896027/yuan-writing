import importlib.util
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_ROOT = ROOT / "skills" / "yuan-writing"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sys.path.insert(0, str(SKILL_ROOT / "scripts"))
prose_scan = load_module("prose_scan", SKILL_ROOT / "scripts" / "prose_scan.py")
prose_diff = load_module("prose_diff", SKILL_ROOT / "scripts" / "prose_diff.py")
check_repo = load_module("check_repo", ROOT / "scripts" / "check_repository.py")
self_test = load_module("self_test", SKILL_ROOT / "evals" / "run_self_test.py")


class TestYuanWriting(unittest.TestCase):
    def test_repository_integrity(self) -> None:
        self.assertEqual(check_repo.check_files_and_links(), [])
        self.assertEqual(check_repo.check_version_consistency(), [])
        self.assertEqual(check_repo.check_workflow_hardening_and_privacy(), [])
        self.assertEqual(check_repo.check_html_xss_escaping(), [])

    def test_benchmark_suite_48_cases(self) -> None:
        self.assertEqual(self_test.check_structure_and_links(), [])
        passed, total, failures = self_test.run_benchmark()
        self.assertEqual(failures, [])
        self.assertEqual(passed, total)
        self.assertEqual(total, 48)

    def test_empty_benchmark_is_not_a_pass(self) -> None:
        empty = '{"scan_cases":[],"security_cases":[],"fidelity_cases":[]}'
        with patch.object(Path, "read_text", return_value=empty):
            passed, total, failures = self_test.run_benchmark()
            self.assertEqual((passed, total), (0, 0))
            self.assertTrue(failures)

    def test_format_guard(self) -> None:
        for bad in ("4.5 / " + "5", "90/" + "100", "\u2605" * 3):
            self.assertRegex(bad, check_repo.LEGACY_SCORE_RE)
        self.assertNotRegex("8.7 / 10", check_repo.LEGACY_SCORE_RE)
        self.assertRegex("/" + "Users" + "/sample/docs", check_repo.PRIVATE_PATH_RE)

    def test_inline_code_formatting_preserves_version_fidelity(self) -> None:
        before = "本次 v2.5.0-dev.5 升级把 p95 延迟从 480ms 降到 160ms [12]。"
        after = "本次 `v2.5.0-dev.5` 调整把 p95 延迟从 480ms 降到 160ms [12]。"
        audit = prose_diff.audit_fidelity(before, after)
        self.assertTrue(audit["passed"], audit["drifts"])

    def test_secret_gate_blocks_without_echo(self) -> None:
        tok = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6"
        res = prose_scan.scan_text(f"token: {tok}")
        self.assertEqual(res["status"], "blocked_secret")
        report = prose_scan.format_human_report("draft.md", res, 10)
        self.assertNotIn(tok, report)


if __name__ == "__main__":
    unittest.main()
