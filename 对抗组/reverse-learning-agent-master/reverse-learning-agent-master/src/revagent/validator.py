"""结论校验引擎。

将学习者结论文本与参考标注按 APK 条目引用比对（ADR-005）。
每条结论关联 ≥1 个可追溯条目引用（组件名 / 权限名 / 端点 / 存储条目）。
不输出完整正确答案（INV-01）。
关联：S-03、F-02、F-03、NACC-02、CE-01、CE-02。
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass

from .parser import ParseResult

# 条目引用：组件名、权限名、URL/端点、类/方法名、资源条目
_REF_RE = re.compile(
    r"([A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+){2,}|"
    r"android\.permission\.[A-Z_]+|https?://[^\s\"']+|/[A-Za-z0-9_/]+)"
)

# 泛化中文提示词需同时命中 ≥2 条才算该条目标注被认可（防止"本地""网络"这类词误命中）
_MIN_WEAK_HITS = 2

# 空结论（CE-02）：直接回车、空白或"我不知道"类表述，一律回到引导态，不做对错判定
_EMPTY_CONCLUSIONS = ("", "我不知道", "不知道", "不清楚", "没看出来", "不会", "嗯")

# 否定性判定：这些判定的结论必须带条目引用（NACC-02）
_NEGATIVE_VERDICTS = ("结论存在偏差",)

# 否定性表述词：出现即视为"指出不符/有误"，该分句内必须点名条目引用
_NEGATION_WORDS = ("不符", "不一致", "有误", "不正确", "错误", "未通过")


@dataclass
class ValidationReport:
    """校验报告。"""

    verdict: str
    refs: list[str]
    detail: str
    hint: str

    def to_dict(self) -> dict:
        return {
            "verdict": self.verdict,
            "refs": self.refs,
            "detail": self.detail,
            "hint": self.hint,
        }


@dataclass
class Annotation:
    """参考标注（按 APK 条目）。"""

    ref: str
    observation: str
    hint_keywords: list[str]


def load_annotations(samples_dir: str, sample_id: str) -> list[Annotation]:
    """加载某样例的参考标注。标注由人编写（O1 人机责任）。"""
    path = os.path.join(samples_dir, f"{sample_id}.json")
    if not os.path.isfile(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [
        Annotation(
            ref=a["ref"],
            observation=a["observation"],
            hint_keywords=a.get("hint_keywords", []),
        )
        for a in data.get("annotations", [])
    ]


def validate(
    conclusion: str,
    annotations: list[Annotation],
    result: ParseResult,
) -> ValidationReport:
    """校验学习者结论。

    Args:
        conclusion: 学习者结论文本。
        annotations: 参考标注列表。
        result: 解析结果（提供条目引用集合）。

    Returns:
        ValidationReport: 含判定、条目引用、细节、方向性提示。
    """
    if _is_empty_conclusion(conclusion):
        return _reguide_report(result)

    conclusion_lower = conclusion.lower()
    result_refs = set(result.refs)
    matched_refs: list[str] = []
    correct_hits = 0
    for ann in annotations:
        if ann.ref not in result_refs and result_refs:
            continue
        if _annotation_matched(conclusion_lower, ann):
            correct_hits += 1
            matched_refs.append(ann.ref)

    if not result.refs:
        return ValidationReport(
            verdict="无法校验",
            refs=[],
            detail="未识别到可校验的 APK 特征条目。",
            hint="请确认输入为有效的教学样例 APK。",
        )

    if correct_hits >= 1 and matched_refs:
        return ValidationReport(
            verdict="结论正确",
            refs=matched_refs,
            detail=f"在 {matched_refs[0]} 处的观察与参考标注一致。",
            hint="可继续练习下一个样例。",
        )

    return _bias_report(conclusion_lower, annotations, result)


def _bias_report(
    conclusion_lower: str,
    annotations: list[Annotation],
    result: ParseResult,
) -> ValidationReport:
    """偏差结论报告：只引用条目差异，不给实际功能结论（F-03 / CE-01 / INV-01）。"""
    result_refs = list(result.refs)
    ref = _bias_ref(conclusion_lower, annotations, result_refs)
    return ValidationReport(
        verdict="结论存在偏差",
        refs=[ref],
        detail=(
            f"结论与参考标注在条目 {ref} 上不一致："
            "该条目的清单属性与入口清单中的调用关系，不支持你给出的判断。"
        ),
        hint=(
            "下一步思考方向：① 回到清单定位该条目的注册位置；"
            "② 比较它与清单中其他条目的属性差异；"
            "③ 再到入口清单确认哪些调用点连接到它。"
        ),
    )


def _bias_ref(
    conclusion_lower: str,
    annotations: list[Annotation],
    result_refs: list[str],
) -> str:
    """选定偏差结论的引用条目：优先与结论中"强关键词"沾边的标注条目，否则取首个解析条目。

    只返回条目名（可追溯引用），不返回观察内容，避免把答案写进报告（INV-01）。
    """
    ref_set = set(result_refs)
    for ann in annotations:
        if ann.ref not in ref_set:
            continue
        if any(_is_strong_keyword(k) and k.lower() in conclusion_lower for k in ann.hint_keywords):
            return ann.ref
    return result_refs[0] if result_refs else "该条目"


def _is_strong_keyword(keyword: str) -> bool:
    """强关键词判定：含 ASCII 标识符（组件名/权限名/端点）或较长，可单条命中。

    纯中文的泛化词（"本地""网络""存储"）单独出现极易误命中——
    例如"这是本地定时回调任务"里的"本地"会把偏差结论误判为正确（F-03 失败）。
    """
    if re.search(r"[A-Za-z0-9]", keyword):
        return True
    return len(keyword) >= 6


def _annotation_matched(conclusion_lower: str, ann: Annotation) -> bool:
    """判断结论是否命中某条标注：强关键词 1 条即可，泛化词需 ≥2 条同时命中（F-02 / F-03）。"""
    strong = 0
    weak = 0
    for k in ann.hint_keywords:
        if k.lower() not in conclusion_lower:
            continue
        if _is_strong_keyword(k):
            strong += 1
        else:
            weak += 1
    return strong >= 1 or weak >= _MIN_WEAK_HITS


def _is_empty_conclusion(conclusion: str) -> bool:
    """空结论判定（CE-02）：容忍首尾标点与空白。"""
    text = conclusion.strip().strip("。.!！?？~～、 ")
    return text in _EMPTY_CONCLUSIONS


def _reguide_report(result: ParseResult) -> ValidationReport:
    """空结论处理：不做对错判定，输出更细粒度引导并指明可观察的具体条目（CE-02 / INV-02）。"""
    refs = result.refs[:3]
    if refs:
        hint = "请尝试指明你观察到的具体组件、权限或端点，可先从这些条目入手：" + "、".join(refs)
    else:
        hint = "请尝试指明你观察到的具体组件、权限或端点。"
    return ValidationReport(
        verdict="需进一步引导",
        refs=[],
        detail="你还没有给出可校验的结论，本轮保持引导状态：先说清你在哪个条目上观察到了什么。",
        hint=hint,
    )


def assert_traceable(report: ValidationReport, result: ParseResult | None = None) -> None:
    """NACC-02 / INV-02 / C-02 守卫：任何"不符/有误"的结论都必须带条目引用。

    三层校验：
    1. 判定为偏差的结论必须有 ≥1 个条目引用；
    2. 给出解析结果时，引用必须来自该次解析（不许凭空引用）；
    3. 逐条检查 detail/hint：凡出现"不符""不一致""有误"等否定性表述的分句，
       该分句内必须点名条目引用，禁止只写"分析有误"这类无依据结论。
    """
    if report.verdict in _NEGATIVE_VERDICTS and not report.refs:
        raise AssertionError(f"NACC-02 违规：否定性结论未关联条目引用: {report!r}")

    refs = list(report.refs)
    for ref in refs:
        if not ref:
            raise AssertionError(f"INV-02 违规：条目引用为空: {report!r}")

    if result is not None and refs:
        allowed = set(result.refs)
        unknown = [r for r in refs if r not in allowed]
        if unknown:
            raise AssertionError(
                f"INV-02 违规：引用未出现在本次解析结果中: {unknown!r}"
            )

    for clause in _split_clauses(report.detail + "。" + report.hint):
        if not any(w in clause for w in _NEGATION_WORDS):
            continue
        if not any(ref in clause for ref in refs):
            raise AssertionError(
                f"NACC-02 违规：否定性表述缺少条目引用: {clause!r}（报告 refs={refs!r}）"
            )


def _split_clauses(text: str) -> list[str]:
    """按中文/英文句读切分，用于逐句核对"否定性表述是否带引用"。"""
    return [c for c in re.split(r"[。；;！!？?\n]", text) if c.strip()]
