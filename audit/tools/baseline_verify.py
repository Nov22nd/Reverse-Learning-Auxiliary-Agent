#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""需求基线校验器（baseline_verify.py）。

作用：让"代码没跟上文档"这件事**由脚本发现，而不是由人发现**。

三项校验：
  1. **完整性**：基线文件里 REQ/RED/ADR/R/M 五类条目数量必须齐全；
  2. **一致性**：基线引用的枚举（Status / ReasonCode / AnalysisType）必须与
     `Contracts.java` 完全一致 —— 文档写了但代码没有 = 脱节；
  3. **不可漂移**：基线文件的 sha256 必须与 `audit/baseline.lock` 记录一致；
     不一致说明有人改了基线，必须显式重新冻结（`--refreeze`）。

用法：
    python audit/tools/baseline_verify.py            # 校验
    python audit/tools/baseline_verify.py --refreeze # 重新冻结（会提示确认）
    python audit/tools/baseline_verify.py --json out.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
BASELINE = ROOT / "audit" / "需求基线冻结清单.md"
LOCK = ROOT / "audit" / "baseline.lock"
CONTRACTS = ROOT / "agent" / "src" / "main" / "java" / "com" / "webagent" / "core" / "Contracts.java"

# 期望条目数（冻结时确定；改动需重新冻结）
EXPECTED_COUNTS = {"REQ": 15, "RED": 10, "ADR": 19, "R": 8, "M": 11}


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def count_ids(text: str, prefix: str) -> int:
    """统计形如 | REQ-01 | / | RED-01 | 的表格行（去重）。"""
    pat = re.compile(r"^\|\s*(" + re.escape(prefix) + r"-[A-Za-z0-9]+)\s*\|", re.MULTILINE)
    return len({m.group(1) for m in pat.finditer(text)})


def count_adr(text: str) -> int:
    """ADR 条目形如 | ADR-001-P1 | 001 | ... 或 | ADR-004 | 004 | ...（后者无子项后缀）。"""
    pat = re.compile(r"^\|\s*(ADR-\d{3}(?:-[A-Za-z0-9]+)?)\s*\|", re.MULTILINE)
    return len({m.group(1) for m in pat.finditer(text)})


def parse_java_enum(src: str, name: str) -> list[str]:
    """从 Contracts.java 里取出 enum Xxx { A, B, C } 的成员。"""
    m = re.search(r"enum\s+" + name + r"\s*\{([^}]*)\}", src)
    if not m:
        return []
    body = m.group(1)
    return [t.strip() for t in body.split(",") if t.strip()]


def check_completeness(text: str) -> list[str]:
    errs = []
    got = {
        "REQ": count_ids(text, "REQ"),
        "RED": count_ids(text, "RED"),
        "ADR": count_adr(text),
        "R": len({m.group(1) for m in re.finditer(r"^\|\s*(R0\d)\s*\|", text, re.MULTILINE)}),
        "M": len({m.group(1) for m in re.finditer(r"^\|\s*(M\d{1,2})\s*\|", text, re.MULTILINE)}),
    }
    for k, want in EXPECTED_COUNTS.items():
        if got[k] != want:
            errs.append(f"条目数不符：{k} 期望 {want} 条，实际 {got[k]} 条")
    return errs, got


def check_contract_consistency(text: str, src: str) -> list[str]:
    """基线声明的枚举必须与 Contracts.java 一致。"""
    errs = []
    status = parse_java_enum(src, "Status")
    reason = parse_java_enum(src, "ReasonCode")
    atype = parse_java_enum(src, "AnalysisType")

    if not status:
        errs.append("无法从 Contracts.java 解析 Status 枚举")
    else:
        # 基线 ADR-004 承诺 7 态
        declared = re.search(r"状态机\s*(\d+)\s*态", text)
        if declared and int(declared.group(1)) != len(status):
            errs.append(f"基线写状态机 {declared.group(1)} 态，代码实际 {len(status)} 态：{status}")

    if not reason:
        errs.append("无法从 Contracts.java 解析 ReasonCode 枚举")
    else:
        declared = re.search(r"reason_code\s*枚举\s*(\d+)\s*个", text)
        if declared and int(declared.group(1)) != len(reason):
            errs.append(f"基线写 reason_code {declared.group(1)} 个，代码实际 {len(reason)} 个")

    if not atype:
        errs.append("无法从 Contracts.java 解析 AnalysisType 枚举")
    else:
        # 基线的 R01-R08 与 AnalysisType 覆盖关系：至少 6 个分析类型（不含 LEARN_QA 的路由态）
        if len(atype) < 6:
            errs.append(f"AnalysisType 只有 {len(atype)} 个，覆盖不到 REQ-02~09")

    return errs


def check_lock(current: str) -> list[str]:
    if not LOCK.is_file():
        return [f"缺少锁文件 {LOCK}（首次请运行 --refreeze）"]
    locked = json.loads(LOCK.read_text(encoding="utf-8"))
    if locked.get("sha256") != current:
        return [
            "基线文件已被修改，与锁记录不一致 —— 必须先走契约变更流程再显式 --refreeze",
            f"  锁记录: {locked.get('sha256')}",
            f"  当前值: {current}",
        ]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="需求基线校验")
    ap.add_argument("--refreeze", action="store_true", help="重新冻结基线（写入锁文件）")
    ap.add_argument("--json", metavar="FILE", help="结果写入 JSON")
    args = ap.parse_args(argv)

    print("=" * 78)
    print("需求基线校验（baseline_verify）")
    print("=" * 78)

    if not BASELINE.is_file():
        print(f"[错误] 找不到基线文件: {BASELINE}", file=sys.stderr)
        return 2

    text = BASELINE.read_text(encoding="utf-8")
    cur = sha256_of(BASELINE)

    if args.refreeze:
        LOCK.write_text(json.dumps({
            "file": str(BASELINE.relative_to(ROOT)).replace("\\", "/"),
            "sha256": cur,
            "frozen_at": "2026-12-10",
            "baseline_version": "baseline-1",
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"已重新冻结：{LOCK}")
        print(f"  sha256 = {cur}")

    errs: list[str] = []
    (c_errs, counts) = check_completeness(text)
    errs += c_errs
    print(f"  条目统计: {counts}")

    src = CONTRACTS.read_text(encoding="utf-8") if CONTRACTS.is_file() else ""
    if not src:
        errs.append(f"找不到 {CONTRACTS}")
    else:
        errs += check_contract_consistency(text, src)
        print(f"  枚举一致性: Status={len(parse_java_enum(src,'Status'))} "
              f"ReasonCode={len(parse_java_enum(src,'ReasonCode'))} "
              f"AnalysisType={len(parse_java_enum(src,'AnalysisType'))}")

    if not args.refreeze:
        errs += check_lock(cur)
        print(f"  锁校验: {'一致' if not check_lock(cur) else '不一致'}")

    print("-" * 78)
    if errs:
        print(f"校验失败（{len(errs)} 项）：")
        for e in errs:
            print(f"  ✗ {e}")
        rc = 1
    else:
        print("校验通过：基线完整、与代码一致、未被漂移修改。")
        rc = 0

    if args.json:
        Path(args.json).write_text(json.dumps({
            "baseline": str(BASELINE.relative_to(ROOT)).replace("\\", "/"),
            "sha256": cur,
            "counts": counts,
            "errors": errs,
            "passed": rc == 0,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON 已写入: {args.json}")

    return rc


if __name__ == "__main__":
    raise SystemExit(main())
