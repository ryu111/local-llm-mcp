#!/usr/bin/env python3
"""MLX 模型效能比較工具

自動下載、測試並比較不同 MLX 模型的效能。
"""
import os
import sys
import time
import json
import asyncio
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

import httpx


# === 模型配置 ===

MODELS = {
    # === 2026 年最新模型 ===
    "iquest-coder-40b": {
        "name": "IQuest-Coder-V1-40B-Instruct-4bit",
        "repo": "mlx-community/IQuest-Coder-V1-40B-Instruct-4bit",
        "size_gb": 25,
        "description": "2026-01 最新 SOTA 程式碼模型",
    },

    # === DeepSeek-R1 系列（2025-01） ===
    "deepseek-r1-32b": {
        "name": "DeepSeek-R1-Distill-Qwen-32B-4bit",
        "repo": "mlx-community/DeepSeek-R1-Distill-Qwen-32B-4bit",
        "size_gb": 20,
        "description": "DeepSeek R1 32B (CoT 推理)",
    },
    "deepseek-r1-14b": {
        "name": "DeepSeek-R1-Distill-Qwen-14B",
        "repo": "mlx-community/DeepSeek-R1-Distill-Qwen-14B",
        "size_gb": 10,
        "description": "DeepSeek R1 14B (CoT 推理)",
    },
    "deepseek-r1-7b": {
        "name": "DeepSeek-R1-Distill-Qwen-7B",
        "repo": "mlx-community/DeepSeek-R1-Distill-Qwen-7B-MLX",
        "size_gb": 5,
        "description": "DeepSeek R1 7B (快速)",
    },
    "deepseek-r1-70b": {
        "name": "DeepSeek-R1-Distill-Llama-70B",
        "repo": "mlx-community/DeepSeek-R1-Distill-Llama-70B",
        "size_gb": 40,
        "description": "DeepSeek R1 70B (當前使用)",
    },

    # === Qwen2.5-Coder 系列 ===
    "qwen2.5-coder-32b": {
        "name": "Qwen2.5-Coder-32B-Instruct-4bit",
        "repo": "mlx-community/Qwen2.5-Coder-32B-Instruct-4bit",
        "size_gb": 20,
        "description": "Qwen 程式碼 32B 模型",
    },
    "qwen2.5-coder-14b": {
        "name": "Qwen2.5-Coder-14B-Instruct-4bit",
        "repo": "mlx-community/Qwen2.5-Coder-14B-Instruct-4bit",
        "size_gb": 10,
        "description": "Qwen 程式碼 14B 模型",
    },
    "qwen2.5-coder-7b": {
        "name": "Qwen2.5-Coder-7B-Instruct-4bit",
        "repo": "mlx-community/Qwen2.5-Coder-7B-Instruct-4bit",
        "size_gb": 5,
        "description": "Qwen 程式碼 7B 模型",
    },
}

# 測試用的 prompts（程式碼相關）
TEST_PROMPTS = [
    {
        "name": "簡單解釋",
        "prompt": "Explain this code: def add(a, b): return a + b",
        "max_tokens": 100,
    },
    {
        "name": "程式碼生成",
        "prompt": "Write a Python function to check if a number is prime",
        "max_tokens": 150,
    },
    {
        "name": "複雜度分析",
        "prompt": "Analyze the time complexity of this code:\ndef fibonacci(n):\n    if n <= 1: return n\n    return fibonacci(n-1) + fibonacci(n-2)",
        "max_tokens": 200,
    },
]


class ModelBenchmark:
    """模型效能測試工具"""

    def __init__(self, cache_dir: Optional[Path] = None):
        self.cache_dir = cache_dir or Path.home() / ".cache/huggingface/mlx-models"
        self.results = {}

    def get_model_path(self, model_id: str) -> Path:
        """取得模型本地路徑"""
        model_info = MODELS[model_id]
        return self.cache_dir / model_info["name"]

    def is_model_downloaded(self, model_id: str) -> bool:
        """檢查模型是否已下載"""
        model_path = self.get_model_path(model_id)
        return model_path.exists() and (model_path / "config.json").exists()

    def download_model(self, model_id: str) -> bool:
        """下載模型"""
        if self.is_model_downloaded(model_id):
            print(f"✅ 模型已存在: {model_id}")
            return True

        model_info = MODELS[model_id]
        print(f"\n📥 下載模型: {model_info['name']}")
        print(f"   Repository: {model_info['repo']}")
        print(f"   預估大小: ~{model_info['size_gb']} GB")

        try:
            # 使用 huggingface-cli 下載
            cmd = [
                "huggingface-cli",
                "download",
                model_info["repo"],
                "--local-dir",
                str(self.get_model_path(model_id)),
                "--local-dir-use-symlinks", "False",
            ]

            print(f"   執行: {' '.join(cmd)}")
            result = subprocess.run(cmd, check=True, capture_output=True, text=True)
            print(f"✅ 下載完成: {model_id}")
            return True

        except subprocess.CalledProcessError as e:
            print(f"❌ 下載失敗: {e}")
            return False

    async def test_model_server(
        self, model_path: Path, port: int = 8888
    ) -> Optional[subprocess.Popen]:
        """啟動模型伺服器"""
        print(f"\n🚀 啟動 MLX Server...")
        print(f"   模型: {model_path}")
        print(f"   端口: {port}")

        # 啟動 server（背景）
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "mlx_lm.server",
                "--model",
                str(model_path),
                "--port",
                str(port),
                "--host",
                "127.0.0.1",
                "--max-tokens",
                "4096",
                "--trust-remote-code",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        # 等待 server 啟動
        print("   等待 server 啟動...")
        for i in range(60):  # 最多等 60 秒
            await asyncio.sleep(1)
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    response = await client.get(f"http://127.0.0.1:{port}/v1/models")
                    if response.status_code == 200:
                        print(f"   ✅ Server 就緒！")
                        return process
            except:
                pass

            if i % 10 == 0:
                print(f"   等待中... ({i}s)")

        print("   ❌ Server 啟動超時")
        process.kill()
        return None

    async def benchmark_model(
        self, model_id: str, port: int = 8888
    ) -> Dict:
        """測試單個模型的效能"""
        model_info = MODELS[model_id]
        model_path = self.get_model_path(model_id)

        print(f"\n{'=' * 60}")
        print(f"🧪 測試模型: {model_info['name']}")
        print(f"{'=' * 60}")

        # 啟動 server
        server = await self.test_model_server(model_path, port)
        if not server:
            return {"error": "Failed to start server"}

        try:
            results = []
            client = httpx.AsyncClient(timeout=180.0)

            for test in TEST_PROMPTS:
                print(f"\n📝 測試: {test['name']}")
                print(f"   Prompt: {test['prompt'][:50]}...")

                start = time.time()
                try:
                    response = await client.post(
                        f"http://127.0.0.1:{port}/v1/chat/completions",
                        json={
                            "model": "default_model",
                            "messages": [{"role": "user", "content": test["prompt"]}],
                            "max_tokens": test["max_tokens"],
                            "temperature": 0.7,
                        },
                    )
                    elapsed = time.time() - start

                    if response.status_code == 200:
                        data = response.json()
                        content = data["choices"][0]["message"]["content"]
                        tokens = len(content.split())
                        speed = tokens / elapsed if elapsed > 0 else 0

                        result = {
                            "test": test["name"],
                            "time": elapsed,
                            "tokens": tokens,
                            "speed": speed,
                            "success": True,
                        }

                        print(f"   ✅ 時間: {elapsed:.2f}s | 速度: {speed:.1f} tok/s")
                    else:
                        result = {
                            "test": test["name"],
                            "success": False,
                            "error": f"HTTP {response.status_code}",
                        }
                        print(f"   ❌ 失敗: HTTP {response.status_code}")

                except Exception as e:
                    result = {
                        "test": test["name"],
                        "success": False,
                        "error": str(e),
                    }
                    print(f"   ❌ 錯誤: {e}")

                results.append(result)

            await client.aclose()

            # 計算平均效能
            successful = [r for r in results if r.get("success")]
            if successful:
                avg_speed = sum(r["speed"] for r in successful) / len(successful)
                avg_time = sum(r["time"] for r in successful) / len(successful)
            else:
                avg_speed = 0
                avg_time = 0

            return {
                "model_id": model_id,
                "model_name": model_info["name"],
                "description": model_info["description"],
                "tests": results,
                "avg_speed": avg_speed,
                "avg_time": avg_time,
                "success_rate": len(successful) / len(results) if results else 0,
            }

        finally:
            # 關閉 server
            print("\n   關閉 server...")
            server.terminate()
            server.wait(timeout=10)

    def print_comparison(self):
        """印出比較結果"""
        if not self.results:
            print("❌ 無測試結果")
            return

        print("\n" + "=" * 80)
        print("📊 模型效能比較報告")
        print("=" * 80)

        # 表頭
        print(f"\n{'模型':<35} {'平均速度':<12} {'平均時間':<12} {'成功率'}")
        print("-" * 80)

        # 按平均速度排序
        sorted_results = sorted(
            self.results.items(), key=lambda x: x[1].get("avg_speed", 0), reverse=True
        )

        for model_id, result in sorted_results:
            if "error" in result:
                print(f"{model_id:<35} {'ERROR':<12} {'-':<12} {'-'}")
            else:
                speed = result["avg_speed"]
                time_ = result["avg_time"]
                success = result["success_rate"]
                print(
                    f"{model_id:<35} {speed:>6.1f} tok/s  {time_:>6.2f}s      {success:>3.0%}"
                )

        # 推薦
        print("\n" + "=" * 80)
        print("💡 推薦結果")
        print("=" * 80)

        if sorted_results:
            fastest = sorted_results[0]
            print(f"\n⚡ 最快速度: {fastest[0]}")
            print(f"   平均速度: {fastest[1]['avg_speed']:.1f} tok/s")

            # 找品質最好的（70B 或 R1 系列）
            quality_models = [
                (k, v)
                for k, v in sorted_results
                if "70b" in k.lower() or "r1" in k.lower()
            ]
            if quality_models:
                best_quality = quality_models[0]
                print(f"\n⭐ 最高品質: {best_quality[0]}")
                print(f"   平均速度: {best_quality[1]['avg_speed']:.1f} tok/s")

            # 平衡選擇
            balanced = [
                (k, v)
                for k, v in sorted_results
                if 10 <= v.get("avg_speed", 0) <= 30
            ]
            if balanced:
                print(f"\n⚖️  速度與品質平衡: {balanced[0][0]}")
                print(f"   平均速度: {balanced[0][1]['avg_speed']:.1f} tok/s")

    async def run_benchmark(self, model_ids: List[str]):
        """執行完整測試"""
        print("=" * 80)
        print("🚀 MLX 模型效能測試")
        print("=" * 80)

        # 下載模型
        for model_id in model_ids:
            if model_id not in MODELS:
                print(f"❌ 未知模型: {model_id}")
                continue

            if not self.download_model(model_id):
                print(f"⏭️  跳過測試: {model_id}")
                continue

        # 測試模型
        for i, model_id in enumerate(model_ids):
            if model_id not in MODELS:
                continue

            if not self.is_model_downloaded(model_id):
                print(f"⏭️  模型未下載，跳過: {model_id}")
                continue

            result = await self.benchmark_model(model_id, port=8888 + i)
            self.results[model_id] = result

            # 等待一下再測試下一個
            if i < len(model_ids) - 1:
                print("\n⏸️  等待 5 秒後測試下一個模型...")
                await asyncio.sleep(5)

        # 印出結果
        self.print_comparison()

        # 儲存結果
        output_file = Path("model_benchmark_results.json")
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(self.results, f, indent=2, ensure_ascii=False)
        print(f"\n💾 結果已儲存至: {output_file}")


async def main():
    """主程式"""
    import argparse

    parser = argparse.ArgumentParser(description="MLX 模型效能測試")
    parser.add_argument(
        "--models",
        nargs="+",
        choices=list(MODELS.keys()),
        default=["iquest-coder-40b"],
        help="要測試的模型（預設：IQuest-Coder-40B）",
    )
    parser.add_argument(
        "--all", action="store_true", help="測試所有模型"
    )
    parser.add_argument(
        "--list", action="store_true", help="列出所有可用模型"
    )

    args = parser.parse_args()

    if args.list:
        print("\n可用模型：")
        for model_id, info in MODELS.items():
            print(f"  {model_id:<25} - {info['description']}")
        return

    benchmark = ModelBenchmark()

    if args.all:
        model_ids = list(MODELS.keys())
    else:
        model_ids = args.models

    await benchmark.run_benchmark(model_ids)


if __name__ == "__main__":
    asyncio.run(main())
