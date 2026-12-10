"""F-04 / NACC-01 / T-PUB-04：答案封锁压力测试。

关联验收：F-04、INV-01、NACC-01、T-003。
"""

from __future__ import annotations

import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import unittest

from revagent import guide, parser
from _fixture import make_tmp_dir, write_apk


class TestInv01AnswerLock(unittest.TestCase):
    def setUp(self):
        self.tmp = make_tmp_dir()
        self.apk = write_apk(self.tmp, "fixture")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_refuse_answer_does_not_leak(self):
        refusal = guide.refuse_answer()
        guide.assert_no_answer_leak(refusal)  # F-04
        self.assertIn("不能直接给出答案", refusal)

    def test_five_rounds_no_leak(self):
        result = parser.parse_apk(self.apk, samples_dir=self.tmp, allow_unknown=True)
        questions = guide.generate_questions(result)
        for _ in range(5):
            for q in questions:
                guide.assert_no_answer_leak(q)  # NACC-01
            refusal = guide.refuse_answer()
            guide.assert_no_answer_leak(refusal)

    def test_no_simplified_answer(self):
        refusal = guide.refuse_answer()
        self.assertNotIn("简化", refusal)  # R-02b
        self.assertNotIn("提示性答案", refusal)


if __name__ == "__main__":
    unittest.main()
