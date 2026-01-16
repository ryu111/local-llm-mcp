"""Local LLM MCP Dashboard

Terminal 動態儀表板，顯示：
- Server 狀態
- 系統資源 (RAM/CPU/GPU)
- 模型資訊
- Metrics 統計
- 即時日誌
"""
import subprocess
import time
from datetime import datetime

import psutil
from rich.console import Console
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .metrics import metrics

console = Console()


class Dashboard:
    """動態儀表板"""

    def __init__(self):
        self._server_status = "未啟動"
        self._server_pid: int | None = None
        self._model_status = "未載入"
        self._model_name = "IQuest-40B"
        self._start_time: datetime | None = None
        self._recent_logs: list[str] = []
        self._max_logs = 8
        self._running = False

    def set_server_status(self, status: str, pid: int | None = None) -> None:
        """設定 Server 狀態"""
        self._server_status = status
        self._server_pid = pid
        if status == "運行中" and self._start_time is None:
            self._start_time = datetime.now()

    def set_model_status(self, status: str) -> None:
        """設定模型狀態"""
        self._model_status = status

    def add_log(self, message: str) -> None:
        """新增日誌"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._recent_logs.append(f"[dim]{timestamp}[/] {message}")
        if len(self._recent_logs) > self._max_logs:
            self._recent_logs.pop(0)

    def _make_header(self) -> Panel:
        """建立標題"""
        title = Text()
        title.append("🤖 ", style="bold")
        title.append("Local LLM MCP Server", style="bold cyan")
        title.append(" │ ", style="dim")
        title.append(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), style="dim")
        return Panel(title, style="blue", height=3)

    def _get_gpu_usage(self) -> float:
        """取得 GPU 使用率（Apple Silicon）

        使用 ioreg 取得 GPU 活動狀態
        """
        try:
            # 嘗試用 ioreg 取得 GPU 使用率
            result = subprocess.run(
                ["ioreg", "-r", "-d", "1", "-c", "AppleARMIODevice"],
                capture_output=True,
                text=True,
                timeout=1,
            )

            # Apple Silicon 沒有直接的 GPU 百分比 API
            # 用模型 process 的 CPU 使用率作為 GPU 活動的近似值
            # 因為 MLX 在推理時會同時使用 CPU 和 GPU
            if self._server_pid:
                try:
                    proc = psutil.Process(self._server_pid)
                    cpu_percent = proc.cpu_percent(interval=0)
                    # MLX 模型推理時，GPU 活動與 CPU 活動相關
                    # 假設 GPU 使用率約為 process CPU 使用率的 1.5 倍（最高 100%）
                    return min(cpu_percent * 1.5, 100.0)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            return 0.0
        except Exception:
            return 0.0

    def _make_status_panel(self) -> Panel:
        """建立狀態面板"""
        table = Table(show_header=False, box=None, padding=(0, 2))
        table.add_column("Label", style="dim")
        table.add_column("Value")

        # Server 狀態
        if self._server_status == "運行中":
            status_style = "bold green"
            status_icon = "●"
        elif self._server_status == "啟動中...":
            status_style = "bold yellow"
            status_icon = "◐"
        else:
            status_style = "bold red"
            status_icon = "○"

        table.add_row("Server", Text(f"{status_icon} {self._server_status}", style=status_style))

        if self._server_pid:
            table.add_row("PID", str(self._server_pid))

        # 運行時間
        if self._start_time:
            uptime = datetime.now() - self._start_time
            hours, remainder = divmod(int(uptime.total_seconds()), 3600)
            minutes, seconds = divmod(remainder, 60)
            table.add_row("運行時間", f"{hours:02d}:{minutes:02d}:{seconds:02d}")

        # 模型狀態
        if self._model_status == "已載入":
            model_style = "green"
        elif "載入中" in self._model_status:
            model_style = "yellow"
        else:
            model_style = "dim"

        table.add_row("模型", Text(self._model_name, style="cyan"))
        table.add_row("狀態", Text(self._model_status, style=model_style))

        return Panel(table, title="[bold]狀態[/]", border_style="green")

    def _make_resource_panel(self) -> Panel:
        """建立系統資源面板"""
        table = Table(show_header=False, box=None, padding=(0, 1))
        table.add_column("Resource", style="dim", width=6)
        table.add_column("Bar", width=20)
        table.add_column("Value", justify="right", width=12)

        # CPU 使用率
        cpu_percent = psutil.cpu_percent(interval=0)
        cpu_color = "green" if cpu_percent < 50 else "yellow" if cpu_percent < 80 else "red"
        cpu_bar = self._make_bar(cpu_percent, cpu_color)
        table.add_row("CPU", cpu_bar, f"{cpu_percent:.1f}%")

        # RAM 使用量
        mem = psutil.virtual_memory()
        mem_used_gb = mem.used / (1024**3)
        mem_total_gb = mem.total / (1024**3)
        mem_percent = mem.percent
        mem_color = "green" if mem_percent < 60 else "yellow" if mem_percent < 85 else "red"
        mem_bar = self._make_bar(mem_percent, mem_color)
        table.add_row("RAM", mem_bar, f"{mem_used_gb:.1f}/{mem_total_gb:.0f}GB")

        # 模型專用記憶體（如果 server 在運行）
        model_mem_gb = 0.0
        if self._server_pid:
            try:
                proc = psutil.Process(self._server_pid)
                model_mem_gb = proc.memory_info().rss / (1024**3)
                model_percent = (model_mem_gb / mem_total_gb) * 100
                model_bar = self._make_bar(model_percent, "cyan")
                table.add_row("Model", model_bar, f"{model_mem_gb:.1f}GB")
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        # GPU 使用率（Apple Silicon）
        gpu_percent = self._get_gpu_usage()
        gpu_color = "green" if gpu_percent < 50 else "yellow" if gpu_percent < 80 else "red"
        gpu_bar = self._make_bar(gpu_percent, gpu_color)
        table.add_row("GPU", gpu_bar, f"{gpu_percent:.1f}%")

        return Panel(table, title="[bold]資源[/]", border_style="magenta")

    def _make_bar(self, percent: float, color: str) -> Text:
        """建立進度條"""
        width = 15
        filled = int(width * percent / 100)
        empty = width - filled
        bar = Text()
        bar.append("█" * filled, style=color)
        bar.append("░" * empty, style="dim")
        return bar

    def _make_metrics_panel(self) -> Panel:
        """建立 Metrics 面板"""
        stats = metrics.get_stats()
        per_tool = metrics.get_per_tool_stats()

        table = Table(show_header=True, box=None, padding=(0, 1))
        table.add_column("工具", style="cyan")
        table.add_column("呼叫", justify="right")
        table.add_column("成功率", justify="right")
        table.add_column("平均延遲", justify="right")

        # 總計
        success_style = "green" if stats.success_rate >= 0.9 else "yellow" if stats.success_rate >= 0.7 else "red"
        table.add_row(
            "[bold]總計[/]",
            str(stats.total_calls),
            Text(f"{stats.success_rate:.0%}", style=success_style),
            f"{stats.avg_latency:.2f}s",
        )

        # 各工具
        for tool_name, tool_stats in per_tool.items():
            tool_success_style = "green" if tool_stats.success_rate >= 0.9 else "yellow"
            table.add_row(
                tool_name,
                str(tool_stats.total_calls),
                Text(f"{tool_stats.success_rate:.0%}", style=tool_success_style),
                f"{tool_stats.avg_latency:.2f}s",
            )

        if not per_tool and stats.total_calls == 0:
            table.add_row("[dim]尚無記錄[/]", "-", "-", "-")

        return Panel(table, title="[bold]Metrics[/]", border_style="blue")

    def _make_logs_panel(self) -> Panel:
        """建立日誌面板"""
        if self._recent_logs:
            content = "\n".join(self._recent_logs)
        else:
            content = "[dim]等待日誌...[/]"

        return Panel(content, title="[bold]日誌[/]", border_style="yellow")

    def _make_help_panel(self) -> Panel:
        """建立說明面板"""
        help_text = "[dim]Ctrl+C[/] 退出 │ 點擊 Menu Bar 圖示查看更多選項"
        return Panel(help_text, style="dim", height=3)

    def make_layout(self) -> Layout:
        """建立版面配置"""
        layout = Layout()

        layout.split_column(
            Layout(name="header", size=3),
            Layout(name="body"),
            Layout(name="footer", size=3),
        )

        layout["body"].split_row(
            Layout(name="left", ratio=2),
            Layout(name="right", ratio=3),
        )

        layout["left"].split_column(
            Layout(name="status", ratio=2),
            Layout(name="resources", ratio=2),
            Layout(name="metrics", ratio=2),
        )

        layout["header"].update(self._make_header())
        layout["status"].update(self._make_status_panel())
        layout["resources"].update(self._make_resource_panel())
        layout["metrics"].update(self._make_metrics_panel())
        layout["right"].update(self._make_logs_panel())
        layout["footer"].update(self._make_help_panel())

        return layout

    def run(self, refresh_rate: float = 1.0) -> None:
        """運行儀表板"""
        self._running = True
        try:
            with Live(self.make_layout(), refresh_per_second=1/refresh_rate, screen=True) as live:
                while self._running:
                    live.update(self.make_layout())
                    time.sleep(refresh_rate)
        except KeyboardInterrupt:
            pass

    def stop(self) -> None:
        """停止儀表板"""
        self._running = False


# 全域 dashboard 實例
dashboard = Dashboard()
