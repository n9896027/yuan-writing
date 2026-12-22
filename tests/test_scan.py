import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/yuan-writing/scripts"
sys.path.insert(0, str(SCRIPTS))
from prose_scan import format_human_report, scan_text


class TestScan(unittest.TestCase):
    def rules(self, text):
        return [h["rule"] for h in scan_text(text)["hits"]]

    def test_score_clean_and_empty(self):
        for text in ("", "请求超时，请重试。", "Retry after 10 seconds.", "`delve`"):
            with self.subTest(text=text):
                result = scan_text(text)
                self.assertEqual(result["score"], 10.0)
                self.assertEqual(result["score_display"], "10.0 / 10")
                self.assertEqual(result["line_stats"], [])

    def test_score_weighting(self):
        result = scan_text("一句话总结：赋能。")
        self.assertEqual(result["score"], 8.7)
        self.assertIn("8.7 / 10", format_human_report("draft", result, 0))
        self.assertEqual(result["line_stats"], [{"line": 1, "A": 1, "B": 1, "total": 2}])

    def test_numeric_score_tenths(self):
        for n in range(15):
            result = scan_text("一句话总结：" * n + "赋能")
            self.assertEqual(str(result["score"]) + " / 10", result["score_display"])

    def test_score_floor(self):
        self.assertEqual(scan_text("赋能" * 80)["score_display"], "0.0 / 10")

    def test_score_length_normalization(self):
        self.assertEqual(scan_text("赋能" * 4 + "文" * 1992)["score"], 9.0)

    def test_positions_and_actions(self):
        text = "`delve` 赋能，赋能。\n> seamless—\n用SeAmLeSs操作。"
        result = scan_text(text)
        self.assertEqual([s["total"] for s in result["line_stats"]], [2, 1])
        self.assertEqual([(h["line"], h["column"]) for h in result["hits"]], [(1, 9), (1, 12), (3, 2)])
        for h in result["hits"]:
            self.assertTrue(h["suggestion"])
            self.assertNotIn("delve", h["context"])
            self.assertTrue(text.splitlines()[h["line"] - 1][h["column"] - 1:].startswith(h["match"]))

    def test_quote_and_code_exclusions(self):
        noise = "——delve——赋能——"
        for region in (f"> {noise}", f"   > > {noise}", f"<blockquote>\n{noise}\n</blockquote>",
                       f"    {noise}", f"\t{noise}", f"<code>{noise}</code>", f"`{noise}`",
                       f"``{noise} `x`\n{noise}``", f"```{noise}```", f"~~~py\n{noise}\n~~~",
                       f"````\n```\n{noise}\n~~~\n{noise}\n````", f"> ```\n> {noise}\n> ```"):
            with self.subTest(region=region):
                result = scan_text(region + "\n有效。")
                self.assertEqual(result["hits"], [])
                self.assertEqual(result["fingerprints"]["dash_count"], 0)
                self.assertEqual(result["stats"]["cjk_chars"], 2)
                self.assertEqual(result["stats"]["en_words"], 0)

    def test_unclosed_fence(self):
        self.assertEqual(self.rules("~~~\n```\ndelve——赋能——"), [])

    def test_matched_fence_resumes_scan(self):
        self.assertEqual(scan_text("```\n> text\n```\n赋能")["hits"][0]["line"], 4)

    def test_other_markdown_exclusions(self):
        self.assertEqual(self.rules("---\ntitle: delve\n---\n|赋能|\n<!--delve-->\n"
                                    "[文](doc/delve)\nhttps://example.org/delve。"), [])

    def test_no_bridging_inline_code(self):
        self.assertEqual(self.rules("不是`foo`，而是文件。del`x`ve"), [])

    def test_connector_spans_and_resets(self):
        result = scan_text("此外，甲。\n\nMoreover, B.\n\n与此同时，丙。\n\n# 标题\n\n此外，丁。")
        self.assertEqual(result["fingerprints"]["max_para_connector_chain"], 3)
        self.assertEqual([h["line"] for h in result["hits"]], [1, 3, 5])

    def test_sentence_chain(self):
        self.assertEqual(self.rules("此外，甲。此外，乙。更重要的是，丙。"), ["A4_connector_chain"] * 3)
        self.assertEqual(self.rules("Moreover, x. Additionally, y. Furthermore, z."), ["A4_connector_chain"] * 3)

    def test_steps_and_rephrasing(self):
        self.assertEqual(self.rules("首先，取样。其次，称重。最后，记录。\n换句话说，先取样。\n此外，需复测。"), [])

    def test_zh_templates(self):
        for text in ("在这个瞬息万变的时代，", "让我们携手努力。", "随着技术快速发展，", "賦能團隊。"):
            with self.subTest(text=text):
                self.assertTrue(self.rules(text))

    def test_translationese(self):
        for text in ("故障是由缓存所导致的。", "在不重启的情况下", "值得一提的是", "due to the fact that"):
            with self.subTest(text=text):
                self.assertIn("B7_translationese", self.rules(text))

    def test_slop_phrases(self):
        for text in ("In today’s ever-evolving world", "Unlock the full potential",
                     "It is worth noting that", "a game-changer", "Let’s dive into the details"):
            with self.subTest(text=text):
                self.assertTrue(self.rules(text))

    def test_literal_terms(self):
        self.assertEqual(self.rules("闭环控制使用稀疏矩阵。检查心智模型。Click Unlock to navigate. "
                                    "Measure financial leverage. test_seamless()"), [])

    def test_explanatory_dashes(self):
        self.assertEqual(self.rules("原因——超时。"), [])
        self.assertEqual(self.rules("Aborted—retry later."), [])
        self.assertEqual(self.rules("数据——尚未复核——仅供参考。"), [])

    def test_dash_boundary(self):
        result = scan_text("甲——\n" * 3 + "乙" * 1497)
        self.assertEqual(result["fingerprints"]["dash_per_1k"], 2.0)
        self.assertEqual(result["hits"], [])
        self.assertEqual(self.rules("甲——乙\n丙——丁\n戊——己"), ["B8_dash_cluster"] * 3)

    def test_local_dash_cluster(self):
        self.assertEqual(self.rules("甲——乙——丙——丁\n" + "字" * 2000), ["B8_dash_cluster"] * 3)
        self.assertEqual(self.rules("x—y—z"), ["B8_dash_cluster"] * 2)

    def test_human_and_json_cli(self):
        for extra in ([], ["--json"]):
            proc = subprocess.run([sys.executable, str(SCRIPTS / "prose_scan.py"), "-", *extra],
                                  input="一句话总结：赋能。", text=True, capture_output=True, check=True)
            self.assertIn("8.7 / 10", proc.stdout)
            if extra:
                self.assertEqual(json.loads(proc.stdout)["score"], 8.7)
            else:
                self.assertIn("第 1 行第 7 列", proc.stdout)
                self.assertIn("建议", proc.stdout)

    def test_preflight_before_protected_regions(self):
        synthetic = "ghp_" + "X" * 30
        result = scan_text(f"> `example [REDACTED] {synthetic}`")
        self.assertEqual(result["status"], "blocked_secret")
        self.assertNotIn("score", result)
        self.assertNotIn(synthetic, str(result))
