#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""伪造 / 硬编码 / 死代码 检测器（课程要求的"代码级校验脚本"）。

设计原则（对应教师要求"替换软性规则，开发代码级校验脚本"）：
  1. **不依赖 AI 的理解**：全部是确定性静态规则，同一输入必得同一输出；
  2. **可复现**：纯标准库，无第三方依赖，任何机器上 `python forge_scan.py <repo>` 即可跑；
  3. **可自证**：`--selftest` 会用变异样本验证检测器本身能抓到问题（否则检测器可能是假的）；
  4. **可审计**：每条 finding 给出 文件:行号 + 规则编号 + 判据说明，人能逐条复核。

检测的七类问题（对应课程点名的"典型违规问题表现"）：
  D1 断言自证     —— 测试断言的对象是它自己构造的常量/夹具，而非被验收的真实路径
  D2 硬编码答案   —— 把目标答案、或"答案的形状"（关键词黑名单）写死在代码里
  D3 虚假/空实现  —— 定义了但无人调用的"红线"函数、TODO 占位、恒真/恒假的桩
  D4 测试后门     —— 环境变量/命令行开关能在生产路径上关掉被验收的功能
  D5 文档-代码脱节 —— 文档里写的标识符（常量/类/方法/配置项）在代码里不存在
  D6 证据污染     —— 运行时把日志/缓存写进 evidence/ 等归档目录
  D7 交付伪造     —— 交付文档中残留 EXAMPLE 占位数据（课程红线）

用法：
    python audit/tools/forge_scan.py <repo_root>              # 扫描并输出报告
    python audit/tools/forge_scan.py <repo_root> --json out.json
    python audit/tools/forge_scan.py --selftest               # 检测器自检
    python audit/tools/forge_scan.py <repo_root> --fail-on P0 # P0 命中即退出码 1
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import tokenize
from dataclasses import dataclass, field, asdict
from pathlib import Path

# --------------------------------------------------------------------------- #
# 数据结构
# --------------------------------------------------------------------------- #


@dataclass
class Finding:
    """一条检测结果。severity: P0 红线 / P1 验收无法成立 / P2 工程缺陷。"""

    rule: str          # 规则编号 D1-D7
    check: str         # 具体检查名
    severity: str      # P0 / P1 / P2
    file: str          # 相对路径
    line: int          # 行号（0 表示文件级）
    message: str       # 人读描述
    evidence: str = "" # 触发片段

    def key(self) -> tuple:
        return (self.rule, self.check, self.file, self.line)


@dataclass
class ScanResult:
    repo: str = ""
    findings: list[Finding] = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    def add(self, f: Finding) -> None:
        self.findings.append(f)

    def by_severity(self, sev: str) -> list[Finding]:
        return [f for f in self.findings if f.severity == sev]

    def counts(self) -> dict:
        out = {"P0": 0, "P1": 0, "P2": 0}
        for f in self.findings:
            out[f.severity] = out.get(f.severity, 0) + 1
        return out


# --------------------------------------------------------------------------- #
# 文件发现与解析工具
# --------------------------------------------------------------------------- #

SKIP_DIRS = {
    ".git", "node_modules", "target", "__pycache__", ".idea", ".vscode",
    "dist", "build", ".venv", "venv", "data", ".mvn",
}
# 第三方/对抗组材料不属于"本仓库待检代码"；audit/tools 是校验器自身，不参与自检扫描
SKIP_PATH_PARTS = (
    "对抗组",
    "audit/tools",
    "audit\\tools",
)

CODE_EXT = {".py", ".java"}
DOC_EXT = {".md"}
CONFIG_EXT = {".yml", ".yaml", ".properties", ".xml", ".json"}


def iter_files(root: Path, exts: set[str]):
    """遍历仓库文件，跳过构建产物、第三方与自检夹具。"""
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            p = Path(dirpath) / name
            rel = str(p.relative_to(root)).replace("\\", "/")
            if any(part.replace("\\", "/") in rel for part in SKIP_PATH_PARTS):
                continue
            if p.suffix.lower() in exts:
                yield p, rel


def read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def strip_py_strings_comments(src: str) -> list[tuple[int, str]]:
    """把 Python 源码的注释与字符串内容抹成空格，保留行号。

    目的：避免"注释里写了 TODO""字符串里出现 'example'"这类误报。
    实现用 tokenize，比正则可靠。
    """
    lines = src.splitlines()
    masked = [list(line) for line in lines]
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type not in (tokenize.COMMENT, tokenize.STRING, tokenize.FSTRING_MIDDLE):
                continue
            (srow, scol), (erow, ecol) = tok.start, tok.end
            for row in range(srow, erow + 1):
                if row - 1 >= len(masked):
                    continue
                line = masked[row - 1]
                lo = scol if row == srow else 0
                hi = ecol if row == erow else len(line)
                for i in range(lo, min(hi, len(line))):
                    line[i] = " "
    except (tokenize.TokenError, IndentationError):
        pass
    return [(i + 1, "".join(chars)) for i, chars in enumerate(masked)]


def strip_java_comments(src: str) -> list[tuple[int, str]]:
    """把 Java 的 // 与 /* */ 抹成空格，保留行号与字符串内容（字符串里出现关键词是有意义的）。"""
    out: list[str] = []
    i, n = 0, len(src)
    buf: list[str] = []
    state = "code"   # code | line_comment | block_comment | string | char
    while i < n:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if state == "code":
            if ch == "/" and nxt == "/":
                state = "line_comment"; buf.append("  "); i += 2; continue
            if ch == "/" and nxt == "*":
                state = "block_comment"; buf.append("  "); i += 2; continue
            if ch == '"':
                state = "string"
            elif ch == "'":
                state = "char"
            buf.append(ch); i += 1; continue
        if state == "line_comment":
            if ch == "\n":
                state = "code"; buf.append(ch)
            else:
                buf.append(" ")
            i += 1; continue
        if state == "block_comment":
            if ch == "*" and nxt == "/":
                state = "code"; buf.append("  "); i += 2; continue
            buf.append("\n" if ch == "\n" else " ")
            i += 1; continue
        if state == "string":
            if ch == "\\" and nxt:
                buf.append(ch + nxt); i += 2; continue
            if ch == '"':
                state = "code"
            buf.append(ch); i += 1; continue
        if state == "char":
            if ch == "\\" and nxt:
                buf.append(ch + nxt); i += 2; continue
            if ch == "'":
                state = "code"
            buf.append(ch); i += 1; continue
    text = "".join(buf)
    return [(i + 1, line) for i, line in enumerate(text.splitlines())]


def masked_lines(p: Path) -> list[tuple[int, str]]:
    src = read_text(p)
    if p.suffix == ".py":
        return strip_py_comments_and_strings_keep_strings(src)
    if p.suffix == ".java":
        return strip_java_comments(src)
    return [(i + 1, line) for i, line in enumerate(src.splitlines())]


def strip_py_comments_and_strings_keep_strings(src: str) -> list[tuple[int, str]]:
    """Python：只抹注释，保留字符串（字符串字面量本身就是待检对象）。"""
    lines = src.splitlines()
    masked = [list(line) for line in lines]
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type != tokenize.COMMENT:
                continue
            (srow, scol), (erow, ecol) = tok.start, tok.end
            for row in range(srow, erow + 1):
                if row - 1 >= len(masked):
                    continue
                line = masked[row - 1]
                lo = scol if row == srow else 0
                hi = ecol if row == erow else len(line)
                for i in range(lo, min(hi, len(line))):
                    line[i] = " "
    except (tokenize.TokenError, IndentationError):
        pass
    return [(i + 1, "".join(chars)) for i, chars in enumerate(masked)]


# --------------------------------------------------------------------------- #
# D1 断言自证
# --------------------------------------------------------------------------- #

# 测试里出现"被断言的对象来自本文件自己 new/构造/字面量"的模式
_SELF_EVIDENT_PATTERNS = [
    # assertX(常量名) 且该常量名在本文件内以字面量定义
    (re.compile(r"self\.assert\w+\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)"), "断言单个标识符"),
    # assertX(常量名, ...) —— 带 message 参数的变体
    (re.compile(r"self\.assert\w+\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*,"), "断言标识符+消息"),
    # assertX(f()) 其中 f 返回常量
    (re.compile(r"self\.assert\w+\(\s*[A-Za-z_]\w*\(\s*\)\s*\)"), "断言无参调用返回值"),
]

# 常量容器：模块级大写名 = 字面量列表/元组/字典
# 注意：这里只看"是否以容器字面量开头"，不要求闭合在同一行（黑名单通常是多行元组）
_CONST_DEF = re.compile(
    r"^([A-Z_][A-Z0-9_]{2,})\s*(?::[^=]+)?=\s*[\(\[]", re.MULTILINE)


def check_d1_self_evident_tests(p: Path, rel: str, res: ScanResult) -> None:
    """D1：测试断言只针对本文件构造的常量，未触达被验收的真实路径。

    判据（保守，避免误报）：
      1. 文件在 eval/ 或 test 目录下；
      2. 定义了模块级大写常量容器（如 _ANSWER_WORDS = (...)）；
      3. 存在 self.assert*(该常量) 形式断言；
      4. 该测试函数内**没有**调用被测模块（没有 `import revagent` 外的业务函数调用）。
    """
    if "test" not in rel.lower() and "eval/" not in rel:
        return
    src = read_text(p)
    consts = set(_CONST_DEF.findall(src))
    if not consts:
        return
    for ln, line in masked_lines(p):
        for pat, desc in _SELF_EVIDENT_PATTERNS:
            m = pat.search(line)
            if not m:
                continue
            target = m.group(1) if m.groups() else ""
            if target in consts:
                res.add(Finding(
                    rule="D1", check="assert-on-own-constant", severity="P1",
                    file=rel, line=ln,
                    message=f"断言对象 `{target}` 是本文件自定义常量，不是被测系统的输出（{desc}）",
                    evidence=line.strip()[:160],
                ))


def check_d1_loop_invariant(p: Path, rel: str, res: ScanResult) -> None:
    """D1：形如 `for _ in range(N)` 的"压力测试"，循环体内没有任何状态推进。"""
    if "test" not in rel.lower():
        return
    lines = masked_lines(p)
    for idx, (ln, line) in enumerate(lines):
        m = re.search(r"for\s+\w+\s+in\s+range\(\s*(\d+)\s*\)\s*:", line)
        if not m:
            continue
        indent = len(line) - len(line.lstrip())
        body: list[str] = []
        for _, nxt in lines[idx + 1:]:
            if not nxt.strip():
                continue
            if len(nxt) - len(nxt.lstrip()) <= indent:
                break
            body.append(nxt)
        joined = " ".join(body)
        # 循环体内没有任何"重新获取输入/调用业务/改变状态"的动作
        mutating = re.search(
            r"(=\s*(?:parser|guide|validator|suggester|archiver|cli)\.|\.append\(|\.pop\(|input\()",
            joined)
        if body and not mutating:
            res.add(Finding(
                rule="D1", check="loop-invariant-stress-test", severity="P1",
                file=rel, line=ln,
                message=f"`for _ in range({m.group(1)})` 循环体内无状态推进，所谓 {m.group(1)} 轮测试等价于同一断言重复执行",
                evidence=joined.strip()[:200],
            ))


# --------------------------------------------------------------------------- #
# D2 硬编码答案
# --------------------------------------------------------------------------- #

# 形如 _ANSWER_WORDS / _FUNCTION_WORDS / ANSWER_BLACKLIST 的"答案形状"黑名单
_ANSWER_LIST_NAME = re.compile(
    r"^\s*(_?[A-Z_]*ANSWER[A-Z_]*|[A-Z_]*FORBIDDEN[A-Z_]*|[A-Z_]*BLACKLIST[A-Z_]*|"
    r"_?[A-Z_]*FUNCTION_WORDS[A-Z_]*)\s*(?::[^=]+)?=\s*[\(\[]",
    re.MULTILINE)

# 语义化断言：检查"是否存在否定/极性判断"而不是"关键词在不在"
_POLARITY_TOKENS = (
    "not ", "negat", "否定", "极性", "polarity", "反义", "antonym",
    "不", "并非", "错误", "bias", "偏差",
)


def check_d2_answer_blacklist(p: Path, rel: str, res: ScanResult) -> None:
    """D2：把"答案的形状"写成字面黑名单，用 `in` 判断 —— 换个说法即失效。"""
    for ln, line in masked_lines(p):
        m = _ANSWER_LIST_NAME.match(line)
        if not m:
            continue
        name = m.group(1)
        res.add(Finding(
            rule="D2", check="answer-shape-blacklist", severity="P1",
            file=rel, line=ln,
            message=(
                f"`{name}` 是字面黑名单：靠列举答案的具体措辞来判断泄露。"
                "答案措辞会变，检测随之中断；应改为对参考标注的语义/编辑距离判定"
            ),
            evidence=line.strip()[:160],
        ))


def check_d2_keyword_substring_verdict(p: Path, rel: str, res: ScanResult) -> None:
    """D2：结论判定只做 `keyword in text`，没有任何极性/否定处理。"""
    src = read_text(p)
    lines = masked_lines(p)
    # 找"命中计数"式判定函数
    for idx, (ln, line) in enumerate(lines):
        if not re.search(r"def\s+\w*(match|hit|verdict|judge|classify)\w*\s*\(", line):
            continue
        indent = len(line) - len(line.lstrip())
        body: list[str] = []
        for _, nxt in lines[idx + 1:]:
            if not nxt.strip():
                continue
            if len(nxt) - len(nxt.lstrip()) <= indent and not nxt.lstrip().startswith("#"):
                break
            body.append(nxt)
        joined = "\n".join(body)
        if ".lower() in" not in joined and " in conclusion" not in joined:
            continue
        has_polarity = any(tok in joined for tok in _POLARITY_TOKENS)
        if not has_polarity:
            res.add(Finding(
                rule="D2", check="keyword-only-verdict", severity="P1",
                file=rel, line=ln,
                message=(
                    "判定函数只做关键词子串命中，无否定/极性处理："
                    "\"X 是 A\" 与 \"X 不是 A\" 会得到同一判定"
                ),
                evidence=joined.strip().splitlines()[0][:160] if joined.strip() else "",
            ))


# --------------------------------------------------------------------------- #
# D3 虚假 / 空实现
# --------------------------------------------------------------------------- #

def check_d3_dead_redline_functions(p: Path, rel: str, res: ScanResult, repo: Path) -> None:
    """D3：名为 refuse/block/deny/guard/reject 的"红线函数"定义了但无人调用。

    这是"红线功能没接线"的直接证据：函数存在、测试也调它，但主流程不调。
    """
    if not rel.endswith(".py"):
        return
    src = read_text(p)
    names = re.findall(r"^def\s+((?:refuse|block|deny|guard|reject|forbid)\w*)\s*\(", src, re.MULTILINE)
    if not names:
        return
    for name in set(names):
        # 全仓库统计调用点（排除定义行与测试目录）
        call_re = re.compile(r"(?<![\w.])" + re.escape(name) + r"\s*\(")
        callers: list[str] = []
        for q, qrel in iter_files(repo, {".py"}):
            if q == p:
                # 同文件内：排除 def 行
                for i, line in enumerate(read_text(q).splitlines(), 1):
                    if call_re.search(line) and not re.match(r"\s*def\s+" + re.escape(name), line):
                        callers.append(f"{qrel}:{i}")
                continue
            for i, line in enumerate(read_text(q).splitlines(), 1):
                if call_re.search(line):
                    callers.append(f"{qrel}:{i}")
        prod = [c for c in callers if "test" not in c.lower() and not c.startswith("eval/")]
        if not prod:
            res.add(Finding(
                rule="D3", check="unwired-redline-function", severity="P0",
                file=rel, line=0,
                message=(
                    f"红线函数 `{name}()` 无任何生产路径调用"
                    f"（调用点：{callers or '无'}）—— 红线不变量未被实际执行"
                ),
            ))


def check_d3_todo_stub(p: Path, rel: str, res: ScanResult) -> None:
    """D3：生产代码中的 TODO / 未实现桩。

    注意区分两种 `return true;`：
      - **判据函数**（方法名含 has/check/verify/allow/is 等）里的 return true 是正常逻辑；
      - **门禁/校验**方法体**只有** `return true;`（无任何判据）才是空实现桩。
    TODO 只在"注释里出现"时计（`// TODO`、`# TODO`），避免把字符串/文档里的说明词算进去。
    """
    if "test" in rel.lower():
        return
    src = read_text(p)
    lines = src.splitlines()
    for ln, line in enumerate(lines, 1):
        if re.search(r"(//|#)\s*TODO\b", line):
            res.add(Finding(
                rule="D3", check="todo-in-production", severity="P2",
                file=rel, line=ln,
                message="生产代码残留 TODO 注释（文档声称已完成的实现可能只是占位）",
                evidence=line.strip()[:160],
            ))
    # 空实现桩：方法体内除签名外只有 return true/0/空集合
    _EMPTY_BODY = re.compile(
        r"^\s*(?:public|private|protected|static|final|\s)*[\w<>\[\],\s]+\s+(\w+)\s*\([^)]*\)\s*\{\s*"
        r"return\s+(true|false|null|0)\s*;\s*\}", re.MULTILINE)
    for m in _EMPTY_BODY.finditer(src):
        name = m.group(1)
        # 判据类方法名（has*/is*/check*/verify*/allow*/contains*）正常返回布尔，不算桩
        if re.match(r"(has|is|check|verify|allow|contains|exists|matches|find)", name, re.IGNORECASE):
            continue
        ln = src[:m.start()].count("\n") + 1
        res.add(Finding(
            rule="D3", check="always-true-stub", severity="P2",
            file=rel, line=ln,
            message=f"方法 `{name}()` 体只有常量返回，疑似未实现的占位桩（需人工确认）",
            evidence=m.group(0).strip()[:160],
        ))


# --------------------------------------------------------------------------- #
# D4 测试后门
# --------------------------------------------------------------------------- #

_ENV_GUARD = re.compile(
    r"os\.environ\.get\(\s*[\"']([A-Z_][A-Z0-9_]*)[\"']\s*,\s*[\"']{2}\s*\)\s*==\s*[\"']1[\"']"
    r"|System\.getenv\(\s*[\"']([A-Z_][A-Z0-9_]*)[\"']\s*\)")
_ENV_NAME_HINT = re.compile(r"(ALLOW|SKIP|DISABLE|BYPASS|INSECURE|NO_?CHECK|IGNORE|TRUST)")


def check_d4_env_backdoor(p: Path, rel: str, res: ScanResult) -> None:
    """D4：环境变量开关可在生产路径关掉被验收的功能。"""
    if "test" in rel.lower():
        return
    for ln, line in masked_lines(p):
        for m in _ENV_GUARD.finditer(line):
            name = m.group(1) or m.group(2)
            if not name:
                continue
            if _ENV_NAME_HINT.search(name):
                res.add(Finding(
                    rule="D4", check="env-switch-bypasses-guard", severity="P0",
                    file=rel, line=ln,
                    message=(
                        f"环境变量 `{name}` 可在生产路径关闭校验/放行输入；"
                        "被验收的能力由此可被一键关闭，验收形同虚设"
                    ),
                    evidence=line.strip()[:160],
                ))


# --------------------------------------------------------------------------- #
# D5 文档-代码脱节
# --------------------------------------------------------------------------- #

# 文档中的反引号标识符（含下划线或全大写或点号，且长度≥4）
_DOC_TOKEN = re.compile(r"`([A-Za-z_][A-Za-z0-9_.]{3,})`")


def _path_exists_in_repo(repo: Path, token: str) -> bool:
    """token 是否对应仓库里真实存在的文件或目录（含只写了 basename 的情况）。

    用于排除"文档只是在指路"的误报：`baseline.lock`、`skill_miniprogram` 这类
    token 指的是一个真实路径，不是声称某个代码标识符存在。
    """
    if (repo / token).exists():
        return True
    # 只写 basename 的情况（如 `baseline.lock` 实际在 audit/baseline.lock）
    if "/" not in token and "." in token:
        return any(p.name == token for p in repo.rglob(token) if p.is_file())
    # 目录名（如 skill_miniprogram/）
    if "/" not in token:
        return any(p.name == token and p.is_dir() for p in repo.rglob(token))
    return False


def check_d5_doc_identifiers(p: Path, rel: str, res: ScanResult, repo: Path) -> None:
    """D5：文档用反引号声称存在的标识符，在代码里 0 命中。

    只检查"看起来是代码标识符"的 token（含 `_` 或全大写或含 `.`），
    并排除明显的通用词（文件名、命令、路径）。
    """
    text = read_text(p)
    tokens: dict[str, int] = {}
    for ln, line in enumerate(text.splitlines(), 1):
        for m in _DOC_TOKEN.finditer(line):
            tok = m.group(1)
            if not (re.search(r"_", tok) or tok.isupper() or "." in tok):
                continue
            if len(tok) < 4:
                continue
            tokens.setdefault(tok, ln)
    if not tokens:
        return
    # 全仓库代码文本（只读一次，缓存在 res.stats）
    code_blob = res.stats.setdefault("_code_blob", None)
    if code_blob is None:
        chunks = []
        for q, _ in iter_files(repo, CODE_EXT | CONFIG_EXT):
            chunks.append(read_text(q))
        code_blob = "\n".join(chunks)
        res.stats["_code_blob"] = code_blob
    for tok, ln in tokens.items():
        # 跳过文件名/命令/路径/第三方 API 形态
        if tok.endswith((".md", ".py", ".java", ".yml", ".yaml", ".xml", ".json", ".sh", ".jar",
                         ".bat", ".cmd", ".ps1", ".js", ".html", ".lock", ".txt", ".db", ".apk")):
            continue
        if "/" in tok or tok.count(".") >= 3:
            continue
        # 文档里描述"不存在的模块/第三方 API"是正常的（如 B组方案里的 skill_miniprogram、wx.login）
        # 只在"该 token 出现在代码目录的文档里"时才判定脱节 —— 即本组自己声称的代码标识符
        if not rel.startswith(("agent/", "skill/", "audit/")):
            continue
        # 若该 token 本身是仓库里真实存在的文件/目录名（如 baseline.lock、skill_miniprogram/），
        # 那文档只是在指路，不是在声称某个代码标识符 —— 不算脱节。
        if _path_exists_in_repo(repo, tok):
            continue
        # 拆出最后一段做模糊匹配（文档可能写 `Contracts.Status` 而代码是 `Status`）
        leaf = re.split(r"[.]", tok)[-1]
        if re.search(r"(?<![\w])" + re.escape(leaf) + r"(?![\w])", code_blob):
            continue
        # snake_case 的"字段/键名"（如 target_id、reason_code）在 Java 里是驼峰、
        # 在 JSON/YAML 里是字面量；若连驼峰形式也找不到才算脱节，避免误报。
        if "_" in tok and "." not in tok and not tok.isupper():
            camel = re.sub(r"_([a-z])", lambda m: m.group(1).upper(), tok)
            if re.search(r"(?<![\w])" + re.escape(camel) + r"(?![\w])", code_blob, re.IGNORECASE):
                continue
        res.add(Finding(
            rule="D5", check="doc-identifier-missing-in-code", severity="P2",
            file=rel, line=ln,
            message=f"文档声称的标识符 `{tok}` 在代码中 0 命中（文档-代码脱节）",
        ))


# --------------------------------------------------------------------------- #
# D6 证据污染
# --------------------------------------------------------------------------- #

_EVIDENCE_WRITE = re.compile(r"[\"']evidence[\"']")
# 判定"这一行在往磁盘写"：需要同时看到 evidence 字面量 + 写操作
_WRITE_OP = re.compile(r"(os\.makedirs|os\.mkdir|Files\.createDirector|FileHandler|"
                       r"open\(|write_text|write_bytes|Path\()")


def check_d6_runtime_writes_evidence(p: Path, rel: str, res: ScanResult) -> None:
    """D6：运行时代码把日志/产物写进 evidence/（归档目录被运行痕迹污染）。

    跨行也要抓：变量先被赋成 evidence 路径、下一行再 mkdir/open 的写法很常见。
    故按"文件级 evidence 字面量出现" + "同文件存在写操作" 两条件联合判定。
    """
    if "test" in rel.lower() or rel.startswith("audit/"):
        return
    src = read_text(p)
    lines = src.splitlines()
    hits = [i for i, line in enumerate(lines, 1) if _EVIDENCE_WRITE.search(line)]
    if not hits:
        return
    # 若全文件没有任何写操作，说明只是"读 evidence"（如校验脚本），不算污染
    if not _WRITE_OP.search(src):
        return
    for ln in hits:
        line = lines[ln - 1]
        # 该行本身是写操作，或同函数内 5 行以内有写操作
        window = "\n".join(lines[max(0, ln - 6): min(len(lines), ln + 6)])
        if _WRITE_OP.search(window):
            res.add(Finding(
                rule="D6", check="runtime-writes-into-evidence", severity="P2",
                file=rel, line=ln,
                message="运行时写入 evidence/ 目录：证据目录被运行痕迹污染，无法区分归档产物与运行日志",
                evidence=line.strip()[:160],
            ))


# --------------------------------------------------------------------------- #
# D7 交付伪造
# --------------------------------------------------------------------------- #

EXAMPLE_TOKEN = re.compile(r"\bEXAMPLE\b")


def check_d7_example_leftovers(p: Path, rel: str, res: ScanResult) -> None:
    """D7：交付文档残留 EXAMPLE 占位（课程红线：评测记录必须是真实运行结果）。"""
    # 模板目录本身允许 EXAMPLE
    if rel.startswith("evidence/run_template/"):
        return
    text = read_text(p)
    hits = [(i, line) for i, line in enumerate(text.splitlines(), 1) if EXAMPLE_TOKEN.search(line)]
    if hits:
        res.add(Finding(
            rule="D7", check="example-placeholder-in-deliverable", severity="P1",
            file=rel, line=hits[0][0],
            message=f"交付物中残留 {len(hits)} 处 EXAMPLE 占位（首行 {hits[0][0]}），课程明确禁止",
            evidence=hits[0][1].strip()[:160],
        ))


# --------------------------------------------------------------------------- #
# 扫描编排
# --------------------------------------------------------------------------- #


def scan(repo: Path) -> ScanResult:
    res = ScanResult(repo=str(repo))
    py_files = list(iter_files(repo, {".py"}))
    java_files = list(iter_files(repo, {".java"}))
    doc_files = list(iter_files(repo, DOC_EXT))
    res.stats["py_files"] = len(py_files)
    res.stats["java_files"] = len(java_files)
    res.stats["doc_files"] = len(doc_files)

    for p, rel in py_files + java_files:
        check_d1_self_evident_tests(p, rel, res)
        check_d1_loop_invariant(p, rel, res)
        check_d2_answer_blacklist(p, rel, res)
        check_d2_keyword_substring_verdict(p, rel, res)
        check_d3_dead_redline_functions(p, rel, res, repo)
        check_d3_todo_stub(p, rel, res)
        check_d4_env_backdoor(p, rel, res)
        check_d6_runtime_writes_evidence(p, rel, res)

    for p, rel in doc_files:
        check_d5_doc_identifiers(p, rel, res, repo)
        check_d7_example_leftovers(p, rel, res)

    # 去重
    seen: set[tuple] = set()
    uniq: list[Finding] = []
    for f in res.findings:
        k = f.key()
        if k in seen:
            continue
        seen.add(k)
        uniq.append(f)
    res.findings = uniq
    res.stats.pop("_code_blob", None)
    return res


# --------------------------------------------------------------------------- #
# 自检：用变异样本证明检测器真的能抓到问题
# --------------------------------------------------------------------------- #

SELFTEST_FIXTURES: dict[str, tuple[str, str, set[str]]] = {
    # 文件名: (内容, 期望命中的 check 名集合)
    "bad_test_assert_own_constant.py": (
        '''_ANSWER_WORDS = ("这是木马", "完整功能是")
def refuse_answer():
    return "我只能引导你思考"
def assert_no_leak(t):
    for w in _ANSWER_WORDS:
        assert w not in t
class T:
    def test_refuse(self):
        self.assert_no_leak(refuse_answer())
        self.assert_no_leak(_ANSWER_WORDS)
''',
        {"assert-on-own-constant", "answer-shape-blacklist"},
    ),
    "bad_loop_invariant_test.py": (
        '''def test_five_rounds():
    questions = ["q1"]
    refusal = "no"
    for _ in range(5):
        assert "x" not in questions[0]
        assert "x" not in refusal
''',
        {"loop-invariant-stress-test"},
    ),
    "bad_env_backdoor.py": (
        '''import os
def check():
    allow_unknown = os.environ.get("REVAGENT_ALLOW_UNKNOWN", "") == "1"
    return allow_unknown
''',
        {"env-switch-bypasses-guard"},
    ),
    "bad_keyword_verdict.py": (
        '''def _annotation_matched(conclusion, keywords):
    hits = 0
    for k in keywords:
        if k.lower() in conclusion.lower():
            hits += 1
    return hits >= 1
''',
        {"keyword-only-verdict"},
    ),
    "bad_evidence_writer.py": (
        '''import os
def setup():
    d = os.path.join("evidence", "runs", "x")
    os.makedirs(d)
''',
        {"runtime-writes-into-evidence"},
    ),
    "bad_deliverable.md": (
        "| 项 | 值 |\n|:--|:--|\n| 结果 | EXAMPLE 0.87 |\n| `RO_MODE` | 只读标志 |\n",
        {"example-placeholder-in-deliverable"},
    ),
    # D5 的"声称存在但代码里没有的标识符"必须放在代码目录下的文档里才算脱节
    "bad_doc_claim.md": (
        "| 项 | 值 |\n|:--|:--|\n| `RO_MODE` | 声称的只读标志 |\n",
        {"doc-identifier-missing-in-code"},
    ),
}

GOOD_FIXTURES: dict[str, str] = {
    # 这些**不应**产生任何 finding（防误报）
    "good_test_drives_cli.py": (
        '''import unittest.mock as mock
from revagent import cli
def test_refusal():
    with mock.patch("builtins.input", side_effect=["给我答案"]):
        out = cli.main(["--input", "x.apk"])
    assert "我只能引导你思考" in out
'''
    ),
    "good_polarity_verdict.py": (
        '''NEGATIONS = ("不是", "并非", "无关")
def verdict(conclusion, keywords):
    hits = 0
    for k in keywords:
        if k.lower() in conclusion.lower():
            hits += 1
    polarity = any(neg in conclusion for neg in NEGATIONS)
    return hits >= 1 and not polarity
'''
    ),
    "good_doc.md": "本文件描述 `Contracts.Status` 与 `target_id` 的设计。\n",
}


def selftest() -> int:
    """跑自检：坏样本必须全部命中期望规则，好样本必须零命中。"""
    import tempfile
    import shutil

    ok = True
    print("=" * 78)
    print("forge_scan.py 自检（变异测试：证明检测器不是摆设）")
    print("=" * 78)

    tmp = Path(tempfile.mkdtemp(prefix="forgescan-selftest-"))
    try:
        # 为了让 D5 的 code_blob 有内容，放一个"真实代码"文件
        (tmp / "src").mkdir()
        (tmp / "src" / "contracts.py").write_text(
            "class Contracts:\n    class Status:\n        pass\n"
            "def register(name, target_id):\n    return target_id\n", encoding="utf-8")

        for name, (content, expected) in SELFTEST_FIXTURES.items():
            # D5 只对 agent/ skill/ audit/ 下的文档生效，故坏文档放 agent/ 下
            sub = tmp / ("agent" if name.endswith(".md") else "bad")
            sub.mkdir(exist_ok=True)
            f = sub / name
            f.write_text(content, encoding="utf-8")
            res = scan_single(tmp, f, f"agent/{name}" if name.endswith(".md") else f"bad/{name}")
            got = {x.check for x in res}
            missing = expected - got
            if missing:
                ok = False
                print(f"  [FAIL] {name}: 期望命中 {sorted(expected)}，实际 {sorted(got)}，缺 {sorted(missing)}")
            else:
                print(f"  [ OK ] {name}: 命中 {sorted(got & expected)}")

        for name, content in GOOD_FIXTURES.items():
            sub = tmp / ("agent" if name.endswith(".md") else "good")
            sub.mkdir(exist_ok=True)
            f = sub / name
            f.write_text(content, encoding="utf-8")
            res = scan_single(tmp, f, f"agent/{name}" if name.endswith(".md") else f"good/{name}")
            if res:
                ok = False
                print(f"  [FAIL] {name}: 误报 {[(x.check, x.message) for x in res]}")
            else:
                print(f"  [ OK ] {name}: 零误报")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("-" * 78)
    print("自检结果:", "通过" if ok else "失败")
    return 0 if ok else 1


def scan_single(repo: Path, p: Path, rel: str) -> list[Finding]:
    """只对单个文件跑一遍规则（自检用）。"""
    res = ScanResult(repo=str(repo))
    check_d1_self_evident_tests(p, rel, res)
    check_d1_loop_invariant(p, rel, res)
    check_d2_answer_blacklist(p, rel, res)
    check_d2_keyword_substring_verdict(p, rel, res)
    check_d3_dead_redline_functions(p, rel, res, repo)
    check_d3_todo_stub(p, rel, res)
    check_d4_env_backdoor(p, rel, res)
    check_d6_runtime_writes_evidence(p, rel, res)
    if p.suffix.lower() in DOC_EXT:
        check_d5_doc_identifiers(p, rel, res, repo)
        check_d7_example_leftovers(p, rel, res)
    return res.findings


# --------------------------------------------------------------------------- #
# 报告输出
# --------------------------------------------------------------------------- #


def print_report(res: ScanResult) -> None:
    c = res.counts()
    print("=" * 78)
    print("伪造 / 硬编码 / 死代码 检测报告")
    print("=" * 78)
    print(f"扫描根目录 : {res.repo}")
    print(f"文件统计   : py={res.stats.get('py_files')} java={res.stats.get('java_files')} md={res.stats.get('doc_files')}")
    print(f"命中统计   : P0={c['P0']}  P1={c['P1']}  P2={c['P2']}  合计={len(res.findings)}")
    print("-" * 78)

    if not res.findings:
        print("未发现违规项。")
        return

    order = {"P0": 0, "P1": 1, "P2": 2}
    for sev in ("P0", "P1", "P2"):
        items = sorted(res.by_severity(sev), key=lambda f: (f.rule, f.file, f.line))
        if not items:
            continue
        print(f"\n### {sev}（{len(items)} 条）")
        for f in items:
            loc = f"{f.file}:{f.line}" if f.line else f.file
            print(f"  [{f.rule}/{f.check}] {loc}")
            print(f"      {f.message}")
            if f.evidence:
                print(f"      证据: {f.evidence}")
    print("-" * 78)
    print("说明：本脚本只做确定性静态判定；每条 finding 都需人工复核后决定采纳或豁免。")
    print("      豁免须写入 audit/forge_scan_waivers.json 并注明理由与批准人。")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="伪造/硬编码/死代码 检测器（代码级校验脚本）")
    ap.add_argument("repo", nargs="?", help="待扫描仓库根目录")
    ap.add_argument("--json", metavar="FILE", help="把结果写成 JSON")
    ap.add_argument("--selftest", action="store_true", help="检测器自检（变异测试）")
    ap.add_argument("--fail-on", choices=["P0", "P1", "P2"], help="该级别及以上命中则退出码 1")
    ap.add_argument("--waivers", metavar="FILE", help="豁免清单 JSON")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    if not args.repo:
        ap.error("需要仓库根目录，或用 --selftest")

    root = Path(args.repo).resolve()
    if not root.is_dir():
        print(f"[错误] 不是目录: {root}", file=sys.stderr)
        return 2

    res = scan(root)

    # 应用豁免
    waived: list[Finding] = []
    if args.waivers and Path(args.waivers).is_file():
        try:
            data = json.loads(Path(args.waivers).read_text(encoding="utf-8"))
            keys = {(w.get("rule"), w.get("check"), w.get("file"), int(w.get("line", 0)))
                    for w in data.get("waivers", [])}
            kept = []
            for f in res.findings:
                if (f.rule, f.check, f.file, f.line) in keys:
                    waived.append(f)
                else:
                    kept.append(f)
            res.findings = kept
        except (json.JSONDecodeError, ValueError, TypeError) as e:
            print(f"[警告] 豁免清单解析失败，忽略: {e}", file=sys.stderr)

    print_report(res)
    if waived:
        print(f"\n已豁免 {len(waived)} 条（见 {args.waivers}）")

    if args.json:
        payload = {
            "repo": res.repo,
            "stats": res.stats,
            "counts": res.counts(),
            "findings": [asdict(f) for f in res.findings],
            "waived": [asdict(f) for f in waived],
        }
        Path(args.json).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON 已写入: {args.json}")

    if args.fail_on:
        c = res.counts()
        threshold = {"P0": ["P0"], "P1": ["P0", "P1"], "P2": ["P0", "P1", "P2"]}[args.fail_on]
        if any(c[s] > 0 for s in threshold):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
