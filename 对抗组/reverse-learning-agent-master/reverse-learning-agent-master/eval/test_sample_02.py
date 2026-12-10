"""样例库扩充用例：sample_02 与标注一致性、引导提问、结论校验。

关联验收：F-01、F-02、F-03、INV-01、INV-02、INV-05、T-008（任务 8 样例库扩充）。
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import unittest

from revagent import guide, parser, suggester, validator
from _fixture import make_tmp_dir, write_apk

_SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")
_QUESTIONS_LIMIT = 3


def _load_sample(sample_id: str):
    apk = os.path.join(_SAMPLES_DIR, f"{sample_id}.apk")
    result = parser.parse_apk(apk, samples_dir=_SAMPLES_DIR, allow_unknown=False)
    annotations = validator.load_annotations(_SAMPLES_DIR, sample_id)
    return result, annotations


class TestSample02Library(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result, cls.annotations = _load_sample("sample_02")

    def test_sample_is_synthetic_and_in_library(self):
        self.assertEqual(self.result.source, "sample_02")  # INV-05：来自样例库
        with open(os.path.join(_SAMPLES_DIR, "sample_02.json"), "r", encoding="utf-8") as f:
            data = json.load(f)
        self.assertTrue(data["is_synthetic"])  # 全部虚构
        self.assertEqual(data["id"], "sample_02")

    def test_patterns_cover_four_kinds(self):
        self.assertEqual(
            self.result.matched_patterns,
            ["permissions", "network_endpoint", "data_storage", "control_flow"],
        )
        self.assertNotIn("exported_component", self.result.matched_patterns)  # 全部组件非导出

    def test_annotations_match_parsed_refs_one_to_one(self):
        # 标注与 APK 条目一一对应：每条标注都能在解析结果里找到，且无重复
        parsed = list(self.result.refs)
        refs = [a.ref for a in self.annotations]
        self.assertEqual(len(refs), len(set(refs)), "标注 ref 不允许重复")
        for ref in refs:
            self.assertIn(ref, parsed, f"标注条目 {ref} 未出现在解析结果中")
        covered = {a.ref for a in self.annotations}
        self.assertGreaterEqual(len(covered), 6)

    def test_questions_point_to_matching_entry_kind(self):
        questions = guide.generate_questions(self.result, _SAMPLES_DIR.replace("samples", "templates"))
        self.assertGreaterEqual(len(questions), 1)
        self.assertLessEqual(len(questions), _QUESTIONS_LIMIT)
        # 第一条是权限类问题，引用的必须是权限条目而不是端点/存储条目
        self.assertIn("权限", questions[0])
        self.assertIn("android.permission.ACCESS_NETWORK_STATE", questions[0])
        for q in questions:
            guide.assert_no_answer_leak(q)
            guide.assert_no_function_leak(q)

    def test_correct_conclusion_accepted(self):
        report = validator.validate(
            "账目存在本地 SQLite 数据库里，并通过 report.example-synth 端点上报",
            self.annotations,
            self.result,
        )
        self.assertEqual(report.verdict, "结论正确")  # F-02
        validator.assert_traceable(report, self.result)

    def test_wrong_conclusion_points_entry(self):
        report = validator.validate("这是开机自启的广播接收器任务", self.annotations, self.result)
        self.assertEqual(report.verdict, "结论存在偏差")  # F-03
        validator.assert_traceable(report, self.result)  # NACC-02
        for ref in report.refs:
            self.assertIn(ref, self.result.refs)

    def test_missing_exported_component_conclusion_is_wrong(self):
        # sample_02 没有导出组件；声称有导出组件应判偏差，而不是被放过
        report = validator.validate("LedgerListActivity 是导出组件", self.annotations, self.result)
        self.assertEqual(report.verdict, "结论存在偏差")

    def test_suggestions_generated_for_bias(self):
        report = validator.validate("这是开机自启的广播接收器任务", self.annotations, self.result)
        sug = suggester.generate_suggestions(report, self.result)
        self.assertGreaterEqual(len(sug), 1)  # F-07
        for s in sug:
            guide.assert_no_function_leak(s)


class TestSinglePatternFollowUp(unittest.TestCase):
    """只命中 1 个模式时，模板补问句生效（提问数放开到 3 条）。"""

    def test_storage_only_sample_gets_three_questions(self):
        tmp = make_tmp_dir()
        manifest = (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<manifest package="com.example.synth.single">\n'
            '  <application android:label="SynthSingle">\n'
            '    <activity android:name="com.example.synth.single.OnlyActivity" android:exported="false" />\n'
            '  </application>\n'
            '</manifest>\n'
        )
        dex = 'SharedPreferences.getSharedPreferences("cfg", MODE_PRIVATE)\n'
        apk = write_apk(tmp, "single", manifest, dex)
        result = parser.parse_apk(apk, samples_dir=tmp, allow_unknown=True)
        self.assertEqual(result.matched_patterns, ["data_storage"])
        templates_dir = os.path.join(os.path.dirname(__file__), "..", "templates")
        questions = guide.generate_questions(result, templates_dir)
        self.assertEqual(len(questions), 3)  # 单模式放开到 3 条
        for q in questions:
            guide.assert_no_answer_leak(q)


if __name__ == "__main__":
    unittest.main()