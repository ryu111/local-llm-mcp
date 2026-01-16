"""程式碼解釋工具

用自然語言解釋程式碼的功能和邏輯。

支援功能：
- 分析程式碼結構
- 生成自然語言解釋
- 支援不同詳細程度（brief, detailed）
"""
import time
from typing import Any

from ..llm_client import LLMClient
from ..metrics import metrics
from ..types import CompletionRequest, Language, DetailLevel


async def explain_code(client: LLMClient, arguments: dict[str, Any]) -> str:
    """解釋程式碼

    Args:
        client: LLM 客戶端
        arguments: 工具參數
            - code: 要解釋的程式碼
            - language: 程式語言 (python/typescript/javascript)
            - detail_level: 詳細程度 (brief/detailed，預設 brief)

    Returns:
        程式碼解釋

    Raises:
        ValueError: 當語言或詳細程度不支援時
    """
    # 提取參數
    code = arguments.get("code", "")
    language_str = arguments.get("language", "python")
    detail_level_str = arguments.get("detail_level", "brief")

    # 轉換為 Enum（處理無效值）
    try:
        language = Language(language_str)
    except ValueError as e:
        raise ValueError(
            f"不支援的語言: {language_str}. "
            f"支援的語言: {', '.join(l.value for l in Language)}"
        ) from e

    try:
        detail_level = DetailLevel(detail_level_str)
    except ValueError as e:
        raise ValueError(
            f"不支援的詳細程度: {detail_level_str}. "
            f"支援的程度: {', '.join(d.value for d in DetailLevel)}"
        ) from e

    # 嘗試使用 prompts 模組，失敗則用 fallback
    try:
        from ..prompts.analysis import get_explanation_prompt
        prompt = get_explanation_prompt(
            code=code,
            language=language,
            detail_level=detail_level,
        )
    except (ImportError, AttributeError):
        # Fallback prompt（根據詳細程度調整）
        detail_instructions = {
            DetailLevel.BRIEF: "用 2-3 段簡要說明程式碼的功能和主要邏輯",
            DetailLevel.DETAILED: "詳細解釋程式碼的每個部分，包括：\n- 整體功能\n- 主要邏輯流程\n- 關鍵演算法或設計模式\n- 潛在的邊界情況處理",
        }

        prompt = f"""請用自然語言解釋以下 {language.value} 程式碼：

```{language.value}
{code}
```

要求：
- {detail_instructions[detail_level]}
- 使用清晰易懂的語言
- 避免過多技術術語
"""

    # 呼叫 LLM 並記錄 metrics
    start_time = time.time()
    success = False

    try:
        response = await client.complete(
            CompletionRequest(
                prompt=prompt,
                system_prompt="你是一個程式碼導師，擅長用清晰的語言解釋程式碼。",
                max_tokens=4096,
                temperature=0.5,  # 解釋可以稍微自由
            )
        )
        success = True
        return response.content
    finally:
        latency = time.time() - start_time
        metrics.record_call("explain_code", success=success, latency=latency)
