# 快速開始指南

5 分鐘內讓 Local LLM MCP Server 運行起來！

## ✅ 前置檢查

確認你的系統符合需求：

```bash
# 檢查 Python 版本（需要 3.11+）
python3 --version

# 檢查可用記憶體（需要 ≥32GB，建議 64GB）
# macOS:
sysctl hw.memsize

# 確認是 Apple Silicon
uname -m  # 應該顯示 arm64
```

## 📥 步驟 1：下載模型

**方式 A：自動下載（推薦）**

```bash
cd /Users/sbu/local-llm-mcp
python3 download_model.py
```

預計時間：10-15 分鐘（取決於網路速度）
模型大小：~20-25 GB

**方式 B：手動下載**

如果自動下載失敗，可手動下載：

```bash
# 使用 huggingface-cli（需要先安裝）
pip install huggingface-hub
huggingface-cli download IQuest/IQuest-Coder-V1-40B-Instruct-4bit \
  --local-dir ~/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit
```

## 📦 步驟 2：安裝依賴

```bash
cd /Users/sbu/local-llm-mcp

# 安裝專案（開發模式）
pip install -e .
```

依賴列表：
- `mlx-lm`: MLX LLM 框架
- `mcp`: Model Context Protocol SDK
- `pytest`: 測試框架（開發用）

## ⚡ 步驟 3：驗證安裝

### 3.1 測試模型載入

```bash
python3 test_model_direct.py
```

預期輸出：
```
============================================================
直接測試模型載入
============================================================
模型路徑: /Users/sbu/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit

🔄 載入模型...
✅ 模型載入完成，耗時: 0.78 秒

📝 測試 prompt: Say OK
🔄 開始推理...
✅ 推理完成，耗時: 0.72 秒
📤 回應: [模型回應]
```

**如果失敗** → 參考 [TROUBLESHOOTING.md](./TROUBLESHOOTING.md)

### 3.2 運行單元測試（可選）

```bash
pytest -v
```

預期：88 tests 全部通過 ✅

### 3.3 端到端測試（可選）

```bash
python3 test_e2e.py
```

這會測試完整流程，包括：
- ModelSingleton 載入
- LLMClient 推理
- 3 個 MCP 工具運作

預計時間：5-10 分鐘

## 🎯 步驟 4：啟動 Claude Code

### 4.1 確認配置

MCP Server 應該已自動配置於 `~/.claude.json`：

```bash
# 檢查配置檔案
cat ~/.claude.json | grep local-llm-mcp
```

應該看到：
```json
"local-llm-mcp": {
  "type": "stdio",
  "command": "python3",
  "args": ["-m", "local_llm_mcp.server"],
  ...
}
```

### 4.2 重啟 Claude Code

```bash
# 如果 Claude Code 正在運行，完全退出後重新啟動
# macOS: Cmd+Q 退出，然後重新開啟
```

### 4.3 驗證 MCP 工具

啟動 Claude Code 後，檢查 MCP Server 是否運行：

1. 開啟 Claude Code
2. 檢查狀態列是否顯示 MCP Server 連接
3. 嘗試使用工具：

```
請幫我為這段 Python 程式碼生成 pytest 測試：

def add(a, b):
    return a + b
```

預期：Claude 會使用 `generate_tests` 工具生成測試。

## 🎉 成功！

如果以上步驟都順利完成，你的 Local LLM MCP Server 已經可以使用了！

---

## 🔧 常見配置

### 調整 max_tokens

修改 `~/.claude.json`：

```json
"env": {
  "LOCAL_LLM_MAX_TOKENS": "8192"  // 預設 4096
}
```

### 調整 temperature

```json
"env": {
  "LOCAL_LLM_TEMPERATURE": "0.5"  // 預設 0.7（更保守）
}
```

### 跳過模型預熱

如果不想要首次啟動時的預熱延遲：

```json
"env": {
  "DISABLE_MODEL_WARMUP": "true"
}
```

### 自訂 Skills 目錄

```json
"env": {
  "CLAUDE_SKILLS_DIR": "/custom/path/to/skills"
}
```

---

## 📊 效能預期

| 操作 | 預期時間 |
|------|---------|
| 首次模型載入 | 0.7-1.0 秒 |
| 簡單推理（< 10 tokens） | 0.5-1.0 秒 |
| 複雜推理（100+ tokens） | 5-30 秒 |
| generate_tests | 1-5 分鐘 |
| analyze_code | 30秒-2分鐘 |
| explain_code | 5-30 秒 |

**記憶體使用**：穩定在 ~25 GB

---

## 🆘 遇到問題？

參考 [TROUBLESHOOTING.md](./TROUBLESHOOTING.md) 獲取：
- 常見錯誤解決方案
- 效能問題診斷
- 記憶體不足處理
- 模型載入失敗排查

---

## 🚀 下一步

- 閱讀完整 [README.md](./README.md) 了解架構細節
- 查看 [PERFORMANCE_REPORT.md](./PERFORMANCE_REPORT.md) 了解效能數據
- 探索 3 個 MCP 工具的進階用法
- 建立自己的 Skills 提升模型表現

祝你使用愉快！🎊
