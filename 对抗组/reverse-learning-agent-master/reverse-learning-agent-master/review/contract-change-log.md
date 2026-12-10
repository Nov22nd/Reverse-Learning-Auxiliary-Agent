# 契约变更记录

> 路径：`review/contract-change-log.md`  
> 关联：`design/intent.md` §6、`docs/conventions/dev-workflow.md` §5

## 变更记录

| Change ID | 内容 | 影响不变量 | 回归测试 | 状态 |
|---|---|---|---|---|
| Change-00 | 输入形态由汇编/二进制片段改为教学虚构 APK（zipfile 解包，条目引用替代偏移量，包体上限 512 bytes→2 MB） | INV-01/02/04/05；受影响验收 F-01/02/03/05/08、CE-01 | T-PUB-01~06、NACC-01~04、CE-01 | 已由 A1/A2 确认并落地 |
| Change-03 | 引导提问模板措辞调整：导出组件类问题 Q1 由"观察导出组件 {ref}，它对外暴露了什么入口？"改为"观察清单条目 {ref}：它在清单里是怎么注册的？注册信息包含哪几项属性？" | 不改不变量，强化 INV-01（提问通道同样不得泄露"某条目是导出组件"这一结论）；受影响验收 CE-01、F-01、F-04 | CE-01（`eval/test_ce01_exported_vs_callback.py`）、F-01（`eval/test_f01_guiding.py`）、T-006/T-009 复跑 | 由 A2 提出并落地，**待 A1 复签**（T-013 阶段发现） |
| Change-04 | 引导提问模板补充"补问句"（6 个模式各 +1 条第 3 问）；提问引用改为按模板类型取对应类型条目（`guide._refs_by_kind`），且只命中 1 个模式时每个模板放开到 3 问 | 不改不变量；影响 F-01 的提问内容与数量上限（仍 ≤3 条） | F-01（`eval/test_f01_guiding.py`）、样例库扩充（`eval/test_sample_02.py` 含单模式 3 问用例）、sample_01/sample_ce01 提问复跑 | 由 A2 提出并落地，**待 A1 复签**（任务 8 阶段） |

## 计划变更（O5，未执行）

| Change ID | 内容 | 影响不变量 | 回归测试 | 状态 |
|---|---|---|---|---|
| Change-01 | 分级引导策略 | INV-01（不得破坏） | T-PUB-04 | 计划中 |
| Change-02 | 多 dex / 多架构清单归一化 | INV-02（条目引用映射回原始清单） | T-PUB-01~03 | 计划中 |

## 变更流程

1. 提出方写提案到本文件
2. 说明影响的不变量、受影响验收项、回归测试范围
3. 两人共同确认后同步更新 `design/intent.md`、`brief/proposal.md`、`eval/criteria.md`
4. AI 提出的变更须人审查，否决记录于 `ai-suggestions.md`