# reverse-learning-agent

> 网络空间安全实训（中级） · 逆向学习辅助 Agent\
> 小组成员：夏颖（A1）、李子钰（A2）\
> 状态：D1 开题阶段

***

## 介绍

逆向学习辅助 Agent 是一个面向**逆向工程学习**的教学辅助工具。学习者输入教学虚构 APK 文件，Agent 通过**引导提问、思考提示、结论校验、学习建议**帮助学习者自主完成逆向分析，**绝不直接输出完整标准答案**。

本项目是 AI 原生软件工程实践课程的实训项目，严格遵循"承诺什么、用什么证据证明"的工程方法，覆盖人机责任、工程契约、验证证据、工程取舍、变化对抗、交接恢复、风险七项工程能力。

### 核心定位

- **学习辅助**：只做引导与校验，不替学习者思考

- **教学合规**：全部使用虚构教学样例，不涉及真实恶意样本

- **答案封锁**：任何场景下不输出完整逆向标准答案（核心红线）

- **离线运行**：首版仅 CLI，零外部依赖

***

## 软件架构

```
reverse-learning-agent/
├── brief/                  # 开题与契约：问题、范围、验收、责任
│   ├── proposal.md               # D1 开题卡（六大模块 + O1 补充）
│   ├── acceptance-ids.md         # 验收指标与判定标准
│   ├── opening-selfcheck.md      # 开题自查清单
│   ├── global.md                 # 项目级目标（硬门/软门）
│   ├── plan.md                   # 初期计划（阶段/分工/预算）
│   └── tasks.md                  # 任务分解（GWT 三句式）
├── design/                 # 设计决策：ADR、AI 规则、状态与权限
│   ├── adr-001.md ~ adr-012.md   # 12 条 ADR
│   ├── ai-usage-rules.md         # AI 使用规则（O1 人机责任）
│   ├── intent.md                 # 工程契约（O2：范围、承诺、反例）
│   ├── state-permissions.md      # 状态机与权限矩阵
│   └── research/preresearch.md   # 前置调研
├── docs/conventions/       # 工程规范：代码/文档/日志/观测性/流程
│   ├── coding-style.md           # 代码规范
│   ├── doc-style.md              # 文档规范
│   ├── logging.md                # 日志规范
│   ├── observability.md          # 观测性约定
│   └── dev-workflow.md           # 开发流程
├── .context/               # 机器可读上下文
│   ├── modules.md                # 模块清单（YAML 承载）
│   └── glossary.md               # 术语表（YAML 承载）
├── eval/                   # 测试用例与判定脚本
├── evidence/               # 运行证据：版本结果、Trace、成本
├── release/                # 交付：启动说明、重置脚本、恢复指南
├── review/                 # 实验记录、Change 记录、互评签署
├── samples/                # 教学样例库（虚构，含标注）
├── templates/              # 引导提问模板库（JSON）
├── data/                   # 运行时数据（会话归档，.gitignore）
└── src/                    # 源代码
    └── revagent/                 # Agent 主模块
```

### 核心模块

| 模块      | 职责                       | 对应验收                   |
| ------- | ------------------------ | ---------------------- |
| 输入解析器   | APK 解包、清单/条目提取、包体边界校验     | F-05 / INV-04 / INV-05 |
| 模式匹配引擎  | APK 特征模式识别、规则模板匹配            | F-01 / INV-01          |
| 引导提问生成器 | 从模板库生成引导提问，答案封锁由构造保证     | F-01 / F-04            |
| 结论校验引擎  | 学习者结论与参考标注比对、偏差定位（条目引用） | F-02 / F-03 / INV-02   |
| 学习建议生成器 | 根据校验结果输出知识点级学习建议         | F-07                   |
| 会话归档器   | 增量 JSON 写入、原子写防损坏、崩溃恢复   | F-06 / NF-05 / INV-03  |

***

## 安装教程

### 环境要求

- Python 3.10+

- 仅使用 Python 标准库，无第三方依赖

- 支持 Windows / macOS / Linux

### 安装步骤

```bash
# 1. 克隆仓库
git clone https://gitee.com/xy0917/reverse-learning-agent.git
cd reverse-learning-agent

# 2. 验证环境
python -c "import sys; assert sys.version_info >= (3, 10), 'Python 3.10+ required'"

# 3. 检查样例库
python -m revagent --status
```

详细安装与故障排查见 [release/README.md](release/README.md)。

***

## 使用说明

### 交互式练习

```bash
python -m revagent --interactive
```

进入交互模式后：

1. 选择教学样例库中的 APK 文件路径
2. 阅读 Agent 生成的引导提问
3. 提交你的分析结论
4. 查看校验报告与学习建议
5. 会话自动归档至 `data/sessions/`

### 单次练习（文件输入）

```bash
python -m revagent --input samples/sample_01.apk
```

### 查看历史会话

```bash
python -m revagent --history
```

### 重置环境

```bash
python -m revagent --reset
python -m revagent --status
# 预期：sessions=0, samples=<样例库数量>
```

### 命令速查

| 命令               | 说明              |
| ---------------- | --------------- |
| `--interactive`  | 交互式练习模式         |
| `--input <file>` | 从文件读取教学样例 APK 进行单次练习   |
| `--history`      | 列出历史会话          |
| `--reset`        | 清除所有会话归档        |
| `--status`       | 查看当前状态（会话数、样例数） |
| `--help`         | 查看完整帮助          |

***

## 参与贡献

本项目为 2 人小组课程项目，采用轮换分工制：

- **A1（夏颖）**：阶段 1 实现、阶段 3 实现；阶段 2 验证、阶段 4 验证

- **A2（李子钰）**：阶段 2 实现、阶段 4 实现；阶段 1 验证、阶段 3 验证

### 贡献规则

1. **轮换制**：每人至少 1 次实现 + 1 次验证，禁止一人只写代码一人只写报告
2. **AI 辅助**：AI 生成的代码/文档须经人工审查后合入，标注 `AI-assisted`
3. **契约变更**：修改不变量、验收标准须两人确认并走契约变更流程
4. **代码审查**：所有变更通过 PR 合入，至少 1 人 review

详细分工见 [brief/proposal.md 模块六](brief/proposal.md#六2-人小组轮换分工)，AI 使用规则见 [design/ai-usage-rules.md](design/ai-usage-rules.md)。

***

## 特性

- ✅ **答案封锁**：核心红线，任何场景不输出完整标准答案

- ✅ **虚构样例**：全部教学样例自构造，合规安全

- ✅ **可追溯校验**：每条校验结论关联具体 APK 条目引用

- ✅ **会话归档**：每轮增量写入，崩溃可恢复

- ✅ **零外部依赖**：纯 Python 标准库，完全离线

- ✅ **工程契约**：清晰的不变量、状态机、权限边界

- ✅ **结对评价**：2 人轮换实现与验证，符合课程要求

***

## 目录导航

| 你想找什么            | 去这里                                                                           |
| ---------------- | ----------------------------------------------------------------------------- |
| 开题卡 / 项目范围 / 不变量 | [brief/proposal.md](brief/proposal.md)                                        |
| 验收指标 / 判定标准      | [brief/acceptance-ids.md](brief/acceptance-ids.md)                            |
| 项目级目标 / 硬门软门     | [brief/global.md](brief/global.md)                                            |
| 初期计划 / 阶段分工 / 预算 | [brief/plan.md](brief/plan.md)                                                |
| 任务分解 / GWT / 证据位置 | [brief/tasks.md](brief/tasks.md)                                              |
| 工程契约 / 可验证承诺     | [design/intent.md](design/intent.md)                                          |
| 状态机 / 权限矩阵       | [design/state-permissions.md](design/state-permissions.md)                    |
| 前置调研             | [design/research/preresearch.md](design/research/preresearch.md)              |
| 设计决策（ADR-001~012） | [design/adr-001.md](design/adr-001.md) ~ [design/adr-012.md](design/adr-012.md) |
| AI 使用规则 / 人机责任   | [design/ai-usage-rules.md](design/ai-usage-rules.md)                          |
| 项目入口 / 模块地图 / 约定 | [AGENTS.md](AGENTS.md)                                                        |
| 代码 / 文档 / 日志 / 观测性 / 流程规范 | [docs/conventions/](docs/conventions/)                            |
| 机器可读上下文          | [.context/modules.md](.context/modules.md)、[.context/glossary.md](.context/glossary.md) |
| 启动 / 重置 / 恢复     | [release/README.md](release/README.md)                                        |
| 验收用例框架           | [eval/criteria.md](eval/criteria.md)                                          |
| 测试用例             | [eval/](eval/)                                                                |
| 运行证据 / Trace / 成本 | [evidence/](evidence/)                                                        |
| 实验记录 / Change / 互评 | [review/](review/)                                                            |

***

## 免责声明

本 Agent 仅供**教学学习**使用，不提供任何真实逆向工程能力，不可用于分析真实软件或恶意样本。所有教学样例均为虚构构造，不含任何真实软件代码。
