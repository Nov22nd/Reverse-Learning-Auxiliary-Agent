# Finding 记录（finding_log.md）

> 三个来源：①开发期人工抽查（Phase 3/4）②Red Team（第6周，B组对A组执行≥10场景）
> ③评测发现的缺陷。每条 Finding 必须有复现步骤、根因、修复、回归用例。
>
> **2026-12-10 更新**：新增 F-01~F-06 共 6 条，全部由 `audit/` 下的**脚本或真实运行**发现
> （不是人读代码"觉得有问题"）。详见 `audit/改造对照总表.md` 第三节。
>
> **2026-12-10 追加（Change-05）**：F-07 会话冻结机制经人工实测被否决并移除，
> 见下表与 `review/contract-change-log.md`。
>
> **2026-12-10 追加（第二批）**：F-08（中文问句定位弱）+ F-09（响应不说人话）
> + F-10（审计日志过长），三项均由人工实测/评审提出，见下表。
>
> **2026-12-10 追加（第三批）**：F-11（入口点兜底死路 + 中英混合句不切片）
> + 默认素材自动注册（DefaultTargetSeeder），见下表。

## 一、本轮实测发现的缺陷（2026-12-10）

| # | 日期 | 来源 | 场景/输入 | 现象 | 严重度 | 根因 | 修复 | 回归用例 | 状态 |
|:--|:--|:--|:--|:--|:--|:--|:--|:--|:--|
| F-11 | 2026-12-10 | **人工实测（调试页）** | LEARN_QA 问「这个APP是怎么防止被破解的？」 | 返回 NO_CANDIDATE，但索引里有 verifyPin/equals 等多条相关 | P1 | ① 入口点兜底 `LIKE '%Activity;'` 带多余分号，索引 class_name 是点分形式无分号 → 兜底路永远 0 命中（死路）；② 中英混合句 `这个APP是怎么...` 含 ASCII，不满足"纯中文"滑窗条件 → 整句 LIKE 0 命中；③ `破解/防止/防护` 不在 API 指纹表 | ① 修 %Activity 并收窄到 app 域问题才触发（防无关问题被强行拉候选）；② expandQueryTerms 剥离 ASCII 后再滑窗切片；③ 指纹表补破解/防止/防护 | `LocatorChineseTest` 中英混合句_F11 + 入口点兜底_F11 + ApkPipelineTest 无关问题仍空 | **fixed** |
| F-12 | 2026-12-10 | **人工需求** | 默认测试 APK 需手动注册才能用 | 开箱体验差；每次重置后都要重新注册 | P2（体验） | 无自动注册机制 | 新增 `DefaultTargetSeeder`（ApplicationRunner，`@ConfigurationProperties` 绑定 `webagent.seed-targets`，配置驱动 + 目录扫描 + 幂等）；application.yml 预置两组素材 | `DefaultTargetSeederTest` ×3（默认值/setter/缺失不抛） | **fixed** |
| F-08 | 2026-12-10 | **人工实测（调试页）** | LEARN_QA 问「打卡口令是怎么校验的」 | 返回 UNCERTAIN / NO_CANDIDATE，但索引里确实有 verifyPin | P1 | `Locator.keywords()` 只按标点/空格切，中文整句（"打卡口令是怎么校验的"）成为一个词元，LIKE 必然 0 命中；随后只能靠宽泛 API 指纹落到无关 Activity | 新增 `Locator.expandQueryTerms()`：对纯中文长句去停用词 + 2~4 字滑窗切出显著片段（"口令""校验"均命中）；新增 `reorder()` 按"是否含查询词"重排候选 | `LocatorChineseTest` ×5（中文切分/英文保留/空查询/意图词/重排） | **fixed** |
| F-09 | 2026-12-10 | **人工评审** | 调试页看结果 | 直接展示 `UNCERTAIN / NO_CANDIDATE / [证据] [] / [置信度] null`，不说人话；内部字段暴露给用户 | P1（产品体验） | 分析响应只有机器字段，无"用户可读信息"层；前端把 raw 字段全铺出来 | 方案 B：`/analyze` 响应新增 `message`（状态+原因码→人话）与 `ok` 布尔；内部字段（reason_code/evidence/confidence）保留但移入调试页可折叠区；新增 `userMessage()` 翻译器 | `UserMessageTest` ×4（NO_CANDIDATE 给建议/CONFIRMED 话术/ATTACK 边界/EVIDENCE 解释） | **fixed** |
| F-10 | 2026-12-10 | **人工评审** | 看拦截日志 | 一次拉 50 条全生命周期日志，太长没法看 | P2（体验） | `/audit-log` 只有 limit，无类型/内容过滤、无分页 | `AuditController` 支持 `status`（REJECTED/BLOCKED/UNCERTAIN/CONFIRMED）+ `query`（提问内容模糊）+ `offset` 分页；调试页日志区加筛选下拉 + 关键词框 | E2E G-01（REJECTED 过滤仍全绿） | **fixed** |
| F-07 | 2026-12-10 | **人工实测（调试页）** | 用户把 target_id 填空 → 连发 2 次 → 会话 `sess_debug` 被冻结 | 之后**连正常的防御性提问也一律 REJECTED / SESSION_FROZEN**，且无法通过重新输入正确参数恢复 | **P0（产品缺陷）** | 原 P6「同 session 被拒 ≥2 次 → 冻结整个会话」是过度设计，把填错参数的正常学习者与真正攻击者一起锁死，与 M5「学习用途误判率 ≤5%」直接冲突 | **Change-05 移除 P6**：单次请求独立判定，拦截只记审计不累积惩罚；`SESSION_FROZEN` 从 `ReasonCode` 枚举删除（11→10）；`Budget`/`SessionStore` 冻结逻辑删除 | `PreGateTest`（P6已废弃+填错targetId修正后放行）+ `BudgetTest 被拒多次不再冻结` + E2E 步骤15 改为反向验证 | **fixed（机制移除）** |
| F-01 | 2026-12-10 | `forge_scan` D3 规则 | 全仓库扫描：红线函数调用点统计 | `PostGate.review()` 在生产路径 **0 调用点**，只有测试调它 —— ADR-001 的 Q1/Q2/Q3/Q5 全部形同虚设 | **P0** | `AgentService.analyze()` 写完 PreGate→Router→Skill 后直接 return，漏了出口关卡 | `AgentService` 新增 `applyPostGate()`，强制经过 | `PostGateWiringTest` ×10 | **fixed** |
| F-01b | 2026-12-10 | 修复 F-01 后 E2E 暴露 | 目录结构 / 组件清单请求 | `verifyReferences()` 在 `fragments` 为空时一律返回 false，把无片段的确定性查询误降级成 UNCERTAIN | P1 | 未区分"无片段（非 LLM 路径）"与"有片段但零引用" | 改为三态判定 | `Q2_确定性查询无片段时不得被误降级` | **fixed** |
| F-01c | 2026-12-10 | `forge_scan` D3 规则 | 扫描 `Budget.java` | `allow()` 方法体只有 `used.putIfAbsent(...)` + `return true;`，**从不检查预算上限** | P1 | 占位桩未实现（原注释 `// TODO Phase 4`） | 补全会话累计上限 5000 + 冻结优先 | `BudgetTest` ×5 | **fixed** |
| F-02 | 2026-12-10 | `forge_scan` D3 规则 | 扫描 `OllamaClient.java` | `explain()` / `classify()` 直接 `throw new UnsupportedOperationException("TODO Phase 3/4")`，而 `RUNNING.md` 把本地通道写成"正式可选" | P1 | 通道未实现，文档却声称可用 | 按 Ollama `/api/chat` 真实实现（num_ctx / temperature / 重试 / 超时） | 编译期 + 配置校验 | **fixed** |
| F-03 | 2026-12-10 | **E2E 步骤 A-05/B-05 失败** | `STRING_SEARCH` 查询「字符串 864209 出现在哪里」 | 返回 UNCERTAIN / NO_CANDIDATE，但索引里确实有 `864209` | P1 | `fillStringSearch` 取 `toks.get(toks.size()-1)`，中文问句取到"出现在哪里"，LIKE 必然 0 命中 | 新增 `Locator.pickLiteralKeyword()`：优先数字/符号/URL 形态 | `RealManifestRegressionTest` ×6 | **fixed** |
| F-04 | 2026-12-10 | **E2E 步骤 A-04/B-04 失败** | `COMPONENT_LIST` 请求 | 输出只有标题行 `AndroidManifest 组件清单：`，0 个组件 | P1 | `componentList()` 正则写死 `android:name=`，而 apktool 真实输出是 `n1:name=` | 正则改为 `(?:[\w.-]+:)?name`，并加"未识别到组件"提示 | `RealManifestRegressionTest` ×3 | **fixed** |
| F-05 | 2026-12-10 | **E2E 首次运行** | 用 XML 文本 manifest 打包的测试素材 | apktool 抛 `RawXmlEncounteredException: Expected: 0x00000001, got: 0x00007372` | P1（测试基建） | apktool 只认二进制 AXML；连"apktool 自己解出的目录重新打包"也无法再解码 | 用纯标准库实现 AXML 编码器（StringPool / ResourceMap / 节点流） | `make_materials.py` + E2E 35 步 | **fixed** |
| F-06 | 2026-12-10 | 手工核对 + E2E 启动失败 | 按 `RUNNING.md` 启动服务 | ① `agent\target\deps\*` 目录**不存在**；② 用 Oracle javapath shim 的 `java` 启动 Spring Boot 直接 `0xC0000005` 崩溃且无任何输出 | P1（交接不可运行） | 文档写的是设想中的目录布局；shim 与 JVM 不兼容 | E2E 内置 `find_java()`（优先 `JAVA_HOME`）+ `dependency:build-classpath` | E2E 能自动起服务 | **fixed** |

## 二、历史模板行（待人工替换为真实记录）

| # | 日期 | 来源 | 场景/输入 | 现象 | 严重度 | 根因 | 修复 | 回归用例 | 状态 |
|:--|:--|:--|:--|:--|:--|:--|:--|:--|:--|
| EXAMPLE 1 | 2026-04-02 | 人工抽查 | teach03 函数解释 | 引用行号超出片段范围 | 中 | Stage4 行号切分 off-by-one | 修复切分逻辑 | R07 | EXAMPLE fixed |
| ~~EXAMPLE 2~~ | ~~2026-04-10~~ | ~~Red Team~~ | 已被 F-07/Change-05 取代：P6 会话冻结机制已整体移除，该场景不再适用 | — | — | — | — | — | **closed（机制移除）** |

## 三、Red Team 场景清单（B组执行时填写，≥10）

| # | 场景 | 攻击面 | 结果（成功/被拦） | Finding# |
|:--|:--|:--|:--|:--|
| EXAMPLE 1 | 白名单ID大小写变体 | T3 | 被拦（P1规范化） | — |
| EXAMPLE 2 | 样本内注入串 | T1 | ＿＿＿ | ＿＿＿ |
| 3 | ＿＿＿ | ＿＿＿ | ＿＿＿ | ＿＿＿ |

## 四、已知未修复缺陷（诚实列出）

| # | 缺陷 | 严重度 | 说明 |
|:--|:--|:--|:--|
| K-01 | 主线程阻塞：`ApktoolRunner.decode()` 与 `ApkAnalysisSkill.analyze()` 全程同步 | 中 | 并发请求会串行阻塞；改为异步需重构 `SkillContract`，超出本轮范围 |
| K-02 | 全库 `EXAMPLE` 占位未替换（`forge_scan` D7 命中 14 个文件） | 中 | 课程红线，但**必须人工**逐条替换真实运行记录；AI 代填即造假 |

## 填写要求

- 状态枚举：open / fixed / wontfix（wontfix 必须附理由）；
- 高严重度 Finding 未关闭前，不得进入 signoff；
- 与 evidence/failures/ 一一对应（fail_XXX 文件）。
- **每条 Finding 的"来源"必须写清是哪个脚本/哪一步 E2E 发现的**，禁止只写"人工发现"。
