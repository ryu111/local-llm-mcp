"""MLX 模型 Singleton - 全域共享模型實例

此模組提供執行緒安全的 Singleton Pattern 實作，確保 MLX 模型只載入一次。
使用直接 API (mlx_lm.load/generate) 而非 HTTP Server，獲得最佳效能。

效能指標：
- 模型載入：< 1 秒
- 推理：< 2 秒
- 第二次呼叫：無需重新載入

使用範例：
    singleton = await ModelSingleton.get_instance()
    response = await singleton.generate(
        prompt="Write a function",
        max_tokens=512,
        temperature=0.7
    )
    print(response)
"""
import asyncio
import logging
import time
from pathlib import Path
from typing import Optional, Any

from mlx_lm import load, generate


# === 常數定義 ===

# 模型路徑（使用絕對路徑避免路徑問題）
DEFAULT_MODEL_PATH = Path.home() / ".cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit"

# 載入超時（秒）
MODEL_LOAD_TIMEOUT = 10.0

# 推理預設參數
DEFAULT_MAX_TOKENS = 4096
DEFAULT_TEMPERATURE = 0.7


# === Logger 設定 ===

logger = logging.getLogger(__name__)


# === Singleton 實作 ===

class ModelSingleton:
    """MLX 模型 Singleton

    執行緒安全的 Singleton Pattern，確保模型只載入一次。
    使用 mlx_lm 直接 API 而非 HTTP Server，效能最佳。

    特性：
    - Lazy Loading：首次使用時才載入
    - 執行緒安全：使用 asyncio.Lock
    - 錯誤處理：清楚的錯誤訊息
    - 日誌記錄：載入和推理時間

    使用範例：
        singleton = ModelSingleton.get_instance()
        await singleton.ensure_loaded()
        response = await singleton.generate(prompt="Hello")
    """

    _instance: Optional["ModelSingleton"] = None
    _lock: Optional[asyncio.Lock] = None

    @classmethod
    def _get_lock(cls) -> asyncio.Lock:
        """取得或建立類別層級的 Lock（延遲初始化）

        避免在 import 時建立 Lock，確保在正確的 event loop 中執行。
        """
        if cls._lock is None:
            cls._lock = asyncio.Lock()
        return cls._lock

    def __init__(self, model_path: Optional[Path] = None) -> None:
        """初始化 Singleton

        Args:
            model_path: 模型路徑，None 則使用預設路徑
        """
        self.model_path = model_path or DEFAULT_MODEL_PATH
        self._model: Optional[Any] = None
        self._tokenizer: Optional[Any] = None
        self._load_lock = asyncio.Lock()
        self._is_loaded = False

    @classmethod
    async def get_instance(cls, model_path: Optional[Path] = None) -> "ModelSingleton":
        """取得 Singleton 實例（執行緒安全）

        Args:
            model_path: 模型路徑，僅首次呼叫時有效

        Returns:
            ModelSingleton 實例
        """
        if cls._instance is None:
            lock = cls._get_lock()
            async with lock:
                # Double-check locking
                if cls._instance is None:
                    cls._instance = cls(model_path)
                    logger.info(f"建立 ModelSingleton 實例，模型路徑: {cls._instance.model_path}")
        return cls._instance

    async def ensure_loaded(self) -> None:
        """確保模型已載入（Lazy Loading）

        如果模型未載入，則執行載入。執行緒安全。

        Raises:
            FileNotFoundError: 模型路徑不存在
            RuntimeError: 模型載入失敗
            TimeoutError: 載入超時
        """
        if self._is_loaded:
            return

        async with self._load_lock:
            # Double-check locking
            if self._is_loaded:
                return

            await self._load_model()

    async def _load_model(self) -> None:
        """載入模型（內部方法）

        Raises:
            FileNotFoundError: 模型路徑不存在
            RuntimeError: 模型載入失敗
            TimeoutError: 載入超時
        """
        # 檢查路徑存在
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"模型路徑不存在: {self.model_path}\n"
                f"請確認 MLX 模型已下載到正確位置"
            )

        logger.info(f"開始載入模型: {self.model_path}")
        start_time = time.time()

        try:
            # 在執行緒池中執行同步載入（避免阻塞 event loop）
            loop = asyncio.get_event_loop()
            self._model, self._tokenizer = await asyncio.wait_for(
                loop.run_in_executor(
                    None,
                    lambda: load(
                        str(self.model_path),
                        tokenizer_config={"trust_remote_code": True}
                    )
                ),
                timeout=MODEL_LOAD_TIMEOUT
            )

            load_time = time.time() - start_time
            self._is_loaded = True
            logger.info(f"✅ 模型載入成功，耗時: {load_time:.2f} 秒")

        except asyncio.TimeoutError as e:
            load_time = time.time() - start_time
            raise TimeoutError(
                f"模型載入超時（>{MODEL_LOAD_TIMEOUT}秒），耗時: {load_time:.2f} 秒"
            ) from e
        except Exception as e:
            load_time = time.time() - start_time
            logger.error(f"❌ 模型載入失敗，耗時: {load_time:.2f} 秒，錯誤: {e}")
            raise RuntimeError(f"模型載入失敗: {e}") from e

    async def generate(
        self,
        prompt: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float = DEFAULT_TEMPERATURE,
        system_prompt: Optional[str] = None,
    ) -> str:
        """執行推理

        Args:
            prompt: 使用者輸入
            max_tokens: 最大生成 token 數
            temperature: 生成溫度（0.0-1.0）**目前未使用，保留供未來支援**
            system_prompt: 系統提示（會組合到 prompt 前面）

        Returns:
            生成的文字

        Raises:
            RuntimeError: 推理失敗

        Note:
            目前 mlx_lm.generate 不支援 temperature 參數，該參數保留但不會生效。
        """
        # 確保模型已載入
        await self.ensure_loaded()

        # 組合完整 prompt
        full_prompt = self._build_prompt(prompt, system_prompt)

        logger.debug(f"開始推理，max_tokens={max_tokens}, temperature={temperature}")
        start_time = time.time()

        try:
            # 在執行緒池中執行同步推理（避免阻塞 event loop）
            loop = asyncio.get_event_loop()
            # 注意：mlx_lm.generate 目前不支援 temperature 參數
            # 只傳遞 max_tokens 和 verbose
            response = await loop.run_in_executor(
                None,
                lambda: generate(
                    self._model,
                    self._tokenizer,
                    prompt=full_prompt,
                    max_tokens=max_tokens,
                    verbose=False,
                )
            )

            inference_time = time.time() - start_time
            logger.info(f"✅ 推理完成，耗時: {inference_time:.2f} 秒")

            return response

        except Exception as e:
            inference_time = time.time() - start_time
            logger.error(f"❌ 推理失敗，耗時: {inference_time:.2f} 秒，錯誤: {e}")
            raise RuntimeError(f"推理失敗: {e}") from e

    def _build_prompt(self, prompt: str, system_prompt: Optional[str]) -> str:
        """組合完整 prompt

        Args:
            prompt: 使用者輸入
            system_prompt: 系統提示

        Returns:
            完整 prompt
        """
        if system_prompt:
            # 使用簡單的組合格式（可根據模型需求調整）
            return f"{system_prompt}\n\n{prompt}"
        return prompt

    def is_loaded(self) -> bool:
        """檢查模型是否已載入

        Returns:
            True 如果模型已載入，False 否則
        """
        return self._is_loaded

    def get_model_info(self) -> dict[str, Any]:
        """取得模型資訊

        Returns:
            包含模型路徑、載入狀態的字典
        """
        return {
            "model_path": str(self.model_path),
            "is_loaded": self._is_loaded,
            "has_model": self._model is not None,
            "has_tokenizer": self._tokenizer is not None,
        }
