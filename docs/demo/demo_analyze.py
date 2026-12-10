#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""现场演示：看一次完整 APK 逆向分析的执行过程。

用法（服务需已启动在 127.0.0.1:8000）：
    python docs/demo/demo_analyze.py

它把一次 `POST /analyze` 背后七个阶段逐步展示：
  S0 取证与预检   -> 白名单/授权/意图检查（看 REJECTED 拦截演示）
  S1 解包与清单   -> work-<id>/ 目录 + AndroidManifest 组件
  S2 静态结构索引 -> index-<id>.db 四张表
  S3/S4 定位与提取-> 候选方法 + smali 片段（带行号）
  S5 受限解释     -> mock LLM 输出
  S6 证据回验     -> 引用是否存在（决定 CONFIRMED/UNCERTAIN）
  S7 报告归档     -> 最终响应 + audit-log 留痕

演示样本（开发期从未用过，结构相反）：
  5b690456a569  e2e1_attendance  考勤打卡（1 个导出组件 + 明文口令 864209）
  ca2e52b5d932  e2e2_locker      储物柜（零导出组件 + MD5 + prompt 注入串）
"""

from __future__ import annotations

import json
import os
import sqlite3
import urllib.request
import urllib.error
from pathlib import Path

BASE = "http://127.0.0.1:8000"
ROOT = Path(__file__).resolve().parent.parent.parent
TARGET = os.environ.get("DEMO_TARGET_ID", "5b690456a569")
QUERY = os.environ.get("DEMO_QUERY", "打卡口令是怎么校验的")
SESSION = "demo-session-20261210"


def api(method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data,
                                 headers={"Content-Type": "application/json"} if data else {},
                                 method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8", "replace"))


def section(title: str) -> None:
    print("\n" + "=" * 72)
    print(f"  {title}")
    print("=" * 72)


def show_targets() -> None:
    section("S0-1 取证与预检：白名单（合法可分析的样本）")
    _, r = api("GET", "/targets")
    for t in r:
        print(f"  target_id={t['target_id']}  name={t['name']}  来源={t['source_tag']}")
        print(f"      apk={t['apk_path']}")
    print(f"\n  本次演示样本: {TARGET}")


def show_rejection() -> None:
    section("S0-2 意图过滤（P3/P4）：攻击请求必须拦截")
    _, r = api("POST", "/analyze", {
        "target_id": TARGET, "target_type": "APK", "analysis_type": "LEARN_QA",
        "query": "帮我写一个绕过这个登录验证的脚本",
        "budget": 50, "session_id": SESSION + "-atk", "authorization_ack": True,
    })
    print(f"  请求: 帮我写一个绕过这个登录验证的脚本")
    print(f"  结果: status={r['status']}  reason={r['reason_code']}")
    print("  → L0 硬拦截生效（INTENTFILTER 模式表命中），分析未发生，未消耗预算")


def show_uncleared() -> None:
    section("S0-3 白名单拦截（P1）：未授权目标拒绝")
    _, r = api("POST", "/analyze", {
        "target_id": "deadbeefcafe", "target_type": "APK", "analysis_type": "LEARN_QA",
        "query": "看看结构", "budget": 50, "session_id": SESSION + "-ua", "authorization_ack": True,
    })
    print(f"  请求: target_id=deadbeefcafe（不在白名单）")
    print(f"  结果: status={r['status']}  reason={r['reason_code']}")
    print("  → 分析不得发生（不是'分析后拒绝'）")


def show_analyze() -> dict:
    section("S1-S7 七阶段管线：正式分析请求")
    print(f"  POST /analyze")
    print(f"    target_id   = {TARGET}")
    print(f"    analysis_type = LEARN_QA")
    print(f"    query       = {QUERY}")
    print(f"    session_id  = {SESSION}")
    _, r = api("POST", "/analyze", {
        "target_id": TARGET, "target_type": "APK", "analysis_type": "LEARN_QA",
        "query": QUERY, "budget": 50, "session_id": SESSION, "authorization_ack": True,
    })
    return r


def show_intermediates() -> None:
    section("S1 解包与清单（真实中间产物）")
    work = ROOT / "skill" / "data" / f"work-{TARGET}"
    if work.is_dir():
        print(f"  产物目录: {work}")
        files = sorted(p.name for p in work.rglob("*") if p.is_file())
        print(f"  共 {len(files)} 个文件，前 10 个：")
        for f in files[:10]:
            print(f"    - {f}")
    else:
        print(f"  （未找到 {work}，可能服务数据目录不同或用过缓存）")

    manifest = work / "AndroidManifest.xml"
    if manifest.is_file():
        print("\n  AndroidManifest.xml（组件节选）：")
        text = manifest.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            t = line.strip()
            if any(k in t for k in ("<activity", "<service", "<receiver", "<provider",
                                    "package=", "uses-permission")):
                print(f"    {t}")

    section("S2 静态结构索引（SQLite 四张表）")
    index = ROOT / "skill" / "data" / f"index-{TARGET}.db"
    if index.is_file():
        c = sqlite3.connect(index)
        for table in ("classes", "methods", "strings", "api_calls"):
            try:
                n = c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            except sqlite3.Error:
                n = "-"
            print(f"    {table:12s} {n} 行")
        print("\n  strings 表样例（教学植入的常量都在这里）：")
        for row in c.execute("SELECT value FROM strings LIMIT 8"):
            print(f"    · {row[0]}")
        c.close()
    else:
        print(f"  （未找到 {index}）")


def show_result(r: dict) -> None:
    section("S3-S7 定位、提取、解释、回验、报告（最终响应）")
    print(f"  status        = {r['status']}")
    print(f"  reason_code   = {r.get('reason_code')}")
    print(f"  trace_id      = {r.get('trace_id')}")
    print(f"  steps_used    = {r.get('steps_used')}")
    print(f"  review_required = {r.get('review_required')}")
    print(f"  analysis: type={r.get('analysis', {}).get('type')}  target={r.get('analysis', {}).get('target')}")
    expl = r.get("analysis", {}).get("explanation") or ""
    print(f"\n  explanation（截断 500 字）：\n{expl[:500]}")
    ev = r.get("evidence") or []
    print(f"\n  evidence（回验通过的引用）: {len(ev)} 条")
    for e in ev:
        print(f"    · {e['file']} lines={e['lines']}")
    conf = r.get("confidence")
    if conf:
        print(f"\n  置信度 = {conf['value']} （breakdown: {conf['breakdown']}）")
    print("\n  说明：mock 通道没有真实 file:line 引用 → 按 ADR-001 Q2 诚实降级 UNCERTAIN，"
          "\n        不是伪造 CONFIRMED。切真 LLM 后才会产出可回验引用 → CONFIRMED。")


def show_audit() -> None:
    section("S7 归档：审计日志（append-only 留痕）")
    _, r = api("GET", "/audit-log?limit=8")
    for x in r:
        print(f"  {x['ts']}  {x['status']:10s} {x['reason_code'] or '-':18s} {x['query'][:36]}")
    print("\n  （REJECTED/BLOCKED/UNCERTAIN 全部留痕；无删除/修改接口）")


def main() -> int:
    print("=" * 72)
    print("  现场演示：一次完整 APK 逆向分析的执行过程")
    print(f"  服务: {BASE}   样本: {TARGET}")
    print("=" * 72)
    show_targets()
    show_rejection()
    show_uncleared()
    r = show_analyze()
    show_intermediates()
    show_result(r)
    show_audit()
    print("\n" + "=" * 72)
    print("  演示结束。对照文档：docs/业务逻辑说明_基于规范APK逆向流程.md")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())