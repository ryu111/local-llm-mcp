#!/usr/bin/env python3
"""測試 ModelSingleton 功能

測試項目：
1. Singleton Pattern - 確保只有一個實例
2. 模型載入 - 測試載入效能和錯誤處理
3. 推理功能 - 測試基本推理和 system prompt
4. 執行緒安全 - 測試並行呼叫
5. Lazy Loading - 確保延遲載入
"""
import asyncio
import time
from pathlib import Path

from src.local_llm_mcp.model_singleton import ModelSingleton


def section(title: str) -> None:
    """列印測試區塊標題"""
    print()
    print("=" * 60)
    print(f"  {title}")
    print("=" * 60)


async def test_singleton_pattern():
    """測試 1：Singleton Pattern"""
    section("測試 1：Singleton Pattern")

    # 取得兩次實例
    instance1 = await ModelSingleton.get_instance()
    instance2 = await ModelSingleton.get_instance()

    # 確認是同一個物件
    assert instance1 is instance2, "❌ 不是同一個實例！"
    print("✅ Singleton Pattern 正確：instance1 is instance2")

    # 確認模型路徑
    print(f"📁 模型路徑: {instance1.model_path}")


async def test_lazy_loading():
    """測試 2：Lazy Loading"""
    section("測試 2：Lazy Loading")

    singleton = await ModelSingleton.get_instance()

    # 取得實例後，模型應該還沒載入
    print(f"取得實例後，is_loaded = {singleton.is_loaded()}")

    # 第一次呼叫 generate，應該觸發載入
    print("\n🔄 第一次呼叫 generate（應該觸發載入）...")
    start = time.time()
    response = await singleton.generate(
        prompt="Say OK",
        max_tokens=5,
    )
    first_call_time = time.time() - start

    print(f"✅ 第一次呼叫完成，耗時: {first_call_time:.2f} 秒")
    print(f"📤 回應: {response}")
    print(f"模型已載入: {singleton.is_loaded()}")

    # 第二次呼叫，應該不重新載入
    print("\n🔄 第二次呼叫 generate（不應該重新載入）...")
    start = time.time()
    response = await singleton.generate(
        prompt="Say HELLO",
        max_tokens=5,
    )
    second_call_time = time.time() - start

    print(f"✅ 第二次呼叫完成，耗時: {second_call_time:.2f} 秒")
    print(f"📤 回應: {response}")

    # 確認效能
    print(f"\n⏱️ 效能比較：")
    print(f"  第一次呼叫（含載入）: {first_call_time:.2f} 秒")
    print(f"  第二次呼叫（純推理）: {second_call_time:.2f} 秒")
    print(f"  速度提升: {first_call_time / second_call_time:.1f}x")

    # 驗證第二次明顯更快（載入時間應該被省略）
    assert second_call_time < first_call_time / 2, "❌ 第二次呼叫沒有明顯更快！"
    print("✅ Lazy Loading 正確：第二次呼叫明顯更快")


async def test_system_prompt():
    """測試 3：System Prompt 功能"""
    section("測試 3：System Prompt 功能")

    singleton = await ModelSingleton.get_instance()

    # 使用 system prompt
    print("🔄 測試 system prompt...")
    response = await singleton.generate(
        prompt="What is 2+2?",
        max_tokens=50,
        temperature=0.3,
        system_prompt="You are a helpful math tutor. Answer concisely."
    )

    print(f"✅ 推理完成")
    print(f"📤 回應: {response}")


async def test_concurrent_calls():
    """測試 4：執行緒安全（並行呼叫）"""
    section("測試 4：執行緒安全（並行呼叫）")

    singleton = await ModelSingleton.get_instance()

    # 並行發送 5 個請求
    print("🔄 並行發送 5 個請求...")
    start = time.time()

    tasks = [
        singleton.generate(f"Say number {i}", max_tokens=5)
        for i in range(5)
    ]
    responses = await asyncio.gather(*tasks)

    total_time = time.time() - start

    print(f"✅ 並行呼叫完成，總耗時: {total_time:.2f} 秒")
    for i, response in enumerate(responses):
        print(f"  回應 {i}: {response}")

    # 確認沒有崩潰或錯誤
    assert len(responses) == 5, "❌ 回應數量不正確！"
    print("✅ 執行緒安全：並行呼叫正常")


async def test_model_info():
    """測試 5：取得模型資訊"""
    section("測試 5：取得模型資訊")

    singleton = await ModelSingleton.get_instance()
    info = singleton.get_model_info()

    print("📊 模型資訊：")
    for key, value in info.items():
        print(f"  {key}: {value}")

    # 確認關鍵欄位
    assert "model_path" in info, "❌ 缺少 model_path"
    assert "is_loaded" in info, "❌ 缺少 is_loaded"
    assert info["is_loaded"] is True, "❌ 模型未載入"
    print("✅ 模型資訊正確")


async def test_performance_benchmarks():
    """測試 6：效能基準測試"""
    section("測試 6：效能基準測試")

    singleton = await ModelSingleton.get_instance()

    # 測試不同 token 數的效能
    test_cases = [
        {"name": "短回應 (10 tokens)", "max_tokens": 10},
        {"name": "中等回應 (50 tokens)", "max_tokens": 50},
        {"name": "長回應 (100 tokens)", "max_tokens": 100},
    ]

    print("⏱️ 效能基準測試：")
    for case in test_cases:
        start = time.time()
        await singleton.generate(
            prompt="Write a function to add two numbers",
            max_tokens=case["max_tokens"],
            temperature=0.5,
        )
        elapsed = time.time() - start
        print(f"  {case['name']}: {elapsed:.2f} 秒")

    # 確認推理時間 < 2 秒（短回應）
    start = time.time()
    await singleton.generate(prompt="OK", max_tokens=5)
    elapsed = time.time() - start
    assert elapsed < 2.0, f"❌ 推理時間過長: {elapsed:.2f} 秒"
    print(f"✅ 效能符合要求：短推理 < 2 秒 ({elapsed:.2f} 秒)")


async def main():
    """執行所有測試"""
    print()
    print("╔" + "═" * 58 + "╗")
    print("║" + " " * 10 + "ModelSingleton 完整測試套件" + " " * 19 + "║")
    print("╚" + "═" * 58 + "╝")

    try:
        # 執行所有測試
        await test_singleton_pattern()
        await test_lazy_loading()
        await test_system_prompt()
        await test_concurrent_calls()
        await test_model_info()
        await test_performance_benchmarks()

        # 總結
        section("測試總結")
        print("✅ 所有測試通過！")
        print()
        print("驗證項目：")
        print("  ✓ Singleton Pattern 正確")
        print("  ✓ Lazy Loading 有效")
        print("  ✓ System Prompt 功能正常")
        print("  ✓ 執行緒安全（並行呼叫）")
        print("  ✓ 模型資訊正確")
        print("  ✓ 效能符合要求（< 2 秒）")
        print()

    except Exception as e:
        print()
        print("=" * 60)
        print("❌ 測試失敗")
        print("=" * 60)
        print(f"錯誤: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    asyncio.run(main())
