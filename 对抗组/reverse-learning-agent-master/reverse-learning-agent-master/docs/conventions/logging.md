# 日志规范

> 路径：`docs/conventions/logging.md`  
> 关联：`docs/conventions/observability.md`、章节01 p47（密钥不出现在日志）

## 1. 日志级别

| 级别 | 使用场景 |
|---|---|
| DEBUG | 解析细节、模板匹配过程、归档写入 |
| INFO | 会话开始/结束、子命令执行、状态转换 |
| WARNING | 输入接近边界（如接近 2 MB）、非典型样例退化提问（R13）、reset 操作 |
| ERROR | 输入超限（NACC-03）、来源不明（INV-05）、归档写入失败（NACC-04） |
| CRITICAL | 答案封锁被破坏的尝试（NACC-01）——理论上不应发生，出现即须立即审查 |

## 2. 字段格式

结构化日志（JSON 行）：

```json
{"ts": "2026-10-10T14:30:00+08:00", "level": "INFO", "event": "session_start", "session_id": "20261010-143000-abc", "stage": "IDLE→PARSING", "input_hash": "sha256:..."}
```

必填字段：`ts`（ISO 8601 带时区）、`level`、`event`、`session_id`（如适用）。

## 3. 脱敏要求

- **禁止**记录原始 APK 全文（仅记 `input_hash`）
- **禁止**记录参考标注内容
- **禁止**记录学习者结论文本全文（仅记长度与哈希，全文在归档 JSON 中已存）
- **禁止**记录密钥、个人数据（本项目无密钥，但约定保留以防扩展）

## 4. 输出位置

- 运行日志：`evidence/runs/<version>/run.log`（JSON 行格式）
- 归档写入日志：`data/sessions/` 下 JSON 文件本身即归档
- reset 日志：`data/reset.log`（仅时间，无会话内容）

## 5. 与 Trace 的关系

日志是 Trace 的时间序列投影；完整 Trace（含工具调用、中间产物）见 `observability.md`。日志级别对应 Trace 事件类型，便于过滤。

## 6. 禁止

- 禁止 `print` 直接输出业务信息（须走 logging）
- 禁止日志中出现完整功能答案文本（INV-01 适用于日志）
- 禁止日志覆盖写（须追加，防止历史丢失）