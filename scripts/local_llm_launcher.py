#!/usr/bin/env python3
"""Local LLM Server 啟動器

設置進程名稱並啟動 MLX LLM Server。
"""
import os
import sys

# 設置進程名稱（必須在其他 import 之前）
try:
    import setproctitle
    setproctitle.setproctitle("Local LLM Server")
except ImportError:
    pass

def main():
    # 模型路徑 - IQuest-Coder-V1-40B-Instruct-4bit
    model_path = os.path.expanduser(
        "~/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit"
    )
    port = 1234

    # 檢查模型
    if not os.path.isdir(model_path):
        print(f"錯誤：模型路徑不存在: {model_path}")
        sys.exit(1)

    print(f"啟動 Local LLM Server...")
    print(f"模型: {model_path}")
    print(f"端口: {port}")

    # 啟動 server（優化參數）
    from mlx_lm.server import main as server_main
    sys.argv = [
        "mlx_lm.server",
        "--model", model_path,
        "--port", str(port),
        "--host", "127.0.0.1",
        "--max-tokens", "4096",          # 增加最大 token 數
        "--trust-remote-code",           # 信任遠程代碼
        "--log-level", "DEBUG",          # 日誌級別（DEBUG 查看詳細載入過程）
        "--temp", "0.7",                 # 預設溫度
        "--top-p", "0.95",               # nucleus sampling
    ]
    server_main()

if __name__ == "__main__":
    main()
