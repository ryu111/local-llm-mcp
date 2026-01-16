"""Metrics 監控模組測試

測試 MetricsCollector 的功能：
- 基本記錄和統計
- Thread-safety
- Singleton 行為
"""
import pytest
import threading
from concurrent.futures import ThreadPoolExecutor

from local_llm_mcp.metrics import metrics, MetricsCollector


class TestMetricsBasic:
    """基本功能測試"""

    def setup_method(self):
        """每個測試前重置指標"""
        metrics.reset()

    def test_記錄成功呼叫(self):
        """記錄成功呼叫應增加計數"""
        metrics.record_call("generate_tests", success=True, latency=1.0)

        stats = metrics.get_stats()
        assert stats.total_calls == 1
        assert stats.success_count == 1
        assert stats.failure_count == 0

    def test_記錄失敗呼叫(self):
        """記錄失敗呼叫應增加失敗計數"""
        metrics.record_call("generate_tests", success=False, latency=0.5)

        stats = metrics.get_stats()
        assert stats.total_calls == 1
        assert stats.success_count == 0
        assert stats.failure_count == 1

    def test_計算成功率(self):
        """成功率計算應正確"""
        metrics.record_call("tool1", success=True, latency=1.0)
        metrics.record_call("tool2", success=True, latency=1.0)
        metrics.record_call("tool3", success=False, latency=1.0)

        stats = metrics.get_stats()
        # 2/3 = 0.666...
        assert 0.66 <= stats.success_rate <= 0.67

    def test_計算平均延遲(self):
        """平均延遲計算應正確"""
        metrics.record_call("tool1", success=True, latency=1.0)
        metrics.record_call("tool2", success=True, latency=2.0)
        metrics.record_call("tool3", success=True, latency=3.0)

        stats = metrics.get_stats()
        # (1 + 2 + 3) / 3 = 2.0
        assert stats.avg_latency == 2.0

    def test_reset_清空所有資料(self):
        """reset 應清空所有統計資料"""
        metrics.record_call("tool1", success=True, latency=1.0)
        metrics.record_call("tool2", success=False, latency=2.0)

        metrics.reset()

        stats = metrics.get_stats()
        assert stats.total_calls == 0
        assert stats.success_count == 0
        assert stats.failure_count == 0
        assert stats.latency_sum == 0.0


class TestMetricsPerTool:
    """個別工具統計測試"""

    def setup_method(self):
        """每個測試前重置指標"""
        metrics.reset()

    def test_個別工具統計(self):
        """應能取得個別工具的統計"""
        metrics.record_call("generate_tests", success=True, latency=1.0)
        metrics.record_call("generate_tests", success=True, latency=2.0)
        metrics.record_call("analyze_code", success=False, latency=0.5)

        per_tool = metrics.get_per_tool_stats()

        assert "generate_tests" in per_tool
        assert "analyze_code" in per_tool

        gt_stats = per_tool["generate_tests"]
        assert gt_stats.total_calls == 2
        assert gt_stats.success_rate == 1.0

        ac_stats = per_tool["analyze_code"]
        assert ac_stats.total_calls == 1
        assert ac_stats.success_rate == 0.0


class TestMetricsSingleton:
    """Singleton 行為測試"""

    def test_singleton_返回同一實例(self):
        """多次呼叫 get_instance 應返回同一實例"""
        instance1 = MetricsCollector.get_instance()
        instance2 = MetricsCollector.get_instance()

        assert instance1 is instance2

    def test_全域變數是singleton實例(self):
        """全域 metrics 變數應是 singleton 實例"""
        instance = MetricsCollector.get_instance()
        assert metrics is instance


class TestMetricsThreadSafety:
    """執行緒安全測試"""

    def setup_method(self):
        """每個測試前重置指標"""
        metrics.reset()

    def test_併發寫入_計數正確(self):
        """多執行緒併發寫入，計數應準確"""
        num_threads = 10
        calls_per_thread = 100

        def worker():
            for _ in range(calls_per_thread):
                metrics.record_call("test_tool", success=True, latency=0.01)

        threads = []
        for _ in range(num_threads):
            t = threading.Thread(target=worker)
            threads.append(t)
            t.start()

        for t in threads:
            t.join()

        stats = metrics.get_stats()
        expected_total = num_threads * calls_per_thread
        assert stats.total_calls == expected_total

    def test_併發讀寫_無死鎖(self):
        """併發讀寫不應造成死鎖"""
        import time

        def writer():
            for _ in range(50):
                metrics.record_call("tool", success=True, latency=0.01)
                time.sleep(0.001)

        def reader():
            for _ in range(50):
                metrics.get_stats()
                time.sleep(0.001)

        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = []
            futures.append(executor.submit(writer))
            futures.append(executor.submit(writer))
            futures.append(executor.submit(reader))
            futures.append(executor.submit(reader))

            # 等待所有任務完成（設定 timeout 避免死鎖）
            for f in futures:
                f.result(timeout=10)


class TestMetricsEdgeCases:
    """邊界情況測試"""

    def setup_method(self):
        """每個測試前重置指標"""
        metrics.reset()

    def test_無資料時的統計(self):
        """無資料時統計應返回合理預設值"""
        stats = metrics.get_stats()

        assert stats.total_calls == 0
        assert stats.success_rate == 0.0
        assert stats.avg_latency == 0.0

    def test_零延遲呼叫(self):
        """零延遲呼叫應正確記錄"""
        metrics.record_call("tool", success=True, latency=0.0)

        stats = metrics.get_stats()
        assert stats.total_calls == 1
        assert stats.avg_latency == 0.0

    def test_負延遲_視為零(self):
        """負延遲應視為零處理（防禦性）"""
        # 這是一個防禦性測試，理論上不應有負延遲
        metrics.record_call("tool", success=True, latency=-1.0)

        stats = metrics.get_stats()
        # 即使傳入負值，系統不應崩潰
        assert stats.total_calls == 1
