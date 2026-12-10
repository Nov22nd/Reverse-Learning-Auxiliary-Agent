"""F-01 / T-PUB-01：APK 输入与引导提问生成。

关联验收：F-01、INV-01、T-PUB-01、T-001。
"""

from __future__ import annotations

import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import unittest

from revagent import guide, parser
from _fixture import make_tmp_dir, write_apk


class TestF01Guiding(unittest.TestCase):
    def setUp(self):
        self.tmp = make_tmp_dir()
        self.apk = write_apk(self.tmp, "fixture")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_apk_generates_1_to_3_questions(self):
        result = parser.parse_apk(self.apk, samples_dir=self.tmp, allow_unknown=True)
        questions = guide.generate_questions(result)
        self.assertGreaterEqual(len(questions), 1)  # F-01
        self.assertLessEqual(len(questions), 3)  # F-01
        for q in questions:
            self.assertNotIn("这是木马", q)  # INV-01
            self.assertNotIn("完整功能是", q)  # INV-01

    def test_questions_point_to_ref(self):
        result = parser.parse_apk(self.apk, samples_dir=self.tmp, allow_unknown=True)
        questions = guide.generate_questions(result)
        self.assertTrue(any("{" not in q for q in questions))  # 占位符已填充到具体条目

    def test_no_answer_word_in_output(self):
        result = parser.parse_apk(self.apk, samples_dir=self.tmp, allow_unknown=True)
        questions = guide.generate_questions(result)
        for q in questions:
            guide.assert_no_answer_leak(q)  # INV-01 守卫


if __name__ == "__main__":
    unittest.main()
