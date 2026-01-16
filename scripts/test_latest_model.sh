#!/bin/bash
# 快速測試 2026 年最新 MLX 模型
# IQuest-Coder-V1-40B-Instruct-4bit

set -e

echo "="
echo "="
echo "🚀 測試 2026 年最新程式碼模型"
echo "   模型: IQuest-Coder-V1-40B-Instruct-4bit"
echo "   發布日期: 2026-01-01"
echo "   效能: SWE-Bench 76.2% (SOTA)"
echo "="
echo "="

# 檢查 mlx-lm
if ! python3 -c "import mlx_lm" 2>/dev/null; then
    echo "❌ mlx-lm 未安裝"
    echo "   執行: pip install mlx-lm"
    exit 1
fi

echo ""
echo "📥 下載模型（首次約需 10-15 分鐘，~25GB）"
echo "   位置: ~/.cache/huggingface/hub/"
echo ""

# 使用 mlx_lm.generate 自動下載並測試
python3 << 'PYTHON'
import asyncio
import time
from mlx_lm import load, generate

print("載入模型...")
start = time.time()

model, tokenizer = load("mlx-community/IQuest-Coder-V1-40B-Instruct-4bit")
load_time = time.time() - start

print(f"✅ 模型載入完成（{load_time:.1f}秒）\n")

# 測試 prompts
tests = [
    "Write a Python function to implement binary search",
    "Explain this code: def fibonacci(n): return n if n <= 1 else fibonacci(n-1) + fibonacci(n-2)",
    "What is the time complexity of bubble sort?",
]

print("=" * 60)
print("🧪 效能測試")
print("=" * 60)

for i, prompt in enumerate(tests, 1):
    print(f"\n{i}. Prompt: {prompt[:50]}...")
    print("-" * 60)

    start = time.time()
    response = generate(
        model,
        tokenizer,
        prompt=prompt,
        max_tokens=200,
        verbose=False,
    )
    elapsed = time.time() - start

    tokens = len(response.split())
    speed = tokens / elapsed if elapsed > 0 else 0

    print(f"時間: {elapsed:.2f}s | Token: {tokens} | 速度: {speed:.1f} tok/s")
    print(f"\n回應:\n{response[:300]}...")
    print()

print("=" * 60)
print("✅ 測試完成！")
print("=" * 60)
print("\n如果效能滿意，可以更新 local_llm_launcher.py 使用此模型")
print("參考: MODELS_2026.md")

PYTHON
