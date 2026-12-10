# 开发流程规范

> 路径：`docs/conventions/dev-workflow.md`  
> 关联：`design/ai-usage-rules.md`、`brief/proposal.md` 模块六

## 1. 分支策略

- `main`：可发布稳定版本，禁止直接推送
- `dev`：开发集成分支
- `feature/<阶段>-<模块>`：功能分支，如 `feature/s1-parser`
- `fix/<验收ID>`：修复分支，如 `fix/NACC-03`

## 2. PR 流程

1. 功能分支开发完成 → 自测通过 → 提 PR 到 `dev`
2. 至少 1 人 review（轮换制，见 §4）
3. CI 须通过：静态检查 + 全套 T-PUB + NACC 测试
4. 合入后删除功能分支

## 3. AI-assisted 标注

- AI 辅助产出的代码/文档须在 PR 描述标注 `AI-assisted`
- 在 `review/ai-usage-log.md` 追加条目：用途、prompt 摘要、人审查结论
- 未标注的产出视为人独立完成，按人产出标准检查
- AI 生成的测试当作候选线索，须人评审后入库（章节01 p35）

## 4. 轮换分工

| 阶段 | 实现者 | 验证者 |
|---|---|---|
| 阶段 1：输入解析与引导提问 | A1 | A2 |
| 阶段 2：结论校验与偏差报告 | A2 | A1 |
| 阶段 3：会话归档与恢复 | A1 | A2 |
| 阶段 4：负向验收与受控反例 | A2 | A1 |

- 每人至少 1 次实现 + 1 次验证
- 禁止一人只写代码、一人只写报告
- 验证者签署结论，AI 输出不等于签署

## 5. 契约变更流程

1. 提出方写 Change 提案到 `review/contract-change-log.md`
2. 说明影响的不变量、受影响验收项、回归测试范围
3. 两人确认后同步更新 `design/intent.md`、`brief/proposal.md`、`eval/criteria.md`
4. AI 提出的变更须人审查，否决记录于 `design/ai-usage-rules.md` §3

## 6. 提交信息

格式：`<type>(<scope>): <subject>`

- type：`feat` / `fix` / `docs` / `refactor` / `test` / `chore`
- scope：模块名或验收 ID
- 示例：`feat(parser): 支持导出组件模式识别 (F-01)`、`fix(archiver): 原子写防损坏 (NACC-04)`

## 7. 禁止

- 禁止直接 push `main`
- 禁止跳过 review 合入
- 禁止 AI 直接修改契约文档定稿
- 禁止为通过测试而删除/弱化测试（章节01 p20 变量 H/S）