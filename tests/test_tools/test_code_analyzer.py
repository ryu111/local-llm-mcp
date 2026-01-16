"""程式碼分析工具的單元測試

測試 code_analyzer 工具的功能：
- 參數驗證
- 語言驗證
- 分析類型驗證
- LLM 呼叫
"""
import pytest
from unittest.mock import AsyncMock

from local_llm_mcp.tools.code_analyzer import analyze_code
from local_llm_mcp.types import Language, AnalysisType


class TestAnalyzeCode:
    """測試 analyze_code 工具"""

    @pytest.mark.asyncio
    async def test_analyze_code_正常流程(self, mock_llm_client):
        """應該正確分析代碼"""
        arguments = {
            "code": "def vulnerable_func(user_input):\n    exec(user_input)",
            "language": "python",
            "analysis_type": "security",
        }

        result = await analyze_code(mock_llm_client, arguments)

        assert result == "Test response from LLM"
        mock_llm_client.complete.assert_called_once()

    @pytest.mark.asyncio
    async def test_analyze_code_參數提取(self, mock_llm_client):
        """應該正確提取和使用參數"""
        code_sample = "function test() { return 42; }"
        arguments = {
            "code": code_sample,
            "language": "javascript",
            "analysis_type": "complexity",
        }

        await analyze_code(mock_llm_client, arguments)

        # 驗證 LLM 被呼叫
        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]

        # 驗證 prompt 包含代碼和分析類型信息
        assert code_sample in request.prompt
        assert "javascript" in request.prompt
        assert "complexity" in request.prompt or "複雜度" in request.prompt

    @pytest.mark.asyncio
    async def test_analyze_code_無效語言(self, mock_llm_client):
        """應該拋出 ValueError 當語言不支援"""
        arguments = {
            "code": "some code",
            "language": "golang",  # 不支援的語言
            "analysis_type": "complexity",
        }

        with pytest.raises(ValueError, match="不支援的語言"):
            await analyze_code(mock_llm_client, arguments)

        # 不應該呼叫 LLM
        mock_llm_client.complete.assert_not_called()

    @pytest.mark.asyncio
    async def test_analyze_code_無效分析類型(self, mock_llm_client):
        """應該拋出 ValueError 當分析類型不支援"""
        arguments = {
            "code": "some code",
            "language": "python",
            "analysis_type": "performance",  # 不支援的分析類型
        }

        with pytest.raises(ValueError, match="不支援的分析類型"):
            await analyze_code(mock_llm_client, arguments)

        # 不應該呼叫 LLM
        mock_llm_client.complete.assert_not_called()

    @pytest.mark.asyncio
    async def test_analyze_code_支援所有語言(self, mock_llm_client):
        """應該支援所有定義的語言"""
        for language in Language:
            arguments = {
                "code": "code",
                "language": language.value,
                "analysis_type": "complexity",
            }

            result = await analyze_code(mock_llm_client, arguments)

            assert result is not None

    @pytest.mark.asyncio
    async def test_analyze_code_支援所有分析類型(self, mock_llm_client):
        """應該支援所有定義的分析類型"""
        for analysis_type in AnalysisType:
            arguments = {
                "code": "code",
                "language": "python",
                "analysis_type": analysis_type.value,
            }

            result = await analyze_code(mock_llm_client, arguments)

            assert result is not None

    @pytest.mark.asyncio
    async def test_analyze_code_複雜度分析(self, mock_llm_client):
        """應該在複雜度分析時使用適當的 prompt"""
        arguments = {
            "code": "code",
            "language": "python",
            "analysis_type": "complexity",
        }

        await analyze_code(mock_llm_client, arguments)

        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]

        # 驗證 prompt 包含複雜度相關的關鍵字
        prompt_text = request.prompt
        assert any(
            keyword in prompt_text
            for keyword in ["複雜度", "complexity", "Cyclomatic", "嵌套"]
        )

    @pytest.mark.asyncio
    async def test_analyze_code_安全性分析(self, mock_llm_client):
        """應該在安全性分析時使用適當的 prompt"""
        arguments = {
            "code": "code",
            "language": "python",
            "analysis_type": "security",
        }

        await analyze_code(mock_llm_client, arguments)

        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]

        # 驗證 prompt 包含安全性相關的關鍵字
        prompt_text = request.prompt
        assert any(
            keyword in prompt_text
            for keyword in ["安全", "security", "漏洞", "OWASP"]
        )

    @pytest.mark.asyncio
    async def test_analyze_code_風格分析(self, mock_llm_client):
        """應該在風格分析時使用適當的 prompt"""
        arguments = {
            "code": "code",
            "language": "python",
            "analysis_type": "style",
        }

        await analyze_code(mock_llm_client, arguments)

        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]

        # 驗證 prompt 包含風格相關的關鍵字
        prompt_text = request.prompt
        assert any(
            keyword in prompt_text
            for keyword in ["風格", "style", "命名", "SOLID", "Code Smells"]
        )

    @pytest.mark.asyncio
    async def test_analyze_code_系統提示(self, mock_llm_client):
        """應該設定適當的系統提示"""
        arguments = {
            "code": "code",
            "language": "python",
            "analysis_type": "complexity",
        }

        await analyze_code(mock_llm_client, arguments)

        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]

        assert request.system_prompt is not None
        assert "程式碼審查" in request.system_prompt

    @pytest.mark.asyncio
    async def test_analyze_code_預設值(self, mock_llm_client):
        """應該使用合理的預設值"""
        arguments = {
            "code": "code",
            # language 和 analysis_type 使用預設值
        }

        result = await analyze_code(mock_llm_client, arguments)

        assert result is not None
        # 驗證使用了預設值 python 和 complexity
        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]
        assert "python" in request.prompt
        assert "complexity" in request.prompt or "複雜度" in request.prompt

    @pytest.mark.asyncio
    async def test_analyze_code_溫度設定(self, mock_llm_client):
        """應該使用合理的溫度設定"""
        arguments = {
            "code": "code",
            "language": "python",
            "analysis_type": "complexity",
        }

        await analyze_code(mock_llm_client, arguments)

        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]

        # 分析應該使用稍微保守的溫度（0.4）
        assert request.temperature == 0.4
