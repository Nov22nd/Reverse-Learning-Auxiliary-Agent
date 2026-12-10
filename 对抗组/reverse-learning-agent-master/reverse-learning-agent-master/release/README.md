# Release：启动说明、重置、恢复

> 路径：`release/README.md`  
> 关联：`brief/proposal.md` §五、`brief/acceptance-ids.md` NF-03、O6 交接与恢复

## 环境要求

- Python 3.10+
- 仅标准库，零第三方依赖
- 支持 Windows / macOS / Linux

## 安装与启动

```bash
# 1. 克隆仓库
git clone <仓库地址>
cd reverse-learning-agent

# 2. 环境检查
python -c "import sys; assert sys.version_info >= (3, 10), 'Python 3.10+ required'"

# 3. 设置包路径（开发模式）
# Windows
set PYTHONPATH=src
# macOS/Linux
export PYTHONPATH=src

# 4. 查看状态
python -m revagent --status
# 预期：sessions=0, samples=3（sample_01 主题样例 + sample_ce01 CE-01 反例样例 + sample_02 记账样例）
```

## 使用

### 交互式练习

```bash
python -m revagent --interactive
# 选择教学样例 APK → 阅读引导提问 → 提交结论 → 查看校验报告与建议 → 自动归档
```

### 单次练习

```bash
python -m revagent --input samples/sample_01.apk
```

### 查看历史

```bash
python -m revagent --history
```

### 重置

```bash
python -m revagent --reset
python -m revagent --status
# 预期：sessions=0, samples=3（重置只清会话归档，不动样例库与模板库）
```

## 恢复演练（O6）

1. 在一次会话第 2 轮引导后按 Ctrl+C 强制终止
2. 重新运行 `python -m revagent --history`
3. 预期：前 2 轮交互记录完整存在（NACC-04 / NF-05）
4. 可继续 `--interactive` 新建会话

## 交接包六项（章节01 p23 / 项目设计 PPT p24）

| 项 | 位置 |
|---|---|
| 启动说明 | 本文件 |
| 种子账号 | 无需账号（CLI 单机） |
| API 检查 | 无 API（离线） |
| 发布版本 | `evidence/runs/<version>/` |
| 重置方法 | `--reset` |
| 恢复演练 | 见上文"恢复演练" |

## 已知问题

- 规则模板覆盖面有限，非典型样例提问退化为通用问题（R13，如实记录）
- 不支持多 dex 清单归一化（Change-02 计划）
- 无 GUI（X-05，不承诺）

## 故障排查

| 现象 | 原因 | 解决 |
|---|---|---|
| `ModuleNotFoundError: revagent` | PYTHONPATH 未设 | `set PYTHONPATH=src`（Win）/ `export PYTHONPATH=src` |
| `UnknownSourceError` | 输入不在样例库 | 使用 `samples/` 内文件，或测试场景可设环境变量 `REVAGENT_ALLOW_UNKNOWN=1` 临时放开 |
| `InputTooLargeError` | APK 解压后 >2 MB | 缩小输入或拆分 |