"""測試生成工具

根據程式碼自動生成單元測試。

支援功能：
- 分析程式碼結構
- 生成測試案例
- 支援不同測試框架（pytest, jest, vitest）
"""
import time
from typing import Any

from ..llm_client import LLMClient
from ..metrics import metrics
from ..types import CompletionRequest, Language, TestingFramework


async def generate_tests(client: LLMClient, arguments: dict[str, Any]) -> str:
    """生成單元測試

    Args:
        client: LLM 客戶端
        arguments: 工具參數
            - code: 要生成測試的程式碼
            - language: 程式語言 (python/typescript/javascript)
            - framework: 測試框架 (pytest/jest/vitest)

    Returns:
        生成的測試程式碼

    Raises:
        ValueError: 當語言或框架不支援時
    """
    # 提取參數
    code = arguments.get("code", "")
    language_str = arguments.get("language", "python")
    framework_str = arguments.get("framework", "pytest")

    # 轉換為 Enum（處理無效值）
    try:
        language = Language(language_str)
    except ValueError as e:
        raise ValueError(
            f"不支援的語言: {language_str}. "
            f"支援的語言: {', '.join(l.value for l in Language)}"
        ) from e

    try:
        framework = TestingFramework(framework_str)
    except ValueError as e:
        raise ValueError(
            f"不支援的測試框架: {framework_str}. "
            f"支援的框架: {', '.join(f.value for f in TestingFramework)}"
        ) from e

    # 嘗試使用 prompts 模組，失敗則用 fallback
    try:
        from ..prompts.test_generation import get_test_generation_prompt
        prompt = get_test_generation_prompt(
            code=code,
            language=language,
            framework=framework,
        )
    except (ImportError, AttributeError):
        # Fallback prompt
        prompt = f"""請為以下 {language.value} 程式碼生成 {framework.value} 測試：

```{language.value}
{code}
```

要求：
- 完整的單元測試
- 包含邊界情況
- 使用適當的斷言
- 遵循 {framework.value} 最佳實踐
"""

    # 呼叫 LLM 並記錄 metrics
    start_time = time.time()
    success = False

    try:
        response = await client.complete(
            CompletionRequest(
                prompt=prompt,
                system_prompt="你是一個專業的測試工程師，擅長編寫高品質的單元測試。",
                max_tokens=4096,
                temperature=0.3,  # 測試生成使用較低溫度
            )
        )
        success = True
        return response.content
    finally:
        latency = time.time() - start_time
        metrics.record_call("generate_tests", success=success, latency=latency)
