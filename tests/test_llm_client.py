"""LLM Client 單元測試

測試 LLM Client 的核心功能：
- 補全請求和回應
- 錯誤分類和重試
- Health Check
- Token 計算（固定為 0）
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from local_llm_mcp.llm_client import LLMClient
from local_llm_mcp.types import (
    LLMConfig,
    RetryPolicy,
    CompletionRequest,
    CompletionResponse,
    TokenUsage,
    LLMError,
    LLMErrorType,
    FinishReason,
)


# ===== 初始化測試 =====

class TestLLMClientInitialization:
    """測試 LLMClient 初始化"""

    def test_初始化時使用預設配置(self):
        """應該使用預設配置初始化"""
        client = LLMClient()

        assert client.config is not None
        assert client.retry_policy is not None
        assert client.config.model == "default_model"

    def test_初始化時使用自訂配置(self, llm_config):
        """應該接受自訂配置"""
        client = LLMClient(config=llm_config)

        assert client.config == llm_config
        assert client.config.model == "test-model"

    def test_初始化時使用自訂重試策略(self, llm_config, retry_policy):
        """應該接受自訂重試策略"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)

        assert client.retry_policy == retry_policy
        assert client.retry_policy.max_retries == 3


# ===== Health Check 測試 =====

class TestHealthCheck:
    """測試健康檢查功能"""

    @pytest.mark.asyncio
    async def test_health_check_模型可用(self, llm_config, mock_model_singleton):
        """模型可用時應該返回 True"""
        client = LLMClient(config=llm_config)

        with patch.object(
            client,
            '_ensure_singleton',
            return_value=mock_model_singleton,
        ):
            result = await client.health_check()

        assert result is True
        mock_model_singleton.ensure_loaded.assert_called_once()

    @pytest.mark.asyncio
    async def test_health_check_模型不可用(self, llm_config):
        """模型不可用時應該返回 False"""
        client = LLMClient(config=llm_config)
        mock_singleton = AsyncMock()
        mock_singleton.ensure_loaded.side_effect = RuntimeError("模型檔案不存在")

        with patch.object(
            client,
            '_ensure_singleton',
            return_value=mock_singleton,
        ):
            result = await client.health_check()

        assert result is False


# ===== 補全請求測試 =====

class TestCompletion:
    """測試補全請求功能"""

    @pytest.mark.asyncio
    async def test_complete_正常流程(
        self,
        llm_config,
        retry_policy,
        mock_model_singleton,
    ):
        """應該正確發送請求並返回回應"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)

        with patch.object(
            client,
            '_ensure_singleton',
            return_value=mock_model_singleton,
        ):
            request = CompletionRequest(
                prompt="Hello LLM",
                system_prompt="You are helpful",
            )

            response = await client.complete(request)

        assert isinstance(response, CompletionResponse)
        assert response.content == "Test response from LLM"
        assert response.usage.total_tokens == 0  # 本地模型無 token 計數
        assert response.finish_reason == FinishReason.UNKNOWN  # 本地模型無 finish_reason

    @pytest.mark.asyncio
    async def test_complete_沒有系統提示(
        self,
        llm_config,
        retry_policy,
        mock_model_singleton,
    ):
        """應該支援不指定系統提示的請求"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)

        with patch.object(
            client,
            '_ensure_singleton',
            return_value=mock_model_singleton,
        ):
            request = CompletionRequest(prompt="Just a user prompt")

            response = await client.complete(request)

        assert response.content is not None
        mock_model_singleton.generate.assert_called_once()

        # 驗證發送的參數
        call_args = mock_model_singleton.generate.call_args
        assert call_args.kwargs['prompt'] == "Just a user prompt"
        assert call_args.kwargs['system_prompt'] is None

    @pytest.mark.asyncio
    async def test_complete_自訂參數(
        self,
        llm_config,
        retry_policy,
        mock_model_singleton,
    ):
        """應該正確傳遞自訂參數"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)

        with patch.object(
            client,
            '_ensure_singleton',
            return_value=mock_model_singleton,
        ):
            request = CompletionRequest(
                prompt="Test",
                max_tokens=2048,
                temperature=0.3,
            )

            await client.complete(request)

        # 驗證發送的參數
        call_args = mock_model_singleton.generate.call_args
        assert call_args.kwargs['max_tokens'] == 2048
        assert call_args.kwargs['temperature'] == 0.3

    @pytest.mark.asyncio
    async def test_complete_返回正確的token使用量(
        self,
        llm_config,
        retry_policy,
        mock_model_singleton,
    ):
        """應該返回 token 使用量為 0（本地模型）"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)

        with patch.object(
            client,
            '_ensure_singleton',
            return_value=mock_model_singleton,
        ):
            request = CompletionRequest(prompt="Test")
            response = await client.complete(request)

        # 驗證 token 使用量都是 0
        assert response.usage.prompt_tokens == 0
        assert response.usage.completion_tokens == 0
        assert response.usage.total_tokens == 0

    @pytest.mark.asyncio
    async def test_complete_返回finish_reason為unknown(
        self,
        llm_config,
        retry_policy,
        mock_model_singleton,
    ):
        """應該返回 finish_reason 為 UNKNOWN（本地模型無此資訊）"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)

        with patch.object(
            client,
            '_ensure_singleton',
            return_value=mock_model_singleton,
        ):
            request = CompletionRequest(prompt="Test")
            response = await client.complete(request)

        assert response.finish_reason == FinishReason.UNKNOWN


# ===== 錯誤分類測試 =====

class TestErrorClassification:
    """測試錯誤分類"""

    def test_classify_error_timeout(self, llm_config):
        """應該分類 TimeoutError 為可重試的 TIMEOUT 錯誤"""
        client = LLMClient(config=llm_config)
        error = TimeoutError("Request timed out")

        classified = client._classify_error(error)

        assert classified.error_type == LLMErrorType.TIMEOUT
        assert classified.retryable is True

    def test_classify_error_file_not_found(self, llm_config):
        """應該分類 FileNotFoundError 為不可重試的 CONNECTION 錯誤"""
        client = LLMClient(config=llm_config)
        error = FileNotFoundError("Model file not found")

        classified = client._classify_error(error)

        assert classified.error_type == LLMErrorType.CONNECTION
        assert classified.retryable is False

    def test_classify_error_runtime_error_memory(self, llm_config):
        """應該分類包含 'memory' 的 RuntimeError 為 RESOURCE_EXHAUSTED"""
        client = LLMClient(config=llm_config)
        error = RuntimeError("CUDA out of memory")

        classified = client._classify_error(error)

        assert classified.error_type == LLMErrorType.RESOURCE_EXHAUSTED
        assert classified.retryable is False

    def test_classify_error_runtime_error_oom(self, llm_config):
        """應該分類包含 'OOM' 的 RuntimeError 為 RESOURCE_EXHAUSTED"""
        client = LLMClient(config=llm_config)
        error = RuntimeError("OOM: out of memory")

        classified = client._classify_error(error)

        assert classified.error_type == LLMErrorType.RESOURCE_EXHAUSTED
        assert classified.retryable is False

    def test_classify_error_runtime_error_load(self, llm_config):
        """應該分類包含 'load' 的 RuntimeError 為 CONNECTION"""
        client = LLMClient(config=llm_config)
        error = RuntimeError("Failed to load model")

        classified = client._classify_error(error)

        assert classified.error_type == LLMErrorType.CONNECTION
        assert classified.retryable is False

    def test_classify_error_runtime_error_model(self, llm_config):
        """應該分類包含 'model' 的 RuntimeError 為 CONNECTION"""
        client = LLMClient(config=llm_config)
        error = RuntimeError("Model initialization failed")

        classified = client._classify_error(error)

        assert classified.error_type == LLMErrorType.CONNECTION
        assert classified.retryable is False

    def test_classify_error_runtime_error_other(self, llm_config):
        """其他 RuntimeError 應該分類為 UNKNOWN"""
        client = LLMClient(config=llm_config)
        error = RuntimeError("Some other runtime error")

        classified = client._classify_error(error)

        assert classified.error_type == LLMErrorType.UNKNOWN
        assert classified.retryable is False

    def test_classify_error_unknown(self, llm_config):
        """未知異常應該分類為 UNKNOWN"""
        client = LLMClient(config=llm_config)
        error = ValueError("Some random error")

        classified = client._classify_error(error)

        assert classified.error_type == LLMErrorType.UNKNOWN
        assert classified.retryable is False


# ===== 重試機制測試 =====

class TestRetryMechanism:
    """測試重試機制"""

    @pytest.mark.asyncio
    async def test_execute_with_retry_首次成功不重試(self, llm_config, retry_policy):
        """第一次成功時不應該重試"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)

        call_count = 0

        async def operation():
            nonlocal call_count
            call_count += 1
            return "success"

        result = await client._execute_with_retry(operation)

        assert result == "success"
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_execute_with_retry_可重試的錯誤(
        self,
        llm_config,
        retry_policy,
    ):
        """遇到可重試錯誤應該重試"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)

        call_count = 0

        async def operation():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise LLMError(
                    error_type=LLMErrorType.TIMEOUT,
                    message="Timeout",
                    retryable=True,
                )
            return "success after retry"

        result = await client._execute_with_retry(operation)

        assert result == "success after retry"
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_execute_with_retry_不可重試的錯誤(
        self,
        llm_config,
        retry_policy,
    ):
        """不可重試的錯誤應該立即拋出"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)

        call_count = 0

        async def operation():
            nonlocal call_count
            call_count += 1
            raise LLMError(
                error_type=LLMErrorType.CONNECTION,
                message="Connection failed",
                retryable=False,
            )

        with pytest.raises(LLMError, match="Connection failed"):
            await client._execute_with_retry(operation)

        assert call_count == 1  # 不應該重試

    @pytest.mark.asyncio
    async def test_execute_with_retry_超過重試上限(
        self,
        llm_config,
        retry_policy,
    ):
        """超過重試上限應該拋出最後的錯誤"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)

        async def operation():
            raise LLMError(
                error_type=LLMErrorType.TIMEOUT,
                message="Always timeout",
                retryable=True,
            )

        with pytest.raises(LLMError, match="Always timeout"):
            await client._execute_with_retry(operation)

    @pytest.mark.asyncio
    async def test_execute_with_retry_指數退避延遲(
        self,
        llm_config,
        retry_policy,
    ):
        """應該使用指數退避計算延遲"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)
        retry_policy.base_delay = 0.01
        retry_policy.max_delay = 0.05
        retry_policy.exponential_base = 2.0

        call_times = []
        import time

        async def operation():
            call_times.append(time.time())
            if len(call_times) < 2:
                raise LLMError(
                    error_type=LLMErrorType.TIMEOUT,
                    message="Timeout",
                    retryable=True,
                )
            return "success"

        result = await client._execute_with_retry(operation)

        assert result == "success"
        assert len(call_times) == 2
        # 驗證有延遲（第二次呼叫應該在第一次之後至少 0.01 秒）
        assert call_times[1] - call_times[0] >= 0.01


# ===== TimeoutError 重試機制測試（新增測試） =====

class TestTimeoutErrorRetry:
    """測試 TimeoutError 能否被正確重試"""

    @pytest.mark.asyncio
    async def test_timeout_error_被分類為可重試(self, llm_config):
        """TimeoutError 應該被分類為可重試"""
        client = LLMClient(config=llm_config)
        error = TimeoutError("Inference timeout")

        classified = client._classify_error(error)

        assert classified.error_type == LLMErrorType.TIMEOUT
        assert classified.retryable is True

    @pytest.mark.asyncio
    async def test_timeout_error_自動重試(
        self,
        llm_config,
        retry_policy,
        mock_model_singleton,
    ):
        """TimeoutError 應該觸發自動重試"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)

        call_count = 0

        async def generate_with_timeout(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise TimeoutError("Timeout on first attempt")
            return "Success after retry"

        mock_model_singleton.generate = AsyncMock(side_effect=generate_with_timeout)

        with patch.object(
            client,
            '_ensure_singleton',
            return_value=mock_model_singleton,
        ):
            request = CompletionRequest(prompt="Test")
            response = await client.complete(request)

        # 應該在重試後成功
        assert response.content == "Success after retry"
        assert call_count == 2  # 一次失敗，一次成功


# ===== FinishReason Enum 測試 =====

class TestFinishReasonEnum:
    """測試 FinishReason Enum"""

    def test_finish_reason_是_enum(self):
        """FinishReason 應該是 Enum"""
        assert hasattr(FinishReason, 'STOP')
        assert hasattr(FinishReason, 'LENGTH')
        assert hasattr(FinishReason, 'ERROR')
        assert hasattr(FinishReason, 'UNKNOWN')

    def test_completion_response_finish_reason_型別(self, llm_config):
        """CompletionResponse.finish_reason 應該是 FinishReason"""
        response = CompletionResponse(
            content="Test",
            usage=TokenUsage(0, 0, 0),
            finish_reason=FinishReason.UNKNOWN,
        )

        assert isinstance(response.finish_reason, FinishReason)
        assert response.finish_reason == FinishReason.UNKNOWN

    @pytest.mark.asyncio
    async def test_complete_返回_finish_reason_enum(
        self,
        llm_config,
        retry_policy,
        mock_model_singleton,
    ):
        """complete() 應該返回 FinishReason Enum（非字串）"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)

        with patch.object(
            client,
            '_ensure_singleton',
            return_value=mock_model_singleton,
        ):
            request = CompletionRequest(prompt="Test")
            response = await client.complete(request)

        assert isinstance(response.finish_reason, FinishReason)


# ===== RuntimeError 分類測試（針對新的 RESOURCE_EXHAUSTED 類型） =====

class TestRuntimeErrorClassification:
    """測試 RuntimeError 的詳細分類"""

    def test_memory_相關錯誤分類為_resource_exhausted(self, llm_config):
        """包含 'memory' 的錯誤應該分類為 RESOURCE_EXHAUSTED"""
        client = LLMClient(config=llm_config)

        test_cases = [
            RuntimeError("GPU memory exhausted"),
            RuntimeError("CUDA out of memory"),
            RuntimeError("Not enough memory"),
            RuntimeError("memory allocation failed"),
        ]

        for error in test_cases:
            classified = client._classify_error(error)
            assert classified.error_type == LLMErrorType.RESOURCE_EXHAUSTED
            assert classified.retryable is False

    def test_oom_相關錯誤分類為_resource_exhausted(self, llm_config):
        """包含 'OOM' 的錯誤應該分類為 RESOURCE_EXHAUSTED"""
        client = LLMClient(config=llm_config)
        error = RuntimeError("OOM: out of memory killer triggered")

        classified = client._classify_error(error)

        assert classified.error_type == LLMErrorType.RESOURCE_EXHAUSTED

    def test_load_相關錯誤分類為_connection(self, llm_config):
        """包含 'load' 的錯誤應該分類為 CONNECTION"""
        client = LLMClient(config=llm_config)

        test_cases = [
            RuntimeError("Failed to load model weights"),
            RuntimeError("Load model failed"),
            RuntimeError("Could not load checkpoint"),
        ]

        for error in test_cases:
            classified = client._classify_error(error)
            assert classified.error_type == LLMErrorType.CONNECTION

    def test_model_相關錯誤分類為_connection(self, llm_config):
        """包含 'model' 的錯誤應該分類為 CONNECTION"""
        client = LLMClient(config=llm_config)

        test_cases = [
            RuntimeError("Model initialization failed"),
            RuntimeError("Invalid model configuration"),
        ]

        for error in test_cases:
            classified = client._classify_error(error)
            assert classified.error_type == LLMErrorType.CONNECTION

    def test_file_相關錯誤分類為_connection(self, llm_config):
        """包含 'file' 的錯誤應該分類為 CONNECTION"""
        client = LLMClient(config=llm_config)
        error = RuntimeError("File I/O error during loading")

        classified = client._classify_error(error)

        assert classified.error_type == LLMErrorType.CONNECTION

    def test_其他_runtime_error_分類為_unknown(self, llm_config):
        """不符合上述條件的 RuntimeError 應該分類為 UNKNOWN"""
        client = LLMClient(config=llm_config)

        test_cases = [
            RuntimeError("Some other runtime error"),
            RuntimeError("Process exited with code 1"),
            RuntimeError("Unknown error occurred"),
        ]

        for error in test_cases:
            classified = client._classify_error(error)
            assert classified.error_type == LLMErrorType.UNKNOWN
            assert classified.retryable is False


# ===== 整合測試 =====

class TestCompletionIntegration:
    """補全請求的整合測試"""

    @pytest.mark.asyncio
    async def test_complete_使用重試恢復_timeout(
        self,
        llm_config,
        retry_policy,
        mock_model_singleton,
    ):
        """應該在 TimeoutError 重試後恢復"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)

        call_count = 0

        async def generate_side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise TimeoutError("First attempt timeout")
            if call_count == 2:
                raise TimeoutError("Second attempt timeout")
            return "Success on third attempt"

        mock_model_singleton.generate = AsyncMock(side_effect=generate_side_effect)

        with patch.object(
            client,
            '_ensure_singleton',
            return_value=mock_model_singleton,
        ):
            request = CompletionRequest(prompt="Test")
            response = await client.complete(request)

        assert response.content == "Success on third attempt"
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_complete_回應生成異常(
        self,
        llm_config,
        retry_policy,
        mock_model_singleton,
    ):
        """generate() 異常應該拋出 LLMError"""
        client = LLMClient(config=llm_config, retry_policy=retry_policy)

        # 使用包含 "model" 的 RuntimeError 以被分類為 CONNECTION
        mock_model_singleton.generate = AsyncMock(
            side_effect=RuntimeError("Model initialization error")
        )

        with patch.object(
            client,
            '_ensure_singleton',
            return_value=mock_model_singleton,
        ):
            request = CompletionRequest(prompt="Test")

            with pytest.raises(LLMError) as exc_info:
                await client.complete(request)

            assert exc_info.value.error_type == LLMErrorType.CONNECTION
