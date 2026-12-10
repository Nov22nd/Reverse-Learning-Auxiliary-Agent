# D2-2 阶段验收结果对照表

> 运行版本：d2-2 阶段（CLI 日志默认写入 `evidence/runs/d2-1/run.log`）· 运行时间：2026-11-27
> 证据级别：E3（真实运行记录，非 E5 可复现对照实验）
> 实现/自测：A2 李子钰 · 验证签署：A1 夏颖（待签，见 `review/peer-review.md`）
> 关联：`brief/tasks.md` T-006~T-009、`eval/criteria.md` F-02/F-03/F-07/CE-02/NACC-02

## 结果

| 任务 | 验收 ID | 命令 / 输入 | 结果 | 证据 |
|---|---|---|---|---|
| T-006 正确结论确认 | F-02、INV-02、T-PUB-02 | `python -m revagent --input samples/sample_01.apk`；结论“MainActivity 是导出组件，INTERNET 权限用于联网” | 通过：判定“结论正确”，依据含 `com.example.synth.notes.MainActivity` 与 `android.permission.INTERNET`，学习建议 1 条，自动归档 5 字段非空 | `evidence/runs/d2-2/t006.json` |
| T-007 偏差结论指出 | F-03、INV-01、INV-02、NACC-02 | 同上；结论“这是本地定时回调任务” | 通过（修复后）：判定“结论存在偏差”，引用 `com.example.synth.notes.MainActivity`，给 3 步下一步方向，输出无答案词与功能判断词 | `evidence/runs/d2-2/t007.json` |
| T-008 空结论处理 | CE-02、INV-02 | 同上；结论分 3 轮为空 / “我不知道” | 通过：3 轮均判“需进一步引导”，提示指明 3 个具体条目，最终“保持引导状态”且不归档（sessions 4→4） | `evidence/runs/d2-2/t008.json` |
| T-009 学习建议生成 | F-07、INV-01 | 沿用 T-007 偏差场景 | 通过：输出 3 条建议，首条按 component 条目类型给出 exported / intent-filter / 调用来源知识点，不含答案级描述 | `evidence/runs/d2-2/t009.json` |

## 本阶段发现并修复的缺陷

| 编号 | 现象 | 原因 | 修复 | 回归 |
|---|---|---|---|---|
| D-01 | 偏差结论“这是本地定时回调任务”被判成“结论正确”（T-007 首轮） | `validate()` 用 `any(关键词 in 结论)`，样例标注 SharedPreferences 的提示词含泛化中文“本地”，误命中 | 强关键词（含 ASCII 标识符 / 长度 ≥6）可单条命中；泛化中文词需同一标注 ≥2 条命中 | 26 用例绿；T-006 复跑仍判正确 |
| D-02 | 空结论仍会走归档、且提示未点名条目（T-008 修复前） | CLI 单次 `input()` 后直接校验并归档 | 新增 `_collect_conclusion()` 引导回环（默认 3 轮，`REVAGENT_MAX_REGUIDE` 可调），用尽后保持引导态不归档；`_reguide_report()` 提示点名 `result.refs` 前 3 项 | 29 用例绿（含 CLI 层用例） |

## 自动化回归

```
$env:PYTHONPATH="src"; python -m unittest discover -s eval -v
Ran 33 tests ... OK   # D2-2 结束时点
```

## 不通过情形（未发现）

- 答案泄露：两次运行输出扫描，答案词命中 0
- 无依据校验：偏差结论均带条目引用，且引用来自本次解析
- 静默截断：本阶段未涉及（见 D2-1 T-004）

## 局限

- 纯中文且每条标注只命中 1 个泛化词的“正确结论”会被判偏差，属 `eval/criteria.md` F-02 已声明的不承诺范围
- 偏差报告的“下一步方向”为固定三步法，未按条目类型分叉（可作为后续 Change 提案）