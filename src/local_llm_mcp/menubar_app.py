"""Local LLM MCP Menu Bar App

macOS Menu Bar 應用程式，提供：
- MCP Server 狀態顯示
- Metrics 監控
- 啟動/停止控制
"""
import logging
import os
import subprocess
import sys
import threading
from pathlib import Path

import rumps
import setproctitle

# 設定 Process 名稱（在活動監視器中顯示）
setproctitle.setproctitle("Local LLM MCP")

from .metrics import metrics
from .dashboard import dashboard

# === 常數定義 ===

APP_NAME = "Local LLM MCP"

# Menu bar 圖示路徑
ASSETS_DIR = Path(__file__).parent.parent.parent / "assets" / "menubar"
ICON_RUNNING = str(ASSETS_DIR / "running.png")
ICON_STOPPED = str(ASSETS_DIR / "stopped.png")
ICON_LOADING = str(ASSETS_DIR / "loading.png")

# === Logger 設定 ===

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(Path.home() / ".local-llm-mcp" / "app.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


class LocalLLMMCPApp(rumps.App):
    """Menu Bar 應用程式

    功能：
    - 顯示 MCP Server 狀態
    - 查看 Metrics 統計
    - 啟動/停止 Server
    - 匯出成果報告
    """

    def __init__(self):
        super().__init__(
            name=APP_NAME,
            icon=ICON_STOPPED,
            quit_button=None,  # 自訂退出按鈕
        )

        self._server_process: subprocess.Popen | None = None
        self._server_thread: threading.Thread | None = None

        # 建立選單項目
        self.menu = [
            rumps.MenuItem("狀態: 未啟動", callback=None),
            None,  # 分隔線
            rumps.MenuItem("📊 查看統計", callback=self.show_stats),
            rumps.MenuItem("📄 匯出報告", callback=self.export_report),
            None,  # 分隔線
            rumps.MenuItem("▶️ 啟動 Server", callback=self.toggle_server),
            rumps.MenuItem("🔄 重新啟動", callback=self.restart_server),
            None,  # 分隔線
            rumps.MenuItem("📁 開啟 Metrics 資料夾", callback=self.open_metrics_folder),
            rumps.MenuItem("📝 查看 Log", callback=self.open_log),
            None,  # 分隔線
            rumps.MenuItem("退出", callback=self.quit_app),
        ]

        logger.info("Menu Bar App 初始化完成")

        # 預設自動啟動 Server
        self._start_server()
        self.menu["▶️ 啟動 Server"].title = "⏹️ 停止 Server"

    def _update_status(self, status: str, icon_path: str) -> None:
        """更新狀態顯示"""
        self.icon = icon_path
        self.menu["狀態: 未啟動"].title = f"狀態: {status}"
        # 同步更新 dashboard
        dashboard.set_server_status(status, self._server_process.pid if self._server_process else None)
        dashboard.add_log(f"狀態變更: {status}")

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

    @rumps.clicked("▶️ 啟動 Server")
    def toggle_server(self, sender) -> None:
        """啟動或停止 Server"""
        if self._server_process is None:
            self._start_server()
            sender.title = "⏹️ 停止 Server"
        else:
            self._stop_server()
            sender.title = "▶️ 啟動 Server"

    def _start_server(self) -> None:
        """啟動 MCP Server"""
        self._update_status("啟動中...", ICON_LOADING)

        def run_server():
            try:
                # 取得專案路徑
                project_dir = Path(__file__).parent.parent.parent

                # 啟動 server
                self._server_process = subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "local_llm_mcp.server",
                    ],
                    cwd=str(project_dir),
                    env={
                        **os.environ,
                        "PYTHONPATH": str(project_dir / "src"),
                    },
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )

                self._update_status("運行中", ICON_RUNNING)
                logger.info("MCP Server 已啟動")

                # 等待 process 結束
                self._server_process.wait()

            except Exception as e:
                logger.error(f"啟動 Server 失敗: {e}")
                self._update_status(f"錯誤: {e}", ICON_STOPPED)
            finally:
                self._server_process = None
                self._update_status("已停止", ICON_STOPPED)

        self._server_thread = threading.Thread(target=run_server, daemon=True)
        self._server_thread.start()

    def _stop_server(self) -> None:
        """停止 MCP Server"""
        if self._server_process:
            self._server_process.terminate()
            self._server_process.wait(timeout=5)
            self._server_process = None
            logger.info("MCP Server 已停止")

        self._update_status("已停止", ICON_STOPPED)

    @rumps.clicked("🔄 重新啟動")
    def restart_server(self, _) -> None:
        """重新啟動 Server"""
        self._stop_server()
        self._start_server()
        self.menu["▶️ 啟動 Server"].title = "⏹️ 停止 Server"

    @rumps.clicked("📁 開啟 Metrics 資料夾")
    def open_metrics_folder(self, _) -> None:
        """開啟 Metrics 資料夾"""
        metrics_dir = Path.home() / ".local-llm-mcp"
        metrics_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(["open", str(metrics_dir)], check=False)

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
        self._stop_server()
        rumps.quit_application()


def main():
    """啟動 Menu Bar App"""
    # 確保目錄存在
    (Path.home() / ".local-llm-mcp").mkdir(parents=True, exist_ok=True)

    # 在背景執行 menu bar app
    app = LocalLLMMCPApp()

    # 啟動 dashboard（會佔用 terminal）
    dashboard_thread = threading.Thread(target=dashboard.run, daemon=True)
    dashboard_thread.start()

    # 主執行緒運行 rumps app
    app.run()


if __name__ == "__main__":
    main()
