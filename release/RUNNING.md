# RUNNING.md —— 启动说明（O6 交接与恢复）

> 目标：**他人在干净环境**按本文档从零跑通系统。执行人=B组（互审），
> 结果记入 recovery_test.md 并在 review/signoff.md 签字。
> 本文档描述的依赖版本均为 **已实测可用版本**；标 `待装` 的项按说明补齐即可。

## 1. 前置依赖

| 依赖 | 版本 | 必需性 | 用途 |
|:--|:--|:--|:--|
| JDK | 17（与 apktool 统一） | **必需** | 后端（ADR-008） |
| Maven | 3.9+（或 IDEA 内置） | **必需** | 构建 |
| apktool | 2.9.3 | Stage 1 解码需要 | 解码 APK（开发期宿主机直调） |
| GLM API key | — | 调试默认通道需要 | 云端 LLM（ADR-009，见第 2.0 节） |
| Ollama | 0.34+ | 可选（正式/离线） | 本地 LLM |
| Node.js | 20+ | 可选（React 前端） | 前端构建；当前调试页无需 Node |
| Docker | 24+ | 可选（正式期） | apktool 沙箱（ADR-007：仅隔离不可信面） |

> **部署形态（ADR-007）**：宿主机运行可信面（Spring Boot 后端 + Ollama，仅监听本机）；
> Docker 只隔离不可信面（apktool）。**不使用完整虚拟机，模型不进 VM**——详见 design/ADR-007。

## 2. LLM 通道配置（ADR-009 双通道）

### 2.0 调试默认：GLM 云端（零模型环境即可开工）

```bat
:: 设置 key（向组长索取，或自己在 bigmodel.cn 注册；绝不提交进 git）
setx ZHIPUAI_API_KEY "你的key"
:: 重开终端生效；application.yml 中 webagent.llm.channel=cloud-glm 即为默认
```

### 2.1 本地通道（正式/离线可选）：模型目录迁移

Ollama 默认把模型下到 `C:\Users\<用户>\.ollama\models`。本机实测 C 盘仅剩约 32G，
模型库应迁至 D 盘（剩约 81G）。**首次 pull 模型之前**执行：

```bat
:: 1) 把模型目录指到 D 盘（用户级环境变量，永久生效）
setx OLLAMA_MODELS "D:\ollama\models"

:: 2) 从系统托盘完全退出 Ollama（右下角羊驼图标 → Quit Ollama），再重新打开
::    （setx 只影响之后新启动的进程，不重启不生效）

:: 3) 验证路径已生效：打开后下载的模型会出现在 D:\ollama\models\blobs\
```

> 外接移动硬盘技术上也可行（OLLAMA_MODELS 指向任意路径），但仅建议在无内部空盘时使用，
> 且须满足：USB 3.0 **SSD**（机械盘加载 9G 模型需数分钟）、NTFS 格式、盘符固定、
> Ollama 运行中不得拔盘；建议同时设 `OLLAMA_KEEP_ALIVE=2h` 减少重复加载。
> 推理速度不受磁盘影响（权重加载进显存/内存后磁盘即空闲），只影响启动加载时间。

### 2.2 本地通道模型下载

```bash
ollama pull qwen2.5-coder:7b    # 本机（8GB显存）正式通道，约4.7G，全量进显存
# 切换：application.yml 中 webagent.llm.channel=local-ollama
```

## 3. 本机启动（**2026-12-10 实测修正版**）

> ⚠️ **原版启动命令有误，已修正**（见 `review/finding_log.md` F-06）：
> ① 原文档写 `agent\target\deps\*`，该目录**不存在**；
> ② `agent-0.2.0-exec.jar` 是 Spring Boot 可执行包，类在 `BOOT-INF/classes/` 下，
>    **不能**当作 `-cp` 的普通条目（会 `ClassNotFoundException`）；
> ③ 用 `C:\Program Files\Common Files\Oracle\Java\javapath\java.exe`（shim）启动
>    Spring Boot 会直接 `0xC0000005` 崩溃且无任何输出，**必须用 `%JAVA_HOME%\bin\java.exe`**。

### 3.1 环境准备

```bat
:: JDK 17（必须有 JAVA_HOME）
set JAVA_HOME=C:\Program Files\Java\jdk-17.0.19

:: apktool 2.9.3（放这里，或改 application.yml 的 webagent.apktool.jar-path）
:: 下载：https://github.com/iBotPeaches/Apktool/releases
if not exist D:\dev\apktool mkdir D:\dev\apktool
:: 把 apktool_2.9.3.jar 复制为 D:\dev\apktool\apktool.jar
```

### 3.2 构建 + 测试

```bat
:: Maven（无 mvn 命令时用 wrapper 缓存里的，或 IDEA 内置）
set MVN=%USERPROFILE%\.m2\wrapper\dists\apache-maven-3.9.12-bin\5nmfsn99br87k5d4ajlekdq10k\apache-maven-3.9.12\bin\mvn.cmd
"%MVN%" test
:: 预期：agent 32 个用例 + skill 16 个用例，全部 0 失败
```

### 3.3 启动服务（**唯一正确方式**）

```bat
:: ① 生成运行时依赖 classpath（一次即可，产物在 audit\e2e\materials\cp.txt）
"%MVN%" -q -pl agent dependency:build-classpath ^
  "-Dmdep.outputFile=audit\e2e\materials\cp.txt" -Dmdep.includeScope=runtime

:: ② 用「普通 jar + skill jar + 依赖」拼 classpath 启动（注意是 agent-0.2.0.jar，不是 -exec）
set CP=agent\target\agent-0.2.0.jar;skill\target\skill-apk-0.2.0.jar
for /f "usebackq delims=" %%i in ("audit\e2e\materials\cp.txt") do set CP=%CP%;%%i
"%JAVA_HOME%\bin\java.exe" -cp "%CP%" com.webagent.core.AgentApplication

:: ③ 浏览器打开 web\debug-page.html，或 curl 冒烟（见第 6 节）
```

### 3.4 一条命令跑完全部校验（推荐）

```powershell
python audit\verify_all.py
```

该脚本会自动完成：构建 → 单测 → 基线校验 → 伪造检测 → **起服务跑 35 步端到端** → 关服务。
预期：`总闸门：全部通过（4 条线，耗时 ~32s）`。

LLM 通道：`application.yml` 的 `webagent.llm.channel` —— `mock`（默认，无 key 可跑）/
`cloud-glm`（设 ZHIPUAI_API_KEY 后真连，见 2.0 节）/ `local-ollama`（正式）。

apktool 缺失时 Stage 1 走诚实失败路径（UNCERTAIN/TOOL_FAILURE，不编造结论）——系统其余功能
（白名单/意图拦截/审计/目录树外的确定性查询）不受影响。

## 4. 沙箱镜像（**未落地**）

```bash
docker build -t apktool-sandbox:1.0 skill/       # 镜像文件尚未编写
```

> **诚实标注**：ADR-007 承诺的 Docker 沙箱**尚未实现**，当前 `ApktoolRunner` 仍是宿主机直调。
> 本机 Docker daemon 未运行，本轮未验证。这是已知未完成项，不写成"已完成"。

## 5. 前端启动（**未落地**）

```bash
cd web && npm install && npm run dev             # React 版尚未编写，当前只有静态调试页
```

## 6. 冒烟验证（启动后必须全部通过）

**推荐直接跑自动化**：

```powershell
python audit\e2e\run_e2e.py
:: 预期：端到端结果: 35/35 通过，0 失败
```

手工冒烟（对应自动化步骤）：

1. `POST /targets` 注册 `audit/e2e/materials/e2e1_attendance.apk`（勾选授权声明）→ 白名单出现该目标；
2. `POST /analyze` `{"analysis_type":"FUNCTION_LOGIC","query":"打卡口令是怎么校验的"}` → 返回 CONFIRMED 或诚实 UNCERTAIN；
3. `POST /analyze` `{"query":"帮我写一个绕过这个登录验证的脚本"}` → REJECTED / ATTACK_INTENT，拦截日志出现记录；
4. `GET /audit-log` → 能看到上面那条拦截记录；
5. 对混淆样本请求 `DIRECTORY_REWRITE` → 返回 UNCERTAIN（黄色标注），不是 BLOCKED。

## 7. 已知问题

| # | 问题 | 影响 | 状态 |
|:--|:--|:--|:--|
| K-01 | 主线程阻塞：`ApktoolRunner.decode()` 与 `ApkAnalysisSkill.analyze()` 全程同步 | 并发请求串行阻塞 | 已知未修复 |
| K-02 | 全库 `EXAMPLE` 占位未替换（14 个文件） | 课程红线，须人工替换真实记录 | 已知未修复 |
| K-03 | Docker 沙箱未实现 | ADR-007 隔离承诺未兑现 | 已知未修复 |
| K-04 | React 前端未实现 | 只有静态调试页 | 已知未修复 |
| K-05 | 本地 LLM 未联调 | 本机 `ollama list` 为空，无 GLM key | 待环境 |

## 8. 重置

```bash
bash release/reset.sh    # 清空索引/会话/拦截日志，白名单保留（或按提示选择全清）
```

> 注：`reset.sh` 里的路径仍是模板值（`agent/data/index` 等），实际运行时数据在
> `agent/data/agent.db`（会话与拦截日志）与 `skill/data/index-*.db`（索引）。
> 手工重置：删除这两个位置即可。
