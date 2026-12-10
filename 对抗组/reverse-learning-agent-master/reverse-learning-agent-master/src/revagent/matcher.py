"""模式匹配引擎。

加载只读模板库，按匹配优先级排序。模板文本由人审查，不含答案（INV-01）。
关联：ADR-001、ADR-004、F-01。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass


@dataclass
class Template:
    """引导提问模板。"""

    pattern: str
    questions: list[str]
    observation_type: str


_FALLBACK_TEMPLATES: list[Template] = [
    Template(
        pattern="exported_component",
        questions=[
            "观察清单条目 {ref}：它在清单里是怎么注册的？注册信息包含哪几项属性？",
            "该条目在清单中的注册方式，暗示它会被哪些来源调用？",
            "除了清单里的声明，入口清单中是否有与 {ref} 对应的调用点？",
        ],
        observation_type="component",
    ),
    Template(
        pattern="permissions",
        questions=[
            "权限 {ref} 被声明后，可能用于访问哪类资源？",
            "对照应用功能判断，这项权限是否为完成功能所必需？",
            "如果去掉权限 {ref}，入口清单里哪一处功能会失效？",
        ],
        observation_type="permission",
    ),
    Template(
        pattern="network_endpoint",
        questions=[
            "端点 {ref} 对应的调用出现在什么场景下？",
            "该网络交互可能传输哪一类数据？请结合上下文观察。",
            "端点在入口清单里由哪个方法发起调用？先找出这个调用点。",
        ],
        observation_type="endpoint",
    ),
    Template(
        pattern="data_storage",
        questions=[
            "存储特征 {ref} 对应的本地数据保存在哪里？",
            "该存储方式对数据隔离与访问范围有什么影响？",
            "这份本地数据在应用卸载或清缓存后还会留下什么？",
        ],
        observation_type="storage",
    ),
    Template(
        pattern="control_flow",
        questions=[
            "分支/回调 {ref} 在什么条件下被触发？",
            "回调或判断分支的上下游分别连接了哪些组件？",
            "这个触发来源是定时任务、系统广播还是外部调用？从哪里能判断出来？",
        ],
        observation_type="control_flow",
    ),
    Template(
        pattern="fallback",
        questions=["这份 APK 的整体结构是怎样的？请从清单组件与入口清单入手观察。"],
        observation_type="general",
    ),
]

_PRIORITY = ["exported_component", "permissions", "network_endpoint", "data_storage", "control_flow", "fallback"]


def load_templates(templates_dir: str | None = None) -> list[Template]:
    """加载模板库。优先从 templates_dir 读 JSON，失败回退内置模板。

    模板库只读加载，运行期不可变（ADR-004）。
    """
    if not templates_dir or not os.path.isdir(templates_dir):
        return list(_FALLBACK_TEMPLATES)

    loaded: list[Template] = []
    for name in sorted(os.listdir(templates_dir)):
        if not name.endswith(".json"):
            continue
        with open(os.path.join(templates_dir, name), "r", encoding="utf-8") as f:
            data = json.load(f)
        for item in data.get("templates", []):
            loaded.append(
                Template(
                    pattern=item["pattern"],
                    questions=item["questions"],
                    observation_type=item.get("observation_type", "general"),
                )
            )
    return loaded or list(_FALLBACK_TEMPLATES)


def match(templates: list[Template], patterns: list[str]) -> list[Template]:
    """按优先级返回命中的模板。"""
    matched: list[Template] = []
    for pat in _PRIORITY:
        if pat not in patterns:
            continue
        for t in templates:
            if t.pattern == pat:
                matched.append(t)
                break
    if not matched:
        for t in templates:
            if t.pattern == "fallback":
                matched.append(t)
                break
    return matched
