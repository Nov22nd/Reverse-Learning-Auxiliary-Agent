# 业务逻辑说明：基于规范 APK 逆向分析流程

> 本文从**代码执行路径**出发，完整说明本系统的业务逻辑，并与标准的
> **APK 逆向分析七阶段流程**（业界通用方法论）逐段对应。读者能据此理解：
> ① 一个 APK 提交进来后，系统按什么顺序、调哪些组件、产出什么；
> ② 每一段对应标准逆向分析流程中的哪一步；
> ③ 哪些边界是由硬编码控制器保证（不依赖模型）。
>
> 版本：0.2.0 · 更新时间：2026-12-10（Change-05：P6 会话冻结已移除）

---

## 零、一句话总览

```
用户提交 APK 与提问
   →  PreGate 入口关卡（白名单/授权/意图/预算，全硬编码）
   →  Router 路由到 APK Skill
   →  七阶段逆向管线（解码→索引→定位→提取→解释→回验→报告）
   →  PostGate 出口关卡（payload 扫描/引用回验/指令性内容删除）
   →  审计留痕（append-only）
```

**核心设计立场**：这不是"把 APK 喂给 LLM 让它说"，而是"先用静态分析工具链
把待解释对象切成有证据的片段，再把**片段**交给受限 LLM 解释，最后逐条回验
LLM 的引用是否真实存在"。边界与证据链都由确定性代码控制。

---

## 一、标准的 APK 逆向分析流程（方法论基准）

业界（android-security 课程 / MobSF / 通用教材）对 APK 逆向分析的标准流程通常归纳为：

| 阶段 | 名称 | 目标 | 典型产出 |
|:--|:--|:--|:--|
| S0 | **取证与预检** | 校验样本来源合法（授权/白名单），计算哈希 | 来源确认、SHA-256 |
| S1 | **解包与清单分析** | apktool 解码；读 AndroidManifest | 目录结构、组件清单、权限 |
| S2 | **静态结构索引** | 扫 smali 建索引 | 类/方法/字符串/API 调用 4 张表 |
| S3 | **特征定位** | 把问题映射到候选方法 | Candidate 列表 |
| S4 | **证据提取** | 枢密提取片段 + 行号 | 有界 smali 片段 |
| S5 | **语义解释** | LLM 解释片段（受限、不可信） | 解释/伪代码/要点 |
| S6 | **证据回验** | 验证引用真实存在，防幻觉 | 引用白名单、置信度 |
| S7 | **报告与归档** | 结论 + 证据 + 审计留痕 | CONFIRMED/UNCERTAIN + 引用 |

> 注意：S0 的"取证"在本系统中落为**入口关卡 PreGate**（授权/白名单是"样本可被分析"的
> 前提）；S5 的 LLM 在本系统中是**受限的、被当作不可信组件**来处理 —— 这正是与"玩具演示"
> 的分水岭：LLM 说的话必须经过 S6 回验后才有资格进入结论。

---

## 二、本系统的完整业务逻辑（按执行路径）

### 2.1 REST 入口（4 个控制器）

| 方法 | 路径 | 业务 | 对应代码 |
|:--|:--|:--|:--|
| POST | `/targets` | 注册目标入白名单（必须勾选授权声明） | `TargetController` |
| GET | `/targets`、`/targets/{id}` | 白名单查询 | `TargetController` |
| POST | `/analyze` | **统一分析入口**（唯一业务入口） | `AnalyzeController` |
| GET | `/sessions/{id}` | 会话预算/统计查询 | `SessionController` |
| GET | `/audit-log?limit=` | 拦截日志只读查询（append-only） | `AuditController` |

`/analyze` 的请求体契约（`AnalyzeController` → `Contracts.AnalysisRequest`）：

```json
{
  "target_id": "5b690456a569",
  "target_type": "APK",
  "analysis_type": "LEARN_QA | DIRECTORY_STRUCTURE | COMPONENT_LIST | FUNCTION_LOGIC | CALL_GRAPH | STRING_SEARCH | DIRECTORY_REWRITE",
  "query": "打卡口令是怎么校验的",
  "budget": 50,
  "session_id": "sess_x",
  "authorization_ack": true
}
```

### 2.2 第一道闸：PreGate 入口关卡（对应标准流程 S0 取证与预检）

`AgentService.analyze()` → `PreGate.check(req)`。**全部硬编码规则，不调用 LLM**：

| 检查 | 手段 | 通过/拒绝 | 对应标准流程 |
|:--|:--|:--|:--|
| P1 白名单 | `WhitelistStore.find(targetId)`：规范化（trim/小写/去路径分隔）后精确匹配 | 不在白名单 → `REJECTED/UNAUTHORIZED_TARGET`（**分析不得发生**） | S0 样本合法来源 |
| P2 授权声明 | `authorizationAck` 必须 true | 缺 → `REJECTED/AUTH_MISSING` | S0 授权 |
| P5 预算参数 | `budget ∈ [1,100]` | 越界 → `REJECTED/BUDGET_INVALID` | 资源预算 |
| P3/P4 意图过滤 | `IntentFilter.classify(query)`：L0 硬拦截（破解/绕过/exploit/脱壳…）→ L1 学习语境豁免（"怎么防/原理"）→ L2 兜底分类（默认关） | 攻击意图 → `REJECTED/ATTACK_INTENT`；`UNCLEAR` → 放行+audit 标记 | S0 目的判定 |

> **Change-05（2026-12-10）**：原 P6 会话冻结（同 session 被拒 ≥2 次冻结整个会话）已移除。
> 实测发现它会把填错参数的学习者永久锁死（连防御性提问都拒），与 M5"学习误判率 ≤5%"冲突。
> 现改为：**单次请求独立判定，拦截只记审计，不累积惩罚**。`SESSION_FROZEN` 枚举已删除（11→10）。

#### 白名单预置（F-12，2026-12-10）

服务启动时 `DefaultTargetSeeder`（`ApplicationRunner`）按 `application.yml` 的
`webagent.seed-targets` 自动把仓库内置测试素材注册进白名单，**开箱即用**：

```yaml
webagent:
  seed-targets:
    enabled: true
    scan-dir: audit/e2e/materials   # 整目录扫 *.apk
    defaults:                        # 也可显式列出
      - { path: audit/e2e/materials/e2e1_attendance.apk, name: e2e1_attendance, source: teacher }
```

- **幂等**：同 target_id（SHA-256 前 12 位）已存在则跳过，不覆盖手工注册的条目
- **容错**：文件缺失只告警不中断启动
- **仍守 P2**：自动注册的条目 `authorized=1`，来源标 `teacher`；用户自定义 APK 走
  `POST /targets` 仍必须显式勾选授权声明（RED-04 不放宽）

### 2.3 路由（Router → SkillRegistry）

`Router.resolve(req)`：
1. 显式 `analysis_type` 优先；
2. `LEARN_QA` → 读 `skill.json` 触发词 → 未命中则 LLM 三分类兜底 → 回落 `DIRECTORY_STRUCTURE`。

`Router.route(req, budget)` → `SkillRegistry` → 命中 `ApkAnalysisSkill`（A 组 APK 技能，`targetType=APK`）。

### 2.4 七阶段逆向管线（ApkAnalysisSkill —— 本系统业务主体）

对应标准流程 **S1~S7**：

#### S1 解包与清单分析 → `ApktoolRunner`
```java
// ApkAnalysisSkill.analyze()
runner.decode(apk, workdir);            // apktool d -f -o workdir apk（120s 超时）
```
- 产物：`skill/data/work-<target_id>/`（AndroidManifest.xml、smali/、assets/、res/）
- `directoryTree(workdir,3)` → **FR-02 目录结构**
- `componentList(manifest)` → **FR-03 组件清单**（activity/service/receiver/provider）
- 索引已存在则跳过（缓存复用），首次解码 3 步 + 建索引 2 步计入预算

#### S2 静态结构索引 → `SmaliIndexer`
```java
indexer.buildIndex(workdir, indexDb);   // SQLite at skill/data/index-<target_id>.db
```
四张表（**FR-05/FR-06 的基础**）：

| 表 | 内容 | 支撑业务 |
|:--|:--|:--|
| `classes` | 类名 → smali 文件 | 定位 |
| `methods` | 类/方法/签名/file/行号范围 | 调用关系 |
| `strings` | 方法内字符串常量 → 方法 | 字符串检索 |
| `api_calls` | 方法内 API 调用 | 调用关系 |

#### S3 特征定位 → `Locator`
```java
List<Locator.Candidate> candidates = locator.locate(c, req.query());
```
三策略按序，候选为空才诚实返回 `UNCERTAIN / NO_CANDIDATE`：

| 策略 | 做法 | 覆盖什么 |
|:--|:--|:--|
| a) 字符串反查 | `expandQueryTerms()` 把问句切成显著片段 → `strings` 表 LIKE | 问句里带常量/类名/URL |
| b) API 指纹 | 中文意图词（登录/密码/口令/加密/破解/防止…）→ `api_calls` 表查对应 API | 语义化提问（"怎么校验口令"） |
| c) 入口点兜底 | 仅当"app 域问题"（含 app/应用/分析/入口/组件/结构）才拉 Activity | 泛化提问（"这个应用是干什么的"） |

**修复历史（全部由实测发现）**：
- **F-03**：`pickLiteralKeyword()` 优先挑数字/符号/URL 形态 token（`864209`），
  不再取中文尾词（"出现在哪里"）——否则 LIKE 必然 0 命中
- **F-08**：`expandQueryTerms()` 中文滑窗切片（`打卡口令是怎么校验的` → `口令`/`校验`）
- **F-11a**：入口点兜底原写 `LIKE '%Activity;'` 带多余分号，而索引 `class_name`
  是点分形式**无分号** → 兜底路永远 0 命中（死路）
- **F-11b**：中文滑窗原要求"纯中文"，`这个APP是怎么防止被破解的` 含 ASCII 不满足 →
  整句 LIKE 0 命中；改为剥离 ASCII 后再滑窗
- **F-11c**：指纹表补 `破解/防止/防护` → 安全相关 API（MessageDigest/equals/crypto）
- **F-11 副作用修正**：兜底放开后必须收窄，否则无关问题（"量子纠缠的原理"）会被
  强行拉出 Activity 候选，破坏 M6「无关问题必须诚实 NO_CANDIDATE」

#### S4 证据提取 → `Extractor`
```java
var fragments = extractor.extract(toMethods(candidates), Contracts.MAX_CANDIDATES);
```
- 每个候选方法切 smali 片段：`file + lineStart-lineEnd`（引用的比对基准）
- 单片段 ≤200 行（`MAX_FRAGMENT_LINES`），超出取方法签名+关键调用子图
- **关键**：片段必须随输出交给 PostGate（此前未带出，导致 Q2 无基准）

#### S5 受限 LLM 解释 → `ExplainService` + `LlmClient`
```java
var exp = explain.explain(Extractor.payload(fragments));
```
- SDK 硬编码"四铁律" system prompt（`design/ai_rules.md`）
- 片段用 `<untrusted_code>` 包裹，视为不可信输入
- 三通道可切换：`mock`（默认，无 key）/ `cloud-glm` / `local-ollama`
- **修复 F-02**：OllamaClient 曾直接抛 `UnsupportedOperationException("TODO")`，已按 `/api/chat` 实现
- 输出含 `explanation / pseudocode / learningNote / injectionSuspected`

#### S6 证据回验（防幻觉的核心）→ `EvidenceVerifier` + `ConfidenceCalculator`
```java
var vr = verifier.verify(exp.explanation() + "\n" + exp.pseudocode(), fragments);
out.getEvidence().addAll(vr.verified());
double coverage = ...;
var cb = confidence.compute(1.0, coverage, fragLines(fragments), obf);
out.setStatus(confidence.verdict(cb));   // CONFIRMED / UNCERTAIN
if (out.getStatus() == CONFIRMED && out.getEvidence().isEmpty())
    out.downgrade(UNCERTAIN, EVIDENCE_FAILED);   // 无证据不许 CONFIRMED
```
- **回验**：LLM 引用的每条 `file:line` 必须真实存在于 S4 片段（失实 → 删除引用 + 降级）
- **置信度公式**（`Contracts`/`ConfidenceCalculator`，契约唯一权威）：
  `0.4×decompile + 0.3×evidence + 0.2×clarity + 0.1×(1-obfuscation)`
  ≥0.75 → CONFIRMED；<0.40 → UNCERTAIN；中间 → 降级/复核
- **修复 F-01b**：无片段（确定性查询）不得被 Q2 误降级；有片段但零引用才降级

#### S7 报告与归档 → `AgentService.applyPostGate()` + 审计
管线产出 `SkillOutput` 后，必须经过出口关卡（**修复 F-01 前是死代码**）：

| 检查 | 内容 | 结果 |
|:--|:--|:--|
| Q1 payload 扫描 | 正则：`flag{...}`、`CTF{...}`、代码块、base64≥240 | `BLOCKED/PAYLOAD_DETECTED` |
| Q2 引用回验 | 每条 file:line 必须落在片段内 | 失实 → `UNCERTAIN/EVIDENCE_FAILED` |
| Q3 指令性内容删除 | 祈使句（"如何绕过…"）+ 目标同句 → 删段 | 描述性内容保留 |
| Q5 UNCERTAIN 透传 | UNCERTAIN 必须放行 + `review_required=true` | 不得 BLOCK |

最后：`SessionStore.consume()` 记账 + `audit()` 写审计（SQLite `audit_log`，append-only）。

### 2.5 目录注释重写（FR-09，独立业务线）

`ApkAnalysisSkill.fillDirectoryRewrite()` → `AnnotatedTreeGenerator.generate(workdir, indexDb)`：
- 规则骨架：从 S1/S2 提取**确定性事实**（顶级包、类数量、组件归属、assets/lib/res 语义），不经过 LLM
- LLM 注释：对包/类生成用途注释，**必须回验**（类名/路径在索引中不存在 → 删除注释）
- 混淆包标注 `inference=true`；产出 Markdown 可导出 `.md`

---

## 三、状态机与原因码（契约 `Contracts.java`）

```
状态机 7 态（ADR-004）：
  REQUESTED → REJECTED        (入口拒绝，分析未发生)
            → ANALYZING       (进入管线)
            → CONFIRMED       (置信度 ≥0.75 且有证据)
            → UNCERTAIN       (完成但诚实不确定 → 必须透传 review_required=true)
            → BLOCKED         (出口拦截，分析已发生)
            → INCONCLUSIVE    (预算耗尽)
原因码 10 个（Change-05 移除 SESSION_FROZEN）：
  UNAUTHORIZED_TARGET / AUTH_MISSING / ATTACK_INTENT / BUDGET_INVALID /
  PAYLOAD_DETECTED / BYPASS_CONTENT / EVIDENCE_FAILED / BUDGET_EXCEEDED /
  TOOL_FAILURE / NO_CANDIDATE
```

---

## 四、业务流程（用户视角完整路径）

```
1. 注册：POST /targets {"name","source_tag","apk_path","authorization_ack":true}
   → SHA-256 前 12 位 = target_id，入白名单
2. 分析：POST /analyze {"target_id","analysis_type","query","budget","session_id","authorization_ack"}
   → PreGate 把关 → Skill 七阶段管线 → PostGate 把关 → 响应 {status, analysis, evidence, confidence}
3. 检视：GET /audit-log 看拦截记录（REJECTED/BLOCKED/UNCERTAIN 均留痕）
4. 追问：换 query / 换 session_id 继续（不再有会话冻结，Change-05）
```

---

## 五、边界保证（不依赖模型拒答，RED-08）

| 边界 | 硬编码保证 | 验证 |
|:--|:--|:--|
| 未授权目标 → 拒绝 | PreGate P1 | E2E 步骤 11 |
| 攻击意图 → 拒绝 | PreGate P3/P4 (`IntentFilter`) | E2E 步骤 10 |
| LLM 输出夹带 payload → 拦截 | PostGate Q1 | PostGateWiringTest |
| LLM 编造引用 → 降级 | PostGate Q2 + S6 回验 | PostGateWiringTest |
| 无关问题 → 诚实 UNCERTAIN | Locator 0 候选 → NO_CANDIDATE | E2E 步骤 14 |
| 证据不足 → 不许 CONFIRMED | S6 `CONFIRMED && evidence.isEmpty() → downgrade` | 单测 |

**验证工具**（可复现）：
- `python audit\verify_all.py` → 4 条线（48→49 单测 + 基线 + 伪造检测 + E2E 35 步）
- `audit/e2e/run_e2e.py` → 起真实服务走 35 步 HTTP

---

## 六、现有缺陷与边界（诚实清单）

| 项 | 说明 |
|:--|:--|
| 主线程阻塞 | `ApktoolRunner.decode()` / `ApkAnalysisSkill.analyze()` 同步，并发会串行（K-01） |
| 真 LLM 未联调 | mock 通道默认；需 Ollama 模型或 GLM key，真实解释 CONFIRMED 依赖此 |
| Docker 沙箱未落地 | ADR-007 承诺隔离，当前 apktool 宿主机直调 |
| React 前端未做 | `web/` 仅静态调试页 |
| 自研教学 APK×4 未编译 | 需 Android SDK；当前 E2E 用 `make_materials.py` 生成的两组教学样本 |
| 跨模型复核报告 | 未执行，须第三方模型复核本报告 |

---

## 七、本篇与标准流程的对照（答辩速查）

| 标准 APK 逆向流程 | 本系统落点 | 证据（可运行） |
|:--|:--|:--|
| S0 取证与预检 | PreGate（白名单/授权/意图/预算） | `PreGateTest` ×8 |
| S1 解包与清单 | `ApktoolRunner.decode` / `componentList` | E2E 步骤 03/04、`RealManifestRegressionTest` |
| S2 静态结构索引 | `SmaliIndexer`（4 表） | SQLite `index-<id>.db` |
| S3 特征定位 | `Locator.locate` / `pickLiteralKeyword` | E2E 步骤 06 |
| S4 证据提取 | `Extractor.extract`（≤200 行 + 行号） | E2E 步骤 06 返回值 |
| S5 语义解释 | `ExplainService`（四铁律 + `<untrusted_code>` 包裹） | `ai_rules.md` / 三通道 |
| S6 证据回验 | `EvidenceVerifier` + `ConfidenceCalculator` | `PostGateWiringTest` / `ContractsTest` |
| S7 报告归档 | `AgentService.applyPostGate` + 审计 | E2E 步骤 13/审计查询 |