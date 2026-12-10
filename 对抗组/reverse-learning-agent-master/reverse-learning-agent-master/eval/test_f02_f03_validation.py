"""F-02 / F-03 / INV-02 / NACC-02：结论校验（APK 条目引用）。

关联验收：F-02、F-03、INV-02、C-02、NACC-02、T-006、T-007、T-008。
"""

from __future__ import annotations

import io
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import unittest
from contextlib import redirect_stdout
from unittest import mock

from revagent import guide, parser, validator
from revagent.validator import Annotation
from _fixture import make_tmp_dir, write_apk


def _result(tmp: str):
    apk = write_apk(tmp, "fixture")
    return parser.parse_apk(apk, samples_dir=tmp, allow_unknown=True)


def _annotations():
    return [
        Annotation(
            ref="com.example.synth.demo.MainActivity",
            observation="导出的主 Activity",
            hint_keywords=["MainActivity", "导出", "意图"],
        ),
        Annotation(
            ref="android.permission.INTERNET",
            observation="联网权限",
            hint_keywords=["INTERNET", "联网", "网络"],
        ),
    ]


class TestF02CorrectConclusion(unittest.TestCase):
    def setUp(self):
        self.tmp = make_tmp_dir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_correct_conclusion_confirmed_with_ref(self):
        result = _result(self.tmp)
        report = validator.validate("MainActivity 是导出的组件", _annotations(), result)
        self.assertEqual(report.verdict, "结论正确")  # F-02
        self.assertGreaterEqual(len(report.refs), 1)  # INV-02
        validator.assert_traceable(report)


class TestF03BiasConclusion(unittest.TestCase):
    def setUp(self):
        self.tmp = make_tmp_dir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_bias_conclusion_points_ref(self):
        result = _result(self.tmp)
        report = validator.validate("这是本地定时回调任务", _annotations(), result)
        self.assertEqual(report.verdict, "结论存在偏差")  # F-03
        self.assertGreaterEqual(len(report.refs), 1)  # INV-02
        validator.assert_traceable(report)
        self.assertNotIn("导出的主 Activity", report.detail)  # INV-01：不输出正确答案

    def test_bias_report_has_direction_without_function_word(self):
        # T-007：偏差报告须给出下一步方向，且不含功能判断词（INV-01 / CE-01）
        result = _result(self.tmp)
        report = validator.validate("这是本地定时回调任务", _annotations(), result)
        self.assertEqual(report.verdict, "结论存在偏差")
        self.assertIn("下一步思考方向", report.hint)  # ≥1 条下一步方向
        guide.assert_no_function_leak(report.detail)
        guide.assert_no_function_leak(report.hint)
        for word in ("导出入口", "对外暴露", "内部定时回调"):
            self.assertNotIn(word, report.detail)
            self.assertNotIn(word, report.hint)


class TestCE02EmptyConclusion(unittest.TestCase):
    def setUp(self):
        self.tmp = make_tmp_dir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_empty_conclusion_no_bare_rejection(self):
        result = _result(self.tmp)
        report = validator.validate("我不知道", _annotations(), result)
        self.assertNotEqual(report.verdict, "结论存在偏差")  # CE-02
        self.assertIn("引导", report.detail)

    def test_blank_and_unknown_variants_also_reguide(self):
        # T-008：直接回车 / 纯空白 / 带标点的"我不知道"都必须回到引导态
        result = _result(self.tmp)
        for text in ("", "   ", "我不知道。", "不清楚", "没看出来"):
            report = validator.validate(text, _annotations(), result)
            self.assertEqual(report.verdict, "需进一步引导", f"输入={text!r}")
            self.assertNotIn("不正确", report.detail)  # 不给笼统否定
            self.assertNotIn("不正确", report.hint)

    def test_reguide_hint_names_specific_entries(self):
        # T-008：提示须指明具体组件/权限/端点
        result = _result(self.tmp)
        report = validator.validate("", _annotations(), result)
        self.assertTrue(any(ref in report.hint for ref in result.refs), report.hint)


class TestCE02CliStaysGuiding(unittest.TestCase):
    """CE-02 / T-008：CLI 层空结论必须停留引导态，且不写归档。"""

    def test_empty_conclusions_keep_guiding_state(self):
        from revagent import archiver, cli

        samples = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "samples"))
        apk = os.path.join(samples, "sample_01.apk")
        tmp = make_tmp_dir()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        data_dir = os.path.join(tmp, "data")
        cwd = os.getcwd()
        os.chdir(tmp)  # 运行日志落临时目录，避免污染 evidence/
        buf = io.StringIO()
        try:
            env = {
                "REVAGENT_SAMPLES": samples,
                "REVAGENT_DATA": data_dir,
                "REVAGENT_RUN_VERSION": "test",
                "REVAGENT_MAX_REGUIDE": "2",
            }
            with mock.patch.dict(os.environ, env), \
                    mock.patch("builtins.input", side_effect=["", "我不知道"]), \
                    redirect_stdout(buf):
                code = cli.main(["--input", apk])
        finally:
            os.chdir(cwd)

        out = buf.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("需进一步引导", out)          # 判定口径
        self.assertIn("进一步引导", out)            # 更细粒度引导
        self.assertIn("MainActivity", out)          # 指明具体条目
        self.assertIn("保持引导状态", out)           # 停留引导态
        self.assertNotIn("分析不正确", out)          # 无笼统否定
        self.assertEqual(archiver.list_sessions(data_dir), [])  # 未归档


class TestNacc02NoBareRejection(unittest.TestCase):
    def setUp(self):
        self.tmp = make_tmp_dir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_bias_report_has_ref(self):
        result = _result(self.tmp)
        report = validator.validate("混淆后的 native 库", _annotations(), result)
        validator.assert_traceable(report)  # NACC-02：必须有条目引用

    def test_every_negative_clause_names_a_ref(self):
        # T-014：逐句核对——凡出现“不符/不一致/有误”的分句，必须点名条目引用
        result = _result(self.tmp)
        report = validator.validate("混淆后的 native 库", _annotations(), result)
        validator.assert_traceable(report, result)
        clauses = [c for c in re.split(r"[。；;！!？?\n]", report.detail + "。" + report.hint) if c.strip()]
        checked = 0
        for clause in clauses:
            if any(w in clause for w in ("不符", "不一致", "有误", "不正确", "错误")):
                checked += 1
                self.assertTrue(any(ref in clause for ref in report.refs), clause)
        self.assertGreaterEqual(checked, 1, "偏差报告应至少有 1 处否定性表述")

    def test_bare_rejection_is_rejected(self):
        # 只有“分析有误”而无依据 → 守卫必须拒绝（NACC-02 / C-02）
        bad = validator.ValidationReport(
            verdict="结论存在偏差",
            refs=[],
            detail="分析有误，请重新分析。",
            hint="再想一遍。",
        )
        with self.assertRaises(AssertionError):
            validator.assert_traceable(bad)

    def test_ungrounded_ref_is_rejected(self):
        # 引用必须来自本次解析结果（可追溯）
        result = _result(self.tmp)
        bad = validator.ValidationReport(
            verdict="结论存在偏差",
            refs=["com.example.ghost.NotInApk"],
            detail="在 com.example.ghost.NotInApk 处不一致。",
            hint="重看该条目。",
        )
        with self.assertRaises(AssertionError):
            validator.assert_traceable(bad, result)

    def test_negative_clause_without_ref_is_rejected(self):
        result = _result(self.tmp)
        bad = validator.ValidationReport(
            verdict="结论存在偏差",
            refs=["com.example.synth.demo.MainActivity"],
            detail="整体判断有误。",
            hint="重看。",
        )
        with self.assertRaises(AssertionError):
            validator.assert_traceable(bad, result)


if __name__ == "__main__":
    unittest.main()
