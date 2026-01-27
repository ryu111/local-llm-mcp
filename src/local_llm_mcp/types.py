"""共用型別與常數定義

此模組定義專案中所有共用的型別、Enum 和常數，
避免硬編碼並提供型別安全。
"""
import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Protocol


def _get_env(key: str, default: str) -> str:
    """從環境變數取得配置"""
    return os.environ.get(key, default)


def _get_env_int(key: str, default: int) -> int:
    """從環境變數取得整數配置"""
    return int(os.environ.get(key, str(default)))


def _get_env_float(key: str, default: float) -> float:
    """從環境變數取得浮點數配置"""
    return float(os.environ.get(key, str(default)))


# === 配置相關 ===

@dataclass
class LLMConfig:
    """LLM 配置

    定義本地 LLM 的推理設定。
    優先從環境變數讀取，否則使用預設值。

    環境變數：
        LOCAL_LLM_MODEL: 模型名稱（保留供未來使用）
        LOCAL_LLM_MAX_TOKENS: 最大 token 數
        LOCAL_LLM_TEMPERATURE: 生成溫度
    """
    model: str = field(
        default_factory=lambda: _get_env("LOCAL_LLM_MODEL", "default_model")
    )
    max_tokens: int = field(
        default_factory=lambda: _get_env_int("LOCAL_LLM_MAX_TOKENS", 4096)
    )
    temperature: float = field(
        default_factory=lambda: _get_env_float("LOCAL_LLM_TEMPERATURE", 0.7)
    )


@dataclass
class RetryPolicy:
    """重試策略配置

    定義遇到可重試錯誤時的重試行為。
    使用指數退避 (exponential backoff) 避免瞬間重試。
    """
    max_retries: int = 3
    base_delay: float = 1.0  # 初始延遲（秒）
    max_delay: float = 30.0  # 最大延遲上限（秒）
    exponential_base: float = 2.0  # 指數基數


# === 請求/回應相關 ===

class FinishReason(Enum):
    """補全結束原因

    說明生成內容為何結束。
    """
    STOP = "stop"  # 正常結束（生成完整回應）
    LENGTH = "length"  # 達到 max_tokens 限制
    ERROR = "error"  # 生成過程發生錯誤
    UNKNOWN = "unknown"  # 無法判斷（如本地模型無此資訊）


@dataclass
class TokenUsage:
    """Token 使用量

    記錄單次請求的 token 消耗，用於監控和成本估算。
    """
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


@dataclass
class CompletionRequest:
    """補全請求

    封裝發送給 LLM 的請求參數。
    """
    prompt: str
    system_prompt: Optional[str] = None
    max_tokens: int = 4096
    temperature: float = 0.7


@dataclass
class CompletionResponse:
    """補全回應

    封裝 LLM 的回應結果。

    注意事項：
        - finish_reason: 本地模型固定為 UNKNOWN（無法取得真實值）
        - usage: 本地模型無 token usage 資料，所有值為 0
    """
    content: str
    usage: TokenUsage
    finish_reason: FinishReason


class LLMClientProtocol(Protocol):
    """LLM Client 介面協議

    定義 LLM Client 必須實現的方法。
    讓 LLMClient 和 ServiceClient 都可以作為工具函數的參數。
    """

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        """發送補全請求"""
        ...

    async def health_check(self) -> bool:
        """檢查模型是否可用"""
        ...


# === 錯誤型別 ===

class LLMErrorType(Enum):
    """LLM 錯誤類型

    分類不同的錯誤情境，方便決定是否重試。
    """
    CONNECTION = "connection"  # 連線失敗
    TIMEOUT = "timeout"  # 請求超時
    RATE_LIMIT = "rate_limit"  # 超過速率限制（雖然本地少見）
    INVALID_RESPONSE = "invalid_response"  # 回應格式錯誤
    RESOURCE_EXHAUSTED = "resource_exhausted"  # 資源耗盡（記憶體不足、GPU OOM 等）
    UNKNOWN = "unknown"  # 未分類錯誤


@dataclass
class LLMError(Exception):
    """LLM 錯誤

    統一的錯誤類型，包含錯誤分類和可重試標記。
    """
    error_type: LLMErrorType
    message: str
    retryable: bool = False  # 是否可重試
    original_error: Optional[Exception] = None  # 原始異常

    def __str__(self) -> str:
        return f"[{self.error_type.value}] {self.message}"


# === 工具相關型別 ===

class Language(Enum):
    """支援的程式語言"""
    PYTHON = "python"
    TYPESCRIPT = "typescript"
    JAVASCRIPT = "javascript"


class TestingFramework(Enum):
    """支援的測試框架"""
    PYTEST = "pytest"
    JEST = "jest"
    VITEST = "vitest"


class AnalysisType(Enum):
    """分析類型"""
    COMPLEXITY = "complexity"  # 複雜度分析
    SECURITY = "security"  # 安全性檢查
    STYLE = "style"  # 程式碼風格


class DetailLevel(Enum):
    """詳細程度"""
    BRIEF = "brief"  # 簡要總結
    DETAILED = "detailed"  # 詳細分析


class ToolName(Enum):
    """MCP 工具名稱"""
    GENERATE_TESTS = "generate_tests"
    ANALYZE_CODE = "analyze_code"
    EXPLAIN_CODE = "explain_code"


# === 服務狀態相關 ===

class ServiceStatus(Enum):
    """LLM Service 狀態

    用於 Menu Bar 顯示和 MCP Proxy 判斷。
    """
    COLD = "cold"  # 🔴 Service 未啟動 或 模型未載入
    LOADING = "loading"  # 🟡 模型載入中
    READY = "ready"  # 🟢 模型已載入，可接受請求
    ERROR = "error"  # ❌ 發生錯誤


@dataclass
class ServiceStatusResponse:
    """服務狀態回應"""
    status: ServiceStatus
    model_loaded: bool
    model_path: Optional[str] = None
    error_message: Optional[str] = None
    uptime_seconds: Optional[float] = None


@dataclass
class GenerateRequest:
    """HTTP Service 生成請求"""
    prompt: str
    system_prompt: Optional[str] = None
    max_tokens: int = 4096
    temperature: float = 0.7


@dataclass
class GenerateResponse:
    """HTTP Service 生成回應"""
    content: str
    success: bool
    error_message: Optional[str] = None
    inference_time: Optional[float] = None


# === 服務配置 ===

# LLM Service 預設 Port
LLM_SERVICE_PORT = 8765
LLM_SERVICE_HOST = "127.0.0.1"
LLM_SERVICE_URL = f"http://{LLM_SERVICE_HOST}:{LLM_SERVICE_PORT}"

# PID 檔案路徑（用於單例控制）
LLM_SERVICE_PID_FILE = "~/.local-llm-mcp/service.pid"


# === 監控指標型別 ===

@dataclass
class MetricsStats:
    """監控指標統計資料

    記錄 MCP 工具的使用統計，包含呼叫次數、成功率、延遲等指標。

    Attributes:
        total_calls: 總呼叫次數
        success_count: 成功次數
        failure_count: 失敗次數
        success_rate: 成功率（0.0-1.0）
        avg_latency: 平均延遲（秒）
        latency_sum: 總延遲時間（秒）
    """
    total_calls: int
    success_count: int
    failure_count: int
    success_rate: float
    avg_latency: float
    latency_sum: float
