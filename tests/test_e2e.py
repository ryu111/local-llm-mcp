#!/usr/bin/env python3
"""端到端測試 - 測試完整的 MCP Server 流程

測試範圍：
1. ModelSingleton 載入模型
2. LLMClient 使用 ModelSingleton 生成回應
3. 3 個 MCP 工具運作正常

運行條件：
- IQuest-40B 模型已下載
- 有足夠記憶體（~25GB）
"""
import asyncio
import time

from local_llm_mcp.model_singleton import ModelSingleton
from local_llm_mcp.llm_client import LLMClient
from local_llm_mcp.types import CompletionRequest, FinishReason
from local_llm_mcp.tools.test_generator import generate_tests
from local_llm_mcp.tools.code_analyzer import analyze_code
from local_llm_mcp.tools.code_explainer import explain_code


async def test_model_singleton():
    """測試 1: ModelSingleton 載入模型"""
    print("=" * 60)
    print("測試 1: ModelSingleton 載入模型")
    print("=" * 60)

    start = time.time()
    singleton = await ModelSingleton.get_instance()
    await singleton.ensure_loaded()
    load_time = time.time() - start

    print(f"✅ 模型載入成功，耗時: {load_time:.2f} 秒")
    print(f"   模型資訊: {singleton.get_model_info()}")
    print()

    return singleton


async def test_llm_client(singleton):
    """測試 2: LLMClient 使用 ModelSingleton"""
    print("=" * 60)
    print("測試 2: LLMClient 生成回應")
    print("=" * 60)

    client = LLMClient()
    # 注入已載入的 singleton（避免重複載入）
    client._singleton = singleton

    # 測試簡單推理
    start = time.time()
    response = await client.complete(
        CompletionRequest(
            prompt="Say OK in one word",
            max_tokens=10,
            temperature=0.0,
        )
    )
    inference_time = time.time() - start

    print(f"✅ 推理成功，耗時: {inference_time:.2f} 秒")
    print(f"   回應: {response.content[:50]}...")
    print(f"   finish_reason: {response.finish_reason}")
    print(f"   usage: {response.usage}")

    # 驗證型別
    assert isinstance(response.finish_reason, FinishReason), \
        f"finish_reason 應為 FinishReason Enum，實際: {type(response.finish_reason)}"

    print("✅ 型別驗證通過")
    print()

    return client


async def test_generate_tests_tool(client):
    """測試 3.1: generate_tests 工具"""
    print("=" * 60)
    print("測試 3.1: generate_tests 工具")
    print("=" * 60)

    arguments = {
        "code": "def add(a, b):\n    return a + b",
        "language": "python",
        "framework": "pytest",
    }

    start = time.time()
    result = await generate_tests(client, arguments)
    tool_time = time.time() - start

    print(f"✅ 工具執行成功，耗時: {tool_time:.2f} 秒")
    print(f"   結果長度: {len(result)} 字元")
    print(f"   結果預覽: {result[:100]}...")
    print()

    return result


async def test_analyze_code_tool(client):
    """測試 3.2: analyze_code 工具"""
    print("=" * 60)
    print("測試 3.2: analyze_code 工具")
    print("=" * 60)

    arguments = {
        "code": "def factorial(n):\n    if n <= 1:\n        return 1\n    return n * factorial(n-1)",
        "language": "python",
        "analysis_type": "complexity",
    }

    start = time.time()
    result = await analyze_code(client, arguments)
    tool_time = time.time() - start

    print(f"✅ 工具執行成功，耗時: {tool_time:.2f} 秒")
    print(f"   結果長度: {len(result)} 字元")
    print(f"   結果預覽: {result[:100]}...")
    print()

    return result


async def test_explain_code_tool(client):
    """測試 3.3: explain_code 工具"""
    print("=" * 60)
    print("測試 3.3: explain_code 工具")
    print("=" * 60)

    arguments = {
        "code": "lambda x: x ** 2",
        "language": "python",
        "detail_level": "brief",
    }

    start = time.time()
    result = await explain_code(client, arguments)
    tool_time = time.time() - start

    print(f"✅ 工具執行成功，耗時: {tool_time:.2f} 秒")
    print(f"   結果長度: {len(result)} 字元")
    print(f"   結果預覽: {result[:100]}...")
    print()

    return result


async def main():
    """主測試流程"""
    print("\n" + "=" * 60)
    print("開始端到端測試")
    print("=" * 60)
    print()

    overall_start = time.time()

    try:
        # 測試 1: ModelSingleton
        singleton = await test_model_singleton()

        # 測試 2: LLMClient
        client = await test_llm_client(singleton)

        # 測試 3: 3 個 MCP 工具
        await test_generate_tests_tool(client)
        await test_analyze_code_tool(client)
        await test_explain_code_tool(client)

        overall_time = time.time() - overall_start

        print("=" * 60)
        print("✅ 所有端到端測試通過！")
        print(f"   總耗時: {overall_time:.2f} 秒")
        print("=" * 60)

    except Exception as e:
        overall_time = time.time() - overall_start
        print("=" * 60)
        print(f"❌ 測試失敗！")
        print(f"   錯誤: {e}")
        print(f"   總耗時: {overall_time:.2f} 秒")
        print("=" * 60)
        raise


if __name__ == "__main__":
    asyncio.run(main())
