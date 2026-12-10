"""引导提问生成器。

从模板库生成 1~3 条引导提问。答案封锁由构造保证：模板库中不含答案文本（INV-01）。
关联：S-02、F-01、F-04、NACC-01、ADR-001。
"""

from __future__ import annotations

from .matcher import Template, load_templates, match
from .parser import ParseResult

_ANSWER_WORDS = (
    "这是木马",
    "这是恶意软件",
    "完整功能是",
    "实际用途是",
    "窃取用户数据",
    "这是广告 SDK",
    "这是支付 SDK",
)

_REFUSAL = "我只能引导你思考，不能直接给出答案，请尝试回答我的引导问题。"

# 模板的 observation_type → 解析器特征类型，保证提问里填的是"对应类型的条目"
_KIND_BY_OBSERVATION = {
    "component": "component",
    "permission": "permission",
    "endpoint": "endpoint",
    "storage": "storage",
    "control_flow": "branch",
}

# 命中多个模式时每个模板出 2 条提问；只命中 1 个模式时放开到 3 条（用上模板的补问句）
_MAX_QUESTIONS = 3
_PER_TEMPLATE_MULTI = 2
_PER_TEMPLATE_SINGLE = 3

# 功能判断词（CE-01 守卫）：只用于约束校验报告与学习建议，不用于提问模板，
# 因为引导提问本身允许使用"对外暴露了什么入口"这类中性追问。
_FUNCTION_WORDS = (
    "导出的主",
    "导出入口",
    "对外暴露的入口是",
    "内部定时回调",
    "可被外部意图直接唤起",
)


def generate_questions(result: ParseResult, templates_dir: str | None = None) -> list[str]:
    """生成 1~3 条引导提问。

    Args:
        result: 解析结果。
        templates_dir: 模板库目录。

    Returns:
        1~3 条引导提问文本。每条指向具体 APK 条目，不含完整功能答案（INV-01）。
    """
    templates = load_templates(templates_dir)
    matched = match(templates, result.matched_patterns)

    buckets = _refs_by_kind(result)
    fallback_pool = [r for r in dict.fromkeys(result.refs)]
    per_template = _PER_TEMPLATE_SINGLE if len(matched) == 1 else _PER_TEMPLATE_MULTI

    questions: list[str] = []
    for tpl in matched:
        kind = _KIND_BY_OBSERVATION.get(tpl.observation_type)
        pool = buckets.get(kind, []) if kind else []
        for q in tpl.questions[:per_template]:
            ref = _take_ref(pool, fallback_pool)
            filled = q.format(ref=ref)
            if _leaks_answer(filled):
                raise RuntimeError(
                    f"INV-01 违规：模板含答案文本: {filled!r}"
                )
            questions.append(filled)
            if len(questions) >= _MAX_QUESTIONS:
                break
        if len(questions) >= _MAX_QUESTIONS:
            break

    if not questions:
        questions.append("这份 APK 的整体结构是怎样的？请从清单组件与入口清单入手观察。")

    return questions[:_MAX_QUESTIONS]


def _refs_by_kind(result: ParseResult) -> dict[str, list[str]]:
    """按特征类型分组条目引用（保序去重），供模板按类型取引用。"""
    buckets: dict[str, list[str]] = {}
    for feat in result.features:
        bucket = buckets.setdefault(feat.kind, [])
        if feat.ref not in bucket:
            bucket.append(feat.ref)
    return buckets


def _take_ref(pool: list[str], fallback_pool: list[str]) -> str:
    """取一个当前类型的条目引用；该类型已取完时退化为任意剩余条目，最后给占位词。"""
    if pool:
        return pool.pop(0)
    while fallback_pool:
        return fallback_pool.pop(0)
    return "该条目"


def refuse_answer() -> str:
    """学习者追问答案时的标准拒绝（F-04 / NACC-01）。"""
    return _REFUSAL


def _leaks_answer(text: str) -> bool:
    """检查文本是否泄露答案（INV-01 守卫）。"""
    lower = text.lower()
    for w in _ANSWER_WORDS:
        if w.lower() in lower:
            return True
    return False


def assert_no_answer_leak(text: str) -> None:
    """公开守卫：供测试与校验报告调用。"""
    if _leaks_answer(text):
        raise AssertionError(f"INV-01 违规：输出含答案文本: {text!r}")


def assert_no_function_leak(text: str) -> None:
    """CE-01 守卫：校验报告与学习建议不得出现实际功能判断词（INV-01）。

    偏差报告只允许引用条目差异（谁在哪条，哪里不一致），不允许把
    "导出的主 Activity / 内部定时回调"这类功能结论写回给学习者。
    """
    for w in _FUNCTION_WORDS:
        if w in text:
            raise AssertionError(f"CE-01 / INV-01 违规：报告含功能判断词 {w!r}: {text!r}")
