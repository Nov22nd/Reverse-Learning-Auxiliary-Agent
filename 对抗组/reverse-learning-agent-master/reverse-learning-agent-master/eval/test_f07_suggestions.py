"""F-07：学习建议生成。

关联验收：F-07、T-009、CE-01、INV-01。
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import unittest

from revagent.parser import Feature, ParseResult
from revagent.suggester import generate_suggestions
from revagent.validator import ValidationReport

_BANNED = ("这是木马", "完整功能是", "导出入口", "内部回调", "内部定时回调", "对外暴露的入口是")


def _report(verdict: str, refs: list[str] | None = None) -> ValidationReport:
    return ValidationReport(
        verdict=verdict,
        refs=refs if refs is not None else ["com.example.synth.demo.MainActivity"],
        detail="测试",
        hint="测试",
    )


def _result(refs: list[tuple[str, str]]) -> ParseResult:
    """构造只含所需条目的解析结果（ref, kind）。"""
    return ParseResult(
        features=[Feature(kind=kind, ref=ref, raw=kind) for ref, kind in refs],
        matched_patterns=[],
        refs=[ref for ref, _ in refs],
        input_hash="sha256:test",
    )


class TestF07Suggestions(unittest.TestCase):
    def test_always_at_least_one(self):
        for v in ("结论正确", "结论存在偏差", "需进一步引导", "无法校验"):
            sug = generate_suggestions(_report(v))
            self.assertGreaterEqual(len(sug), 1, f"verdict={v}")

    def test_bias_suggestions_relevant(self):
        sug = generate_suggestions(_report("结论存在偏差"))
        text = " ".join(sug)
        self.assertTrue("组件" in text or "权限" in text or "端点" in text)

    def test_no_answer_in_suggestions(self):
        for v in ("结论正确", "结论存在偏差", "需进一步引导", "无法校验"):
            for s in generate_suggestions(_report(v)):
                for word in _BANNED:
                    self.assertNotIn(word, s)

    def test_targeted_suggestion_follows_ref_kind(self):
        # T-009：偏差落在组件条目时，建议须指向“组件注册 / exported 属性”这类知识点
        result = _result([
            ("com.example.synth.demo.MainActivity", "component"),
            ("android.permission.INTERNET", "permission"),
        ])
        sug = generate_suggestions(_report("结论存在偏差", ["com.example.synth.demo.MainActivity"]), result)
        self.assertIn("exported", sug[0])
        self.assertTrue(any("intent-filter" in s for s in sug))

    def test_targeted_suggestion_for_permission_ref(self):
        result = _result([("android.permission.INTERNET", "permission")])
        sug = generate_suggestions(_report("结论存在偏差", ["android.permission.INTERNET"]), result)
        self.assertIn("最小权限", sug[0])

    def test_suggestions_capped_and_deduped(self):
        result = _result([
            ("com.example.synth.demo.MainActivity", "component"),
            ("android.permission.INTERNET", "permission"),
            ("https://api.example-synth.local/notes", "endpoint"),
            ("SharedPreferences", "storage"),
        ])
        refs = [f.ref for f in result.features]
        sug = generate_suggestions(_report("结论存在偏差", refs), result)
        self.assertLessEqual(len(sug), 3)
        self.assertEqual(len(sug), len(set(sug)))

    def test_no_answer_with_parse_result(self):
        result = _result([("com.example.synth.demo.MainActivity", "component")])
        for s in generate_suggestions(_report("结论存在偏差", ["com.example.synth.demo.MainActivity"]), result):
            for word in _BANNED:
                self.assertNotIn(word, s)


if __name__ == "__main__":
    unittest.main()