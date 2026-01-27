"""LLM HTTP Service - 中央推理服務

提供 HTTP API 給多個 Claude MCP Proxy 共用，
實現單一模型實例服務多個 Claude 會話。

啟動方式：
    python -m local_llm_mcp.llm_service

或透過 Menu Bar App 啟動。

API Endpoints:
    POST /generate    - 執行推理
    POST /warmup      - 手動載入模型
    GET  /status      - 狀態查詢
    GET  /health      - 健康檢查
    POST /shutdown    - 關閉服務
"""
import asyncio
import logging
import os
import signal
import subprocess
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

import setproctitle
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .model_singleton import ModelSingleton
from .types import (
    LLM_SERVICE_HOST,
    LLM_SERVICE_PID_FILE,
    LLM_SERVICE_PORT,
    ServiceStatus,
)

# 設定 Process 名稱
setproctitle.setproctitle("Local LLM Service")

# === Logger 設定 ===

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


# === Pydantic Models (for FastAPI) ===


class GenerateRequestModel(BaseModel):
    """生成請求"""
    prompt: str
    system_prompt: Optional[str] = None
    max_tokens: int = 4096
    temperature: float = 0.7


class GenerateResponseModel(BaseModel):
    """生成回應"""
    content: str
    success: bool
    error_message: Optional[str] = None
    inference_time: Optional[float] = None


class StatusResponseModel(BaseModel):
    """狀態回應"""
    status: str
    model_loaded: bool
    model_path: Optional[str] = None
    error_message: Optional[str] = None
    uptime_seconds: Optional[float] = None


class HealthResponseModel(BaseModel):
    """健康檢查回應"""
    healthy: bool
    service: str = "local-llm-service"


# === 全域狀態 ===

_start_time: float = 0.0
_current_status: ServiceStatus = ServiceStatus.COLD
_error_message: Optional[str] = None
_loading_lock: asyncio.Lock | None = None


def _get_loading_lock() -> asyncio.Lock:
    """取得或建立 loading lock"""
    global _loading_lock
    if _loading_lock is None:
        _loading_lock = asyncio.Lock()
    return _loading_lock


# === PID 管理 ===


def _get_pid_file() -> Path:
    """取得 PID 檔案路徑"""
    return Path(LLM_SERVICE_PID_FILE).expanduser()


def _write_pid_file() -> None:
    """寫入 PID 檔案"""
    pid_file = _get_pid_file()
    pid_file.parent.mkdir(parents=True, exist_ok=True)
    pid_file.write_text(str(os.getpid()))
    logger.info(f"PID 檔案已建立: {pid_file}")


def _remove_pid_file() -> None:
    """移除 PID 檔案"""
    pid_file = _get_pid_file()
    if pid_file.exists():
        pid_file.unlink()
        logger.info("PID 檔案已移除")


def _check_existing_service() -> Optional[int]:
    """檢查是否有現有服務運行

    Returns:
        現有服務的 PID，如果沒有則返回 None
    """
    pid_file = _get_pid_file()
    if not pid_file.exists():
        return None

    try:
        pid = int(pid_file.read_text().strip())

        # 檢查 process 是否存在
        os.kill(pid, 0)

        # === 額外檢查進程是否是僵屍狀態 ===
        try:
            result = subprocess.run(
                ["ps", "-p", str(pid), "-o", "state="],
                capture_output=True,
                text=True,
                timeout=2
            )
            state = result.stdout.strip()
            if state == "Z":  # 僵屍進程
                logger.warning(f"發現僵屍進程 (PID: {pid})，清理 PID 檔案")
                _remove_pid_file()
                return None
        except Exception:
            # 如果 ps 命令失敗，繼續使用 kill 0 的結果
            pass
        # === 額外檢查結束 ===

        return pid
    except (ValueError, OSError):
        # PID 無效或 process 不存在，清理舊的 PID 檔案
        _remove_pid_file()
        return None


# === FastAPI Lifespan ===


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI 生命週期管理"""
    global _start_time, _current_status

    # 啟動時
    _start_time = time.time()
    _write_pid_file()
    logger.info(f"🚀 LLM Service 啟動於 http://{LLM_SERVICE_HOST}:{LLM_SERVICE_PORT}")

    # 預設不載入模型（紅燈狀態）
    _current_status = ServiceStatus.COLD
    logger.info("🔴 服務已啟動，模型未載入（等待手動 warmup）")

    yield

    # 關閉時
    _remove_pid_file()
    logger.info("LLM Service 已關閉")


# === FastAPI App ===

app = FastAPI(
    title="Local LLM Service",
    description="中央推理服務，供多個 Claude MCP Proxy 共用",
    version="1.0.0",
    lifespan=lifespan,
)


# === API Endpoints ===


@app.get("/health", response_model=HealthResponseModel)
async def health_check() -> HealthResponseModel:
    """健康檢查（不會觸發模型載入）"""
    return HealthResponseModel(healthy=True)


@app.get("/status", response_model=StatusResponseModel)
async def get_status() -> StatusResponseModel:
    """取得服務狀態（不會觸發模型載入）"""
    global _current_status, _error_message

    # 取得 ModelSingleton 資訊（不載入）
    try:
        singleton = await ModelSingleton.get_instance()
        model_info = singleton.get_model_info()
        model_loaded = model_info["is_loaded"]
        model_path = model_info["model_path"]

        # 更新狀態
        if model_loaded:
            _current_status = ServiceStatus.READY
    except Exception as e:
        model_loaded = False
        model_path = None
        _error_message = str(e)

    uptime = time.time() - _start_time if _start_time > 0 else None

    return StatusResponseModel(
        status=_current_status.value,
        model_loaded=model_loaded,
        model_path=model_path,
        error_message=_error_message,
        uptime_seconds=uptime,
    )


@app.post("/warmup", response_model=StatusResponseModel)
async def warmup_model() -> StatusResponseModel:
    """手動載入模型（從 🔴 Cold 變成 🟢 Ready）"""
    global _current_status, _error_message

    lock = _get_loading_lock()

    async with lock:
        # 如果已經載入，直接返回
        try:
            singleton = await ModelSingleton.get_instance()
            if singleton.is_loaded():
                _current_status = ServiceStatus.READY
                return StatusResponseModel(
                    status=_current_status.value,
                    model_loaded=True,
                    model_path=singleton.get_model_info()["model_path"],
                )
        except Exception:
            pass

        # 開始載入
        _current_status = ServiceStatus.LOADING
        logger.info("🟡 開始載入模型...")

        try:
            singleton = await ModelSingleton.get_instance()
            await singleton.ensure_loaded()

            _current_status = ServiceStatus.READY
            _error_message = None
            logger.info("🟢 模型載入完成")

            return StatusResponseModel(
                status=_current_status.value,
                model_loaded=True,
                model_path=singleton.get_model_info()["model_path"],
            )

        except Exception as e:
            _current_status = ServiceStatus.ERROR
            _error_message = str(e)
            logger.error(f"❌ 模型載入失敗: {e}")

            return StatusResponseModel(
                status=_current_status.value,
                model_loaded=False,
                error_message=_error_message,
            )


@app.post("/generate", response_model=GenerateResponseModel)
async def generate(request: GenerateRequestModel) -> GenerateResponseModel:
    """執行推理

    注意：模型必須先透過 /warmup 載入，否則返回錯誤。
    """
    global _current_status, _error_message

    start_time = time.time()

    try:
        # 檢查模型是否已載入（不自動載入）
        if _current_status == ServiceStatus.COLD:
            raise HTTPException(
                status_code=503,
                detail="模型未載入，請先呼叫 /warmup 載入模型"
            )

        if _current_status == ServiceStatus.ERROR:
            raise HTTPException(
                status_code=503,
                detail=f"模型載入失敗: {_error_message}"
            )

        # 執行推理
        singleton = await ModelSingleton.get_instance()
        content = await singleton.generate(
            prompt=request.prompt,
            system_prompt=request.system_prompt,
            max_tokens=request.max_tokens,
            temperature=request.temperature,
        )

        inference_time = time.time() - start_time

        return GenerateResponseModel(
            content=content,
            success=True,
            inference_time=inference_time,
        )

    except HTTPException:
        raise
    except Exception as e:
        inference_time = time.time() - start_time
        logger.error(f"推理失敗: {e}")

        return GenerateResponseModel(
            content="",
            success=False,
            error_message=str(e),
            inference_time=inference_time,
        )


@app.post("/shutdown")
async def shutdown():
    """關閉服務"""
    logger.info("收到關閉請求，準備關閉...")

    # 延遲關閉，讓 response 先返回
    async def delayed_shutdown():
        await asyncio.sleep(0.5)
        os.kill(os.getpid(), signal.SIGTERM)

    asyncio.create_task(delayed_shutdown())

    return {"message": "Service shutting down..."}


# === 主程式 ===


def main():
    """啟動 LLM Service"""
    # 檢查是否有現有服務
    existing_pid = _check_existing_service()
    if existing_pid:
        logger.error(f"❌ LLM Service 已在運行 (PID: {existing_pid})")
        logger.error(f"   請先停止現有服務，或刪除 PID 檔案: {_get_pid_file()}")
        sys.exit(1)

    # 啟動服務
    uvicorn.run(
        app,
        host=LLM_SERVICE_HOST,
        port=LLM_SERVICE_PORT,
        log_level="info",
    )


if __name__ == "__main__":
    main()
