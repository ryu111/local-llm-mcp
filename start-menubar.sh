#!/bin/bash
# Local LLM MCP Menu Bar App 啟動腳本

PROJECT_DIR="/Users/sbu/Desktop/side project/local-llm-mcp"
VENV_DIR="$PROJECT_DIR/.venv"

# 啟動 venv
source "$VENV_DIR/bin/activate"

# 設定環境變數
export PYTHONPATH="$PROJECT_DIR/src"

# 確保目錄存在
mkdir -p ~/.local-llm-mcp

# 切換到專案目錄
cd "$PROJECT_DIR"

# 啟動 Menu Bar App
exec python -m local_llm_mcp.menubar_app
