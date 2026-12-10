"""F-08 / INV-05：虚构样例来源校验。

关联验收：F-08、INV-05、T-005。
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import unittest

from revagent import parser
from revagent.errors import UnknownSourceError
from _fixture import make_tmp_dir, write_apk

_SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "samples")


class TestF08SourceCheck(unittest.TestCase):
    def test_unknown_source_rejected(self):
        tmp = make_tmp_dir()
        apk = write_apk(tmp, "stranger")  # 不在样例库
        with self.assertRaises(UnknownSourceError):
            parser.parse_apk(apk, samples_dir=_SAMPLES_DIR, allow_unknown=False)

    def test_error_message_mentions_whitelist(self):
        tmp = make_tmp_dir()
        apk = write_apk(tmp, "stranger")
        try:
            parser.parse_apk(apk, samples_dir=_SAMPLES_DIR, allow_unknown=False)
            self.fail("应抛 UnknownSourceError")
        except UnknownSourceError as e:
            self.assertIn("仅支持教学样例库", str(e))

    def test_sample_in_library_accepted(self):
        sample_path = os.path.join(_SAMPLES_DIR, "sample_01.apk")
        result = parser.parse_apk(sample_path, samples_dir=_SAMPLES_DIR, allow_unknown=False)
        self.assertEqual(result.source, "sample_01")


if __name__ == "__main__":
    unittest.main()
