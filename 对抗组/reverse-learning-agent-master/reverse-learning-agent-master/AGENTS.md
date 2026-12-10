# AGENTS.md — 逆向学习辅助 Agent 项目入口

> 本文件是 Agent 与人共同的项目地图。Agent 启动时先读本文件，知道去哪找什么。

## 项目一句话定位

逆向学习辅助 Agent：面向逆向工程学习者的 CLI 教学辅助工具，仅做引导提问与结论校验，**绝不输出完整标准答案**（核心红线 INV-01），首版纯 Python 标准库、离线运行。

## 模块地图

| 目录 | 职责 | 关键文件 |
|---|---|---|
| `brief/` | 开题与契约：问题、范围、验收、责任、项目级目标/计划/任务 | `proposal.md`、`acceptance-ids.md`、`opening-selfcheck.md`、`global.md`、`plan.md`、`tasks.md` |
| `design/` | 设计决策：ADR、AI 规则、状态与权限、前置调研 | `adr-001~012.md`、`intent.md`、`state-permissions.md`、`ai-usage-rules.md`、`research/preresearch.md` |
| `docs/conventions/` | 工程规范：代码/文档/日志/观测性/开发流程 | `coding-style.md`、`doc-style.md`、`logging.md`、`observability.md`、`dev-workflow.md` |
| `.context/` | 机器可读上下文 | `modules.md`（YAML 承载）、`glossary.md`（YAML 承载） |
| `src/revagent/` | 源代码主模块 | `__init__.py`、`cli.py`、`parser.py`、`matcher.py`、`guide.py`、`validator.py`、`archiver.py` |
| `samples/` | 教学样例库（虚构，含标注） | `sample_01.apk`+`.json`（主题样例）、`sample_ce01.apk`+`.json`（CE-01 反例）、`sample_02.apk`+`.json`（记账样例），APK 与标注成对 |
| `eval/` | 测试用例与判定脚本 | `criteria.md`、`test_*.py` |
| `evidence/` | 运行证据：版本结果、Trace、成本 | `runs/<version>/`、`results.md`、`cost.md` |
| `release/` | 交付：启动说明、重置、恢复 | `README.md` |
| `review/` | 实验记录、Change、互评签署 | `ai-suggestions.md`、`ai-usage-log.md`、`contract-change-log.md` |

## 三条最重要的工程约定

1. **答案封锁是核心红线**：任何代码路径、任何输出文本不得包含完整功能描述/完整反编译/标准答案。引导提问只能来自 `templates/` 模板库（只读加载），模板文本由人审查。修改模板或标注须两人确认。
2. **零外部依赖**：仅用 Python 3.10+ 标准库。禁止引入 androguard、PyYAML、LLM SDK 等第三方库。新增依赖须走 ADR。
3. **虚构样本隔离**：`samples/` 仅含自构造虚构样例，标注 `is_synthetic: true`。禁止放入真实软件/恶意样本 APK。处理来源不明输入须拒绝（INV-05）。

## 构建与测试命令

```bash
# 环境检查
python -c "import sys; assert sys.version_info >= (3, 10)"

# 交互式运行
python -m revagent --interactive

# 单次输入
python -m revagent --input samples/sample_01.apk

# 查看状态 / 历史 / 重置
python -m revagent --status
python -m revagent --history
python -m revagent --reset

# 运行测试
python -m pytest eval/ -v
# 或无 pytest 时
python -m unittest discover -s eval -v

# 静态检查（若安装）
ruff check src/ eval/
```

## Agent 操作约定

- **可读**：`brief/`、`design/`、`docs/conventions/`、`samples/`、`AGENTS.md`、`.context/`
- **可写**：`src/`（经人审查后合入）、`eval/`（测试草稿须人核对断言）、`evidence/`（运行产物）、`review/ai-suggestions.md`（建议待审）
- **禁止写**：`brief/proposal.md`、`brief/acceptance-ids.md`、`design/intent.md`、`design/state-permissions.md`、`design/ai-usage-rules.md`、`samples/*` 标注内容、`templates/` 模板文本——这些是人负责的契约/标注/模板，AI 修改须走两人确认（见 `design/ai-usage-rules.md`）
- **禁止**：生成参考标注库内容；定义/修改不变量与验收标准；设计引导提问模板最终文本；代替验证者签署结论

## 验证与签署

- 所有验证结论由验证者（人）签署，AI 输出不等于签署
- AI 辅助产出的代码/文档须标注 `AI-assisted` 并链接 `review/ai-usage-log.md`
- 契约变更须两人确认，记录于 `review/contract-change-log.md`