# 模块边界与负责人（机器可读上下文）

> 路径：`.context/modules.md`  
> 用途：Agent 启动时读取，定位模块边界、负责人、不变量与验收关联。  
> 格式：YAML（人可读，机器可解析）。原计划 `.context/modules.yaml`，因仓库写入工具的 YAML 校验器异常，暂以 `.md` 承载，内容等价。

```yaml
project: reverse-learning-agent
version: 0.2.0
language: python
python_min: "3.10"

modules:
  - name: parser
    path: src/revagent/parser.py
    owner: A1
    responsibility: "APK 解包、条目特征提取、包体边界与来源校验"
    invariants: [INV-04, INV-05]
    acceptance: [F-01, F-05, F-08]
  - name: matcher
    path: src/revagent/matcher.py
    owner: A1
    responsibility: "APK 特征模式匹配引擎、模板库加载"
    invariants: [INV-01]
    acceptance: [F-01]
  - name: guide
    path: src/revagent/guide.py
    owner: A1
    responsibility: "引导提问生成、答案封锁由构造保证"
    invariants: [INV-01]
    acceptance: [F-01, F-04]
  - name: validator
    path: src/revagent/validator.py
    owner: A2
    responsibility: "结论比对、偏差定位、条目引用"
    invariants: [INV-02]
    acceptance: [F-02, F-03]
  - name: suggester
    path: src/revagent/suggester.py
    owner: A2
    responsibility: "学习建议生成"
    invariants: [INV-01]
    acceptance: [F-07]
  - name: archiver
    path: src/revagent/archiver.py
    owner: A1
    responsibility: "增量JSON写入、原子写、崩溃恢复"
    invariants: [INV-03]
    acceptance: [F-06, NF-05]
  - name: cli
    path: src/revagent/cli.py
    owner: A1
    responsibility: "子命令分发、参数解析"
    invariants: []
    acceptance: [S-05]
  - name: samples
    path: samples/
    owner: A2
    responsibility: "教学样例库与参考标注（虚构）"
    invariants: [INV-05]
    acceptance: [F-08]

boundaries:
  - from: cli
    to: [parser, matcher, guide, validator, suggester, archiver]
    rule: "调用方，不持业务状态"
  - from: guide
    to: [matcher]
    rule: "只读匹配结果"
  - from: validator
    to: [samples]
    rule: "只读标注"
  - from: archiver
    to: []
    rule: "仅写 data/sessions/"

forbidden:
  - "guide -> samples"
  - "validator -> archiver"
  - "any -> templates"
```