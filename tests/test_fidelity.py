import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/yuan-writing/scripts"
sys.path.insert(0, str(SCRIPTS))
from fidelity import anchors, audit_fidelity


def approval(**fields):
    return dict({"kind": "numbers", "before": "3%", "after": "4%", "reason": "修订表 2"}, **fields)


def allow(*entries):
    return json.dumps({"allow": entries}, ensure_ascii=False)


class TestAnchors(unittest.TestCase):
    def check_changes(self, kind, pairs):
        for before, after in pairs:
            with self.subTest(before=before, after=after):
                result = audit_fidelity(before, after)
                self.assertFalse(result["passed"], result)
                self.assertIn(kind, {r["kind"] for r in result["differences"]})

    def test_mixed_revision(self):
        source = ("值得注意的是，v2.5.0-dev.5 仅限本地使用。请运行 `saveDraft()`，"
                  "p95 从 480ms 降到 160ms（样本量 1,200 次）[12]。\n"
                  "Never run git push. See [guide](https://example.org/a?lang=en#check).")
        revised = ("`v2.5.0-dev.5` 仅限本地使用。运行 `saveDraft()` 后，"
                   "p95 从 480ms 降到 160ms（样本量 1,200 次）[12]。\n"
                   "Never run git push. Read [文档](https://example.org/a?lang=en#check).")
        result = audit_fidelity(source, revised)
        self.assertTrue(result["passed"], result)

    def test_full_expressions(self):
        for literal in ("￥1,234.50万元", "-$1,002.50", "USD 3.4 million", "20.01 EUR", "1.2e-3",
                        "+5.4%", "4％", "2.4个百分点", "10%–20%", "2 至 4 天", "2.5 GB", "4℃",
                        "2026年12月22日", "2026-12-22", "2026/12/22", "December 2, 2026",
                        "14:30:12", "<0.05", "v2.5.0-dev.5"):
            with self.subTest(literal=literal):
                self.assertEqual([a.key for a in anchors(literal)], [("numbers", literal)])

    def test_decimal_values_are_not_partial_dates(self):
        for literal in ("1234.56%", "2026.07万元", "10.5-20.5%", "1000-2000元", "3.4pp",
                        "2026-12-22T15:38:03+08:00"):
            with self.subTest(literal=literal):
                self.assertEqual([a.key for a in anchors(literal)], [("numbers", literal)])
        self.check_changes("numbers", [("1234.56%", "1234.56"), ("2026.07万元", "2026.07元")])

    def test_currency(self):
        self.check_changes("numbers", [("￥500", "$500"), ("$123", "123"), ("45 万元", "45 亿元"),
                                       ("USD 120.50", "EUR 120.50"), ("4,000.00", "4000")])

    def test_sign_and_comparison(self):
        self.check_changes("numbers", [("-3.5%", "+3.5%"), ("P<0.05", "P>0.05"), ("≥2", "≤2"),
                                       ("−2", "2"), ("-0.3", "0.3")])

    def test_metric_units(self):
        self.check_changes("numbers", [("5ms", "5s"), ("16 GB", "16 MB"), ("12%", "12"),
                                       ("12个百分点", "12%"), ("4℃", "4°F"), ("200bps", "200bp")])

    def test_dates(self):
        self.check_changes("numbers", [("2026-04-01", "2026-01-04"), ("12月2日", "12月3日"),
                                       ("April 12, 2026", "May 12, 2026"), ("10:59", "11:59")])

    def test_ranges(self):
        self.check_changes("numbers", [("10–20%", "10–25%"), ("3至8天", "8至3天"),
                                       ("10-20", "10~20"), ("2 to 5", "2 and 5")])

    def test_numbered_steps(self):
        self.check_changes("numbers", [("1. Start", "2. Start"), ("3、运行", "运行")])

    def test_version_formatting(self):
        self.assertTrue(audit_fidelity("v1.0.0", "`v1.0.0`")["passed"])
        self.check_changes("numbers", [("v1.0.0", "`v1.0.1`"), ("v1.0.0-rc.1", "v1.0.0-rc.2")])

    def test_multiplicity(self):
        result = audit_fidelity("10% 和 10% 和 10%", "10%")
        self.assertEqual(result["details"]["missing_numbers"], ["10%", "10%"])
        self.assertEqual(len(result["differences"]), 2)
        self.check_changes("inline_codes", [("`x`", "`x` `x`")])
        self.check_changes("urls", [("https://example.org " * 2, "https://example.org")])

    def test_reordering(self):
        self.check_changes("numbers", [("A 10 B 20", "A 20 B 10")])
        self.check_changes("inline_codes", [("`a` `b`", "`b` `a`")])
        self.assertFalse(audit_fidelity("`x` only", "only `x`")["passed"])

    def test_inline_code(self):
        self.check_changes("inline_codes", [("`saveDraft()`", "`save_draft()`"), ("", "`newId`"),
                                            ("``x `x` y``", "``x `y` y``"), ("`a\nb`", "`a\nc`")])

    def test_fenced_and_indented_code(self):
        for sample in ("```py\n# hello\n```", "~~~~\n~~~\nhello\n~~~~", "    hello",
                       "```\nhello", "> ~~~\n> hello\n> ~~~"):
            with self.subTest(sample=sample):
                result = audit_fidelity(sample, sample.replace("hello", "goodbye"))
                self.assertFalse(result["details"]["code_blocks_intact"])
                self.assertFalse(result["passed"])

    def test_quoted_fact_still_protected(self):
        self.check_changes("numbers", [("> 原价 20 元。", "> 原价 25 元。")])

    def test_flags(self):
        self.check_changes("flags", [("--mode fast", "--mode auto"), ("--dry-run", "--force"), ("--mode=local", "--mode=online"),
                                     ("-v", "-q"), ("运行。", "运行 --quiet。")])

    def test_commands(self):
        self.check_changes("commands", [("git status", "git push"), ("npm run test", "npm run build"),
                                        ("python3 scripts/a.py", "python3 scripts/b.py"),
                                        ("cachectl purge --all", "cachectl purge --local")])

    def test_command_context(self):
        self.check_changes("commands", [("tool sync --cache fast", "tool flush --cache fast"),
                                        ("Run tool sync --cache fast", "Run tool sync --cache slow")])
        self.assertTrue(audit_fidelity("Run git status before testing.", "Check git status.")["passed"])

    def test_ordinary_verbs(self):
        self.assertTrue(audit_fidelity("Go to settings and make a copy.", "Copy the file.")["passed"])

    def test_paths(self):
        self.check_changes("paths", [("src/api.py", "src/ui.py"), ("../lib/stable", "../lib/test"),
                                     ("~/docs/a.md", "~/docs/b.md"), ("/opt/app/a", "/opt/app/b"),
                                     (r"C:\work\file.py", r"C:\work\files.py"), ("README.md", "guide.md")])

    def test_identifiers(self):
        self.check_changes("identifiers", [("p95", "p99"), ("saveDraft()", "readDraft()"),
                                           ("retry_budget", "retry_limit"), ("cache.get", "cache.set")])

    def test_url_components(self):
        url = "https://docs.example.org/a_(b)?lang=en&n=10#part"
        self.assertEqual(anchors(f"[docs]({url})。")[0].key, ("urls", url))
        self.assertEqual(anchors(f"<{url}>.")[0].key, ("urls", url))
        for piece in ("https", "docs", "a_", "lang", "en", "10", "part"):
            self.check_changes("urls", [(url, url.replace(piece, "new"))])

    def test_citations(self):
        self.check_changes("citations", [("[12]", "[13]"), ("[1, 2]", "[1]"), ("[^note]", "[^end]"),
                                         ("[@smith]", "[@jones]"), ("arXiv:2301.12345", "arXiv:2301.12344"),
                                         (r"\cite{paper}", r"\cite{other}"), ("[a](#old)", "[a](#new)"),
                                         ("[text][ref]", "[text][other]"), ("[ref]:", "")])

    def test_evidence(self):
        self.check_changes("evidence_tags", [("【工作假说】", "【项目事实】"), ("mock", "production"),
                                             ("", "local-runtime"), ("static", "staging")])

    def test_marker_not_hidden_by_flag(self):
        self.check_changes("polarity", [("never --force", "--force"), ("only --local", "--local")])

    def test_chinese_negation(self):
        self.check_changes("polarity", [("不建议修改", "建议修改"), ("严禁上传", "可以上传"),
                                        ("仅限内部", "对外开放"), ("禁止进入", "不禁止进入"),
                                        ("严禁发布", "不严禁发布"), ("仅限内部", "并非仅限内部"),
                                        ("不建议上传", "不建议不上传"),
                                        ("不得写入", "可以写入"), ("允許", "不允許")])

    def test_english_negation(self):
        self.check_changes("polarity", [("Never publish", "Publish"), ("must not", "must"),
                                        ("must not", "should not"), ("do not", "do"), ("can't", "can"),
                                        ("won’t", "will"), ("local only", "local"), ("", "prohibited")])

    def test_negation_word_boundaries(self):
        self.assertEqual(anchors("notebook notable innocent nobody nevertheless onlychild"), [])

    def test_order_relative_to_negation(self):
        self.assertFalse(audit_fidelity("Never `a`. Use `b`.", "Use `a`. Never `b`.")["passed"])

    def test_lines_and_columns(self):
        result = audit_fidelity("\n费用 20%。", "现价\n\n  10%")
        row, = result["differences"]
        self.assertEqual([row[k] for k in ("before_line", "before_column", "after_line", "after_column")],
                         [2, 4, 3, 3])

    def test_long_text_shrink_guard(self):
        self.assertFalse(audit_fidelity("文" * 600, "字" * 329)["passed"])
        self.assertTrue(audit_fidelity("文" * 600, "字" * 330)["passed"])


class TestAllowlist(unittest.TestCase):
    def test_approved_replacement(self):
        result = audit_fidelity("利润 3%", "利润 4%", allow(approval()))
        self.assertTrue(result["passed"])
        self.assertEqual(result["approved"], 1)
        self.assertEqual(result["differences"][0]["reason"], "修订表 2")

    def test_match_repeated_values_at_correct_position(self):
        result = audit_fidelity("3% 3% 3%", "3% 4% 3%", allow(approval(before_column=4)))
        self.assertTrue(result["passed"])
        row, = result["differences"]
        self.assertEqual((row["before_column"], row["after_column"]), (4, 4))

    def test_approved_add_remove(self):
        for old, new in ((None, "3%"), ("3%", None)):
            result = audit_fidelity(old or "", new or "", allow(approval(before=old, after=new)))
            self.assertTrue(result["passed"])

    def test_no_implicit_waiver(self):
        result = audit_fidelity("3% `x`", "4% `y`", allow(approval()))
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["drifts"]), 1)

    def test_ambiguous_needs_location(self):
        with self.assertRaises(ValueError):
            audit_fidelity("3% 3%", "4% 4%", allow(approval()))
        result = audit_fidelity("3% 3%", "4% 4%", allow(approval(before_column=1)))
        self.assertFalse(result["passed"])
        self.assertEqual(result["approved"], 1)

    def test_reject_unused_repeated_or_reversed_waiver(self):
        for raw in (allow(approval(), approval()), allow(approval(before="4%", after="3%")),
                    allow(approval(after="*")), allow(approval(before_line=2))):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                audit_fidelity("3%", "4%", raw)

    def test_reject_invalid_schema(self):
        for raw in ("", "{", "null", "[]", "{}", '{"allow": [], "allow": []}', '{"allow":"*"}',
                    allow({"kind": "numbers"}), allow(approval(reason=" ")), allow(approval(kind="*")),
                    allow(approval(count=2)), allow(approval(before=3)), allow(approval(after_line=True))):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                audit_fidelity("3%", "4%", raw)


class TestFidelityCLI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.before = self.folder / "source.md"
        self.after = self.folder / "revised.md"
        self.before.write_text("利润 3%", encoding="utf-8")
        self.after.write_text("利润 4%", encoding="utf-8")

    def invoke(self, *args):
        return subprocess.run([sys.executable, "-W", "error", str(SCRIPTS / "prose_diff.py"),
                               self.before, self.after, *args], text=True, capture_output=True, cwd=self.folder)

    def test_default_is_strict(self):
        for args in ([], ["--strict"]):
            result = self.invoke(*args)
            self.assertEqual(result.returncode, 1)
            self.assertIn("numbers | L1:4", result.stdout)
            self.assertIn("3%", result.stdout)
            self.assertIn("4%", result.stdout)

    def test_json_fails_closed(self):
        result = self.invoke("--json")
        self.assertEqual(result.returncode, 1)
        self.assertFalse(json.loads(result.stdout)["passed"])

    def test_approved_in_all_reports(self):
        path = self.folder / "changes.json"
        path.write_text(allow(approval(reason="<approved>")), encoding="utf-8")
        result = self.invoke("--allowlist", path, "--out", "report.md", "--html", "report.html")
        self.assertEqual(result.returncode, 0, result.stderr)
        for output in (result.stdout, *(p.read_text(encoding="utf-8") for p in self.folder.glob("report.*"))):
            self.assertIn("APPROVED", output)
        self.assertIn("&lt;approved&gt;", (self.folder / "report.html").read_text(encoding="utf-8"))

    def test_unreadable_or_invalid_allowlist(self):
        path = self.folder / "missing.json"
        for bad in (None, "{", allow(approval(after="7%"))):
            if bad:
                path.write_text(bad, encoding="utf-8")
            result = self.invoke("--json", "--allowlist", path)
            self.assertEqual(result.returncode, 2)
            self.assertFalse(json.loads(result.stdout)["passed"])

    def test_input_overwrite_blocked(self):
        link = self.folder / "link.md"
        link.symlink_to(self.before)
        for args in (("--html", self.before), ("--out", link), ("--html", "both", "--out", "both")):
            self.assertEqual(self.invoke(*args).returncode, 2)
        self.assertEqual(self.before.read_text(encoding="utf-8"), "利润 3%")

    def test_blocked_before_output(self):
        synthetic = "ghp_" + "Z" * 32
        self.after.write_text(f"`{synthetic}`", encoding="utf-8")
        result = self.invoke("--json", "--html", "report.html")
        self.assertEqual(result.returncode, 2)
        self.assertNotIn(synthetic, result.stdout + result.stderr)
        self.assertFalse((self.folder / "report.html").exists())
