"""程式碼解釋工具的單元測試

測試 code_explainer 工具的功能：
- 參數驗證
- 語言驗證
- 詳細程度驗證
- LLM 呼叫
"""
import pytest
from unittest.mock import AsyncMock

from local_llm_mcp.tools.code_explainer import explain_code
from local_llm_mcp.types import Language, DetailLevel


class TestExplainCode:
    """測試 explain_code 工具"""

    @pytest.mark.asyncio
    async def test_explain_code_正常流程(self, mock_llm_client):
        """應該正確解釋代碼"""
        arguments = {
            "code": "def hello():\n    print('Hello, World!')",
            "language": "python",
            "detail_level": "brief",
        }

        result = await explain_code(mock_llm_client, arguments)

        assert result == "Test response from LLM"
        mock_llm_client.complete.assert_called_once()

    @pytest.mark.asyncio
    async def test_explain_code_參數提取(self, mock_llm_client):
        """應該正確提取和使用參數"""
        code_sample = "function test() { return 42; }"
        arguments = {
            "code": code_sample,
            "language": "javascript",
            "detail_level": "detailed",
        }

        await explain_code(mock_llm_client, arguments)

        # 驗證 LLM 被呼叫
        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]

        # 驗證 prompt 包含代碼和詳細程度信息
        assert code_sample in request.prompt
        assert "javascript" in request.prompt

    @pytest.mark.asyncio
    async def test_explain_code_無效語言(self, mock_llm_client):
        """應該拋出 ValueError 當語言不支援"""
        arguments = {
            "code": "some code",
            "language": "ruby",  # 不支援的語言
            "detail_level": "brief",
        }

        with pytest.raises(ValueError, match="不支援的語言"):
            await explain_code(mock_llm_client, arguments)

        # 不應該呼叫 LLM
        mock_llm_client.complete.assert_not_called()

    @pytest.mark.asyncio
    async def test_explain_code_無效詳細程度(self, mock_llm_client):
        """應該拋出 ValueError 當詳細程度不支援"""
        arguments = {
            "code": "some code",
            "language": "python",
            "detail_level": "ultra_detailed",  # 不支援的詳細程度
        }

        with pytest.raises(ValueError, match="不支援的詳細程度"):
            await explain_code(mock_llm_client, arguments)

        # 不應該呼叫 LLM
        mock_llm_client.complete.assert_not_called()

    @pytest.mark.asyncio
    async def test_explain_code_支援所有語言(self, mock_llm_client):
        """應該支援所有定義的語言"""
        for language in Language:
            arguments = {
                "code": "code",
                "language": language.value,
                "detail_level": "brief",
            }

            result = await explain_code(mock_llm_client, arguments)

            assert result is not None

    @pytest.mark.asyncio
    async def test_explain_code_支援所有詳細程度(self, mock_llm_client):
        """應該支援所有定義的詳細程度"""
        for detail_level in DetailLevel:
            arguments = {
                "code": "code",
                "language": "python",
                "detail_level": detail_level.value,
            }

            result = await explain_code(mock_llm_client, arguments)

            assert result is not None

    @pytest.mark.asyncio
    async def test_explain_code_簡要模式(self, mock_llm_client):
        """應該在簡要模式使用簡潔的 prompt"""
        arguments = {
            "code": "code",
            "language": "python",
            "detail_level": "brief",
        }

        await explain_code(mock_llm_client, arguments)

        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]

        # 驗證 prompt 包含簡要要求
        prompt_text = request.prompt
        assert "簡要" in prompt_text or "2-3" in prompt_text

    @pytest.mark.asyncio
    async def test_explain_code_詳細模式(self, mock_llm_client):
        """應該在詳細模式使用詳細的 prompt"""
        arguments = {
            "code": "code",
            "language": "python",
            "detail_level": "detailed",
        }

        await explain_code(mock_llm_client, arguments)

        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]

        # 驗證 prompt 包含詳細要求
        prompt_text = request.prompt
        assert "詳細" in prompt_text or "每個部分" in prompt_text or "邏輯流程" in prompt_text

    @pytest.mark.asyncio
    async def test_explain_code_系統提示(self, mock_llm_client):
        """應該設定適當的系統提示"""
        arguments = {
            "code": "code",
            "language": "python",
            "detail_level": "brief",
        }

        await explain_code(mock_llm_client, arguments)

        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]

        assert request.system_prompt is not None
        assert "導師" in request.system_prompt or "教" in request.system_prompt

    @pytest.mark.asyncio
    async def test_explain_code_預設詳細程度(self, mock_llm_client):
        """應該使用 brief 作為預設詳細程度"""
        arguments = {
            "code": "code",
            "language": "python",
            # detail_level 不指定，應使用預設值
        }

        result = await explain_code(mock_llm_client, arguments)

        assert result is not None
        # 驗證使用了預設值 brief
        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]
        # 簡要模式應該只要求 2-3 段
        assert "2-3" in request.prompt or "簡要" in request.prompt

    @pytest.mark.asyncio
    async def test_explain_code_溫度設定(self, mock_llm_client):
        """應該使用稍微寬鬆的溫度設定"""
        arguments = {
            "code": "code",
            "language": "python",
            "detail_level": "brief",
        }

        await explain_code(mock_llm_client, arguments)

        call_args = mock_llm_client.complete.call_args
        request = call_args[0][0]

        # 解釋可以稍微自由一點（溫度 0.5）
        assert request.temperature == 0.5

    @pytest.mark.asyncio
    async def test_explain_code_空代碼(self, mock_llm_client):
        """應該處理空代碼"""
        arguments = {
            "code": "",
            "language": "python",
            "detail_level": "brief",
        }

        result = await explain_code(mock_llm_client, arguments)

        assert result is not None

    @pytest.mark.asyncio
    async def test_explain_code_複雜代碼(self, mock_llm_client):
        """應該處理複雜代碼"""
        complex_code = """
class DataProcessor:
    def __init__(self, data):
        self.data = data

    def process(self):
        if isinstance(self.data, list):
            return [self._transform(x) for x in self.data]
        else:
            return self._transform(self.data)

    def _transform(self, value):
        return value * 2 if isinstance(value, (int, float)) else str(value)
"""
        arguments = {
            "code": complex_code,
            "language": "python",
            "detail_level": "detailed",
        }

        result = await explain_code(mock_llm_client, arguments)

        assert result is not None
        assert mock_llm_client.complete.called

    @pytest.mark.asyncio
    async def test_explain_code_詳細程度影響說明(self, mock_llm_client):
        """應該根據詳細程度調整說明"""
        brief_args = {
            "code": "def add(a, b): return a + b",
            "language": "python",
            "detail_level": "brief",
        }

        detailed_args = {
            "code": "def add(a, b): return a + b",
            "language": "python",
            "detail_level": "detailed",
        }

        # 執行簡要解釋
        await explain_code(mock_llm_client, brief_args)
        brief_call = mock_llm_client.complete.call_args
        brief_prompt = brief_call[0][0].prompt

        mock_llm_client.reset_mock()

        # 執行詳細解釋
        await explain_code(mock_llm_client, detailed_args)
        detailed_call = mock_llm_client.complete.call_args
        detailed_prompt = detailed_call[0][0].prompt

        # 詳細版本應該要求更多細節
        assert len(detailed_prompt) > len(brief_prompt)
