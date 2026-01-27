"""LLM Service Client - HTTP Client for LLM Service

提供與 LLM Service HTTP API 通訊的客戶端。
MCP Server 透過此 Client 連接到中央 LLM Service。

使用範例：
    client = ServiceClient()
    status = await client.get_status()
    if status.status == ServiceStatus.READY:
        response = await client.generate(prompt="Hello")
"""
import logging
from typing import Optional

import httpx

from .types import (
    LLM_SERVICE_URL,
    ServiceStatus,
    ServiceStatusResponse,
    GenerateRequest,
    GenerateResponse,
    CompletionRequest,
    CompletionResponse,
    TokenUsage,
    FinishReason,
)

# === Logger 設定 ===

logger = logging.getLogger(__name__)


# === 常數定義 ===

# HTTP 請求超時（秒）
DEFAULT_TIMEOUT = 120.0  # 推理可能需要較長時間
HEALTH_CHECK_TIMEOUT = 5.0


class ServiceClientError(Exception):
    """Service Client 錯誤"""
    pass


class ServiceUnavailableError(ServiceClientError):
    """Service 不可用"""
    pass


class ServiceClient:
    """LLM Service HTTP Client

    提供與 LLM Service 通訊的方法。
    實現與原本 LLMClient 相同的介面，方便替換。
    """

    def __init__(
        self,
        base_url: str = LLM_SERVICE_URL,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        """初始化 Client

        Args:
            base_url: LLM Service URL
            timeout: 預設請求超時（秒）
        """
        self.base_url = base_url
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """取得或建立 HTTP Client"""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout,
            )
        return self._client

    async def close(self) -> None:
        """關閉 Client"""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def is_service_available(self) -> bool:
        """檢查 Service 是否可用

        Returns:
            True 如果 Service 可連接，False 否則
        """
        try:
            client = await self._get_client()
            response = await client.get(
                "/health",
                timeout=HEALTH_CHECK_TIMEOUT,
            )
            return response.status_code == 200
        except Exception:
            return False

    async def get_status(self) -> ServiceStatusResponse:
        """取得 Service 狀態

        Returns:
            ServiceStatusResponse

        Raises:
            ServiceUnavailableError: Service 不可用
        """
        try:
            client = await self._get_client()
            response = await client.get("/status", timeout=HEALTH_CHECK_TIMEOUT)
            response.raise_for_status()

            data = response.json()
            return ServiceStatusResponse(
                status=ServiceStatus(data["status"]),
                model_loaded=data["model_loaded"],
                model_path=data.get("model_path"),
                error_message=data.get("error_message"),
                uptime_seconds=data.get("uptime_seconds"),
            )

        except httpx.ConnectError as e:
            raise ServiceUnavailableError(
                f"無法連接到 LLM Service ({self.base_url}): {e}"
            ) from e
        except Exception as e:
            raise ServiceClientError(f"取得狀態失敗: {e}") from e

    async def warmup(self) -> ServiceStatusResponse:
        """觸發模型載入

        Returns:
            ServiceStatusResponse

        Raises:
            ServiceUnavailableError: Service 不可用
        """
        try:
            client = await self._get_client()
            # warmup 可能需要較長時間
            response = await client.post("/warmup", timeout=60.0)
            response.raise_for_status()

            data = response.json()
            return ServiceStatusResponse(
                status=ServiceStatus(data["status"]),
                model_loaded=data["model_loaded"],
                model_path=data.get("model_path"),
                error_message=data.get("error_message"),
                uptime_seconds=data.get("uptime_seconds"),
            )

        except httpx.ConnectError as e:
            raise ServiceUnavailableError(
                f"無法連接到 LLM Service ({self.base_url}): {e}"
            ) from e
        except Exception as e:
            raise ServiceClientError(f"Warmup 失敗: {e}") from e

    async def generate(self, request: GenerateRequest) -> GenerateResponse:
        """執行推理

        Args:
            request: GenerateRequest

        Returns:
            GenerateResponse

        Raises:
            ServiceUnavailableError: Service 不可用
        """
        try:
            client = await self._get_client()
            response = await client.post(
                "/generate",
                json={
                    "prompt": request.prompt,
                    "system_prompt": request.system_prompt,
                    "max_tokens": request.max_tokens,
                    "temperature": request.temperature,
                },
            )
            response.raise_for_status()

            data = response.json()
            return GenerateResponse(
                content=data["content"],
                success=data["success"],
                error_message=data.get("error_message"),
                inference_time=data.get("inference_time"),
            )

        except httpx.ConnectError as e:
            raise ServiceUnavailableError(
                f"無法連接到 LLM Service ({self.base_url}): {e}"
            ) from e
        except Exception as e:
            raise ServiceClientError(f"推理失敗: {e}") from e

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        """執行推理（與原本 LLMClient 相同介面）

        這個方法提供與原本 LLMClient.complete() 相同的介面，
        方便在 MCP Server 中替換。

        Args:
            request: CompletionRequest

        Returns:
            CompletionResponse
        """
        # 轉換為 GenerateRequest
        gen_request = GenerateRequest(
            prompt=request.prompt,
            system_prompt=request.system_prompt,
            max_tokens=request.max_tokens,
            temperature=request.temperature,
        )

        # 呼叫 generate
        gen_response = await self.generate(gen_request)

        if not gen_response.success:
            raise ServiceClientError(
                gen_response.error_message or "推理失敗"
            )

        # 轉換為 CompletionResponse
        return CompletionResponse(
            content=gen_response.content,
            usage=TokenUsage(
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
            ),
            finish_reason=FinishReason.UNKNOWN,
        )

    async def health_check(self) -> bool:
        """健康檢查（與原本 LLMClient 相同介面）

        Returns:
            True 如果 Service 可用且模型已載入
        """
        try:
            status = await self.get_status()
            return status.model_loaded
        except Exception:
            return False
