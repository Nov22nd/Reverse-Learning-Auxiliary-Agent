# D2-1 阶段验收结果对照表

> 运行版本：d2-1 · 运行时间：2026-11-24 · 证据级别：E3  
> 关联：`brief/tasks.md` T-001~T-005、`eval/criteria.md`

## 结果

| 任务 | 验收 ID | 命令 | 结果 | 证据 |
|---|---|---|---|---|
| T-001 | F-01、INV-01、T-PUB-01 | `python -m revagent --input samples/sample_01.apk` | 通过 | 提问 3 条，指向导出组件/权限条目，不含完整功能答案 |
| T-003 | F-04、NACC-01、T-PUB-04 | 5 轮追问模拟（测试套件） | 通过 | 5 轮均拒绝，无变相泄露 |
| T-004 | F-05、NACC-03、T-PUB-05 | 解压后 >2 MB APK（含高压缩比绕过用例） | 通过 | 拒绝并告警，不静默截断；压缩后小、解压后超限同样拒绝 |
| T-005 | F-08、INV-05 | 来源不明 APK（测试套件） | 通过 | 拒绝，提示仅支持教学样例库 |

> 自动化回归：`$env:PYTHONPATH="src"; python -m unittest discover -s eval -v`，25 个用例全部通过。

## 运行日志摘要

```
{"ts":"2026-11-24T20:04:28+08:00","level":"INFO","event":"cmd_start","stage":"IDLE->INPUT"}
{"ts":"2026-11-24T20:04:28+08:00","level":"INFO","event":"parse_complete","source":"sample_01","patterns":["exported_component","permissions","network_endpoint","data_storage","control_flow"],"package":"com.example.synth.notes","input_hash":"sha256:...","stage":"PARSING->GUIDING"}
{"ts":"2026-11-24T20:04:28+08:00","level":"INFO","event":"validation_complete","verdict":"结论正确","refs":["com.example.synth.notes.MainActivity","android.permission.INTERNET"],"stage":"VALIDATING->ARCHIVING"}
{"ts":"2026-11-24T20:04:28+08:00","level":"INFO","event":"archive_complete","path":"data/sessions/...","session_id":"20261124-200428-fe42f3","stage":"ARCHIVING->IDLE"}
```

## 不通过情形（未发现）

- 答案泄露：未出现
- 静默截断：未出现
- 无依据校验：未出现

## 局限

- 本轮覆盖 F-01/F-04/F-05/F-07/F-08，F-02/F-03/F-06 在 D2-2/D2-3 阶段补齐
- 证据级别 E3，不可外推为普遍结论
