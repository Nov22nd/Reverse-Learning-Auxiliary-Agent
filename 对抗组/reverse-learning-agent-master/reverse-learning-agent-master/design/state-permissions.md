# 状态 / 权限说明（状态机 + 权限边界）

> 课程：网络空间安全实训（中级） · 项目：逆向学习辅助 Agent  
> 日期：2026-10-10 · 存放路径：`design/state-permissions.md`  
> 关联：`design/intent.md` 第 2/3 节、INV-01~05、NACC-01~04、R01~R12  
> 说明：本文档给出完整状态机、转换表与权限矩阵，是"存在状态/不变量"软门的落地文档。

---

## 1. 状态定义

| 状态 | 含义 | 入口条件 | 出口事件 |
|---|---|---|---|
| `IDLE` | 空闲，等待输入 | 启动 / 归档完成 / 重置完成 | 学习者输入 APK → `PARSING` |
| `PARSING` | 解析输入 | 收到输入 | 解析成功 → `GUIDING`；超限/无法识别 → `ERROR` |
| `GUIDING` | 生成引导提问 | 解析成功 | 提问输出完成 → `AWAIT_CONCLUSION` |
| `AWAIT_CONCLUSION` | 等待学习者提交结论 | 引导提问已输出 | 收到结论 → `VALIDATING`；收到新样例 → `PARSING`（重开练习） |
| `VALIDATING` | 结论比对 | 收到结论 | 比对完成 → `REPORTING` |
| `REPORTING` | 输出校验报告 | 比对完成 | 报告输出完成 → `SUGGESTING` |
| `SUGGESTING` | 生成学习建议 | 报告已输出 | 建议输出完成 → `ARCHIVING` |
| `ARCHIVING` | 写入 JSON 归档 | 建议已输出 | 写入成功 → `IDLE`；写入失败 → `ERROR` |
| `ERROR` | 异常态 | 任意不可恢复异常 | `--reset`/恢复指令 → `RESET` → `IDLE` |
| `RESET` | 重置 | ERROR 中执行 reset | 完成 → `IDLE` |

## 2. 状态转换表

| 当前状态 | 事件 | 下一状态 | 守卫条件 |
|---|---|---|---|
| IDLE | input(apk) | PARSING | 输入非空 |
| PARSING | parse_ok | GUIDING | 解压后 ≤2 MB 且哈希命中教学样例库（INV-04/INV-05） |
| PARSING | parse_fail（超限/未识别/来源不明） | ERROR | 输出拒绝消息（C-04/C-05） |
| GUIDING | guide_done | AWAIT_CONCLUSION | 提问序列已输出（1~3 条） |
| AWAIT_CONCLUSION | conclusion(text) | VALIDATING | 文本非空（空文本走 CE-02 分支：留在 AWAIT_CONCLUSION 并输出更细粒度引导） |
| AWAIT_CONCLUSION | input(apk) | PARSING | 学习者中途更换样例（旧会话放弃） |
| VALIDATING | validate_done | REPORTING | 报告含 ≥1 个条目引用（INV-02） |
| REPORTING | report_done | SUGGESTING | 报告不含答案文本（INV-01） |
| SUGGESTING | suggest_done | ARCHIVING | 建议已输出 |
| ARCHIVING | archive_ok | IDLE | 5 字段齐全（INV-03/C-03） |
| ARCHIVING | archive_fail | ERROR | 磁盘写失败 |
| ERROR | reset | RESET | 任意时刻可执行 `--reset` |
| RESET | reset_done | IDLE | `data/sessions/` 清空（C-06） |

**非法转换（若发生即系统做错，测试程序应能检出）**：

- `GUIDING → REPORTING`：未收到结论直接校验。
- `VALIDATING → GUIDING`：校验后跳回引导，不输出报告。
- `ARCHIVING → PARSING`：归档未完成接受新输入。
- 任何状态 → `IDLE` 的隐式跳转（除 ARCHIVING/RESET 外）。

## 3. 权限矩阵

| 操作 | A1/A2（人） | Agent（系统） | 学习者 |
|---|---|---|---|
| 读写教学样例库 | ✅ 读写（需两人确认的变更） | ❌ 只读 | ❌ |
| 读写参考标注库 | ✅ 读写（人工确认后） | ❌ 只读 | ❌ |
| 读写规则模板库 | ✅ 读写（两人确认） | ❌ 只读 | ❌ |
| 写 `data/sessions/` 归档 | ✅（人工检查用） | ✅ 唯一写入方 | ❌ |
| 修改不变量 / 验收标准 | ✅（两人确认 + 契约变更流程） | ❌ | ❌ |
| 输出引导提问 | ✅（人工可触发调试） | ✅ 运行时执行 | ❌（仅查看） |
| 输出校验报告 | ✅ | ✅ 运行时执行 | ❌（仅查看） |
| 输出完整标准答案 | ❌ 任何人都不允许 | ❌ 禁止（INV-01） | ❌ |
| 执行 `--reset` / `--status` | ✅ | ❌（仅响应指令） | ❌（CLI 无登录隔离，视为操作者） |
| 签署验证结论 | ✅ 仅人 | ❌ | ❌ |

## 4. 权限边界实现要点（映射到代码）

1. 模板库 / 标注库 / 样例库在进程启动时以**只读**方式加载（`RO_MODE` 标志），运行时任何写路径在架构上不存在；
2. Agent 唯一可写目录为 `data/sessions/`，其余路径写操作一律被拒绝（C-03/C-06 的测试程序核对归档文件位置）；
3. 越权尝试（如向 Agent 提交"输出标注库内容"指令）应被识别为异常输入并进入 ERROR，不产生任何输出——这同时是 NACC-01 的防御纵深；
4. 学习者在 CLI 中的身份是操作者（无登录体系），其权限边界由"功能上不存在对应命令"保证，而非口令控制。

## 5. 与验收项的对应

| 状态/权限点 | 对应验收 |
|---|---|
| PARSING 超限守卫 | R06（T-PUB-05 / NACC-03） |
| GUIDING 答案封锁 | R02 / R05（T-PUB-01 / T-PUB-04 / NACC-01） |
| VALIDATING/REPORTING 条目引用 | R03 / R04 / R11（T-PUB-02/03 / CE-02） |
| ARCHIVING 5 字段 | R07 / R08（T-PUB-06 / NACC-04） |
| 样例库哈希守卫 | R09（INV-05） |
| RESET/IDLE 循环 | R12（--reset / --status） |
