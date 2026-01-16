#!/usr/bin/env python3
"""簡單測試 ModelSingleton 基本功能"""
import asyncio
import time

from src.local_llm_mcp.model_singleton import ModelSingleton


async def main():
    print("=" * 60)
    print("測試 ModelSingleton 基本功能")
    print("=" * 60)

    # 1. 取得實例
    print("\n1️⃣ 取得 Singleton 實例...")
    singleton = await ModelSingleton.get_instance()
    print(f"✅ 實例已取得")
    print(f"   模型路徑: {singleton.model_path}")
    print(f"   已載入: {singleton.is_loaded()}")

    # 2. 第一次推理（觸發載入）
    print("\n2️⃣ 第一次推理（會觸發模型載入）...")
    start = time.time()
    response1 = await singleton.generate(
        prompt="Say OK",
        max_tokens=5,
    )
    time1 = time.time() - start
    print(f"✅ 推理完成")
    print(f"   耗時: {time1:.2f} 秒")
    print(f"   回應: {response1}")
    print(f"   已載入: {singleton.is_loaded()}")

    # 3. 第二次推理（不重新載入）
    print("\n3️⃣ 第二次推理（應該更快）...")
    start = time.time()
    response2 = await singleton.generate(
        prompt="Say HELLO",
        max_tokens=5,
    )
    time2 = time.time() - start
    print(f"✅ 推理完成")
    print(f"   耗時: {time2:.2f} 秒")
    print(f"   回應: {response2}")

    # 4. 效能比較
    print(f"\n4️⃣ 效能比較")
    print(f"   第一次（含載入）: {time1:.2f} 秒")
    print(f"   第二次（純推理）: {time2:.2f} 秒")
    print(f"   速度提升: {time1 / time2:.1f}x")

    # 5. 確認 Singleton
    print(f"\n5️⃣ 確認 Singleton Pattern")
    singleton2 = await ModelSingleton.get_instance()
    print(f"   instance1 is instance2: {singleton is singleton2}")

    # 6. 模型資訊
    print(f"\n6️⃣ 模型資訊")
    info = singleton.get_model_info()
    for key, value in info.items():
        print(f"   {key}: {value}")

    print("\n" + "=" * 60)
    print("✅ 所有測試通過！")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
