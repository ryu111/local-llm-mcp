#!/usr/bin/env python3
"""直接測試模型載入和推理（不透過 server）"""
import time
from mlx_lm import load, generate

model_path = "/Users/sbu/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit"

print("=" * 60)
print("直接測試模型載入")
print("=" * 60)
print(f"模型路徑: {model_path}")
print()

# 載入模型
print("🔄 載入模型...")
start = time.time()
model, tokenizer = load(model_path, tokenizer_config={"trust_remote_code": True})
load_time = time.time() - start
print(f"✅ 模型載入完成，耗時: {load_time:.2f} 秒")
print()

# 測試推理
prompt = "Say OK"
print(f"📝 測試 prompt: {prompt}")
print("🔄 開始推理...")
start = time.time()
response = generate(model, tokenizer, prompt=prompt, max_tokens=5, verbose=False)
inference_time = time.time() - start

print(f"✅ 推理完成，耗時: {inference_time:.2f} 秒")
print(f"📤 回應: {response}")
print()
print("=" * 60)
print("測試成功！")
print("=" * 60)
