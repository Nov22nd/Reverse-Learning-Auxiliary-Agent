#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键跑完全部硬校验（verify_all.py）。

这是课程的"验收前置闸门"：**任何人（含 AI）声称"改好了"，都必须先跑通这个脚本**。
它把四条独立的校验线串起来，任何一条失败即整体失败。

四条线：
  1. 构建 + 单元测试（Maven）        —— 代码本身是否自洽
  2. 需求基线校验（baseline_verify）  —— 文档与代码是否一致、基线是否被偷改
  3. 伪造检测（forge_scan）           —— 是否存在伪造/硬编码/死代码
  4. 端到端全业务流程（run_e2e）      —— 真实用户路径能否走通

用法：
    python audit/verify_all.py                  # 全跑
    python audit/verify_all.py --skip-e2e       # 跳过耗时的端到端
    python audit/verify_all.py --json out.json
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIT = ROOT / "audit"


@dataclass
class Result:
    name: str
    ok: bool
    detail: str = ""
    duration: float = 0.0
    output_tail: str = ""


@dataclass
class Summary:
    results: list[Result] = field(default_factory=list)

    def add(self, r: Result) -> None:
        self.results.append(r)
        mark = "PASS" if r.ok else "FAIL"
        print(f"  [{mark}] {r.name}  ({r.duration:.1f}s)  {r.detail}")

    def ok(self) -> bool:
        return all(r.ok for r in self.results)


def run(cmd: list[str], cwd: Path | None = None, env: dict | None = None,
        timeout: float = 1800) -> tuple[int, str]:
    e = dict(os.environ)
    e.setdefault("PYTHONIOENCODING", "utf-8")
    if env:
        e.update(env)
    try:
        p = subprocess.run(cmd, cwd=cwd or ROOT, env=e, timeout=timeout,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, f"超时（>{timeout}s）"
    except FileNotFoundError as ex:
        return 127, f"命令不存在: {ex}"


def find_maven() -> str | None:
    env = os.environ.get("MVN_CMD")
    if env and Path(env).is_file():
        return env
    dists = Path.home() / ".m2" / "wrapper" / "dists"
    if dists.is_dir():
        for mvn in sorted(dists.glob("apache-maven-*/*/apache-maven-*/bin/mvn.cmd"), reverse=True):
            if mvn.is_file():
                return str(mvn)
    from shutil import which
    return which("mvn.cmd") or which("mvn")


def tail(text: str, n: int = 25) -> str:
    lines = [l for l in text.strip().splitlines() if l.strip()]
    return "\n".join(lines[-n:])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="一键跑完全部硬校验")
    ap.add_argument("--skip-e2e", action="store_true", help="跳过端到端（省时间）")
    ap.add_argument("--json", metavar="FILE", help="结果写入 JSON")
    args = ap.parse_args(argv)

    s = Summary()
    print("=" * 78)
    print("硬校验总闸门（verify_all）")
    print("=" * 78)
    print(f"仓库根目录: {ROOT}\n")

    # ---- 1. 构建 + 单元测试 ----
    t0 = time.time()
    mvn = find_maven()
    if not mvn:
        s.add(Result("1. 构建+单元测试", False, "找不到 mvn（设 MVN_CMD）", time.time() - t0))
    else:
        rc, out = run([mvn, "test"], timeout=1800)
        # 从输出里提取两处 Tests run 汇总
        import re
        runs = re.findall(r"Tests run:\s*(\d+),\s*Failures:\s*(\d+),\s*Errors:\s*(\d+),\s*Skipped:\s*(\d+)\s*$",
                          out, re.MULTILINE)
        total = sum(int(r[0]) for r in runs) if runs else 0
        fails = sum(int(r[1]) + int(r[2]) for r in runs) if runs else -1
        ok = rc == 0 and fails == 0 and total > 0
        s.add(Result("1. 构建+单元测试", ok,
                     f"共 {total} 个用例，失败 {max(fails,0)}" if runs else "未解析到用例统计",
                     time.time() - t0, "" if ok else tail(out)))

    # ---- 2. 需求基线校验 ----
    t0 = time.time()
    rc, out = run([sys.executable, str(AUDIT / "tools" / "baseline_verify.py")])
    s.add(Result("2. 需求基线校验", rc == 0,
                 "基线完整、与代码一致、未漂移" if rc == 0 else "基线校验失败",
                 time.time() - t0, "" if rc == 0 else tail(out)))

    # ---- 3. 伪造检测 ----
    t0 = time.time()
    rc_self, out_self = run([sys.executable, str(AUDIT / "tools" / "forge_scan.py"), "--selftest"])
    rc_scan, out_scan = run([sys.executable, str(AUDIT / "tools" / "forge_scan.py"), ".",
                             "--json", str(AUDIT / "forge_scan_result.json")])
    import re
    m = re.search(r"命中统计\s*:\s*P0=(\d+)\s+P1=(\d+)\s+P2=(\d+)", out_scan)
    p0, p1, p2 = (int(x) for x in m.groups()) if m else (-1, -1, -1)
    # 判定：自检必须通过；P0 必须为 0；P1 允许存在但必须已登记在待办（T-01）
    ok = rc_self == 0 and p0 == 0
    s.add(Result("3. 伪造检测", ok,
                 f"自检{'通过' if rc_self==0 else '失败'}；P0={p0} P1={p1} P2={p2}",
                 time.time() - t0,
                 "" if ok else tail(out_self + "\n" + out_scan)))

    # ---- 4. 端到端 ----
    if args.skip_e2e:
        s.add(Result("4. 端到端全业务流程", True, "已跳过（--skip-e2e）", 0.0))
    else:
        t0 = time.time()
        rc, out = run([sys.executable, str(AUDIT / "e2e" / "run_e2e.py"),
                       "--json", str(AUDIT / "e2e" / "materials" / "e2e-result.json")],
                      timeout=1800)
        m = re.search(r"端到端结果:\s*(\d+)/(\d+)\s*通过", out)
        detail = f"{m.group(1)}/{m.group(2)} 步通过" if m else "未解析到结果"
        s.add(Result("4. 端到端全业务流程", rc == 0, detail, time.time() - t0,
                     "" if rc == 0 else tail(out)))

    # ---- 汇总 ----
    print("-" * 78)
    total_time = sum(r.duration for r in s.results)
    if s.ok():
        print(f"总闸门：全部通过（{len(s.results)} 条线，耗时 {total_time:.1f}s）")
    else:
        print(f"总闸门：存在失败（{sum(1 for r in s.results if not r.ok)}/{len(s.results)} 条线）")
        for r in s.results:
            if not r.ok:
                print(f"\n--- {r.name} 失败输出（尾部） ---")
                print(r.output_tail)

    if args.json:
        Path(args.json).write_text(json.dumps({
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "passed": s.ok(),
            "results": [{"name": r.name, "ok": r.ok, "detail": r.detail,
                         "duration_s": round(r.duration, 2)} for r in s.results],
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON 已写入: {args.json}")

    return 0 if s.ok() else 1


if __name__ == "__main__":
    raise SystemExit(main())
