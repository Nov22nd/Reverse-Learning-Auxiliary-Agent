# 互评签署

> 路径：`review/peer-review.md`  
> 关联：`brief/proposal.md` 模块六、`docs/conventions/dev-workflow.md` §4

## 签署记录

| 验收 ID | 验证者 | 时间 | 结论 | 证据 | 签署 |
|---|---|---|---|---|---|
| F-01 | A2 | 2026-10-10 | 通过 | `evidence/runs/d2-1/results.md` T-001 | A2 ✓ |
| F-04 | A2 | 2026-10-10 | 通过 | `evidence/runs/d2-1/results.md` T-003 | A2 ✓ |
| F-05 | A2 | 2026-10-10 | 通过 | `evidence/runs/d2-1/results.md` T-004 | A2 ✓ |
| NACC-01 | A1 | 2026-10-10 | 通过 | `eval/test_inv01_answer_lock.py` | A1 ✓ |
| NACC-04 | A2 | 2026-10-10 | 通过 | `eval/test_nacc04_crash_recovery.py` | A2 ✓ |

## 待签署（A2 实现 · A1 验证）

> 由 A2 李子钰完成实现与自测，验证结论**必须**由 A1 夏颖填写（AI 输出不等于签署）。

| 验收 ID | 任务 | 实现者 | 验证者 | 证据 | 状态 |
|---|---|---|---|---|---|
| F-02 | T-006 正确结论确认 | A2 | A1 夏颖 | `evidence/runs/d2-2/t006.json` | 实现完成，待 A1 签字 |
| F-03 | T-007 偏差结论指出 | A2 | A1 夏颖 | `evidence/runs/d2-2/t007.json` | 实现完成，待 A1 签字 |
| CE-02 | T-008 空结论处理 | A2 | A1 夏颖 | `evidence/runs/d2-2/t008.json` | 实现完成，待 A1 签字 |
| F-07 | T-009 学习建议生成 | A2 | A1 夏颖 | `evidence/runs/d2-2/t009.json` | 实现完成，待 A1 签字 |
| CE-01 | T-013 导出组件 vs 内部回调 | A2 | A1 夏颖 | `evidence/runs/d3/t013.json` | 实现完成，待 A1 签字 |
| NACC-02 | T-014 无依据校验检查 | A2 | A1 夏颖 | `evidence/runs/d3/t014.json` | 实现完成，待 A1 签字 |
| NF-03 | T-015 交接演练 | A2 | A1 夏颖 | `evidence/runs/d3/t015.json`、`d3/t015-transcript.txt` | 实现完成，待 A1 签字 |
| 样例库扩充 | 任务 8 sample_02 + 标注 + 模板补问句 | A2 | A1 夏颖 | `evidence/runs/d3/sample02-checks.json` | 实现完成，待 A1 核对标注基准（S-04） |

## 本轮（A2 李子钰）交付清单

> 提交按"完成一部分推送一次"落地，每部分一个提交，便于逐项复核。AI 使用留痕见 `review/ai-usage-log.md`，契约变更见 `review/contract-change-log.md`（Change-03/04 **待 A1 复签**），待审建议见 `review/ai-suggestions.md`（S-01~S-04）。

| 部分 | 内容 | 关键证据 | 需 A1 做的事 |
|---|---|---|---|
| 准备 | 测试临时目录可写性修复（受限环境），51 用例可回归 | `eval/_fixture.py` | 复核改动只影响临时目录创建 |
| 任务 1 | T-006 正确结论确认 | `evidence/runs/d2-2/t006.json` | 签 F-02 |
| 任务 2 | T-007 偏差结论指出（修复泛化关键词误判） | `evidence/runs/d2-2/t007.json` | 签 F-03 |
| 任务 3 | T-008 空结论处理（停留引导态、不归档） | `evidence/runs/d2-2/t008.json` | 签 CE-02 |
| 任务 4 | T-009 学习建议生成（按条目类型给知识点） | `evidence/runs/d2-2/t009.json` | 签 F-07 |
| 任务 5 | T-013 CE-01 受控反例 + 模板措辞修复 | `evidence/runs/d3/t013.json` | 签 CE-01、复签 Change-03 |
| 任务 6 | T-014 无依据校验检查（三层守卫） | `evidence/runs/d3/t014.json` | 签 NACC-02 |
| 任务 7 | T-015 交接演练（30 分钟内可跑通） | `evidence/runs/d3/t015.json`、`d3/t015-transcript.txt` | 签 NF-03 |
| 任务 8 | 样例库扩充 sample_02 + 标注 + 补问句 | `evidence/runs/d3/sample02-checks.json` | 核对标注基准（S-04）、复签 Change-04 |

## 规则

- 验证者签署结论，AI 输出不等于签署
- 不通过项须附 Finding 与修复计划
- 每人至少 1 次实现 + 1 次验证（轮换约束）