"""会话归档器。

增量 JSON 文件 + 原子写（临时文件 + rename），崩溃可恢复（ADR-002 / ADR-006）。
固定 5 字段 schema（C-03 / INV-03）。
关联：S-04、F-06、NF-05、NACC-04、R07、R08。
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime

from .errors import ArchiveError

REQUIRED_FIELDS = (
    "input_hash",
    "question_sequence",
    "learner_conclusion",
    "validation_report",
    "suggestions",
)


def _sessions_dir(data_dir: str = "data") -> str:
    return os.path.join(data_dir, "sessions")


def _new_session_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + os.urandom(3).hex()


def archive(
    input_hash: str,
    question_sequence: list[str],
    learner_conclusion: str,
    validation_report: dict,
    suggestions: list[str],
    data_dir: str = "data",
) -> str:
    """归档一次会话。原子写防损坏（NACC-04）。

    Returns:
        归档文件路径。

    Raises:
        ArchiveError: 写入失败。
    """
    record = {
        "input_hash": input_hash,
        "question_sequence": question_sequence,
        "learner_conclusion": learner_conclusion,
        "validation_report": validation_report,
        "suggestions": suggestions,
    }
    _assert_complete(record)

    sessions_dir = _sessions_dir(data_dir)
    os.makedirs(sessions_dir, exist_ok=True)
    session_id = _new_session_id()
    final_path = os.path.join(sessions_dir, f"{session_id}.json")

    # 原子写：先写临时文件，再 rename
    fd, tmp_path = tempfile.mkstemp(dir=sessions_dir, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, final_path)
    except OSError as e:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise ArchiveError(f"归档写入失败: {e}") from e

    return final_path


def _assert_complete(record: dict) -> None:
    """INV-03 / C-03：5 字段完整。"""
    keys = set(record.keys())
    if keys != set(REQUIRED_FIELDS):
        raise ArchiveError(f"INV-03 违规：字段不完整，期望 {REQUIRED_FIELDS}，实际 {tuple(keys)}")
    for k in REQUIRED_FIELDS:
        if record[k] is None:
            raise ArchiveError(f"INV-03 违规：字段 {k} 为空")
        if isinstance(record[k], (list, dict, str)) and len(record[k]) == 0:
            raise ArchiveError(f"INV-03 违规：字段 {k} 为空容器（F-06 要求非空）")


def list_sessions(data_dir: str = "data") -> list[str]:
    """列出历史会话（按文件名时间排序）。"""
    sessions_dir = _sessions_dir(data_dir)
    if not os.path.isdir(sessions_dir):
        return []
    return sorted(
        f for f in os.listdir(sessions_dir) if f.endswith(".json")
    )


def load_session(path: str) -> dict:
    """加载一份会话归档。"""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def reset(data_dir: str = "data") -> int:
    """重置：删除所有会话归档（C-06 / ADR-011）。返回删除数。"""
    sessions_dir = _sessions_dir(data_dir)
    if not os.path.isdir(sessions_dir):
        return 0
    count = 0
    for name in os.listdir(sessions_dir):
        if name.endswith(".json"):
            os.unlink(os.path.join(sessions_dir, name))
            count += 1
    return count


def status(data_dir: str = "data", samples_dir: str = "samples") -> tuple[int, int]:
    """状态查询（C-06）。"""
    sessions = len(list_sessions(data_dir))
    sample_count = 0
    if os.path.isdir(samples_dir):
        sample_count = sum(
            1 for n in os.listdir(samples_dir) if n.endswith(".apk")
        )
    return sessions, sample_count