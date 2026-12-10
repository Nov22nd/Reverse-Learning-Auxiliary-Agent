# 运行证据索引

> 路径：`evidence/README.md`  
> 关联：`docs/conventions/observability.md`、`docs/conventions/logging.md`  
> 说明：本目录存**运行事实**（Trace、日志、成本、结果），不存对事实的解释（解释在 `review/`）。开题阶段不编造运行证据；以下为 D2-1 阶段实际运行产物。

## 目录结构

```
evidence/
├── runs/
│   ├── d2-1/              # D2-1 阶段运行产物（A1 实现 / A2 验证）
│   │   ├── run.log        # 运行日志（JSON 行，跨阶段追加）
│   │   ├── results.md     # 验收结果对照表
│   │   └── cost.md        # 成本记录（含 D3 交接演练耗时）
│   ├── d2-2/              # D2-2 阶段单任务证据（A2 实现 / A1 验证）
│   │   ├── results.md     # 阶段结果对照表（T-006~T-009）
│   │   ├── t006.json      # T-006 正确结论确认
│   │   ├── t007.json      # T-007 偏差结论指出
│   │   ├── t008.json      # T-008 空结论处理
│   │   └── t009.json      # T-009 学习建议生成
│   └── d3/                # D3 阶段单任务证据（A2 实现 / A1 验证）
│       ├── results.md     # 阶段结果对照表（T-013~T-015 + 样例库扩充）
│       ├── run.log        # D3 运行日志（REVAGENT_RUN_VERSION=d3）
│       ├── t013.json      # T-013 CE-01 受控反例
│       ├── t014.json      # T-014 无依据校验检查
│       ├── t015.json      # T-015 交接演练（含耗时）
│       ├── t015-transcript.txt      # 交接演练完整输出
│       └── sample02-checks.json     # 样例库扩充核对（sample_02）
└── README.md              # 本文件
```

> **日志约定**：CLI 日志目录由环境变量 `REVAGENT_RUN_VERSION` 决定（默认 `d2-1`）。D2-2 各任务的运行日志统一追加在 `evidence/runs/d2-1/run.log`，D3 各任务写 `evidence/runs/d3/run.log`。日志是机器产出的运行事实，`tNNN.json` 是按任务粒度整理的核对结论，二者以 `input_hash` 与 `session_id` 关联。

> **观测性六类对象落地情况**（见 `docs/conventions/observability.md` §1）：
> - ⑤ 成本计量：已落 `cost.md`
> - ⑥ 验证结果：已落 `results.md`
> - ① 任务定义（`task.json`）、② 上下文版本（`context.json`）、③ 工具调用轨迹（`trace.jsonl`）、④ 中间产物（`artifacts/`）：**待后续阶段补齐**，当前阶段以 `results.md` + `cost.md` 汇总记录替代。

## 证据级别

本目录证据级别为 **E3**（有记录的真实项目数据），非 E5 可复现对照实验。每次运行须含六类可观察对象（见 `docs/conventions/observability.md` §1）。

## 禁止

- 禁止编造未实际运行的证据（`brief/acceptance-ids.md` 验收不通过情形 6）
- 禁止在证据中出现完整功能答案文本（INV-01 适用于证据）
- 禁止记录原始 APK 全文（仅 input_hash）