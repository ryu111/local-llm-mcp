"""LLM Client - 連接本地 LLM 的客戶端

使用 ModelSingleton 直接 API 與本地模型通訊。
提供補全請求、健康檢查和自動重試機制。
"""
import asyncio
from typing import Optional, Callable, Awaitable, TypeVar

from .model_singleton import ModelSingleton
from .types import (
    LLMConfig,
    RetryPolicy,
    CompletionRequest,
    CompletionResponse,
    TokenUsage,
    FinishReason,
    LLMError,
    LLMErrorType,
)

T = TypeVar('T')


class LLMClient:
    """本地 LLM 客戶端

    使用 ModelSingleton 直接 API，提供：
    - 補全請求 (complete)
    - 健康檢查 (health_check)
    - 自動重試機制

    使用範例：
        client = LLMClient()
        if await client.health_check():
            response = await client.complete(
                CompletionRequest(prompt="Hello!")
            )
            print(response.content)
    """

    def __init__(
        self,
        config: Optional[LLMConfig] = None,
        retry_policy: Optional[RetryPolicy] = None,
    ) -> None:
        """初始化客戶端

        Args:
            config: LLM 配置，None 則使用預設值
            retry_policy: 重試策略，None 則使用預設值
        """
        self.config = config or LLMConfig()
        self.retry_policy = retry_policy or RetryPolicy()
        self._singleton: Optional[ModelSingleton] = None

    async def _ensure_singleton(self) -> ModelSingleton:
        """確保 Singleton 已取得

        Returns:
            ModelSingleton 實例
        """
        if self._singleton is None:
            self._singleton = await ModelSingleton.get_instance()
        return self._singleton

    async def health_check(self) -> bool:
        """檢查模型是否可用

        檢查 ModelSingleton 是否可正常載入模型。

        Returns:
            True 如果模型可用，False 否則
        """
        try:
            singleton = await self._ensure_singleton()
            # 檢查模型是否可載入
            await singleton.ensure_loaded()
            return True
        except Exception:
            # 任何錯誤都表示模型不可用
            return False

    async def complete(
        self,
        request: CompletionRequest,
    ) -> CompletionResponse:
        """發送補全請求

        Args:
            request: 補全請求參數

        Returns:
            補全回應

        Raises:
            LLMError: 當請求失敗時
        """
        async def _do_complete() -> CompletionResponse:
            singleton = await self._ensure_singleton()

            try:
                # 使用 ModelSingleton 生成
                content = await singleton.generate(
                    prompt=request.prompt,
                    max_tokens=request.max_tokens,
                    temperature=request.temperature,
                    system_prompt=request.system_prompt,
                )

                # 建構回應（本地模型無 usage 和 finish_reason 資料）
                usage = TokenUsage(
                    prompt_tokens=0,  # 本地模型無此資料
                    completion_tokens=0,
                    total_tokens=0,
                )

                return CompletionResponse(
                    content=content,
                    usage=usage,
                    finish_reason=FinishReason.UNKNOWN,  # 本地模型無法取得真實值
                )

            except Exception as e:
                raise self._classify_error(e)

        # 使用重試機制執行
        return await self._execute_with_retry(_do_complete)


    def _classify_error(self, error: Exception) -> LLMError:
        """分類錯誤類型

        將各種異常轉換為統一的 LLMError。

        Args:
            error: 原始異常

        Returns:
            分類後的 LLMError
        """
        if isinstance(error, TimeoutError):
            return LLMError(
                error_type=LLMErrorType.TIMEOUT,
                message=f"模型推理超時: {error}",
                retryable=True,  # 超時可能是暫時性的，允許重試
                original_error=error,
            )
        elif isinstance(error, FileNotFoundError):
            return LLMError(
                error_type=LLMErrorType.CONNECTION,  # 複用 CONNECTION 表示「無法取得模型」
                message=f"模型檔案不存在: {error}",
                retryable=False,
                original_error=error,
            )
        elif isinstance(error, RuntimeError):
            # 根據錯誤訊息細分 RuntimeError 類型
            error_msg = str(error).lower()

            # 記憶體相關錯誤（OOM, memory）
            if any(keyword in error_msg for keyword in ["memory", "oom", "out of memory"]):
                return LLMError(
                    error_type=LLMErrorType.RESOURCE_EXHAUSTED,
                    message=f"記憶體不足: {error}",
                    retryable=False,  # 記憶體不足無法透過重試解決
                    original_error=error,
                )

            # 模型載入相關錯誤（load, model, file）
            if any(keyword in error_msg for keyword in ["load", "model", "file"]):
                return LLMError(
                    error_type=LLMErrorType.CONNECTION,
                    message=f"模型載入失敗: {error}",
                    retryable=False,  # 載入失敗通常是配置問題，不可重試
                    original_error=error,
                )

            # 其他 RuntimeError
            return LLMError(
                error_type=LLMErrorType.UNKNOWN,
                message=f"模型執行錯誤: {error}",
                retryable=False,
                original_error=error,
            )
        else:
            return LLMError(
                error_type=LLMErrorType.UNKNOWN,
                message=f"未知錯誤: {error}",
                retryable=False,
                original_error=error,
            )

    async def _execute_with_retry(
        self,
        operation: Callable[[], Awaitable[T]],
    ) -> T:
        """帶重試的操作執行

        使用指數退避策略處理暫時性錯誤。

        Args:
            operation: 要執行的非同步操作

        Returns:
            操作結果

        Raises:
            LLMError: 當重試次數耗盡或遇到不可重試錯誤時
        """
        last_error: Optional[LLMError] = None

        for attempt in range(self.retry_policy.max_retries + 1):
            try:
                return await operation()
            except LLMError as e:
                # 如果不可重試或已達重試上限，直接拋出
                if not e.retryable or attempt >= self.retry_policy.max_retries:
                    raise

                # 記錄錯誤並計算延遲時間
                last_error = e
                delay = min(
                    self.retry_policy.base_delay * (
                        self.retry_policy.exponential_base ** attempt
                    ),
                    self.retry_policy.max_delay,
                )

                # 等待後重試
                await asyncio.sleep(delay)

        # 理論上不會到這裡，但以防萬一
        raise last_error or LLMError(
            error_type=LLMErrorType.UNKNOWN,
            message="重試次數耗盡",
            retryable=False,
        )
