"""Local LLM MCP Menu Bar App

macOS Menu Bar 應用程式，提供：
- LLM Service 狀態顯示（🔴/🟡/🟢）
- 啟動/停止 LLM Service
- 手動載入模型
- Metrics 監控

架構：
    Menu Bar App → 控制 → LLM Service (HTTP)
                        ↑
    多個 Claude 實例 → MCP Proxy → 連接
"""
import asyncio
import logging
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Optional

import httpx
import rumps
import setproctitle

# === 進程標題常數 ===

# Menu Bar App 的進程標題（用於 setproctitle 和 pgrep）
PROCESS_TITLE_MENUBAR = "Local LLM MCP"

# 設定 Process 名稱（在活動監視器中顯示）
setproctitle.setproctitle(PROCESS_TITLE_MENUBAR)

from .metrics import metrics
from .dashboard import dashboard
from .types import (
    LLM_SERVICE_HOST,
    LLM_SERVICE_PORT,
    LLM_SERVICE_URL,
    ServiceStatus,
)

# === 常數定義 ===

APP_NAME = "Local LLM"

# Menu bar 圖示路徑
ASSETS_DIR = Path(__file__).parent.parent.parent / "assets" / "menubar"
ICON_READY = str(ASSETS_DIR / "running.png")  # 🟢
ICON_COLD = str(ASSETS_DIR / "stopped.png")  # 🔴
ICON_LOADING = str(ASSETS_DIR / "loading.png")  # 🟡

# === Logger 設定 ===

log_dir = Path.home() / ".local-llm-mcp"
log_dir.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(log_dir / "app.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


class LocalLLMMCPApp(rumps.App):
    """Menu Bar 應用程式

    功能：
    - 顯示 LLM Service 狀態
    - 啟動/停止 LLM Service
    - 手動載入模型
    - 查看 Metrics 統計
    """

    def __init__(self):
        super().__init__(
            name=APP_NAME,
            icon=ICON_COLD,
            quit_button=None,  # 自訂退出按鈕
        )

        self._service_process: Optional[subprocess.Popen] = None
        self._current_status: ServiceStatus = ServiceStatus.COLD
        self._status_check_timer: Optional[rumps.Timer] = None
        self._service_available: bool = False
        self._stdout_file = None
        self._stderr_file = None

        # 建立選單項目
        self.menu = [
            rumps.MenuItem("狀態: 🔴 未啟動", callback=None),
            None,  # 分隔線
            rumps.MenuItem("▶️ 啟動 Service", callback=self.toggle_service),
            rumps.MenuItem("🔥 載入模型", callback=self.warmup_model),
            None,  # 分隔線
            rumps.MenuItem("📊 查看統計", callback=self.show_stats),
            rumps.MenuItem("📄 匯出報告", callback=self.export_report),
            None,  # 分隔線
            rumps.MenuItem("📁 開啟資料夾", callback=self.open_folder),
            rumps.MenuItem("📝 查看 Log", callback=self.open_log),
            None,  # 分隔線
            rumps.MenuItem("退出", callback=self.quit_app),
        ]

        logger.info("Menu Bar App 初始化完成")

        # 檢查是否有孤兒 Service
        if self._adopt_orphan_service():
            # 已接管孤兒，不需要啟動新的
            self.menu["▶️ 啟動 Service"].title = "⏹️ 停止 Service"
        else:
            # 沒有孤兒，啟動新的 Service
            self._start_service()
            self.menu["▶️ 啟動 Service"].title = "⏹️ 停止 Service"

        # 啟動狀態檢查定時器
        self._start_status_checker()

    def _close_log_files(self) -> None:
        """關閉 log 檔案控制代碼"""
        if self._stdout_file is not None:
            try:
                self._stdout_file.close()
            except Exception:
                pass
            self._stdout_file = None
        if self._stderr_file is not None:
            try:
                self._stderr_file.close()
            except Exception:
                pass
            self._stderr_file = None

    def _update_status_display(self, status: ServiceStatus, message: str = "") -> None:
        """更新狀態顯示"""
        self._current_status = status

        if status == ServiceStatus.READY:
            self.icon = ICON_READY
            status_text = "🟢 就緒"
        elif status == ServiceStatus.LOADING:
            self.icon = ICON_LOADING
            status_text = "🟡 載入中"
        elif status == ServiceStatus.ERROR:
            self.icon = ICON_COLD
            status_text = f"❌ 錯誤"
        else:  # COLD
            self.icon = ICON_COLD
            status_text = "🔴 待載入"

        self.menu["狀態: 🔴 未啟動"].title = f"狀態: {status_text}"

        # 更新 dashboard
        dashboard.set_server_status(
            status_text,
            self._service_process.pid if self._service_process else None
        )
        if message:
            dashboard.add_log(message)

    def _adopt_orphan_service(self) -> bool:
        """嘗試接管已運行的孤兒 Service

        Returns:
            True 如果發現並接管了孤兒 Service，False 否則
        """
        try:
            # 嘗試連接健康檢查端點
            response = httpx.get(f"{LLM_SERVICE_URL}/health", timeout=2.0)
            if response.status_code == 200:
                logger.info("發現孤兒 Service，已接管")
                self._service_available = True

                # 嘗試取得詳細狀態
                try:
                    status_response = httpx.get(f"{LLM_SERVICE_URL}/status", timeout=2.0)
                    if status_response.status_code == 200:
                        data = status_response.json()
                        status = ServiceStatus(data["status"])
                        self._update_status_display(status, "已接管現有 Service")
                    else:
                        # /status 失敗，但 /health 成功，假設為 COLD
                        logger.warning(f"/status 回應異常 (status_code: {status_response.status_code})")
                        self._update_status_display(ServiceStatus.COLD, "已接管現有 Service（狀態未知）")
                except httpx.TimeoutException:
                    logger.warning("/status 請求超時，假設為 COLD")
                    self._update_status_display(ServiceStatus.COLD, "已接管現有 Service（狀態未知）")
                except Exception as e:
                    logger.warning(f"/status 請求失敗: {e}，假設為 COLD")
                    self._update_status_display(ServiceStatus.COLD, "已接管現有 Service（狀態未知）")

                return True

        except (httpx.ConnectError, httpx.TimeoutException):
            # 預期的連線失敗（沒有孤兒 Service）
            logger.debug("沒有發現孤兒 Service（連線失敗）")
        except Exception as e:
            # 其他非預期錯誤應該記錄
            logger.error(f"檢查孤兒 Service 時發生非預期錯誤: {e}")

        return False

    def _start_status_checker(self) -> None:
        """啟動狀態檢查定時器"""
        @rumps.timer(5)  # 每 5 秒檢查一次
        def check_status(sender):
            self._check_service_status()

        self._status_check_timer = check_status

    def _check_service_status(self) -> None:
        """檢查 Service 狀態（主執行緒安全版本）

        策略：
        1. 背景執行緒執行 HTTP 請求，將結果存入 _pending_status_update
        2. 主執行緒（timer callback）讀取 _pending_status_update 並更新 UI
        """
        # === 檢查進程是否閃退 ===
        if self._service_process is not None:
            return_code = self._service_process.poll()
            if return_code is not None:
                # 進程已終止（閃退）
                logger.warning(f"Service 進程已終止 (return_code: {return_code})")
                self._service_process = None
                self._service_available = False
                self._update_status_display(
                    ServiceStatus.ERROR,
                    f"Service 閃退 (exit: {return_code})"
                )
                self._update_toggle_button_title()
                return
        # === 檢查進程結束 ===

        # 處理上次背景執行緒的結果（如果有）
        if hasattr(self, '_pending_status_update'):
            status, available, error_msg = self._pending_status_update
            delattr(self, '_pending_status_update')

            if status is not None and self._current_status != status:
                self._update_status_display(status, error_msg or "")
            self._service_available = available

        # 啟動新的背景檢查（不阻塞主執行緒）
        def check_in_background():
            """在背景執行緒執行 HTTP 請求，結果存入 _pending_status_update"""
            try:
                response = httpx.get(
                    f"{LLM_SERVICE_URL}/status",
                    timeout=2.0,
                )
                if response.status_code == 200:
                    data = response.json()
                    status = ServiceStatus(data["status"])
                    # 儲存結果，下次 timer 觸發時由主執行緒處理
                    self._pending_status_update = (status, True, None)
                    return

            except Exception as e:
                logger.debug(f"狀態檢查失敗: {e}")

            # Service 不可用
            if self._current_status not in (ServiceStatus.COLD, ServiceStatus.ERROR):
                self._pending_status_update = (ServiceStatus.ERROR, False, "Service 連線失敗")
            else:
                self._pending_status_update = (None, False, None)

        threading.Thread(target=check_in_background, daemon=True).start()

    def _update_toggle_button_title(self) -> None:
        """更新啟動/停止按鈕的標題"""
        # 尋找現有按鈕（可能是 "▶️ 啟動 Service" 或 "⏹️ 停止 Service"）
        start_button = self.menu.get("▶️ 啟動 Service")
        stop_button = self.menu.get("⏹️ 停止 Service")

        # 同時檢查 _service_process 和 _service_available
        if self._service_process is None and not self._service_available:
            # 沒有任何服務可用，顯示「啟動」
            if stop_button:
                stop_button.title = "▶️ 啟動 Service"
        else:
            # 有服務運行中（自己啟動的或孤兒），顯示「停止」
            if start_button:
                start_button.title = "⏹️ 停止 Service"

    @rumps.clicked("▶️ 啟動 Service")
    def toggle_service(self, sender) -> None:
        """啟動或停止 Service"""
        # 判斷是否需要停止（不只看 _service_process，也看 _service_available）
        if self._service_process is not None or self._service_available:
            self._stop_service()
            sender.title = "▶️ 啟動 Service"
        else:
            self._start_service()
            sender.title = "⏹️ 停止 Service"

    def _start_service(self) -> None:
        """啟動 LLM Service"""
        # 先檢查 Service 是否已在運行
        try:
            response = httpx.get(f"{LLM_SERVICE_URL}/health", timeout=1.0)
            if response.status_code == 200:
                logger.info("LLM Service 已在運行，跳過啟動")
                self._update_status_display(ServiceStatus.COLD, "Service 已運行（模型未載入）")
                # 標記為已連接（即使不是我們啟動的）
                self._service_available = True
                return
        except Exception:
            pass

        self._update_status_display(ServiceStatus.LOADING, "啟動 Service 中...")

        def run_service():
            try:
                # 取得專案路徑
                project_dir = Path(__file__).parent.parent.parent

                # 準備 log 檔案
                service_log_dir = Path.home() / ".local-llm-mcp"
                service_log_dir.mkdir(parents=True, exist_ok=True)
                service_stdout_log = service_log_dir / "service_stdout.log"
                service_stderr_log = service_log_dir / "service_stderr.log"

                try:
                    # 開啟 log 檔案（追加模式）
                    self._stdout_file = open(service_stdout_log, "a")
                    self._stderr_file = open(service_stderr_log, "a")

                    # 啟動 LLM Service
                    # 重定向 stdout/stderr 到 log 檔案以便診斷閃退問題
                    self._service_process = subprocess.Popen(
                        [
                            sys.executable,
                            "-m",
                            "local_llm_mcp.llm_service",
                        ],
                        cwd=str(project_dir),
                        env={
                            **os.environ,
                            "PYTHONPATH": str(project_dir / "src"),
                        },
                        stdout=self._stdout_file,
                        stderr=self._stderr_file,
                    )

                    logger.info(f"LLM Service 已啟動 (PID: {self._service_process.pid})")

                    # 等待 Service 啟動
                    import time
                    for _ in range(10):  # 最多等 10 秒
                        time.sleep(1)
                        try:
                            response = httpx.get(f"{LLM_SERVICE_URL}/health", timeout=1.0)
                            if response.status_code == 200:
                                self._update_status_display(ServiceStatus.COLD, "Service 已啟動（模型未載入）")
                                return
                        except Exception:
                            pass

                    self._update_status_display(ServiceStatus.ERROR, "Service 啟動超時")

                finally:
                    # 子進程啟動後，父進程可以安全關閉檔案控制代碼
                    self._close_log_files()

            except Exception as e:
                logger.error(f"啟動 Service 失敗: {e}")
                self._update_status_display(ServiceStatus.ERROR, f"啟動失敗: {e}")
                self._close_log_files()

        threading.Thread(target=run_service, daemon=True).start()

    def _stop_service(self) -> None:
        """停止 LLM Service（包括孤兒 Service）"""
        # 先嘗試透過 HTTP API 優雅關閉
        api_shutdown_success = False
        try:
            response = httpx.post(f"{LLM_SERVICE_URL}/shutdown", timeout=2.0)
            if response.status_code == 200:
                logger.info("已透過 API 關閉 Service")
                api_shutdown_success = True
        except Exception as e:
            logger.warning(f"API 關閉失敗: {e}")

        # 如果透過 API 關閉成功，確認服務真的停止
        if api_shutdown_success:
            import time
            for _ in range(5):  # 最多等 5 秒
                time.sleep(1)
                try:
                    httpx.get(f"{LLM_SERVICE_URL}/health", timeout=1.0)
                except Exception:
                    # 連線失敗表示服務已停止
                    logger.info("確認 Service 已完全停止")
                    break
            else:
                logger.warning("Service 關閉後仍可連接，可能未完全停止")

        # 如果有進程引用，等待並強制終止
        if self._service_process:
            try:
                self._service_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                logger.warning("進程未在 5 秒內結束，強制終止")
                self._service_process.kill()
            self._service_process = None

        # 關閉 log 檔案
        self._close_log_files()

        self._service_available = False
        self._update_status_display(ServiceStatus.COLD, "Service 已停止")

    @rumps.clicked("🔥 載入模型")
    def warmup_model(self, _) -> None:
        """手動載入模型"""
        if self._current_status == ServiceStatus.READY:
            rumps.alert(
                title="模型已載入",
                message="模型已經載入完成，無需重複載入。",
                ok="確定",
            )
            return

        if self._current_status == ServiceStatus.LOADING:
            rumps.alert(
                title="載入中",
                message="模型正在載入中，請稍候...",
                ok="確定",
            )
            return

        # 檢查 Service 是否可用
        try:
            response = httpx.get(f"{LLM_SERVICE_URL}/health", timeout=2.0)
            if response.status_code != 200:
                raise Exception("Health check failed")
        except Exception:
            rumps.alert(
                title="Service 未啟動",
                message="無法連接到 LLM Service，請先啟動 Service。",
                ok="確定",
            )
            return

        self._update_status_display(ServiceStatus.LOADING, "載入模型中...")

        def do_warmup():
            try:
                response = httpx.post(
                    f"{LLM_SERVICE_URL}/warmup",
                    timeout=120.0,  # 模型載入可能需要較長時間
                )
                if response.status_code == 200:
                    data = response.json()
                    if data["model_loaded"]:
                        self._update_status_display(ServiceStatus.READY, "模型載入完成")
                        rumps.notification(
                            title=APP_NAME,
                            subtitle="模型已就緒",
                            message="現在可以使用 LLM 功能了！",
                        )
                    else:
                        self._update_status_display(
                            ServiceStatus.ERROR,
                            f"模型載入失敗: {data.get('error_message', '未知錯誤')}"
                        )
                else:
                    self._update_status_display(ServiceStatus.ERROR, "模型載入請求失敗")

            except Exception as e:
                logger.error(f"模型載入失敗: {e}")
                self._update_status_display(ServiceStatus.ERROR, f"載入失敗: {e}")

        threading.Thread(target=do_warmup, daemon=True).start()

    @rumps.clicked("📊 查看統計")
    def show_stats(self, _) -> None:
        """顯示 Metrics 統計"""
        stats = metrics.get_stats()
        per_tool = metrics.get_per_tool_stats()

        # 建立統計訊息
        message = (
            f"總呼叫次數: {stats.total_calls}\n"
            f"成功率: {stats.success_rate:.1%}\n"
            f"平均延遲: {stats.avg_latency:.2f}s\n"
            f"\n個別工具:"
        )

        for tool_name, tool_stats in per_tool.items():
            message += f"\n  • {tool_name}: {tool_stats.total_calls} 次 ({tool_stats.success_rate:.0%})"

        if not per_tool:
            message += "\n  （尚無記錄）"

        rumps.alert(
            title="MCP 工具統計",
            message=message,
            ok="確定",
        )

    @rumps.clicked("📄 匯出報告")
    def export_report(self, _) -> None:
        """匯出成果報告"""
        report = metrics.export_report()

        # 保存到檔案
        report_file = Path.home() / ".local-llm-mcp" / "report.txt"
        report_file.write_text(report, encoding="utf-8")

        # 用預設編輯器開啟
        subprocess.run(["open", str(report_file)], check=False)

        rumps.notification(
            title=APP_NAME,
            subtitle="報告已匯出",
            message=f"已保存到: {report_file}",
        )

    @rumps.clicked("📁 開啟資料夾")
    def open_folder(self, _) -> None:
        """開啟資料夾"""
        folder = Path.home() / ".local-llm-mcp"
        folder.mkdir(parents=True, exist_ok=True)
        subprocess.run(["open", str(folder)], check=False)

    @rumps.clicked("📝 查看 Log")
    def open_log(self, _) -> None:
        """開啟 Log 檔案"""
        log_file = Path.home() / ".local-llm-mcp" / "app.log"
        if log_file.exists():
            subprocess.run(["open", str(log_file)], check=False)
        else:
            rumps.alert(
                title="Log 檔案",
                message="Log 檔案尚未建立",
                ok="確定",
            )

    @rumps.clicked("退出")
    def quit_app(self, _) -> None:
        """退出應用程式"""
        # 同時檢查 _service_process 和 _service_available
        if self._service_process or self._service_available:
            response = rumps.alert(
                title="退出確認",
                message="是否同時停止 LLM Service？",
                ok="停止並退出",
                cancel="僅退出（Service 繼續運行）",
            )
            if response == 1:  # OK
                self._stop_service()

        rumps.quit_application()


def _kill_existing_instances() -> int:
    """終止所有現有的 Menu Bar App 實例（除了自己）

    Returns:
        被終止的進程數量
    """
    current_pid = os.getpid()
    killed_count = 0

    try:
        # 使用 pgrep -x 精確匹配進程標題，避免誤殺 Proxy
        # -x: 只匹配完整進程標題（不會匹配 "Local LLM MCP Proxy"）
        result = subprocess.run(
            ["pgrep", "-x", PROCESS_TITLE_MENUBAR],
            capture_output=True,
            text=True,
            timeout=5
        )

        if result.returncode == 0:
            pids = [int(p) for p in result.stdout.strip().split('\n') if p]
            for pid in pids:
                if pid != current_pid:
                    try:
                        os.kill(pid, signal.SIGTERM)
                        logger.info(f"終止舊的 Menu Bar App 實例 (PID: {pid})")
                        killed_count += 1
                    except OSError as e:
                        # 進程可能已經結束或無權限終止
                        logger.debug(f"無法終止 PID {pid}: {e}")

            # 等待進程實際結束（最多 5 秒）
            if killed_count > 0:
                for _ in range(10):
                    result = subprocess.run(
                        ["pgrep", "-x", PROCESS_TITLE_MENUBAR],
                        capture_output=True,
                        text=True,
                        timeout=2
                    )
                    remaining = [int(p) for p in result.stdout.strip().split('\n') if p and int(p) != current_pid]
                    if not remaining:
                        logger.info("所有舊實例已完全終止")
                        break
                    time.sleep(0.5)
                else:
                    logger.warning(f"部分舊實例未在 5 秒內結束")

    except subprocess.TimeoutExpired:
        logger.warning("pgrep 執行超時")
    except Exception as e:
        logger.warning(f"清理舊實例時發生錯誤: {e}")

    return killed_count


def _cleanup_orphan_pid_file() -> None:
    """清理可能存在的孤兒 PID 檔案"""
    pid_file = Path.home() / ".local-llm-mcp" / "menubar.pid"
    lock_file = Path.home() / ".local-llm-mcp" / "menubar.lock"

    try:
        # 如果 PID 檔案存在，檢查進程是否還活著
        if pid_file.exists():
            old_pid = int(pid_file.read_text().strip())
            try:
                # 使用 signal 0 檢查進程是否存在（不發送信號）
                os.kill(old_pid, 0)
                logger.debug(f"PID {old_pid} 仍在運行，不清理")
            except OSError:
                # 進程不存在，清理孤兒檔案
                pid_file.unlink()
                logger.info(f"已清理孤兒 PID 檔案 (PID: {old_pid})")

        # 清理可能存在的空鎖檔案
        if lock_file.exists() and lock_file.stat().st_size == 0:
            lock_file.unlink()
            logger.info("已清理空鎖檔案")

    except Exception as e:
        logger.debug(f"清理孤兒檔案時發生錯誤: {e}")


def _check_singleton() -> bool:
    """檢查是否已有實例在運行（使用文件鎖）

    Returns:
        True 如果可以啟動（沒有其他實例），False 否則
    """
    import fcntl

    lock_file = Path.home() / ".local-llm-mcp" / "menubar.lock"
    pid_file = Path.home() / ".local-llm-mcp" / "menubar.pid"

    # 確保目錄存在
    lock_file.parent.mkdir(parents=True, exist_ok=True)

    # 開啟鎖文件（如果不存在則創建）
    # 使用全域變數保持文件開啟狀態
    global _singleton_lock_fd
    _singleton_lock_fd = open(lock_file, "w")

    try:
        # 嘗試取得排他鎖（非阻塞）
        fcntl.flock(_singleton_lock_fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (IOError, OSError):
        # 無法取得鎖，表示有其他實例
        logger.warning("另一個 Menu Bar App 實例已在運行（無法取得鎖）")
        _singleton_lock_fd.close()
        return False

    # 成功取得鎖，寫入 PID
    pid_file.write_text(str(os.getpid()))
    logger.info(f"單例鎖取得成功 (PID: {os.getpid()})")

    return True


def main():
    """啟動 Menu Bar App"""
    # 確保目錄存在
    (Path.home() / ".local-llm-mcp").mkdir(parents=True, exist_ok=True)

    # 清理舊實例（新增）
    killed = _kill_existing_instances()
    if killed > 0:
        logger.info(f"已清理 {killed} 個舊的 Menu Bar App 實例")

    # 清理孤兒 PID 檔案（新增）
    _cleanup_orphan_pid_file()

    # 單例檢查（保留作為雙重保險）
    if not _check_singleton():
        logger.info("Menu Bar App 已在運行，退出")
        sys.exit(0)

    # 建立 app
    app = LocalLLMMCPApp()

    # 啟動 dashboard（會佔用 terminal）
    dashboard_thread = threading.Thread(target=dashboard.run, daemon=True)
    dashboard_thread.start()

    # 主執行緒運行 rumps app
    app.run()


if __name__ == "__main__":
    main()
