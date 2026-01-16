"""測試生成 Prompt 模板

提供給 generate_tests 工具使用的 prompt 模板，
根據不同的語言和測試框架組合生成對應的測試程式碼。
"""

from ..types import Language, TestingFramework


# === 系統提示詞（支援 Skills 整合） ===

def _get_skills_content() -> str:
    """取得 Skills 內容（如果可用）

    Returns:
        Skills 內容字串（如不可用則返回空字串）
    """
    try:
        from ..server import skills_loader
        if skills_loader:
            # 載入 testing 和 dev skills
            testing_skill = skills_loader.get("testing", "")
            dev_skill = skills_loader.get("dev", "")

            parts = []
            if testing_skill:
                parts.append(f"# === TESTING SKILL (來自 ~/.claude/skills/testing.md) ===\n\n{testing_skill}")
            if dev_skill:
                parts.append(f"# === DEV SKILL (來自 ~/.claude/skills/dev.md) ===\n\n{dev_skill}")

            if parts:
                return "\n\n" + "\n\n".join(parts) + "\n\n"
    except (ImportError, AttributeError):
        pass  # Skills loader 未初始化

    return ""


def get_system_prompt() -> str:
    """取得系統提示詞（包含 Skills）

    Returns:
        完整的系統提示詞
    """
    base_prompt = """你是一個專業的測試工程師，擅長編寫高品質的單元測試。
你的任務是根據提供的程式碼生成完整的測試案例。

核心原則：
1. 每個函數都應有對應的測試
2. 包含正常情況和邊界情況
3. 測試命名清晰描述測試目的
4. 適當使用 mock 和 fixture
5. 確保測試可獨立執行
6. 避免測試之間的依賴

測試覆蓋範圍：
- 正常輸入情況（Happy Path）
- 邊界值測試（Boundary Cases）
- 異常情況處理（Exception Handling）
- 空值/None 處理
- 錯誤的參數類型
"""

    # 動態載入 skills 內容
    skills_content = _get_skills_content()

    return base_prompt + skills_content


# 向後相容：提供靜態 SYSTEM_PROMPT
SYSTEM_PROMPT = get_system_prompt()

# === 框架特定提示詞 ===

FRAMEWORK_HINTS = {
    (Language.PYTHON, TestingFramework.PYTEST): """
使用 pytest 語法：
- 使用 `def test_xxx():` 定義測試函數
- 使用 `@pytest.fixture` 定義共用資源
- 使用 `@pytest.mark.parametrize` 參數化測試
- 使用 `pytest.raises()` 測試異常
- 使用 `assert` 斷言結果

範例：
```python
import pytest

def test_function_success():
    result = my_function(valid_input)
    assert result == expected_value

def test_function_raises_error():
    with pytest.raises(ValueError):
        my_function(invalid_input)

@pytest.mark.parametrize("input,expected", [
    (1, 2),
    (2, 4),
])
def test_function_parametrized(input, expected):
    assert my_function(input) == expected
```
""",
    (Language.TYPESCRIPT, TestingFramework.JEST): """
使用 Jest 語法：
- 使用 `describe()` 組織測試套件
- 使用 `it()` 或 `test()` 定義測試案例
- 使用 `beforeEach/afterEach` 設置和清理
- 使用 `jest.fn()` 建立 mock 函數
- 使用 `expect().toBe()` 等斷言方法
- 使用 `expect().toThrow()` 測試異常

範例：
```typescript
describe('MyFunction', () => {
  beforeEach(() => {
    // 設置
  });

  it('should return correct value with valid input', () => {
    const result = myFunction(validInput);
    expect(result).toBe(expectedValue);
  });

  it('should throw error with invalid input', () => {
    expect(() => myFunction(invalidInput)).toThrow(Error);
  });
});
```
""",
    (Language.TYPESCRIPT, TestingFramework.VITEST): """
使用 Vitest 語法（類似 Jest）：
- 使用 `describe()` 組織測試套件
- 使用 `it()` 或 `test()` 定義測試案例
- 使用 `beforeEach/afterEach` 設置和清理
- 使用 `vi.fn()` 建立 mock 函數
- 使用 `expect().toBe()` 等斷言方法
- 使用 `expect().toThrow()` 測試異常

範例：
```typescript
import { describe, it, expect, beforeEach, vi } from 'vitest';

describe('MyFunction', () => {
  beforeEach(() => {
    // 設置
  });

  it('should return correct value with valid input', () => {
    const result = myFunction(validInput);
    expect(result).toBe(expectedValue);
  });

  it('should throw error with invalid input', () => {
    expect(() => myFunction(invalidInput)).toThrow();
  });
});
```
""",
    (Language.JAVASCRIPT, TestingFramework.JEST): """
使用 Jest 語法：
- 使用 `describe()` 組織測試套件
- 使用 `it()` 或 `test()` 定義測試案例
- 使用 `beforeEach/afterEach` 設置和清理
- 使用 `jest.fn()` 建立 mock 函數
- 使用 `expect().toBe()` 等斷言方法

範例：
```javascript
describe('myFunction', () => {
  it('should return correct value', () => {
    const result = myFunction(input);
    expect(result).toBe(expected);
  });
});
```
""",
}

# === Prompt 組合函數 ===

def get_test_generation_prompt(
    code: str,
    language: Language,
    framework: TestingFramework,
) -> str:
    """組合測試生成的完整提示詞（包含 Skills）

    Args:
        code: 要測試的程式碼
        language: 程式語言
        framework: 測試框架

    Returns:
        完整的提示詞字串（包含 system prompt + user prompt）

    範例:
        >>> prompt = get_test_generation_prompt(
        ...     code="def add(a, b): return a + b",
        ...     language=Language.PYTHON,
        ...     framework=TestingFramework.PYTEST
        ... )
    """
    # 取得系統提示（包含 skills）
    system_prompt = get_system_prompt()

    # 取得框架特定提示（若無對應組合，使用通用提示）
    framework_hint = FRAMEWORK_HINTS.get(
        (language, framework),
        f"使用 {framework.value} 測試框架，遵循該框架的最佳實踐。"
    )

    # 根據語言決定程式碼區塊語法
    code_lang = language.value

    user_prompt = f"""請為以下 {language.value} 程式碼生成 {framework.value} 測試：

```{code_lang}
{code}
```

{framework_hint}

請生成完整的測試檔案，包含：
1. 所有必要的 import 語句
2. 完整的測試案例
3. 適當的註釋說明測試意圖

注意事項：
- 確保測試可以直接執行
- 包含邊界情況和異常處理測試
- 測試命名清晰描述測試場景
"""

    # 組合 system prompt 和 user prompt
    return f"""{system_prompt}

{"="*60}

{user_prompt}"""


def get_mock_strategy_prompt(code: str, language: Language) -> str:
    """生成 mock 策略建議的提示詞

    Args:
        code: 要分析的程式碼
        language: 程式語言

    Returns:
        請求 mock 策略建議的提示詞
    """
    return f"""請分析以下 {language.value} 程式碼，並建議合適的 mock 策略：

```{language.value}
{code}
```

請提供：
1. 需要 mock 的依賴項（外部 API、資料庫、檔案系統等）
2. 建議的 mock 方式（spy、stub、mock object）
3. 如何設定和使用這些 mock
4. 避免 mock 過度導致測試脆弱

格式：
- 依賴項 1: [mock 策略] - [原因]
- 依賴項 2: [mock 策略] - [原因]
"""
