#!/usr/bin/env python3
"""下載 MLX 模型（使用 Python API）"""

import os
import sys
from pathlib import Path
from huggingface_hub import snapshot_download
from datetime import datetime

def format_bytes(bytes_val):
    """格式化位元組為人類可讀格式"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_val < 1024.0:
            return f"{bytes_val:.2f} {unit}"
        bytes_val /= 1024.0
    return f"{bytes_val:.2f} PB"

def download_model(
    repo_id: str,
    local_dir: Path,
    model_name: str = None
):
    """下載 HuggingFace 模型

    Args:
        repo_id: HuggingFace repository ID
        local_dir: 本地儲存目錄
        model_name: 模型顯示名稱（用於日誌）
    """

    model_name = model_name or repo_id.split('/')[-1]

    print("=" * 60)
    print(f"📥 下載模型：{model_name}")
    print("=" * 60)
    print(f"Repository: {repo_id}")
    print(f"目標路徑: {local_dir}")
    print("=" * 60)
    print()

    # 檢查是否已存在
    if local_dir.exists() and (local_dir / "config.json").exists():
        print(f"✅ 模型已存在於：{local_dir}")
        print()

        # 顯示大小
        total_size = sum(
            f.stat().st_size
            for f in local_dir.rglob('*')
            if f.is_file()
        )
        print(f"模型大小：{format_bytes(total_size)}")
        print()
        print("如需重新下載，請先刪除目錄：")
        print(f"  rm -rf '{local_dir}'")
        return True

    # 創建目標目錄
    local_dir.mkdir(parents=True, exist_ok=True)

    print(f"⏳ 開始下載... ({datetime.now().strftime('%H:%M:%S')})")
    print("（這可能需要 10-15 分鐘，請耐心等待）")
    print()

    try:
        # 下載模型
        downloaded_path = snapshot_download(
            repo_id=repo_id,
            local_dir=str(local_dir),
            local_dir_use_symlinks=False,
            resume_download=True,  # 支援斷點續傳
        )

        print()
        print("=" * 60)
        print(f"✅ 下載完成！({datetime.now().strftime('%H:%M:%S')})")
        print("=" * 60)
        print(f"模型位置：{downloaded_path}")

        # 計算總大小
        total_size = sum(
            f.stat().st_size
            for f in Path(downloaded_path).rglob('*')
            if f.is_file()
        )
        print(f"模型大小：{format_bytes(total_size)}")
        print()

        # 驗證
        config_file = Path(downloaded_path) / "config.json"
        if config_file.exists():
            print("✅ 驗證成功：config.json 存在")
        else:
            print("❌ 驗證失敗：找不到 config.json")
            return False

        print()
        print("=" * 60)
        print("🎉 模型下載完成並驗證通過！")
        print("=" * 60)
        print()
        print("下一步：")
        print("1. 更新 local_llm_launcher.py 使用新模型")
        print("2. 或執行測試腳本：")
        print("   ./test_latest_model.sh")
        print()

        return True

    except KeyboardInterrupt:
        print()
        print("⚠️  下載已中斷")
        print()
        print("部分下載的檔案已保存，下次執行會自動續傳。")
        return False

    except Exception as e:
        print()
        print(f"❌ 下載失敗：{e}")
        print()
        print("請檢查：")
        print("1. 網路連線是否正常")
        print("2. 硬碟空間是否足夠（需要 ~30GB）")
        print("3. Repository ID 是否正確")
        return False


if __name__ == "__main__":
    # IQuest-Coder-40B-Instruct-4bit
    repo_id = "mlx-community/IQuest-Coder-V1-40B-Instruct-4bit"
    model_name = "IQuest-Coder-V1-40B-Instruct-4bit"
    local_dir = Path.home() / ".cache/huggingface/mlx-models" / model_name

    success = download_model(repo_id, local_dir, model_name)
    sys.exit(0 if success else 1)
