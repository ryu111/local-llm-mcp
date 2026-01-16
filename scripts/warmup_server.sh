#!/bin/bash
# 預熱 LLM Server - 觸發模型載入

echo "🔥 開始預熱 LLM Server..."
echo "（第一次載入 20GB 模型可能需要 10-15 分鐘）"
echo ""

# 等待 server 完成配置載入
echo "⏳ 等待 server 準備就緒..."
sleep 30

echo ""
echo "📡 發送預熱請求..."
echo "開始時間: $(date '+%H:%M:%S')"
echo ""

# 發送簡單請求，timeout 設為 20 分鐘
START_TIME=$(date +%s)

curl -s -m 1200 -X POST http://127.0.0.1:1234/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "mlx-community/IQuest-Coder-V1-40B-Instruct-4bit",
    "messages": [{"role": "user", "content": "Hi"}],
    "max_tokens": 3,
    "temperature": 0.1
  }' > /tmp/warmup_response.json 2>&1

END_TIME=$(date +%s)
ELAPSED=$((END_TIME - START_TIME))

echo ""
echo "⏱️  耗時: ${ELAPSED} 秒 ($(($ELAPSED / 60)) 分鐘)"
echo "結束時間: $(date '+%H:%M:%S')"
echo ""

if [ $? -eq 0 ]; then
    echo "✅ 預熱成功！"
    echo ""
    echo "回應內容:"
    cat /tmp/warmup_response.json | jq -r '.choices[0].message.content // "N/A"' 2>/dev/null || cat /tmp/warmup_response.json
else
    echo "❌ 預熱失敗"
    cat /tmp/warmup_response.json
fi

echo ""
echo "🎯 Server 現在已就緒，後續請求將會快很多（< 10 秒）"
