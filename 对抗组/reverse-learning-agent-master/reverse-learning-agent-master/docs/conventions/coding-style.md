# 代码规范

> 路径：`docs/conventions/coding-style.md`  
> 关联：NF-04（代码规范验收项）

## 1. 语言与版本

- Python 3.10+，仅标准库
- 类型注解必填（函数签名、公共类属性）
- 编码 UTF-8，行尾 LF

## 2. 命名

| 类型 | 风格 | 示例 |
|---|---|---|
| 模块/文件 | snake_case | `parser.py`、`archiver.py` |
| 函数/方法 | snake_case | `parse_apk()`、`match_pattern()` |
| 类 | PascalCase | `ParseResult`、`ValidationReport` |
| 常量 | UPPER_SNAKE | `MAX_APK_BYTES = 2 * 1024 * 1024` |
| 私有 | 前缀下划线 | `_load_templates()` |
| 不变量 ID | 大写连字符 | `INV-01`、`NACC-04` |

## 3. Docstring

- 风格：Google 风格
- 公共函数/类必填 docstring，覆盖率 ≥ 70%（NF-04）
- 模块顶部 docstring 说明模块职责与关联不变量

```python
def parse_apk(apk_path: str) -> ParseResult:
    """解析教学样例 APK 文件。

    Args:
        apk_path: APK（ZIP）文件路径。

    Returns:
        ParseResult: 含条目特征与模式标签。

    Raises:
        InputTooLargeError: 解压后 > 2 MB（INV-04）。
        UnknownSourceError: 输入不在样例库（INV-05）。
    """
```

## 4. 注释

- 解释"为什么"，不解释"是什么"（代码本身已说明）
- 涉及不变量的代码须注释关联 ID：`# INV-01: 模板库只读，输出由构造保证不含答案`
- 禁止注释掉的代码提交

## 5. 静态检查

- 工具：`ruff`（首选）或 `pylint`
- 标准：无 error 级问题（NF-04）
- 运行：`ruff check src/ eval/`
- 类型检查：`python -m mypy src/ --ignore-missing-imports`（可选）

## 6. 模块结构

- 单文件 < 300 行；超长拆分
- 公共 API 在 `__init__.py` 显式导出
- 业务模块不直接 `print`，统一走 `logging`（见 `logging.md`）

## 7. 错误处理

- 自定义异常继承 `RevAgentError` 基类
- 错误对象含 `error_code`、`stage`、`recoverable`（见 ADR-007）
- 禁止裸 `except:`，须捕获具体异常

## 8. 测试代码

- 测试文件 `test_<被测模块>.py`
- 测试函数 `test_<行为>_<条件>`
- 断言须关联验收 ID：`assert ...  # F-01: 引导提问数量 1~3`