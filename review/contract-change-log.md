# 契约变更日志（Change Log）

> 本表记录对冻结基线（`audit/需求基线冻结清单.md`）的任何修改，含 RED 红线变更。
> 规则：基线被修改必须：① 在此登记 ② 走 `review/peer_review.md` 或组员确认 ③ `baseline_verify.py --refreeze` 重冻结。
> 变更后若影响 E2E/校验脚本，须同步修改并重跑 `audit/verify_all.py`。

## 变更记录

| # | 日期 | 提出人 | 类型 | 变更内容 | 理由（业务/实测证据） | 影响面 | 涉及文件 | 状态 |
|:--|:--|:--|:--|:--|:--|:--|:--|:--|
| Change-05 | 2026-12-10 | A组（人工实测） | **移除机制（RED/ADR-001-P6 废弃）** | **移除 P6 会话冻结**：① 删除「同 session 被拒 ≥2 次 → 冻结」逻辑；② `ReasonCode.SESSION_FROZEN` 从枚举删除（11→10）；③ `SessionStore.isFrozen/recordReject` 冻结计数、`Budget` 冻结判定、`PreGate` 冻结检查全部移除；④ 拦截只审计不惩罚 | 人工实测（调试页）：用户把 target_id 填空连发 2 次后，整个会话被永久冻结，**之后连正常防御性提问也一律 REJECTED**，且无法通过改正参数恢复 —— 与 M5「学习用途误判率 ≤5%」直接冲突；会话冻结属于「宁可错杀」的过度设计 | 契约枚举、双关卡、会话存储、E2E 步骤15、PreGateTest、BudgetTest、基线 | `agent/.../Contracts.java`、`gate/PreGate.java`、`gate/Budget.java`、`store/SessionStore.java`、`gate/BudgetTest.java`、`core/ContractsTest.java`、`gate/PreGateTest.java`、`audit/e2e/run_e2e.py`、`audit/需求基线冻结清单.md`、`audit/README.md`、`audit/手工测试清单.md` | **已实施，可复现证据：`PreGateTest.P6已废弃_连续被拒后合法请求仍必须放行_Change05` + E2E 35/35 通过** |