"""MCP Server 主程式

負責註冊 MCP tools 和 prompts，並處理 MCP 協議通訊。
"""
import logging
from typing import Any

import setproctitle

# 設定 Process 名稱（在活動監視器中顯示）
setproctitle.setproctitle("Local LLM MCP Server")

from mcp.server import Server
from mcp.types import Tool, TextContent

from .llm_client import LLMClient
from .types import ToolName
from .skills_loader import SkillsLoader

# 設定 logger
logger = logging.getLogger(__name__)

# 建立 MCP Server 實例
app = Server("local-llm-mcp")

# LLM Client（在 main() 中初始化）
llm_client: LLMClient | None = None

# Skills Loader（在 main() 中初始化）
skills_loader: SkillsLoader | None = None


# === 工具註冊 ===


@app.list_tools()
async def list_tools() -> list[Tool]:
    """列出所有可用的工具"""
    return [
        Tool(
            name=ToolName.GENERATE_TESTS.value,
            description="根據程式碼自動生成單元測試",
            inputSchema={
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "要生成測試的程式碼",
                    },
                    "language": {
                        "type": "string",
                        "enum": ["python", "typescript", "javascript"],
                        "description": "程式語言",
                    },
                    "framework": {
                        "type": "string",
                        "enum": ["pytest", "jest", "vitest"],
                        "description": "測試框架",
                    },
                },
                "required": ["code", "language", "framework"],
            },
        ),
        Tool(
            name=ToolName.ANALYZE_CODE.value,
            description="分析程式碼的複雜度、安全性、風格等",
            inputSchema={
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "要分析的程式碼",
                    },
                    "language": {
                        "type": "string",
                        "enum": ["python", "typescript", "javascript"],
                        "description": "程式語言",
                    },
                    "analysis_type": {
                        "type": "string",
                        "enum": ["complexity", "security", "style"],
                        "description": "分析類型",
                    },
                },
                "required": ["code", "language", "analysis_type"],
            },
        ),
        Tool(
            name=ToolName.EXPLAIN_CODE.value,
            description="用自然語言解釋程式碼的功能和邏輯",
            inputSchema={
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "要解釋的程式碼",
                    },
                    "language": {
                        "type": "string",
                        "enum": ["python", "typescript", "javascript"],
                        "description": "程式語言",
                    },
                    "detail_level": {
                        "type": "string",
                        "enum": ["brief", "detailed"],
                        "description": "詳細程度",
                        "default": "brief",
                    },
                },
                "required": ["code", "language"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """處理工具呼叫

    根據工具名稱動態 import 對應的工具函數並執行。

    Args:
        name: 工具名稱
        arguments: 工具參數

    Returns:
        工具執行結果

    Raises:
        ValueError: 不支援的工具名稱
        RuntimeError: LLM Client 未初始化
    """
    global llm_client
    logger.info(f"呼叫工具: {name}, 參數: {arguments}")

    # 確保 client 已初始化
    if llm_client is None:
        raise RuntimeError("LLM Client 未初始化")

    try:
        # 驗證工具名稱
        tool_name = ToolName(name)
    except ValueError:
        raise ValueError(f"不支援的工具: {name}")

    # 動態 import 工具函數並執行
    if tool_name == ToolName.GENERATE_TESTS:
        from .tools.test_generator import generate_tests

        result = await generate_tests(llm_client, arguments)
    elif tool_name == ToolName.ANALYZE_CODE:
        from .tools.code_analyzer import analyze_code

        result = await analyze_code(llm_client, arguments)
    elif tool_name == ToolName.EXPLAIN_CODE:
        from .tools.code_explainer import explain_code

        result = await explain_code(llm_client, arguments)
    else:
        # 理論上不會到達這裡（已在上面驗證）
        raise ValueError(f"不支援的工具: {name}")

    logger.info(f"工具執行完成: {name}")
    return [TextContent(type="text", text=result)]


# === Prompts 註冊（未來擴展） ===

# @app.list_prompts()
# async def list_prompts() -> list[Prompt]:
#     """列出所有可用的 prompts"""
#     return []


# === 主程式進入點 ===


async def _warmup_model(client: LLMClient) -> None:
    """預熱模型，減少首次推理延遲

    透過執行一個簡短的推理請求來載入模型到記憶體並初始化 KV cache。
    """
    from .types import CompletionRequest

    logger.info("預熱模型中...")
    try:
        await client.complete(
            CompletionRequest(
                prompt="Hello",
                max_tokens=5,
                temperature=0.0,
            )
        )
        logger.info("模型預熱完成")
    except Exception as e:
        logger.warning(f"模型預熱失敗（不影響後續使用）: {e}")


async def main():
    """啟動 MCP Server"""
    global llm_client, skills_loader
    from mcp.server.stdio import stdio_server
    import os
    from pathlib import Path

    logger.info("啟動 Local LLM MCP Server")

    # === 初始化 Skills Loader ===
    # 支援自定義 skills 路徑（環境變數）
    skills_dir_str = os.environ.get("CLAUDE_SKILLS_DIR")
    skills_dir = Path(skills_dir_str) if skills_dir_str else None

    loader = SkillsLoader(skills_dir)
    skills_loader = loader  # 設定全域變數

    # 載入 skills
    skills = loader.load()
    if skills:
        logger.info(f"✅ 載入 {len(skills)} 個 Skills: {', '.join(skills.keys())}")
    else:
        logger.warning("⚠️  未找到任何 Skills（將使用內建 prompts）")

    # === 初始化 LLM Client ===
    # 使用 ModelSingleton 直接 API，不需要 context manager
    client = LLMClient()
    llm_client = client  # 設定全域變數供 call_tool() 使用

    try:
        logger.info("✅ LLM Client 初始化完成")

        # 預熱模型（可選，可透過環境變數控制）
        if os.environ.get("DISABLE_MODEL_WARMUP", "").lower() != "true":
            await _warmup_model(client)

        async with stdio_server() as (read_stream, write_stream):
            await app.run(
                read_stream,
                write_stream,
                app.create_initialization_options(),
            )
    finally:
        # 確保資源清理
        llm_client = None
        skills_loader = None
        logger.info("LLM Client 已關閉")


if __name__ == "__main__":
    import asyncio

    # 設定 logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    # 啟動 server
    asyncio.run(main())
