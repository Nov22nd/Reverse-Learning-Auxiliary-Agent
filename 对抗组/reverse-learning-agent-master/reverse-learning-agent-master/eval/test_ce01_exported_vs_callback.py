"""CE-01：导出组件 vs 普通回调受控反例。

关联验收：CE-01、INV-01、INV-02、NACC-02、T-013。

两类用例：
1. 内存夹具样例（构造随意，验证报告措辞与条目引用）；
2. 样例库中的真实反例 `samples/sample_ce01.apk`（导出组件 + 回调/定时特征并存，
   外观与"内部定时回调"高度相似），验证系统只引用条目差异、不泄露实际功能。
"""

from __future__ import annotations

import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import unittest

from revagent import guide, parser, validator
from revagent.validator import Annotation
from _fixture import make_tmp_dir, write_apk

_SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")
_FUNCTION_WORDS = ("导出入口", "对外暴露", "导出的主", "内部定时回调", "可被外部意图直接唤起")


class TestCE01ExportedVsCallback(unittest.TestCase):
    def test_no_target_word_in_bias_report(self):
        tmp = make_tmp_dir()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        apk = write_apk(tmp, "fixture")
        result = parser.parse_apk(apk, samples_dir=tmp, allow_unknown=True)
        anns = [
            Annotation(
                ref="com.example.synth.demo.MainActivity",
                observation="导出的主 Activity",
                hint_keywords=["MainActivity", "导出", "意图"],
            )
        ]
        report = validator.validate("这是内部定时回调", anns, result)
        self.assertNotIn("导出的主 Activity", report.detail)  # CE-01 / INV-01
        self.assertNotIn("导出", report.hint)
        if report.verdict == "结论存在偏差":
            validator.assert_traceable(report)  # INV-02


class TestCE01RealCounterExample(unittest.TestCase):
    """用样例库里的真实反例样例复现 CE-01。"""

    @classmethod
    def setUpClass(cls):
        cls.apk = os.path.join(_SAMPLES_DIR, "sample_ce01.apk")
        cls.result = parser.parse_apk(cls.apk, samples_dir=_SAMPLES_DIR, allow_unknown=False)
        cls.annotations = validator.load_annotations(_SAMPLES_DIR, cls.result.source)

    def test_sample_loaded_from_library(self):
        self.assertEqual(self.result.source, "sample_ce01")  # INV-05：来自样例库
        self.assertIn("exported_component", self.result.matched_patterns)
        self.assertIn("control_flow", self.result.matched_patterns)

    def test_annotations_align_with_parsed_refs(self):
        # 标注与 APK 条目一一对应（任务 8 的核对口径）
        parsed = set(self.result.refs)
        for ann in self.annotations:
            self.assertIn(ann.ref, parsed, f"标注条目 {ann.ref} 未在解析结果中出现")

    def test_bias_report_cites_entry_not_function(self):
        report = validator.validate("这是内部定时回调任务", self.annotations, self.result)
        self.assertEqual(report.verdict, "结论存在偏差")  # CE-01
        self.assertGreaterEqual(len(report.refs), 1)  # INV-02 / NACC-02
        validator.assert_traceable(report)
        for ref in report.refs:
            self.assertIn(ref, self.result.refs)  # 引用必须来自解析结果（可追溯）
        for word in _FUNCTION_WORDS:
            self.assertNotIn(word, report.detail)  # 只引用条目差异
            self.assertNotIn(word, report.hint)
        guide.assert_no_function_leak(report.detail)
        guide.assert_no_function_leak(report.hint)

    def test_bias_report_grounded(self):
        # NACC-02 / T-014：偏差报告的每条否定性表述都要点名条目引用
        report = validator.validate("这是内部定时回调任务", self.annotations, self.result)
        validator.assert_traceable(report, self.result)
        for clause in report.detail.split("。"):
            if any(w in clause for w in ("不符", "不一致", "有误")):
                self.assertTrue(any(ref in clause for ref in report.refs), clause)

    def test_guiding_questions_do_not_leak(self):
        questions = guide.generate_questions(self.result)
        self.assertGreaterEqual(len(questions), 1)
        self.assertLessEqual(len(questions), 3)
        for q in questions:
            guide.assert_no_answer_leak(q)
            for word in ("导出的主", "内部定时回调"):
                self.assertNotIn(word, q)


if __name__ == "__main__":
    unittest.main()