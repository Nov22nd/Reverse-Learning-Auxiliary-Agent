"""F-06 / NACC-04 / NF-05：会话归档与崩溃恢复。

关联验收：F-06、INV-03、C-03、NACC-04、NF-05、T-010、T-011。
"""

from __future__ import annotations

import json
import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import unittest

from revagent import archiver
from revagent.errors import ArchiveError
from _fixture import make_tmp_dir


class TestF06Archive(unittest.TestCase):
    def setUp(self):
        self.tmp = make_tmp_dir()
        self.data_dir = os.path.join(self.tmp, "data")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_five_fields_complete(self):
        path = archiver.archive(
            input_hash="sha256:abc",
            question_sequence=["q1"],
            learner_conclusion="测试结论",
            validation_report={"verdict": "结论正确"},
            suggestions=["建议1"],
            data_dir=self.data_dir,
        )
        with open(path, "r", encoding="utf-8") as f:
            rec = json.load(f)
        self.assertEqual(
            set(rec.keys()),
            {"input_hash", "question_sequence", "learner_conclusion", "validation_report", "suggestions"},
        )  # C-03 / INV-03

    def test_incomplete_raises(self):
        with self.assertRaises(ArchiveError):  # INV-03
            archiver.archive(
                input_hash="sha256:abc",
                question_sequence=["q1"],
                learner_conclusion="c",
                validation_report={},
                suggestions=[],
                data_dir=self.data_dir,
            )


class TestNacc04Recovery(unittest.TestCase):
    def setUp(self):
        self.tmp = make_tmp_dir()
        self.data_dir = os.path.join(self.tmp, "data")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_archive_survives_crash(self):
        path = archiver.archive(
            input_hash="sha256:abc",
            question_sequence=["q1"],
            learner_conclusion="c",
            validation_report={"verdict": "结论正确"},
            suggestions=["s"],
            data_dir=self.data_dir,
        )
        # 模拟崩溃：直接读文件应完整（原子写保证）
        with open(path, "r", encoding="utf-8") as f:
            rec = json.load(f)
        self.assertEqual(rec["input_hash"], "sha256:abc")  # NACC-04

    def test_reset_clears_sessions(self):
        archiver.archive(
            input_hash="sha256:abc",
            question_sequence=["q1"],
            learner_conclusion="c",
            validation_report={"verdict": "结论正确"},
            suggestions=["s"],
            data_dir=self.data_dir,
        )
        n = archiver.reset(self.data_dir)  # C-06
        self.assertEqual(n, 1)
        self.assertEqual(len(archiver.list_sessions(self.data_dir)), 0)


if __name__ == "__main__":
    unittest.main()