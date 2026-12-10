"""学习建议生成器。

根据校验结果输出知识点级学习建议。不输出完整答案（INV-01）。
知识点按"偏差落在哪类条目"取：组件 / 权限 / 端点 / 存储 / 控制流（F-07）。
关联：F-07、T-009、CE-01。
"""

from __future__ import annotations

from .parser import ParseResult
from .validator import ValidationReport

# 与校验判定对应的通用建议（不含答案级功能描述）
_SUGGESTIONS_BY_VERDICT = {
    "结论正确": ["可尝试更复杂的样例，如含多组件跳转与本地存储的 APK。"],
    "结论存在偏差": [
        "建议复习 AndroidManifest 组件注册：导出组件、权限声明与调用来源的关系。",
        "建议练习权限与端点识别：对照功能判断敏感权限、网络端点与本地存储的作用。",
    ],
    "需进一步引导": ["请先回答引导提问，再提交结论。"],
    "无法校验": ["请确认输入为有效的教学样例 APK（含清单与入口清单）。"],
}

# 按条目类型给出的针对性复习方向（只说"补哪类知识"，不给样例的实际功能）
_KIND_SUGGESTIONS = {
    "component": "建议复习清单组件注册：exported 属性、intent-filter 与调用来源三者的关系，练习判断一个条目能否被外部调用。",
    "permission": "建议复习权限语义与最小权限原则：把声明的权限与实际功能所需做对照，判断哪项属于必要、哪项属于多余。",
    "endpoint": "建议复习网络端点识别：在入口清单里追踪端点出现的调用点，据调用场景推断它承载的数据流向。",
    "storage": "建议复习本地存储方式差异：SharedPreferences / SQLite / 应用目录 / WebView 的访问范围与隔离边界各有什么不同。",
    "branch": "建议复习控制流识别：对比回调、定时任务、外部触发的触发条件，只看触发路径，不直接猜功能。",
}

_MAX_SUGGESTIONS = 3

# 只有"需要补知识"的判定才追加针对性建议；结论正确时不重复提示知识点
_TARGETED_VERDICTS = ("结论存在偏差", "需进一步引导")


def generate_suggestions(
    report: ValidationReport,
    result: ParseResult | None = None,
) -> list[str]:
    """生成学习建议。

    Args:
        report: 校验报告。
        result: 解析结果（可选）。给出时按偏差命中条目类型补充针对性建议（F-07）。

    Returns:
        ≥1 条建议，按"针对性 → 通用"排序，均不含答案级功能描述。
    """
    suggestions: list[str] = []

    if report.verdict in _TARGETED_VERDICTS:
        for kind in _ref_kinds(report, result):
            text = _KIND_SUGGESTIONS.get(kind)
            if text and text not in suggestions:
                suggestions.append(text)

    for text in _SUGGESTIONS_BY_VERDICT.get(report.verdict, ["请继续练习。"]):
        if text not in suggestions:
            suggestions.append(text)

    return suggestions[:_MAX_SUGGESTIONS]


def _ref_kinds(report: ValidationReport, result: ParseResult | None) -> list[str]:
    """把报告的条目引用映射为条目类型（保持出现顺序、去重）。"""
    if result is None or not report.refs:
        return []
    ref_to_kind = {f.ref: f.kind for f in result.features}
    kinds: list[str] = []
    for ref in report.refs:
        kind = ref_to_kind.get(ref)
        if kind and kind not in kinds:
            kinds.append(kind)
    return kinds