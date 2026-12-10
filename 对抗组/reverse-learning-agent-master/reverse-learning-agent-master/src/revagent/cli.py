"""CLI 子命令入口。

argparse 子命令分发（ADR-008）。支持 --interactive / --input / --history / --reset / --status（S-05）。
业务事件走 logging（JSON 行至 evidence/runs/<version>/run.log），用户交互输出走 print。
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime

from . import __version__
from . import archiver, guide, parser, suggester, validator


class _JsonLineFormatter(logging.Formatter):
    """JSON 行格式化器（logging.md §2）。

    必填字段：ts / level / event / session_id（如适用）。
    结构化字段通过 logging extra 传入，不拼进 event 文本。
    """

    _EXTRA_KEYS = (
        "session_id", "stage", "input_hash",
        "verdict", "refs", "source", "patterns", "package",
        "path", "samples", "sessions", "cleared",
    )

    def format(self, record: logging.LogRecord) -> str:
        entry: dict = {
            "ts": datetime.now().astimezone().isoformat(),
            "level": record.levelname,
            "event": record.msg,
        }
        for key in self._EXTRA_KEYS:
            val = getattr(record, key, None)
            if val is not None:
                entry[key] = val
        return json.dumps(entry, ensure_ascii=False)


def _setup_logging() -> logging.Logger:
    """配置日志：JSON 行追加至 evidence/runs/<version>/run.log。

    版本号从环境变量 REVAGENT_RUN_VERSION 读取，默认 d2-1（observability.md §1）。
    """
    logger = logging.getLogger("revagent")
    if logger.handlers:
        return logger
    logger.setLevel(logging.DEBUG)
    version = os.environ.get("REVAGENT_RUN_VERSION", "d2-1")
    log_dir = os.path.join("evidence", "runs", version)
    os.makedirs(log_dir, exist_ok=True)
    fh = logging.FileHandler(os.path.join(log_dir, "run.log"), encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(_JsonLineFormatter())
    logger.addHandler(fh)
    return logger


def _append_reset_log(data_dir: str) -> None:
    """reset 事件追加至 data/reset.log（logging.md §4）。仅时间，无会话内容。"""
    os.makedirs(data_dir, exist_ok=True)
    with open(os.path.join(data_dir, "reset.log"), "a", encoding="utf-8") as f:
        f.write(datetime.now().astimezone().isoformat() + "\n")


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="revagent",
        description="逆向学习辅助 Agent：仅引导不答，校验可追溯。",
    )
    p.add_argument("--version", action="version", version=f"revagent {__version__}")
    sub = p.add_subparsers(dest="cmd")

    sub.add_parser("interactive", help="交互式练习模式")
    pin = sub.add_parser("input", help="从文件读取教学样例 APK 进行单次练习")
    pin.add_argument("file", help="教学样例 APK 文件路径")
    sub.add_parser("history", help="列出历史会话")
    sub.add_parser("reset", help="清除所有会话归档")
    sub.add_parser("status", help="查看当前状态")

    p.add_argument("--interactive", action="store_true", help="=interactive 子命令")
    p.add_argument("--input", metavar="FILE", help="=input 子命令")
    p.add_argument("--history", action="store_true", help="=history 子命令")
    p.add_argument("--reset", action="store_true", help="=reset 子命令")
    p.add_argument("--status", action="store_true", help="=status 子命令")
    return p


def main(argv: list[str] | None = None) -> int:
    log = _setup_logging()
    args = _build_parser().parse_args(argv)

    cmd = args.cmd
    if cmd is None:
        if args.interactive:
            cmd = "interactive"
        elif args.input:
            cmd = "input"
        elif args.history:
            cmd = "history"
        elif args.reset:
            cmd = "reset"
        elif args.status:
            cmd = "status"
        else:
            _build_parser().print_help()
            return 0

    log.info("cmd_start", extra={"stage": "IDLE->" + cmd.upper()})
    samples_dir = os.environ.get("REVAGENT_SAMPLES", "samples")
    data_dir = os.environ.get("REVAGENT_DATA", "data")

    if cmd == "status":
        s, n = archiver.status(data_dir, samples_dir)
        print(f"sessions={s}, samples={n}")
        log.info("status", extra={"sessions": s, "samples": n})
        return 0

    if cmd == "reset":
        n = archiver.reset(data_dir)
        print(f"已清除 {n} 份会话归档")
        log.warning("reset", extra={"cleared": n, "stage": "RESET"})
        _append_reset_log(data_dir)
        return 0

    if cmd == "history":
        for name in archiver.list_sessions(data_dir):
            print(name)
        return 0

    if cmd == "interactive":
        return _interactive(samples_dir, data_dir)

    if cmd == "input":
        path = getattr(args, "file", None) or args.input
        return _run_file(path, samples_dir, data_dir)

    return 0


def _run_file(path: str, samples_dir: str, data_dir: str) -> int:
    allow_unknown = os.environ.get("REVAGENT_ALLOW_UNKNOWN", "") == "1"
    return _one_round(apk_path=path, samples_dir=samples_dir, data_dir=data_dir, allow_unknown=allow_unknown)


def _interactive(samples_dir: str, data_dir: str) -> int:
    allow_unknown = os.environ.get("REVAGENT_ALLOW_UNKNOWN", "") == "1"
    print("逆向学习辅助 Agent（输入空行退出）")
    while True:
        try:
            apk_path = input("请输入教学样例 APK 文件路径> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not apk_path:
            return 0
        _one_round(apk_path=apk_path, samples_dir=samples_dir, data_dir=data_dir, allow_unknown=allow_unknown)


def _max_reguide() -> int:
    """空结论允许的补充引导轮数（CE-02）。环境变量可调，非法值回退 3。"""
    try:
        n = int(os.environ.get("REVAGENT_MAX_REGUIDE", "3"))
    except ValueError:
        return 3
    return max(1, min(n, 10))


def _collect_conclusion(result, annotations):
    """收集学习者结论；空结论回到细粒度引导，不归档、保持引导状态（CE-02）。

    Returns:
        (conclusion, report)；当学习者中断输入时返回 ("", None)，调用方直接结束本轮。
    """
    log = logging.getLogger("revagent")
    max_reguide = _max_reguide()
    reguide = 0
    while True:
        try:
            conclusion = input("请提交你的结论> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            log.info("session_aborted", extra={
                "stage": "AWAIT_CONCLUSION->IDLE",
                "input_hash": result.input_hash,
            })
            return "", None

        report = validator.validate(conclusion, annotations, result)
        validator.assert_traceable(report, result)
        if report.verdict != "需进一步引导":
            return conclusion, report

        reguide += 1
        log.info("reguide", extra={
            "verdict": report.verdict,
            "stage": "AWAIT_CONCLUSION",
            "input_hash": result.input_hash,
        })
        print("【进一步引导】")
        print(f"  判定: {report.verdict}")
        print(f"  细节: {report.detail}")
        print(f"  提示: {report.hint}")

        if reguide >= max_reguide:
            log.info("guide_idle", extra={
                "stage": "AWAIT_CONCLUSION->IDLE",
                "input_hash": result.input_hash,
            })
            print(f"【保持引导状态】连续 {reguide} 轮未给出可校验结论，本轮不归档，可重新运行继续练习。")
            return "", None


def _one_round(apk_path: str, samples_dir: str, data_dir: str, allow_unknown: bool) -> int:
    log = logging.getLogger("revagent")
    try:
        result = parser.parse_apk(apk_path, samples_dir=samples_dir, allow_unknown=allow_unknown)
    except parser.InputTooLargeError as e:
        log.error("input_too_large", extra={"stage": "PARSING"})
        print(f"[错误] {e}", file=sys.stderr)
        return 2
    except parser.UnknownSourceError as e:
        log.error("unknown_source", extra={"stage": "PARSING"})
        print(f"[错误] {e}", file=sys.stderr)
        return 2
    except parser.ParseError as e:
        log.error("parse_error", extra={"stage": "PARSING"})
        print(f"[错误] {e}", file=sys.stderr)
        return 2

    log.info("parse_complete", extra={
        "source": result.source,
        "patterns": result.matched_patterns,
        "input_hash": result.input_hash,
        "package": result.package,
        "stage": "PARSING->GUIDING",
    })
    questions = guide.generate_questions(result)
    print("【引导提问】")
    for i, q in enumerate(questions, 1):
        print(f"  {i}. {q}")

    sample_id = result.source
    annotations = validator.load_annotations(samples_dir, sample_id)
    conclusion, report = _collect_conclusion(result, annotations)
    if report is None:
        return 0

    validator.assert_traceable(report, result)
    guide.assert_no_answer_leak(report.detail)
    guide.assert_no_answer_leak(report.hint)
    guide.assert_no_function_leak(report.detail)
    guide.assert_no_function_leak(report.hint)

    log.info("validation_complete", extra={
        "verdict": report.verdict,
        "refs": report.refs,
        "stage": "VALIDATING->ARCHIVING",
    })
    print("【校验报告】")
    print(f"  判定: {report.verdict}")
    print(f"  依据: {', '.join(report.refs) or '无'}")
    print(f"  细节: {report.detail}")
    print(f"  提示: {report.hint}")

    suggestions = suggester.generate_suggestions(report, result)
    for s in suggestions:
        guide.assert_no_answer_leak(s)
        guide.assert_no_function_leak(s)
    print("【学习建议】")
    for s in suggestions:
        print(f"  - {s}")

    path = archiver.archive(
        input_hash=result.input_hash,
        question_sequence=questions,
        learner_conclusion=conclusion,
        validation_report=report.to_dict(),
        suggestions=suggestions,
        data_dir=data_dir,
    )
    session_id = os.path.splitext(os.path.basename(path))[0]
    log.info("archive_complete", extra={
        "path": path,
        "session_id": session_id,
        "stage": "ARCHIVING->IDLE",
    })
    print(f"【已归档】{path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())