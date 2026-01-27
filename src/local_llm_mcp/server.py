"""MCP Server 主程式（Proxy 模式）

輕量級 MCP Server，透過 HTTP 連接到中央 LLM Service。
支援多個 Claude 實例共用同一個 LLM Service。

架構：
    Claude Code → MCP Server (Stdio/Proxy) → LLM Service (HTTP)

特性：
- 自動確保 LLM Service 運行（不載入模型，避免耗 RAM）
- 嚴格單例檢查，防止多開
- Lazy loading：首次呼叫工具時才載入模型
"""
import logging
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import setproctitle

# 設定 Process 名稱（在活動監視器中顯示）
setproctitle.setproctitle("Local LLM MCP Proxy")

from mcp.server import Server
from mcp.types import Tool, TextContent

from .service_client import ServiceClient, ServiceUnavailableError
from .types import ToolName, ServiceStatus, LLM_SERVICE_PORT, LLM_SERVICE_HOST
from .skills_loader import SkillsLoader

# 設定 logger
logger = logging.getLogger(__name__)

# === 單例控制常數 ===
PID_FILE = Path.home() / ".local-llm-mcp" / "service.pid"
LOCK_FILE = Path.home() / ".local-llm-mcp" / "service.lock"


# === 單例檢查與自動啟動 ===


def _is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    """檢查 Port 是否被佔用

    這是最可靠的檢查方式，直接檢查 Port 是否有程式監聽。
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        try:
            s.connect((host, port))
            return True
        except (socket.timeout, ConnectionRefusedError, OSError):
            return False


def _is_service_process_running() -> bool:
    """檢查 LLM Service 進程是否運行中

    三重檢查機制：
    1. PID 檔案是否存在
    2. PID 對應的進程是否存在
    3. Port 是否被監聽（最終確認）
    """
    # 檢查 1: Port 是否被監聽（最可靠）
    if _is_port_in_use(LLM_SERVICE_PORT, LLM_SERVICE_HOST):
        logger.debug(f"Port {LLM_SERVICE_PORT} 已被佔用，Service 運行中")
        return True

    # 檢查 2: PID 檔案
    if PID_FILE.exists():
        try:
            pid = int(PID_FILE.read_text().strip())
            # 檢查 3: 進程是否存在
            os.kill(pid, 0)  # 不會真的 kill，只是檢查
            logger.debug(f"PID {pid} 進程存在，但 Port 未監聽（可能正在啟動）")
            return True
        except (ValueError, ProcessLookupError, PermissionError):
            # PID 檔案無效或進程不存在，清理
            logger.debug("PID 檔案無效，清理中...")
            PID_FILE.unlink(missing_ok=True)

    return False


def _start_llm_service() -> bool:
    """啟動 LLM Service（不載入模型）

    使用 subprocess 啟動 LLM Service 進程。
    Service 啟動後是 COLD 狀態（紅燈），不會載入模型，不消耗 RAM。

    Returns:
        True 如果成功啟動，False 如果失敗
    """
    # 再次檢查，避免競爭條件
    if _is_service_process_running():
        logger.info("✅ LLM Service 已運行，跳過啟動")
        return True

    logger.info("🚀 自動啟動 LLM Service（不載入模型）...")

    try:
        # 確保目錄存在
        PID_FILE.parent.mkdir(parents=True, exist_ok=True)

        # 取得專案路徑
        project_dir = Path(__file__).parent.parent.parent

        # 準備 log 檔案
        log_dir = Path.home() / ".local-llm-mcp"
        log_dir.mkdir(parents=True, exist_ok=True)
        service_stdout_log = log_dir / "service_stdout.log"
        service_stderr_log = log_dir / "service_stderr.log"

        # 初始化檔案控制代碼變數
        stdout_file = None
        stderr_file = None

        try:
            # 開啟 log 檔案（追加模式）
            stdout_file = open(service_stdout_log, "a")
            stderr_file = open(service_stderr_log, "a")

            # 啟動 LLM Service（背景進程）
            # 重定向 stdout/stderr 到 log 檔案以便診斷閃退問題
            process = subprocess.Popen(
                [sys.executable, "-m", "local_llm_mcp.llm_service"],
                cwd=str(project_dir),
                env={
                    **os.environ,
                    "PYTHONPATH": str(project_dir / "src"),
                },
                stdout=stdout_file,
                stderr=stderr_file,
                start_new_session=True,  # 讓進程獨立於父進程
            )

            # 寫入 PID 檔案
            PID_FILE.write_text(str(process.pid))
            logger.info(f"📝 PID 寫入: {process.pid}")

            # 等待 Service 啟動（最多 15 秒）
            for i in range(30):
                time.sleep(0.5)
                if _is_port_in_use(LLM_SERVICE_PORT, LLM_SERVICE_HOST):
                    logger.info(f"✅ LLM Service 已啟動（🔴 模型未載入）")
                    return True

                # 檢查進程是否還活著
                if process.poll() is not None:
                    logger.error(f"❌ LLM Service 進程異常退出，exit code: {process.returncode}")
                    return False

            logger.error("❌ LLM Service 啟動超時（15 秒）")
            return False

        finally:
            # 子進程啟動後，父進程可以安全關閉檔案控制代碼
            if stdout_file is not None:
                try:
                    stdout_file.close()
                except Exception:
                    pass
            if stderr_file is not None:
                try:
                    stderr_file.close()
                except Exception:
                    pass

    except Exception as e:
        logger.error(f"❌ 啟動 LLM Service 失敗: {e}")
        return False


async def _ensure_service_running(client: ServiceClient) -> bool:
    """確保 LLM Service 運行中

    檢查順序：
    1. 嘗試連接現有 Service
    2. 如果連不上，檢查進程是否存在
    3. 如果進程不存在，自動啟動
    4. 啟動後再次確認連接

    Returns:
        True 如果 Service 可用，False 否則
    """
    # 嘗試 1: 直接連接
    if await client.is_service_available():
        logger.info("✅ LLM Service 已連接")
        return True

    logger.info("⚠️ LLM Service 未運行，嘗試自動啟動...")

    # 嘗試 2: 啟動 Service
    if not _start_llm_service():
        logger.error("❌ 無法啟動 LLM Service")
        return False

    # 嘗試 3: 確認連接
    for _ in range(10):
        time.sleep(0.5)
        if await client.is_service_available():
            logger.info("✅ LLM Service 連接成功")
            return True

    logger.error("❌ LLM Service 啟動後仍無法連接")
    return False

# 建立 MCP Server 實例
app = Server("local-llm-mcp")

# Service Client（在 main() 中初始化）
service_client: ServiceClient | None = None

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
    透過 ServiceClient 連接到 LLM Service。

    Args:
        name: 工具名稱
        arguments: 工具參數

    Returns:
        工具執行結果

    Raises:
        ValueError: 不支援的工具名稱
        RuntimeError: Service Client 未初始化或 Service 不可用
    """
    global service_client
    logger.info(f"呼叫工具: {name}, 參數: {arguments}")

    # 確保 client 已初始化
    if service_client is None:
        raise RuntimeError("Service Client 未初始化")

    # 檢查 Service 是否可用
    try:
        status = await service_client.get_status()
        if status.status == ServiceStatus.COLD:
            raise RuntimeError(
                "LLM Service 模型未載入。\n"
                "請透過 Menu Bar App 點擊「🔥 載入模型」來載入模型。"
            )
        elif status.status == ServiceStatus.ERROR:
            raise RuntimeError(f"LLM Service 錯誤: {status.error_message}")
    except ServiceUnavailableError as e:
        raise RuntimeError(
            f"LLM Service 不可用。請先啟動 Service:\n"
            f"  python -m local_llm_mcp.llm_service\n"
            f"錯誤: {e}"
        )

    try:
        # 驗證工具名稱
        tool_name = ToolName(name)
    except ValueError:
        raise ValueError(f"不支援的工具: {name}")

    # 動態 import 工具函數並執行
    # 注意：工具函數現在接收 ServiceClient 而非 LLMClient
    if tool_name == ToolName.GENERATE_TESTS:
        from .tools.test_generator import generate_tests

        result = await generate_tests(service_client, arguments)
    elif tool_name == ToolName.ANALYZE_CODE:
        from .tools.code_analyzer import analyze_code

        result = await analyze_code(service_client, arguments)
    elif tool_name == ToolName.EXPLAIN_CODE:
        from .tools.code_explainer import explain_code

        result = await explain_code(service_client, arguments)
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


async def _check_service(client: ServiceClient) -> bool:
    """檢查 LLM Service 是否可用

    Args:
        client: ServiceClient

    Returns:
        True 如果 Service 可用，False 否則
    """
    try:
        available = await client.is_service_available()
        if available:
            status = await client.get_status()
            logger.info(f"📡 LLM Service 狀態: {status.status.value}")
            if status.model_loaded:
                logger.info("🟢 模型已載入")
            else:
                logger.info("🔴 模型未載入（請透過 Menu Bar App 手動載入）")
            return True
        else:
            logger.warning("⚠️ LLM Service 不可用")
            return False
    except Exception as e:
        logger.warning(f"⚠️ 無法連接 LLM Service: {e}")
        return False


async def main():
    """啟動 MCP Server (Proxy 模式)

    流程：
    1. 初始化 Skills Loader
    2. 初始化 Service Client
    3. 確保 LLM Service 運行（自動啟動，不載入模型）
    4. 啟動 MCP Server
    """
    global service_client, skills_loader
    from mcp.server.stdio import stdio_server
    from .types import LLM_SERVICE_URL

    logger.info("🚀 啟動 Local LLM MCP Proxy")
    logger.info(f"📡 連接到 LLM Service: {LLM_SERVICE_URL}")

    # === 初始化 Skills Loader ===
    skills_dir_str = os.environ.get("CLAUDE_SKILLS_DIR")
    skills_dir = Path(skills_dir_str) if skills_dir_str else None

    loader = SkillsLoader(skills_dir)
    skills_loader = loader

    skills = loader.load()
    if skills:
        logger.info(f"✅ 載入 {len(skills)} 個 Skills: {', '.join(skills.keys())}")
    else:
        logger.warning("⚠️  未找到任何 Skills（將使用內建 prompts）")

    # === 初始化 Service Client ===
    client = ServiceClient()
    service_client = client

    try:
        logger.info("✅ Service Client 初始化完成")

        # === 確保 LLM Service 運行（自動啟動，不載入模型）===
        # 這是關鍵步驟：確保 Service 運行但不載入模型（避免耗 RAM）
        service_available = await _ensure_service_running(client)

        if service_available:
            # 檢查詳細狀態
            status = await client.get_status()
            logger.info(f"📡 LLM Service 狀態: {status.status.value}")
            if status.model_loaded:
                logger.info("🟢 模型已載入")
            else:
                logger.info("🔴 模型未載入（請透過 Menu Bar App 手動載入）")
        else:
            logger.warning("⚠️ LLM Service 不可用，工具呼叫可能會失敗")

        # === 啟動 MCP Server ===
        async with stdio_server() as (read_stream, write_stream):
            await app.run(
                read_stream,
                write_stream,
                app.create_initialization_options(),
            )
    finally:
        if service_client:
            await service_client.close()
        service_client = None
        skills_loader = None
        logger.info("Service Client 已關閉")


if __name__ == "__main__":
    import asyncio

    # 設定 logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    # 啟動 server
    asyncio.run(main())
