# Plan：初期计划

> 项目：逆向学习辅助 Agent  
> 日期：2026-10-10 · 存放路径：`brief/plan.md`  
> 关联：`brief/global.md`、`brief/tasks.md`、`brief/proposal.md` 模块六  
> 用途：D1→D2→D3 阶段计划、轮换分工、停止条件、预算。对应章节01 p28 Agent Loop 八件事。

---

## 1. 阶段划分

| 阶段 | 名称 | 主要交付 | 实现者 | 验证者 | 状态 |
|---|---|---|---|---|---|
| D1 | 开题 | `brief/`、`design/` 开题部分、`AGENTS.md`、`docs/conventions/`、`.context/` | A1+A2 | 互查 | 已完成 |
| D2-1 | 阶段 1：输入解析与引导提问 | `src/revagent/parser.py`、`matcher.py`、`guide.py`、`templates/`、`samples/`、`eval/test_f01*.py` | A1 | A2 | 已自测 |
| D2-2 | 阶段 2：结论校验与偏差报告 | `src/revagent/validator.py`、`eval/test_f02*.py`、`test_f03*.py` | A2 | A1 | 已自测 |
| D2-3 | 阶段 3：会话归档与恢复 | `src/revagent/archiver.py`、`eval/test_f06*.py`、`test_nacc04*.py` | A1 | A2 | 已自测 |
| D3 | 阶段 4：负向验收与受控反例 | `eval/test_nacc01*.py`、`test_ce01*.py`、`evidence/`、`release/`、`review/` | A2 | A1 | 已自测 |

---

## 2. 轮换分工

| 成员 | 实现阶段 | 验证阶段 |
|---|---|---|
| A1（夏颖） | D2-1、D2-3 | D2-2 验证、D3 验证 |
| A2（李子钰） | D2-2、D3 | D2-1 验证、D2-3 验证 |

约束：每人至少 1 次实现 + 1 次验证；禁止一人只写代码、一人只写报告。详细分工见 `brief/proposal.md` 模块六。

---

## 3. Agent Loop 八件事（每阶段须显式定义）

| # | 项 | 本项目设定 |
|---|---|---|
| ① 当前状态 | 状态机见 `design/state-permissions.md`（IDLE→PARSING→...→IDLE） |
| ② 下一步计划 | 见 `brief/tasks.md` |
| ③ 可调用工具 | 仅 Python 标准库；无网络、无 LLM、无外部 API |
| ④ 成功条件 | 对应阶段验收 ID 全部通过（见 `brief/global.md` §6） |
| ⑤ 预算 | 单阶段 ≤2 人日；Token=0（无 LLM）；墙钟见 NF-01 |
| ⑥ 停止条件 | 同一测试连续失败 3 次；或 Agent 提出改契约/不变量 → 停止升级到人 |
| ⑦ 恢复点 | 每轮交互后增量归档（ADR-002）；崩溃后 `--history` 恢复最近会话 |
| ⑧ 升级到人 | 修改不变量/标注/模板/契约 → 必须两人确认（`design/ai-usage-rules.md`） |

---

## 4. 预算

| 项 | 预算 | 说明 |
|---|---|---|
| 人力 | 每阶段 ≤2 人日，合计 ≤8 人日 | 2 人小组 |
| Token | 0 | 首版无 LLM 调用 |
| 墙钟 | 单次引导 ≤3s、校验 ≤5s（NF-01） | 2 MB 以内输入 |
| 人工审查时间 | 每阶段 ≥1 人时 | 最贵且不可省（章节01 p48） |

超预算 50% 以上时，先检查是否偏离任务定义，而非继续硬做（章节01 p62）。

---

## 5. 停止条件（统一）

1. 同一测试用例连续失败 3 次 → 停止，归因后决定修复或升级
2. Agent 提出修改 INV/标注/模板/契约 → 停止，必须两人确认
3. 答案封锁测试（T-PUB-04）任一轮失败 → 立即停止，红线事件
4. 预算超限 50% → 停止，重新评估任务定义
5. 发现规格本身漏洞 → 停止，修订规格（`brief/tasks.md`）后继续

---

## 6. 里程碑与交付物

| 里程碑 | 交付物 | 验收门 |
|---|---|---|
| D1 完成 | `brief/`、`design/`、`AGENTS.md`、`docs/conventions/`、`.context/` | 开题两道门自查（`opening-selfcheck.md`） |
| D2-1 完成 | parser/matcher/guide + samples + F-01/F-04 测试 | T-PUB-01、T-PUB-04 通过 |
| D2-2 完成 | validator + F-02/F-03 测试 | T-PUB-02、T-PUB-03 通过 |
| D2-3 完成 | archiver + F-06/NACC-04 测试 | T-PUB-06、NACC-04 通过 |
| D3 完成 | 全套 NACC/CE 测试 + evidence + release + review | 全部验收 ID 通过，签署完成 |

---

## 7. 风险与缓解

| 风险 | 缓解 |
|---|---|
| 规则模板覆盖面不足（R13） | 如实记录负结果；Change-01 分级引导缓解 |
| 标注构造耗时 | A2 专职，按样例逐条构造，不走 AI 生成 |
| 崩溃恢复未覆盖 | NACC-04 强制测试，原子写由 ADR-002 保证 |
| 答案封锁被变相破坏 | T-PUB-04 + NACC-01 + CE-01 三重测试 |