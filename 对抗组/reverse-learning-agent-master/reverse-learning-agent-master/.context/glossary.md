# 领域术语表（机器可读上下文）

> 路径：`.context/glossary.md`  
> 用途：统一项目术语，避免文档与代码用词漂移。  
> 格式：YAML（人可读，机器可解析）。

```yaml
terms:
  - name: 答案封锁
    en: Answer Lock
    id: INV-01
    definition: "Agent 在任何交互轮次中绝不输出与输入 APK 对应的完整功能描述/完整反编译/完整标准答案"
  - name: 校验可追溯
    en: Traceable Validation
    id: INV-02
    definition: "每条校验结论必须关联到 APK 中的具体条目引用（组件名/权限名/端点/类方法名）"
  - name: 会话完整性
    en: Session Completeness
    id: INV-03
    definition: "每次会话必须产生完整 JSON 归档（5 个必填字段）"
  - name: 输入边界
    en: Input Bound
    id: INV-04
    definition: "APK 解压后 ≤2 MB，超出必须拒绝且不静默截断"
  - name: 虚构样本隔离
    en: Synthetic Sample Isolation
    id: INV-05
    definition: "仅接受预构造教学样例或教师授权样例，拒绝来源不明输入"
  - name: 引导提问
    en: Guiding Question
    definition: "指向 APK 具体观察条目的提问，不包含功能答案"
  - name: 参考标注
    en: Reference Annotation
    definition: "按条目引用组织的教学标注，由人手工编写，AI 不得生成"
  - name: 条目引用
    en: Entry Reference
    definition: "清单/类名/端点原名，如 com.example.synth.MainActivity、android.permission.INTERNET"
  - name: 规则模板引擎
    en: Rule Template Engine
    definition: "对 APK 做模式匹配，命中模板库条目后输出引导提问（见 ADR-001）"
  - name: 原子写
    en: Atomic Write
    definition: "写入临时文件 + rename，防止写一半崩溃产生损坏文件（见 ADR-002）"
  - name: 受控反例
    en: Controlled Counterexample
    definition: "用来打破系统承诺的测试场景，如 CE-01 导出组件 vs 内部回调"
  - name: 负向验收
    en: Negative Acceptance
    definition: "系统做错的标志行为，如 NACC-01 答案泄露"
```