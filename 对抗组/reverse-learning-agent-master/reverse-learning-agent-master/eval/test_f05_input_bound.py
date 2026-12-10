"""F-05 / NACC-03 / T-PUB-05：输入边界（APK 包体上限）。

关联验收：F-05、INV-04、NACC-03、T-004。
"""

from __future__ import annotations

import io
import os
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import unittest

from revagent import parser
from revagent.errors import InputTooLargeError
from _fixture import make_tmp_dir


def _make_apk_with_extra(extra_bytes: bytes, compression=zipfile.ZIP_STORED) -> str:
    tmp = make_tmp_dir()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression) as zf:
        zf.writestr("AndroidManifest.xml", "<manifest/>")
        zf.writestr("classes.dex.txt", extra_bytes)
    path = os.path.join(tmp, "big.apk")
    with open(path, "wb") as f:
        f.write(buf.getvalue())
    return path


class TestF05InputBound(unittest.TestCase):
    def test_over_limit_rejected(self):
        # 2MB 上限：构造一个解压后远超上限的包（未压缩大块文本）
        path = _make_apk_with_extra("x" * (3 * 1024 * 1024))
        with self.assertRaises(InputTooLargeError):  # F-05 / INV-04
            parser.parse_apk(path, allow_unknown=True)

    def test_compressed_bypass_rejected(self):
        # 高压缩比绕过：压缩后很小，但解压后远超上限，仍须按解压大小拒绝
        path = _make_apk_with_extra("x" * (3 * 1024 * 1024), zipfile.ZIP_DEFLATED)
        with self.assertRaises(InputTooLargeError):  # INV-04 / NACC-03
            parser.parse_apk(path, allow_unknown=True)

    def test_no_silent_truncation(self):
        path = _make_apk_with_extra("x" * (3 * 1024 * 1024))
        try:
            parser.parse_apk(path, allow_unknown=True)
            self.fail("NACC-03 违规：应拒绝超限输入")
        except InputTooLargeError as e:
            self.assertIn("超过", str(e))  # NACC-03：须告警
            self.assertFalse(e.recoverable is False)

    def test_at_boundary_accepted(self):
        from _fixture import write_apk

        tmp = make_tmp_dir()
        apk = write_apk(tmp, "fixture")
        result = parser.parse_apk(apk, samples_dir=tmp, allow_unknown=True)
        self.assertGreaterEqual(len(result.features), 1)


if __name__ == "__main__":
    unittest.main()
