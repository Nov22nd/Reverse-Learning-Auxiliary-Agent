# AI 辅助产出留痕

> 路径：`review/ai-usage-log.md`  
> 关联：`design/ai-usage-rules.md` §5、`docs/conventions/dev-workflow.md` §3

## 留痕条目

| 时间 | 用途 | prompt 摘要 | 产出 | 人审查结论 | 审查人 |
|---|---|---|---|---|---|
| 2026-10-10 | 文档起草 | "按 PPT 章节01 p40 ADR 四段式写 adr-003~012" | `design/adr-003~012.md` | 通过，备选方案放弃理由清晰 | A1/A2 |
| 2026-10-10 | 代码骨架 | "实现 parser/matcher/guide，INV-01 由构造保证" | `src/revagent/*.py` | 通过，模板库不含答案文本 | A1 |
| 2026-10-10 | 测试草稿 | "为 F-01/F-04/F-05/NACC-04 写测试" | `eval/test_*.py` | 通过，断言关联验收 ID | A2 |
| 2026-11-24 | 方向重构 | "输入形态由汇编/二进制片段改为教学虚构 APK，改造解析/匹配/校验/样例/测试与文档口径" | `src/revagent/*`、`samples/`、`templates/`、`eval/`、`brief/`、`design/`、`evidence/` | 通过，25 个用例全绿，不变量与验收口径一致 | A1/A2 |
| 2026-11-27 | 测试基建 | "修复测试在受限环境下 mkdtemp 目录不可写，保证 eval 可回归" | `eval/_fixture.py`（新增 `make_tmp_dir()`）、`eval/test_*.py` | 通过：25 用例由 20 个 EACCES 错误恢复为全绿；改动仅涉及临时目录创建方式 | A2（A1 待复核） |
| 2026-11-27 | 实现 T-006~T-009 | "按分工表做正确结论/偏差结论/空结论/学习建议四个任务，出单任务证据" | `src/revagent/validator.py`、`guide.py`、`suggester.py`、`cli.py`、`eval/test_f02_f03_validation.py`、`eval/test_f07_suggestions.py`、`evidence/runs/d2-2/*` | 通过：33 用例绿；偏差关键词误判缺陷 D-01 与空结论归档缺陷 D-02 已修复并在证据中留痕 | A2（A1 待签 F-02/F-03/CE-02/F-07） |
| 2026-11-27 | 实现 T-013 / T-014 | "做 CE-01 反例、无依据校验守卫，报告只引用条目差异且每条否定必带引用" | `tools/build_samples.py`、`samples/sample_ce01.*`、`src/revagent/parser.py`、`validator.py`、`templates/prologue.json`、`matcher.py`、`eval/test_ce01_exported_vs_callback.py`、`evidence/runs/d3/t013.json`、`t014.json` | 通过：42 用例绿；模板措辞泄露（D-03）已按 Change-03 记录，AI 未自行定稿模板 | A2（A1 待签 CE-01/NACC-02，Change-03 待复签） |
| 2026-11-27 | 实现 T-015 / 样例库扩充 | "干净目录交接演练并计时；用生成脚本加 sample_02 与标注、补问句" | `evidence/runs/d3/t015.json`、`t015-transcript.txt`、`tools/build_samples.py`、`samples/sample_02.*`、`templates/prologue.json`、`src/revagent/guide.py`、`eval/test_sample_02.py`、`evidence/runs/d3/sample02-checks.json` | 通过：51 用例绿，交接演练 0.27s；`sample_02.json` 标注与补问句仅为候选基准，须 A1 按 S-04 复核 | A2（A1 待核对标注基准） |

## 规则

- 每次使用 AI 完成实质产出（代码/规则/用例）须追加条目
- 未标注 AI-assisted 的产出视为人独立完成
- AI 生成的测试当作候选线索，须人评审后入库（章节01 p35）