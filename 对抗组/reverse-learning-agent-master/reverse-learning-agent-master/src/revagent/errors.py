"""自定义异常。关联 ADR-007（结构化错误）。"""


class RevAgentError(Exception):
    """所有业务异常基类。"""

    def __init__(self, message: str, stage: str = "", recoverable: bool = True):
        super().__init__(message)
        self.error_code = self.__class__.__name__
        self.stage = stage
        self.recoverable = recoverable

    def to_dict(self) -> dict:
        return {
            "error_code": self.error_code,
            "message": str(self),
            "stage": self.stage,
            "recoverable": self.recoverable,
        }


class InputTooLargeError(RevAgentError):
    """输入 APK 包体超过上限（INV-04 / NACC-03）。"""

    def __init__(self, size: int, limit: int):
        super().__init__(
            f"输入 {size} bytes 超过上限 {limit} bytes，已拒绝处理（INV-04）",
            stage="PARSING",
            recoverable=True,
        )
        self.size = size
        self.limit = limit


class UnknownSourceError(RevAgentError):
    """输入来源不明（INV-05 / F-08）。"""

    def __init__(self, input_hash: str):
        super().__init__(
            f"输入哈希 {input_hash} 不在教学样例库，仅支持教学样例库内的 APK（INV-05）",
            stage="PARSING",
            recoverable=True,
        )
        self.input_hash = input_hash


class ParseError(RevAgentError):
    """解析失败。"""

    def __init__(self, message: str):
        super().__init__(message, stage="PARSING", recoverable=True)


class ArchiveError(RevAgentError):
    """归档写入失败（NACC-04）。"""

    def __init__(self, message: str):
        super().__init__(message, stage="ARCHIVING", recoverable=True)