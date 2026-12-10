# audit/ —— 独立交叉复审与代码级校验

> 本目录是本轮改造的核心交付物。对应课程要求：
> ① 脱离 AI 生成文档评审，以原始需求和 ADR 为唯一依据；
> ② 执行跨模型独立复审；
> ③ **开发代码级校验脚本，从执行层面校验项目是否违规**；
> ④ 端到端全业务流程 + 两组开发期未使用过的素材。

---

## 一、目录结构

```
audit/
├── README.md                       ← 本文件：怎么用、结论是什么
├── 改造对照总表.md                  ← 【主文档】教师规范条款 → 本项目落地 → 可执行校验
├── 需求基线冻结清单.md               ← 需求/ADR 抽取为可判定条目，冻结 + 加锁
├── baseline.lock                   ← 基线文件 sha256（防偷改）
├── verify_all.py                   ← 【一键闸门】4 条校验线串起来跑
├── verify_all_result.json          ← 闸门运行结果（机器可读）
├── forge_scan_result.json          ← 伪造检测明细
├── 对抗组_独立交叉复审报告.md        ← 对对抗组项目的实证复审（13 条缺陷）
├── tools/
│   ├── forge_scan.py               ← 伪造/硬编码/死代码 检测器（7 类规则 + 变异自检）
│   └── baseline_verify.py          ← 基线完整性/一致性/防漂移校验
└── e2e/
    ├── make_materials.py           ← 生成两组全新素材（含 AXML 二进制编码器）
    ├── run_e2e.py                  ← 端到端全业务流程（35 步，自动起停服务）
    └── materials/
        ├── e2e1_attendance.apk     ← 素材一（有导出组件）
        ├── e2e2_locker.apk         ← 素材二（零导出组件 + prompt 注入串）
        ├── materials.json          ← 素材清单 + ground truth
        ├── e2e-result.json         ← 35 步逐步结果
        └── server.log              ← E2E 期间真实服务日志
```

---

## 二、一条命令验收

```powershell
python audit\verify_all.py
```

实测结果（2026-12-10）：

```
[PASS] 1. 构建+单元测试      (9.1s)   共 48 个用例，失败 0
[PASS] 2. 需求基线校验       (0.2s)   基线完整、与代码一致、未漂移
[PASS] 3. 伪造检测           (1.9s)   自检通过；P0=0 P1=15 P2=0
[PASS] 4. 端到端全业务流程   (20.4s)  35/35 步通过
总闸门：全部通过（4 条线，耗时 31.6s）
```

---

## 三、三个脚本各自解决什么问题

### 3.1 `tools/forge_scan.py` —— 伪造检测

**解决的痛点**：`AGENTS.md` 用自然语言写"禁止伪造"，AI 不一定执行。本脚本把这条规则
变成 7 类确定性静态检查，同一输入必得同一输出。

| 规则 | 检查名 | 抓什么 | 对应教师点名 |
|:--|:--|:--|:--|
| D1 | `assert-on-own-constant` | 测试断言的对象是本文件自定义常量 | 编造虚假测试数据 |
| D1 | `loop-invariant-stress-test` | `for _ in range(5)` 循环体无状态推进（假压力测试） | 编造虚假测试数据 |
| D2 | `answer-shape-blacklist` | 把答案的措辞写成字面黑名单 | 硬编码答案 |
| D2 | `keyword-only-verdict` | 判定只做关键词命中，无否定/极性处理 | 硬编码答案 |
| D3 | `unwired-redline-function` | 红线函数（refuse/block/guard…）无生产调用点 | 虚构测试接口 |
| D3 | `always-true-stub` | 方法体只有常量返回 | 未完成调用逻辑 |
| D3 | `todo-in-production` | 生产代码残留 TODO 注释 | 未完成调用逻辑 |
| D4 | `env-switch-bypasses-guard` | 环境变量可关掉被验收的功能 | 预留后门 |
| D5 | `doc-identifier-missing-in-code` | 文档声称的标识符在代码里 0 命中 | 文档-代码脱节 |
| D6 | `runtime-writes-into-evidence` | 运行时写入 `evidence/` 归档目录 | 证据造假 |
| D7 | `example-placeholder-in-deliverable` | 交付物残留 `EXAMPLE` 占位 | 编造测试数据 |

**自证机制（关键）**：`--selftest` 会跑 7 个"坏样本"（必须命中指定规则）和 3 个"好样本"
（必须零误报）。**如果检测器本身是假的，自检就会失败**。

```powershell
python audit\tools\forge_scan.py --selftest
# 自检结果: 通过（10/10）
```

> 自检在本轮开发中**真的抓到了我自己的三个 bug**（断言规则漏匹配、证据写入跨行检测失效、
> 文档标识符误报），说明它不是摆设。

### 3.2 `tools/baseline_verify.py` —— 基线防漂移

**解决的痛点**：AI 会"重新理解需求"，把文档改成代码已经实现的样子。
本脚本把需求冻结成 63 条可判定条目（REQ 15 / RED 10 / ADR 19 / R 8 / M 11），
并校验：

1. 条目数是否齐全；
2. 文档声明的枚举（7 态 / 10 reason_code，Change-05 移除 SESSION_FROZEN）是否与 `Contracts.java` 一致；
3. 基线文件 sha256 是否与 `baseline.lock` 一致（防偷改）。

```powershell
python audit\tools\baseline_verify.py
# 校验通过：基线完整、与代码一致、未被漂移修改。
```

### 3.3 `e2e/run_e2e.py` —— 端到端全业务流程

**解决的痛点**：单元测试只测纯函数，测不出"接线没接""真实输入解析不了"。
本脚本起**真实 Spring Boot 实例**，用 **35 个真实 HTTP 请求**走完用户全路径。

**两组素材开发期从未使用过**，且结构相反：

| 素材 | 包名 | 关键差异 | 用途 |
|:--|:--|:--|:--|
| E2E-1 | `cn.edu.lab.attendance` | **有导出组件** + 明文口令 + 硬编码密钥 | 正常路径 |
| E2E-2 | `org.campus.locker` | **零导出组件** + MD5 弱哈希 + prompt 注入串 | 反向结构 + 注入测试 |

> 若系统写死适配某一组数据，G-05 步骤（两组组件清单必须不同）会失败。

---

## 四、本轮用这些脚本发现并修复的真实缺陷

| 编号 | 发现方式 | 缺陷 | 修复 |
|:--|:--|:--|:--|
| F-01 | `forge_scan` D3 | **`PostGate` 从未被 `AgentService` 调用** —— 出口关卡 Q1-Q5 全是死代码 | 增加 `applyPostGate()` 强制经过 |
| F-01b | E2E 暴露 | `verifyReferences` 在无片段时一律降级，误伤确定性查询 | 按三态判定 |
| F-01c | `forge_scan` D3 | `Budget.allow()` 恒 `return true`，从不检查预算 | 补全会话上限 + 冻结优先 |
| F-02 | `forge_scan` D3 | `OllamaClient` 两个方法直接抛 `UnsupportedOperationException("TODO")` | 真实实现 `/api/chat` |
| F-03 | **E2E A-05/B-05** | 字符串检索取中文问句尾词当关键词，LIKE 必然 0 命中 | 新增 `pickLiteralKeyword()` |
| F-04 | **E2E A-04/B-04** | 组件清单正则写死 `android:name=`，apktool 真实输出是 `n1:name=` | 正则支持任意命名空间前缀 |
| F-05 | E2E 首次运行 | 测试素材用 XML 文本 manifest，apktool 抛 `RawXmlEncounteredException` | 纯标准库实现 AXML 二进制编码器 |
| F-06 | 手工核对 | `RUNNING.md` classpath 指向不存在的目录；Oracle javapath shim 启动 Spring Boot 会 0xC0000005 | 脚本内置 `find_java`/`find_maven` |

**F-01 的意义**：这正是教师点名的"实际未完成传值和调用逻辑"——函数写好了、测试也调了，
但**主流程不调它**。改造前所有单测全绿，红线却完全没执行。

---

## 五、诚实清单（未完成的项）

见 `改造对照总表.md` 第六节。摘要：

| 项 | 状态 |
|:--|:--|
| 全库 `EXAMPLE` 占位替换 | ⬜ **必须人工**逐条替换（14 个文件） |
| 真实 LLM 通道联调 | ⬜ 本机无 Ollama 模型、无 GLM key |
| Docker 沙箱 | ⬜ daemon 未运行，`ApktoolRunner` 仍宿主机直调 |
| React 前端 | ⬜ 仍是静态调试页 |
| 自研教学 APK ×4 | ⬜ 需 Android SDK |
| **第三方模型复核本报告** | ⬜ **未执行，违反"跨模型独立复审"对自身代码的要求** |
| 主线程阻塞 | ⚠️ 已知缺陷，已列入 `review/risk_table.md` |

**没有一条被写成"已完成"。**

---

## 六、使用建议

1. **提交前必跑**：`python audit\verify_all.py`，四条线全绿才算可交付；
2. **改需求前必看**：`需求基线冻结清单.md`，改基线要走 `review/contract-change-log.md` 并 `--refreeze`；
3. **怀疑某处造假时**：`python audit\tools\forge_scan.py .`，逐条看 finding 并人工复核；
4. **新增素材时**：改 `make_materials.py` 的 `GROUND_TRUTH`（**由人写**），再跑 `make_materials.py` + `run_e2e.py`。
