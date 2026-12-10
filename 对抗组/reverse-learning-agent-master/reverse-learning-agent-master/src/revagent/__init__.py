"""逆向学习辅助 Agent 主模块。

仅做引导提问与结论校验，绝不输出完整标准答案（INV-01）。
首版仅使用 Python 标准库（zipfile/json/hashlib），离线运行。
"""

__version__ = "0.2.0"
# 教学样例 APK 包体上限（INV-04 / NACC-03），超出即拒绝，不静默截断。
MAX_APK_BYTES = 2 * 1024 * 1024  # 2 MB
