# 观测性约定

> 路径：`docs/conventions/observability.md`  
> 关联：章节01 p34（可观察性六类对象）、章节03（Evaluation 与 Observability）

## 1. 六类可观察对象（Trace 必含）

每次 Agent 运行须记录以下六类，合起来构成完整 Trace：

| # | 对象 | 记录内容 | 存放位置 |
|---|---|---|---|
| ① | 任务定义 | 输入 APK 哈希、约束（解压后 ≤2 MB）、成功标准（关联验收 ID） | `evidence/runs/<version>/task.json` |
| ② | 上下文版本 | 实际加载的样例文件清单 + commit hash、模板库版本 | `evidence/runs/<version>/context.json` |
| ③ | 工具调用轨迹 | 每次内部调用的名称、参数摘要、返回摘要、耗时 | `evidence/runs/<version>/trace.jsonl` |
| ④ | 中间产物 | 每次文件修改的 diff（如有）、解析中间结果 | `evidence/runs/<version>/artifacts/` |
| ⑤ | 成本计量 | Token 消耗（本项目零 LLM，恒为 0）、墙钟时间、调用次数 | `evidence/runs/<version>/cost.md` |
| ⑥ | 验证结果 | 每次测试的输入、输出、通过与否、关联验收 ID | `evidence/runs/<version>/results.md` |

> **阶段落地说明**：开题阶段仅落地 ⑤ 成本计量（`cost.md`）与 ⑥ 验证结果（`results.md`），①~④ 随 D2/D3 阶段逐步补齐（见 `evidence/README.md`）。

## 2. 三项最小判断（章节03）

| 判断 | 含义 | 落地 |
|---|---|---|
| 有记录 | 能在关键位置看到实际值 | 上述六类对象均落盘 |
| 能关联 | 知道记录属于哪一次运行 | 所有记录含 `session_id` 与 `run_version` |
| 能定位 | 能回答一个具体问题 | Trace 可按 `event` 类型过滤，按 `ts` 排序 |

## 3. 两类"日志"区分

| 类型 | 含义 | 本项目对应 |
|---|---|---|
| 业务输入日志 | 被分析的输入（教学样例 APK、学习者结论） | `data/sessions/<id>.json` 中的 `input_hash`、`learner_conclusion` |
| 程序运行日志 | 程序自身处理过程的记录 | `evidence/runs/<version>/run.log` |

二者不可混淆：分析"程序为何算错"须看运行日志，而非业务输入。

## 4. 不保证

- 观测性不保证唯一根因（章节03）
- 观测性不等于模型内部解释或思维链（章节01 p33）
- Trace 是行为证据，不是"它想了什么"的证据

## 5. 评估词汇（章节01 p51）

描述运行结果时使用统一词汇：

- **Task**：交给 Agent 的明确工作单元
- **Trial**：对同一 Task 的一次完整运行
- **Trace**：一次 Trial 的完整可观察记录（上述六类合集）
- **Grader**：判定结果好坏的机制（测试套件 + 人工评审）
- **Outcome**：Trial 的可判定终态（通过/失败/部分完成）
- **Harness**：承载运行的环境与脚手架

## 6. 证据级别标注

任何关于系统能力的结论须标注证据级别（章节01 p52）：

- E1 轶事 / E2 受控演示 / E3 有记录的真实数据 / E4 结构化基准 / E5 可复现对照实验
- 本项目开题阶段证据为 E3（有记录的真实项目数据），不外推为普遍结论