#!/usr/bin/env python3
"""測試 LLM Server 基本功能"""
import httpx
import json
import time

def test_llm_server():
    url = "http://127.0.0.1:1234/v1/chat/completions"

    payload = {
        "model": "mlx-community/IQuest-Coder-V1-40B-Instruct-4bit",
        "messages": [{"role": "user", "content": "Say OK"}],
        "max_tokens": 5,
        "temperature": 0.1
    }

    print("測試 LLM Server...")
    print(f"URL: {url}")

    start_time = time.time()

    try:
        # 初次啟動可能需要載入模型，增加 timeout 到 300 秒
        response = httpx.post(url, json=payload, timeout=300.0)
        response.raise_for_status()

        elapsed = time.time() - start_time
        data = response.json()

        content = data.get("choices", [{}])[0].get("message", {}).get("content", "N/A")

        print(f"\n✅ Server 回應成功")
        print(f"Response: {content}")
        print(f"Time To First Token (TTFT): {elapsed:.2f}s")
        print(f"\n完整回應：")
        print(json.dumps(data, indent=2, ensure_ascii=False))

        return True

    except Exception as e:
        print(f"\n❌ 測試失敗: {e}")
        return False

if __name__ == "__main__":
    success = test_llm_server()
    exit(0 if success else 1)
