# Review：实验记录、Change、互评签署

> 路径：`review/README.md`  
> 关联：`design/ai-usage-rules.md`、`docs/conventions/dev-workflow.md`  
> 说明：本目录存对运行事实的**解释与复核**（事实在 `evidence/`）。

## 目录内容

| 文件 | 用途 |
|---|---|
| `ai-suggestions.md` | AI 建议待审列表与否决记录 |
| `ai-usage-log.md` | AI 辅助产出留痕（AI-assisted 标注） |
| `contract-change-log.md` | 契约变更记录（两人确认） |
| `experiment-log.md` | 实验记录（O4 取舍、成本对比） |
| `peer-review.md` | 互评签署（A1/A2 互签验证结论） |

## 签署规则

- 所有验证结论由验证者（人）签署，AI 输出不等于签署（`design/ai-usage-rules.md` §2）
- 签署格式：`[验收ID] 验证者:XX 时间:YYYY-MM-DD 结论:通过/不通过 证据:evidence/...`
- 不通过项须附 Finding 与修复计划