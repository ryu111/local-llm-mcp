"""generate_tests MCP 工具測試

測試 generate_tests 工具的功能：
- 成功案例（不同語言和框架組合）
- 失敗案例（不支援的語言/框架）
- Mock LLMClient 驗證
"""
import pytest
from unittest.mock import AsyncMock, MagicMock

from local_llm_mcp.tools.test_generator import generate_tests
from local_llm_mcp.types import CompletionResponse, TokenUsage, FinishReason


@pytest.fixture
def mock_client():
    """建立 Mock LLMClient"""
    client = MagicMock()
    client.complete = AsyncMock(
        return_value=CompletionResponse(
            content="def test_example():\n    assert True",
            usage=TokenUsage(prompt_tokens=50, completion_tokens=50, total_tokens=100),
            finish_reason=FinishReason.STOP,
        )
    )
    return client


class TestGenerateTestsSuccess:
    """成功案例測試"""

    @pytest.mark.asyncio
    async def test_python_pytest_組合(self, mock_client):
        """測試 Python + pytest 組合"""
        result = await generate_tests(
            mock_client,
            {
                "code": "def add(a, b): return a + b",
                "language": "python",
                "framework": "pytest",
            },
        )

        assert "test" in result.lower()
        mock_client.complete.assert_called_once()

    @pytest.mark.asyncio
    async def test_typescript_jest_組合(self, mock_client):
        """測試 TypeScript + jest 組合"""
        result = await generate_tests(
            mock_client,
            {
                "code": "function add(a: number, b: number): number { return a + b; }",
                "language": "typescript",
                "framework": "jest",
            },
        )

        assert result is not None
        mock_client.complete.assert_called_once()

    @pytest.mark.asyncio
    async def test_javascript_vitest_組合(self, mock_client):
        """測試 JavaScript + vitest 組合"""
        result = await generate_tests(
            mock_client,
            {
                "code": "const add = (a, b) => a + b;",
                "language": "javascript",
                "framework": "vitest",
            },
        )

        assert result is not None
        mock_client.complete.assert_called_once()


class TestGenerateTestsFailure:
    """失敗案例測試"""

    @pytest.mark.asyncio
    async def test_不支援的語言_拋出ValueError(self, mock_client):
        """測試不支援的語言應拋出 ValueError"""
        with pytest.raises(ValueError, match="不支援的語言"):
            await generate_tests(
                mock_client,
                {
                    "code": "some code",
                    "language": "ruby",  # 不支援
                    "framework": "pytest",
                },
            )

    @pytest.mark.asyncio
    async def test_不支援的框架_拋出ValueError(self, mock_client):
        """測試不支援的框架應拋出 ValueError"""
        with pytest.raises(ValueError, match="不支援的測試框架"):
            await generate_tests(
                mock_client,
                {
                    "code": "def foo(): pass",
                    "language": "python",
                    "framework": "unittest",  # 不支援
                },
            )

    @pytest.mark.asyncio
    async def test_空程式碼_仍可執行(self, mock_client):
        """測試空程式碼輸入（應仍可執行，由 LLM 決定輸出）"""
        result = await generate_tests(
            mock_client,
            {
                "code": "",
                "language": "python",
                "framework": "pytest",
            },
        )

        # 空程式碼仍會呼叫 LLM
        assert result is not None
        mock_client.complete.assert_called_once()


class TestGenerateTestsPrompt:
    """驗證 Prompt 建構"""

    @pytest.mark.asyncio
    async def test_prompt_包含程式碼(self, mock_client):
        """驗證 prompt 包含原始程式碼"""
        code = "def calculate_sum(numbers): return sum(numbers)"

        await generate_tests(
            mock_client,
            {
                "code": code,
                "language": "python",
                "framework": "pytest",
            },
        )

        # 取得傳入的 CompletionRequest
        call_args = mock_client.complete.call_args
        request = call_args[0][0]  # 第一個位置參數

        assert code in request.prompt

    @pytest.mark.asyncio
    async def test_prompt_包含語言資訊(self, mock_client):
        """驗證 prompt 包含語言資訊"""
        await generate_tests(
            mock_client,
            {
                "code": "def foo(): pass",
                "language": "python",
                "framework": "pytest",
            },
        )

        call_args = mock_client.complete.call_args
        request = call_args[0][0]

        assert "python" in request.prompt.lower()

    @pytest.mark.asyncio
    async def test_prompt_包含框架資訊(self, mock_client):
        """驗證 prompt 包含框架資訊"""
        await generate_tests(
            mock_client,
            {
                "code": "def foo(): pass",
                "language": "python",
                "framework": "pytest",
            },
        )

        call_args = mock_client.complete.call_args
        request = call_args[0][0]

        assert "pytest" in request.prompt.lower()

    @pytest.mark.asyncio
    async def test_使用較低溫度(self, mock_client):
        """驗證測試生成使用較低溫度（確保一致性）"""
        await generate_tests(
            mock_client,
            {
                "code": "def foo(): pass",
                "language": "python",
                "framework": "pytest",
            },
        )

        call_args = mock_client.complete.call_args
        request = call_args[0][0]

        # 溫度應該較低（< 0.5）
        assert request.temperature <= 0.5
