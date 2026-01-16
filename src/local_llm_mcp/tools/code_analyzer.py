"""程式碼分析工具

分析程式碼的複雜度、安全性、風格等。

支援功能：
- 複雜度分析（Cyclomatic Complexity, Cognitive Complexity）
- 安全性檢查（OWASP 常見漏洞）
- 風格檢查（命名規範、程式碼異味）
"""
import time
from typing import Any

from ..llm_client import LLMClient
from ..metrics import metrics
from ..types import CompletionRequest, Language, AnalysisType


async def analyze_code(client: LLMClient, arguments: dict[str, Any]) -> str:
    """分析程式碼

    Args:
        client: LLM 客戶端
        arguments: 工具參數
            - code: 要分析的程式碼
            - language: 程式語言 (python/typescript/javascript)
            - analysis_type: 分析類型 (complexity/security/style)

    Returns:
        分析結果

    Raises:
        ValueError: 當語言或分析類型不支援時
    """
    # 提取參數
    code = arguments.get("code", "")
    language_str = arguments.get("language", "python")
    analysis_type_str = arguments.get("analysis_type", "complexity")

    # 轉換為 Enum（處理無效值）
    try:
        language = Language(language_str)
    except ValueError as e:
        raise ValueError(
            f"不支援的語言: {language_str}. "
            f"支援的語言: {', '.join(l.value for l in Language)}"
        ) from e

    try:
        analysis_type = AnalysisType(analysis_type_str)
    except ValueError as e:
        raise ValueError(
            f"不支援的分析類型: {analysis_type_str}. "
            f"支援的類型: {', '.join(a.value for a in AnalysisType)}"
        ) from e

    # 嘗試使用 prompts 模組，失敗則用 fallback
    try:
        from ..prompts.analysis import get_analysis_prompt
        prompt = get_analysis_prompt(
            code=code,
            language=language,
            analysis_type=analysis_type,
        )
    except (ImportError, AttributeError):
        # Fallback prompt（根據分析類型客製化）
        analysis_focus = {
            AnalysisType.COMPLEXITY: "複雜度（Cyclomatic Complexity、嵌套深度、函數長度）",
            AnalysisType.SECURITY: "安全性（注入漏洞、XSS、CSRF、敏感資料處理）",
            AnalysisType.STYLE: "程式碼風格（命名規範、Code Smells、SOLID 原則）",
        }

        prompt = f"""請分析以下 {language.value} 程式碼的{analysis_focus[analysis_type]}：

```{language.value}
{code}
```

要求：
- 指出具體問題
- 提供改善建議
- 評估嚴重程度
- 給出程式碼範例（如適用）
"""

    # 呼叫 LLM 並記錄 metrics
    start_time = time.time()
    success = False

    try:
        response = await client.complete(
            CompletionRequest(
                prompt=prompt,
                system_prompt="你是一個專業的程式碼審查員，擅長分析程式碼品質。",
                max_tokens=4096,
                temperature=0.4,
            )
        )
        success = True
        return response.content
    finally:
        latency = time.time() - start_time
        metrics.record_call("analyze_code", success=success, latency=latency)
