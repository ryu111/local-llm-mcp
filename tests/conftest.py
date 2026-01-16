"""Pytest 配置與共用 fixtures

定義測試用的 fixtures：
- Mock ModelSingleton
- Mock 補全回應
- 測試配置
"""
import pytest
from unittest.mock import AsyncMock, MagicMock
from typing import AsyncGenerator
import httpx

from local_llm_mcp.types import (
    LLMConfig,
    RetryPolicy,
    CompletionResponse,
    TokenUsage,
    LLMError,
    LLMErrorType,
    FinishReason,
)
from local_llm_mcp.llm_client import LLMClient


@pytest.fixture
def llm_config():
    """標準 LLM 配置"""
    return LLMConfig(
        model="test-model",
        max_tokens=4096,
        temperature=0.7,
    )


@pytest.fixture
def retry_policy():
    """標準重試策略"""
    return RetryPolicy(
        max_retries=3,
        base_delay=0.1,  # 測試用的短延遲
        max_delay=1.0,
        exponential_base=2.0,
    )


@pytest.fixture
def mock_token_usage():
    """Mock Token 使用量

    注意：本地模型無 token 計數，所以都是 0
    """
    return TokenUsage(
        prompt_tokens=0,
        completion_tokens=0,
        total_tokens=0,
    )


@pytest.fixture
def mock_completion_response(mock_token_usage):
    """Mock 補全回應"""
    return CompletionResponse(
        content="Test response from LLM",
        usage=mock_token_usage,
        finish_reason=FinishReason.UNKNOWN,
    )


@pytest.fixture
def mock_llm_error():
    """Mock LLM 錯誤"""
    return LLMError(
        error_type=LLMErrorType.CONNECTION,
        message="Mock connection error",
        retryable=True,
        original_error=Exception("Mocked error"),
    )


@pytest.fixture
def mock_model_singleton():
    """Mock ModelSingleton

    提供能夠模擬 ModelSingleton.generate() 的物件。
    """
    singleton = AsyncMock()
    singleton.generate = AsyncMock(return_value="Test response from LLM")
    singleton.ensure_loaded = AsyncMock(return_value=None)
    return singleton


@pytest.fixture
def mock_llm_client(llm_config, retry_policy, mock_completion_response):
    """Mock LLMClient - 完全 Mock 版本

    適用於測試不依賴真實 LLMClient 的場景。
    """
    client = AsyncMock(spec=LLMClient)
    client.config = llm_config
    client.retry_policy = retry_policy
    client.complete = AsyncMock(return_value=mock_completion_response)
    client.health_check = AsyncMock(return_value=True)

    return client


# ===== 非同步測試相關 =====

@pytest.fixture
def anyio_backend():
    """設定 anyio 後端為 asyncio（用於 pytest-asyncio）"""
    return "asyncio"


# ===== 測試輔助函數 =====

@pytest.fixture
def mock_llm_error_factory():
    """工廠函數：創建各種類型的 LLMError"""
    def _factory(
        error_type: LLMErrorType = LLMErrorType.UNKNOWN,
        message: str = "Test error",
        retryable: bool = False,
    ) -> LLMError:
        return LLMError(
            error_type=error_type,
            message=message,
            retryable=retryable,
            original_error=Exception(message),
        )

    return _factory
