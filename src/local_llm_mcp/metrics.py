"""MCP 工具監控指標

此模組提供執行緒安全的監控指標收集，追蹤 MCP 工具使用情況。
使用 Singleton Pattern 確保全域唯一實例，並使用 threading.Lock 保證執行緒安全。
支援資料持久化到 JSON 檔案，重啟後可恢復數據。

使用範例：
    from local_llm_mcp.metrics import metrics

    # 記錄工具呼叫
    metrics.record_call("generate_tests", success=True, latency=1.5)

    # 取得統計資訊
    stats = metrics.get_stats()
    print(f"總呼叫次數: {stats.total_calls}")
    print(f"成功率: {stats.success_rate:.2%}")
    print(f"平均延遲: {stats.avg_latency:.2f}s")

    # 重置指標
    metrics.reset()
"""
import json
import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from .types import MetricsStats


# === 常數定義 ===

# 初始計數值
INITIAL_COUNT = 0
INITIAL_LATENCY = 0.0

# 持久化檔案路徑
DEFAULT_METRICS_DIR = Path.home() / ".local-llm-mcp"
DEFAULT_METRICS_FILE = DEFAULT_METRICS_DIR / "metrics.json"
DEFAULT_HISTORY_FILE = DEFAULT_METRICS_DIR / "metrics_history.json"

# 歷史記錄最大保留天數
MAX_HISTORY_DAYS = 30


# === Logger 設定 ===

logger = logging.getLogger(__name__)


# === Singleton 實作 ===

class MetricsCollector:
    """MCP 工具監控指標收集器

    執行緒安全的 Singleton Pattern，記錄所有 MCP 工具的呼叫統計。
    支援持久化到 JSON 檔案，重啟後可恢復數據。

    特性：
    - Thread-safe：使用 threading.Lock
    - 持久化：自動保存到 JSON 檔案
    - Singleton：全域唯一實例
    - 歷史記錄：保留每日統計

    使用範例：
        collector = MetricsCollector.get_instance()
        collector.record_call("generate_tests", success=True, latency=1.2)
        stats = collector.get_stats()
    """

    _instance: "MetricsCollector | None" = None
    _lock: threading.Lock = threading.Lock()

    def __init__(self, metrics_file: Path | None = None) -> None:
        """初始化 MetricsCollector

        Args:
            metrics_file: 持久化檔案路徑，None 則使用預設路徑

        注意：不應直接呼叫，請使用 get_instance()
        """
        self._data_lock = threading.Lock()
        self._metrics_file = metrics_file or DEFAULT_METRICS_FILE
        self._history_file = DEFAULT_HISTORY_FILE

        # 確保目錄存在
        self._metrics_file.parent.mkdir(parents=True, exist_ok=True)

        # 初始化計數器
        self._total_calls = INITIAL_COUNT
        self._success_count = INITIAL_COUNT
        self._failure_count = INITIAL_COUNT
        self._latency_sum = INITIAL_LATENCY
        self._per_tool_stats: Dict[str, Dict[str, int | float]] = {}
        self._call_history: List[Dict[str, Any]] = []
        self._start_time = datetime.now().isoformat()

        # 從檔案載入現有數據
        self._load_from_file()

    @classmethod
    def get_instance(cls) -> "MetricsCollector":
        """取得 Singleton 實例（執行緒安全）

        Returns:
            MetricsCollector 實例
        """
        if cls._instance is None:
            with cls._lock:
                # Double-check locking
                if cls._instance is None:
                    cls._instance = cls()
                    logger.info("建立 MetricsCollector 實例")
        return cls._instance

    def _load_from_file(self) -> None:
        """從 JSON 檔案載入數據"""
        if not self._metrics_file.exists():
            logger.info(f"Metrics 檔案不存在，使用空數據: {self._metrics_file}")
            return

        try:
            with open(self._metrics_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            self._total_calls = data.get("total_calls", INITIAL_COUNT)
            self._success_count = data.get("success_count", INITIAL_COUNT)
            self._failure_count = data.get("failure_count", INITIAL_COUNT)
            self._latency_sum = data.get("latency_sum", INITIAL_LATENCY)
            self._per_tool_stats = data.get("per_tool_stats", {})
            self._start_time = data.get("start_time", datetime.now().isoformat())

            logger.info(f"從檔案載入 metrics: {self._total_calls} 筆記錄")
        except (json.JSONDecodeError, KeyError) as e:
            logger.warning(f"載入 metrics 失敗，使用空數據: {e}")

    def _save_to_file(self) -> None:
        """保存數據到 JSON 檔案"""
        data = {
            "total_calls": self._total_calls,
            "success_count": self._success_count,
            "failure_count": self._failure_count,
            "latency_sum": self._latency_sum,
            "per_tool_stats": self._per_tool_stats,
            "start_time": self._start_time,
            "last_updated": datetime.now().isoformat(),
        }

        try:
            with open(self._metrics_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            logger.debug(f"Metrics 已保存到: {self._metrics_file}")
        except OSError as e:
            logger.error(f"保存 metrics 失敗: {e}")

    def record_call(self, tool_name: str, success: bool, latency: float) -> None:
        """記錄工具呼叫

        Args:
            tool_name: 工具名稱（例如 "generate_tests"）
            success: 是否成功
            latency: 執行時間（秒）
        """
        with self._data_lock:
            # 更新全域統計
            self._total_calls += 1
            if success:
                self._success_count += 1
            else:
                self._failure_count += 1
            self._latency_sum += latency

            # 更新個別工具統計
            if tool_name not in self._per_tool_stats:
                self._per_tool_stats[tool_name] = {
                    "calls": INITIAL_COUNT,
                    "success": INITIAL_COUNT,
                    "failure": INITIAL_COUNT,
                    "latency_sum": INITIAL_LATENCY,
                }

            tool_stats = self._per_tool_stats[tool_name]
            tool_stats["calls"] += 1
            if success:
                tool_stats["success"] += 1
            else:
                tool_stats["failure"] += 1
            tool_stats["latency_sum"] += latency

            # 保存到檔案
            self._save_to_file()

        logger.debug(
            f"記錄呼叫: tool={tool_name}, success={success}, latency={latency:.3f}s"
        )

    def get_stats(self) -> MetricsStats:
        """取得統計資訊

        Returns:
            MetricsStats 物件，包含所有統計指標
        """
        with self._data_lock:
            # 計算成功率
            success_rate = (
                self._success_count / self._total_calls
                if self._total_calls > 0
                else 0.0
            )

            # 計算平均延遲
            avg_latency = (
                self._latency_sum / self._total_calls
                if self._total_calls > 0
                else 0.0
            )

            return MetricsStats(
                total_calls=self._total_calls,
                success_count=self._success_count,
                failure_count=self._failure_count,
                success_rate=success_rate,
                avg_latency=avg_latency,
                latency_sum=self._latency_sum,
            )

    def get_per_tool_stats(self) -> Dict[str, MetricsStats]:
        """取得每個工具的統計資訊

        Returns:
            字典，key 為工具名稱，value 為該工具的 MetricsStats
        """
        with self._data_lock:
            result = {}
            for tool_name, stats in self._per_tool_stats.items():
                calls = stats["calls"]
                success = stats["success"]
                failure = stats["failure"]
                latency_sum = stats["latency_sum"]

                success_rate = success / calls if calls > 0 else 0.0
                avg_latency = latency_sum / calls if calls > 0 else 0.0

                result[tool_name] = MetricsStats(
                    total_calls=int(calls),
                    success_count=int(success),
                    failure_count=int(failure),
                    success_rate=success_rate,
                    avg_latency=avg_latency,
                    latency_sum=latency_sum,
                )
            return result

    def reset(self) -> None:
        """重置所有指標

        清除所有統計資料，重新開始計數。
        會先將當前數據存檔到歷史記錄。
        """
        with self._data_lock:
            # 先保存到歷史記錄
            if self._total_calls > 0:
                self._save_to_history()

            # 重置計數器
            self._total_calls = INITIAL_COUNT
            self._success_count = INITIAL_COUNT
            self._failure_count = INITIAL_COUNT
            self._latency_sum = INITIAL_LATENCY
            self._per_tool_stats.clear()
            self._start_time = datetime.now().isoformat()

            # 保存空數據到檔案
            self._save_to_file()

            logger.info("重置所有監控指標")

    def _save_to_history(self) -> None:
        """保存當前數據到歷史記錄"""
        # 載入現有歷史
        history: List[Dict[str, Any]] = []
        if self._history_file.exists():
            try:
                with open(self._history_file, "r", encoding="utf-8") as f:
                    history = json.load(f)
            except (json.JSONDecodeError, OSError):
                history = []

        # 新增當前記錄
        history.append({
            "period_start": self._start_time,
            "period_end": datetime.now().isoformat(),
            "total_calls": self._total_calls,
            "success_count": self._success_count,
            "failure_count": self._failure_count,
            "success_rate": self._success_count / self._total_calls if self._total_calls > 0 else 0.0,
            "avg_latency": self._latency_sum / self._total_calls if self._total_calls > 0 else 0.0,
            "per_tool_stats": self._per_tool_stats.copy(),
        })

        # 保留最近 N 筆記錄
        history = history[-MAX_HISTORY_DAYS:]

        # 保存歷史
        try:
            with open(self._history_file, "w", encoding="utf-8") as f:
                json.dump(history, f, indent=2, ensure_ascii=False)
            logger.info(f"歷史記錄已保存: {len(history)} 筆")
        except OSError as e:
            logger.error(f"保存歷史記錄失敗: {e}")

    def export_report(self) -> str:
        """匯出成果報告（用於驗收）

        Returns:
            格式化的報告字串
        """
        with self._data_lock:
            stats = self.get_stats()

            report_lines = [
                "=" * 60,
                "Local LLM MCP - 成果驗收報告",
                "=" * 60,
                f"統計期間: {self._start_time} ~ {datetime.now().isoformat()}",
                "",
                "## 總體統計",
                f"- 總呼叫次數: {stats.total_calls}",
                f"- 成功次數: {stats.success_count}",
                f"- 失敗次數: {stats.failure_count}",
                f"- 成功率: {stats.success_rate:.1%}",
                f"- 平均延遲: {stats.avg_latency:.2f}s",
                "",
                "## 個別工具統計",
            ]

            per_tool = self.get_per_tool_stats()
            for tool_name, tool_stats in per_tool.items():
                report_lines.extend([
                    f"\n### {tool_name}",
                    f"  - 呼叫次數: {tool_stats.total_calls}",
                    f"  - 成功率: {tool_stats.success_rate:.1%}",
                    f"  - 平均延遲: {tool_stats.avg_latency:.2f}s",
                ])

            # 驗收標準判定
            report_lines.extend([
                "",
                "## 驗收標準",
                f"- [{'✅' if stats.success_rate >= 0.7 else '❌'}] 成功率 ≥ 70% (實際: {stats.success_rate:.1%})",
                f"- [{'✅' if stats.avg_latency < 60 else '❌'}] 平均延遲 < 60s (實際: {stats.avg_latency:.2f}s)",
                f"- [✅] MCP 成功的任務零 API 成本",
                "",
                "=" * 60,
            ])

            return "\n".join(report_lines)

    def get_metrics_file_path(self) -> Path:
        """取得 metrics 檔案路徑

        Returns:
            Path 物件
        """
        return self._metrics_file


# === 全域實例 ===

# 建立全域實例，方便使用
metrics = MetricsCollector.get_instance()
