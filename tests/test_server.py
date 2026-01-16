"""MCP Server 整合測試

測試 MCP Server 的功能：
- 工具列表
- 工具呼叫和參數驗證
- 錯誤處理
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from local_llm_mcp.server import llm_client
from local_llm_mcp.types import ToolName


class TestServerConfiguration:
    """測試 Server 配置（延遲初始化設計）"""

    def test_server_llm_client_初始為None(self):
        """llm_client 在模組載入時應為 None（延遲初始化）"""
        assert llm_client is None

    def test_call_tool_未初始化時拋出錯誤(self):
        """當 llm_client 未初始化時，call_tool 應拋出 RuntimeError"""
        import local_llm_mcp.server as server_module

        # 確保 llm_client 為 None
        original = server_module.llm_client
        server_module.llm_client = None

        try:
            import asyncio
            from local_llm_mcp.server import call_tool

            with pytest.raises(RuntimeError, match="LLM Client 未初始化"):
                asyncio.get_event_loop().run_until_complete(
                    call_tool("generate_tests", {"code": "x", "language": "python", "framework": "pytest"})
                )
        finally:
            server_module.llm_client = original

    def test_llm_config_環境變數讀取(self):
        """LLMConfig 應該正確讀取環境變數"""
        import os
        from local_llm_mcp.types import LLMConfig

        # 設定環境變數
        os.environ["LOCAL_LLM_MODEL"] = "test-model"
        os.environ["LOCAL_LLM_MAX_TOKENS"] = "2048"
        os.environ["LOCAL_LLM_TEMPERATURE"] = "0.5"

        try:
            config = LLMConfig()
            assert config.model == "test-model"
            assert config.max_tokens == 2048
            assert config.temperature == 0.5
        finally:
            # 恢復原始環境變數
            os.environ.pop("LOCAL_LLM_MODEL", None)
            os.environ.pop("LOCAL_LLM_MAX_TOKENS", None)
            os.environ.pop("LOCAL_LLM_TEMPERATURE", None)


class TestCallTool:
    """測試工具呼叫功能"""

    @pytest.mark.asyncio
    async def test_call_tool_generate_tests(self, mock_llm_client):
        """應該正確呼叫 generate_tests"""
        from local_llm_mcp.server import call_tool

        with patch("local_llm_mcp.server.llm_client", mock_llm_client):
            arguments = {
                "code": "def add(a, b):\n    return a + b",
                "language": "python",
                "framework": "pytest",
            }

            result = await call_tool(ToolName.GENERATE_TESTS.value, arguments)

            assert len(result) == 1
            assert result[0].type == "text"
            assert "Test response" in result[0].text

    @pytest.mark.asyncio
    async def test_call_tool_analyze_code(self, mock_llm_client):
        """應該正確呼叫 analyze_code"""
        from local_llm_mcp.server import call_tool

        with patch("local_llm_mcp.server.llm_client", mock_llm_client):
            arguments = {
                "code": "def vulnerable():\n    exec(input())",
                "language": "python",
                "analysis_type": "security",
            }

            result = await call_tool(ToolName.ANALYZE_CODE.value, arguments)

            assert len(result) == 1
            assert result[0].type == "text"
            assert "Test response" in result[0].text

    @pytest.mark.asyncio
    async def test_call_tool_explain_code(self, mock_llm_client):
        """應該正確呼叫 explain_code"""
        from local_llm_mcp.server import call_tool

        with patch("local_llm_mcp.server.llm_client", mock_llm_client):
            arguments = {
                "code": "def hello():\n    print('Hello')",
                "language": "python",
                "detail_level": "brief",
            }

            result = await call_tool(ToolName.EXPLAIN_CODE.value, arguments)

            assert len(result) == 1
            assert result[0].type == "text"
            assert "Test response" in result[0].text

    @pytest.mark.asyncio
    async def test_call_tool_無效工具名稱(self, mock_llm_client):
        """應該拋出 ValueError 當工具名稱無效"""
        from local_llm_mcp.server import call_tool

        with patch("local_llm_mcp.server.llm_client", mock_llm_client):
            with pytest.raises(ValueError, match="不支援的工具"):
                await call_tool("non_existent_tool", {})

    @pytest.mark.asyncio
    async def test_call_tool_參數驗證(self, mock_llm_client):
        """應該驗證工具參數"""
        from local_llm_mcp.server import call_tool

        with patch("local_llm_mcp.server.llm_client", mock_llm_client):
            # 缺少必要參數 - 使用完全無效的語言
            arguments = {
                "code": "some code",
                "language": "invalid_language",  # 無效的語言
                "framework": "pytest",
            }

            # 應該拋出 ValueError
            with pytest.raises(ValueError):
                await call_tool(ToolName.GENERATE_TESTS.value, arguments)

    @pytest.mark.asyncio
    async def test_call_tool_返回格式(self, mock_llm_client):
        """應該返回正確的文字內容格式"""
        from local_llm_mcp.server import call_tool

        with patch("local_llm_mcp.server.llm_client", mock_llm_client):
            arguments = {
                "code": "code",
                "language": "python",
                "framework": "pytest",
            }

            result = await call_tool(ToolName.GENERATE_TESTS.value, arguments)

            assert isinstance(result, list)
            assert len(result) == 1
            content = result[0]
            assert hasattr(content, "type")
            assert hasattr(content, "text")
            assert content.type == "text"


class TestToolNamesEnum:
    """測試工具名稱 Enum"""

    def test_tool_names支援所有工具(self):
        """應該定義所有必要的工具名稱"""
        assert hasattr(ToolName, "GENERATE_TESTS")
        assert hasattr(ToolName, "ANALYZE_CODE")
        assert hasattr(ToolName, "EXPLAIN_CODE")

    def test_tool_names值(self):
        """工具名稱應該有正確的字符串值"""
        assert ToolName.GENERATE_TESTS.value == "generate_tests"
        assert ToolName.ANALYZE_CODE.value == "analyze_code"
        assert ToolName.EXPLAIN_CODE.value == "explain_code"
