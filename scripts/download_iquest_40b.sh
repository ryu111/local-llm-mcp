#!/bin/bash
# 下載 IQuest-Coder-40B-Instruct-4bit 模型
# 顯示進度並在完成時通知

set -e

MODEL_NAME="IQuest-Coder-V1-40B-Instruct-4bit"
MODEL_REPO="mlx-community/IQuest-Coder-V1-40B-Instruct-4bit"
MODEL_DIR="$HOME/.cache/huggingface/mlx-models/$MODEL_NAME"

echo "=================================================="
echo "📥 下載 IQuest-Coder-40B-Instruct-4bit"
echo "=================================================="
echo "Repository: $MODEL_REPO"
echo "目標路徑: $MODEL_DIR"
echo "預估大小: ~25 GB"
echo "預估時間: 10-15 分鐘（依網速而定）"
echo "=================================================="
echo ""

# 檢查是否已下載
if [ -d "$MODEL_DIR" ] && [ -f "$MODEL_DIR/config.json" ]; then
    echo "✅ 模型已存在於: $MODEL_DIR"
    echo ""
    echo "如需重新下載，請先刪除目錄："
    echo "rm -rf \"$MODEL_DIR\""
    exit 0
fi

# 檢查 huggingface-cli
if ! command -v huggingface-cli &> /dev/null; then
    echo "❌ huggingface-cli 未安裝"
    echo ""
    echo "安裝方法："
    echo "pip install -U huggingface-hub"
    exit 1
fi

# 創建目標目錄
mkdir -p "$MODEL_DIR"

echo "⏳ 開始下載..."
echo "（進度會顯示在下方）"
echo ""

# 下載模型（顯示進度）
huggingface-cli download \
    "$MODEL_REPO" \
    --local-dir "$MODEL_DIR" \
    --local-dir-use-symlinks False \
    2>&1 | while IFS= read -r line; do
        echo "$(date '+%H:%M:%S') | $line"
    done

echo ""
echo "=================================================="
echo "✅ 下載完成！"
echo "=================================================="
echo "模型位置: $MODEL_DIR"
echo "模型大小: $(du -sh "$MODEL_DIR" | cut -f1)"
echo ""

# 驗證下載
if [ -f "$MODEL_DIR/config.json" ]; then
    echo "✅ 驗證成功：config.json 存在"
else
    echo "❌ 驗證失敗：找不到 config.json"
    exit 1
fi

echo ""
echo "=================================================="
echo "🎉 模型下載完成並驗證通過！"
echo "=================================================="
echo ""
echo "下一步："
echo "1. 更新 local_llm_launcher.py 使用新模型"
echo "2. 或執行測試腳本："
echo "   ./test_latest_model.sh"
echo ""
