"""測試生成工具的單元測試

測試 test_generator 工具的功能：
- 參數驗證
- 語言驗證
- 框架驗證
- LLM 呼叫
"""
import pytest
from unittest.mock import AsyncMock

from local_llm_mcp.tools.test_generator import generate_tests
from local_llm_mcp.types import Language, TestingFramework


class TestGenerateTests:
    """測試 generate_tests 工具"""

    @pytest.mark.asyncio
    async def test_generate_tests_正常流程(self, mock_llm_client):
        """應該正確生成測試"""
        arguments = {
            "code": "def add(a, b):\n    return a + b",
            "language": "python",
            "framework": "pytest",
        }

        result = await generate_tests(mock_llm_client, arguments)

        assert result == "Test response from LLM"
        mock_llm_client.complete.assert_called_once()

    @pytest.mark.asyncio
    async def test_generate_tests_參數提取(self, mock_llm_client):
        """應該正確提取和使用參數"""
        code_sample = "function test() { return 42; }"
        arguments = {
            "code": code_sample,
            "language": "javascript",
            "framework": "jest",
        }

        await generate_tests(mock_llm_client, arguments)

        # 驗證 LLM 被呼叫
        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]  # 第一個位置參數

        # 驗證 prompt 包含代碼和語言信息
        assert code_sample in request.prompt
        assert "jest" in request.prompt
        assert "javascript" in request.prompt

    @pytest.mark.asyncio
    async def test_generate_tests_無效語言(self, mock_llm_client):
        """應該拋出 ValueError 當語言不支援"""
        arguments = {
            "code": "some code",
            "language": "rust",  # 不支援的語言
            "framework": "pytest",
        }

        with pytest.raises(ValueError, match="不支援的語言"):
            await generate_tests(mock_llm_client, arguments)

        # 不應該呼叫 LLM
        mock_llm_client.complete.assert_not_called()

    @pytest.mark.asyncio
    async def test_generate_tests_無效框架(self, mock_llm_client):
        """應該拋出 ValueError 當框架不支援"""
        arguments = {
            "code": "some code",
            "language": "python",
            "framework": "unittest",  # 不支援的框架
        }

        with pytest.raises(ValueError, match="不支援的測試框架"):
            await generate_tests(mock_llm_client, arguments)

        # 不應該呼叫 LLM
        mock_llm_client.complete.assert_not_called()

    @pytest.mark.asyncio
    async def test_generate_tests_支援所有語言(self, mock_llm_client):
        """應該支援所有定義的語言"""
        for language in Language:
            arguments = {
                "code": "code",
                "language": language.value,
                "framework": "pytest",
            }

            result = await generate_tests(mock_llm_client, arguments)

            assert result is not None

    @pytest.mark.asyncio
    async def test_generate_tests_支援所有框架(self, mock_llm_client):
        """應該支援所有定義的測試框架"""
        for framework in TestingFramework:
            arguments = {
                "code": "code",
                "language": "python",
                "framework": framework.value,
            }

            result = await generate_tests(mock_llm_client, arguments)

            assert result is not None

    @pytest.mark.asyncio
    async def test_generate_tests_使用正確的溫度(self, mock_llm_client):
        """應該使用較低的溫度（0.3）來確保一致性"""
        arguments = {
            "code": "code",
            "language": "python",
            "framework": "pytest",
        }

        await generate_tests(mock_llm_client, arguments)

        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]

        assert request.temperature == 0.3

    @pytest.mark.asyncio
    async def test_generate_tests_系統提示(self, mock_llm_client):
        """應該設定適當的系統提示"""
        arguments = {
            "code": "code",
            "language": "python",
            "framework": "pytest",
        }

        await generate_tests(mock_llm_client, arguments)

        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]

        assert request.system_prompt is not None
        assert "測試工程師" in request.system_prompt

    @pytest.mark.asyncio
    async def test_generate_tests_預設值(self, mock_llm_client):
        """應該使用合理的預設值"""
        arguments = {
            "code": "code",
            # language 和 framework 使用預設值
        }

        result = await generate_tests(mock_llm_client, arguments)

        assert result is not None
        # 驗證使用了預設值 python 和 pytest
        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]
        assert "python" in request.prompt
        assert "pytest" in request.prompt

    @pytest.mark.asyncio
    async def test_generate_tests_空代碼(self, mock_llm_client):
        """應該處理空代碼"""
        arguments = {
            "code": "",
            "language": "python",
            "framework": "pytest",
        }

        result = await generate_tests(mock_llm_client, arguments)

        assert result is not None

    @pytest.mark.asyncio
    async def test_generate_tests_複雜代碼(self, mock_llm_client):
        """應該處理複雜代碼"""
        complex_code = """
def complex_function(data):
    if isinstance(data, list):
        return [x * 2 for x in data if x > 0]
    elif isinstance(data, dict):
        return {k: v * 2 for k, v in data.items() if v > 0}
    else:
        raise ValueError("Invalid input")
"""
        arguments = {
            "code": complex_code,
            "language": "python",
            "framework": "pytest",
        }

        result = await generate_tests(mock_llm_client, arguments)

        assert result is not None
        assert mock_llm_client.complete.called

    @pytest.mark.asyncio
    async def test_generate_tests_大小寫敏感性(self, mock_llm_client):
        """應該正確處理大小寫"""
        # 小寫應該成功
        arguments = {
            "code": "code",
            "language": "python",
            "framework": "pytest",
        }

        result = await generate_tests(mock_llm_client, arguments)
        assert result is not None

        # 混合大小寫應該失敗
        mock_llm_client.reset_mock()
        arguments_mixed = {
            "code": "code",
            "language": "Python",  # 大寫
            "framework": "pytest",
        }

        with pytest.raises(ValueError):
            await generate_tests(mock_llm_client, arguments_mixed)
