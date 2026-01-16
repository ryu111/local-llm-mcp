# 故障排除指南

遇到問題？這裡提供常見問題的解決方案。

## 📋 快速診斷

執行完整診斷：

```bash
cd /Users/sbu/local-llm-mcp

# 1. 檢查 Python 版本
python3 --version

# 2. 檢查模型是否存在
ls ~/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit/

# 3. 測試模型載入
python3 test_model_direct.py

# 4. 運行測試套件
pytest -v

# 5. 檢查 MCP 配置
cat ~/.claude.json | grep local-llm-mcp
```

---

## ❌ 模型相關問題

### 問題 1: 模型下載失敗

**症狀**：
```
FileNotFoundError: 模型路徑不存在
```

**原因**：模型未下載或下載不完整

**解決方案**：

```bash
# 方案 A：重新下載
cd /Users/sbu/local-llm-mcp
python3 download_model.py

# 方案 B：檢查下載進度
ls -lh ~/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit/

# 方案 C：手動下載
pip install huggingface-hub
huggingface-cli download IQuest/IQuest-Coder-V1-40B-Instruct-4bit \
  --local-dir ~/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit
```

**驗證**：
```bash
# 應該看到 config.json 和模型檔案（~25GB）
ls -lh ~/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit/
```

---

### 問題 2: 模型載入超時

**症狀**：
```
TimeoutError: 模型載入超時（>10秒）
```

**原因**：
- 首次載入需要更多時間
- 記憶體不足
- 其他程式佔用資源

**解決方案**：

```bash
# 1. 檢查記憶體使用
top -l 1 | grep PhysMem

# 2. 關閉其他大型程式
# 3. 增加 timeout（如果真的需要）
# 修改 src/local_llm_mcp/model_singleton.py:
# MODEL_LOAD_TIMEOUT = 30.0  # 從 10.0 增加到 30.0

# 4. 重新測試
python3 test_model_direct.py
```

---

### 問題 3: trust_remote_code 錯誤

**症狀**：
```
ValueError: The repository contains custom code which must be executed...
```

**原因**：模型使用自訂架構，需要信任遠端程式碼

**解決方案**：

已在程式碼中處理（`tokenizer_config={"trust_remote_code": True}`），如果仍遇到問題：

```bash
# 檢查 model_singleton.py 是否包含：
grep "trust_remote_code" src/local_llm_mcp/model_singleton.py

# 應該看到：
# tokenizer_config={"trust_remote_code": True}
```

---

## 💾 記憶體相關問題

### 問題 4: 記憶體不足（OOM）

**症狀**：
```
RuntimeError: 記憶體不足
LLMErrorType.RESOURCE_EXHAUSTED
```

**診斷**：

```bash
# 檢查當前記憶體使用
top -l 1 | grep PhysMem

# 檢查總記憶體
sysctl hw.memsize
```

**解決方案**：

```bash
# 方案 A：釋放記憶體
# 1. 關閉其他大型應用程式
# 2. 重啟系統（如果必要）

# 方案 B：使用更小的模型（未來）
# IQuest-40B 需要 ~25GB
# 可考慮 IQuest-8B（需要 ~8GB）

# 方案 C：增加 swap（不推薦，會很慢）
```

**預防**：
- 確保系統有 ≥32GB RAM（建議 64GB）
- 運行 LLM 時避免同時開啟其他大型應用

---

### 問題 5: 記憶體持續增長

**症狀**：隨著使用時間增長，記憶體使用不斷上升

**原因**：可能的記憶體洩漏

**診斷**：

```bash
# 監控記憶體變化
watch -n 5 'top -l 1 | grep Python'
```

**解決方案**：

```bash
# 1. 重啟 Claude Code
# 2. 檢查是否有未釋放的模型實例
# 3. 如果持續發生，提交 issue
```

---

## ⚡ 效能相關問題

### 問題 6: 推理速度慢（> 30 秒）

**症狀**：簡單 prompt 需要 30 秒以上

**診斷**：

```bash
# 測試基準速度
python3 test_model_direct.py

# 預期：0.7-1.0 秒載入 + 0.5-1.0 秒推理
```

**可能原因與解決方案**：

| 原因 | 解決方案 |
|------|---------|
| **首次推理** | 正常，第二次會快很多 |
| **CPU 佔用高** | 關閉其他程式 |
| **記憶體swap** | 確保有足夠 RAM |
| **模型未預熱** | 啟用預熱（移除 `DISABLE_MODEL_WARMUP`） |

---

### 問題 7: HTTP Server 卡住（舊架構）

**症狀**：
```
使用 MLX LM Server（http://localhost:1234），請求 10+ 分鐘無回應
```

**原因**：IQuest-40B 的自訂架構與 MLX HTTP Server 不相容

**解決方案**：

**✅ 已解決**：專案已改用直接 API，不再使用 HTTP Server

如果你仍在使用舊架構：

```bash
# 1. 更新到最新程式碼
git pull

# 2. 確認使用 ModelSingleton（直接 API）
grep "ModelSingleton" src/local_llm_mcp/llm_client.py
```

---

## 🔧 MCP 相關問題

### 問題 8: MCP Server 未啟動

**症狀**：Claude Code 中看不到 local-llm-mcp 工具

**診斷**：

```bash
# 1. 檢查配置檔案
cat ~/.claude.json | grep -A 10 local-llm-mcp

# 2. 檢查 Python 路徑
which python3

# 3. 手動啟動 MCP Server
python3 -m local_llm_mcp.server
```

**解決方案**：

```bash
# 方案 A：重新配置
# 確保 ~/.claude.json 包含正確配置

# 方案 B：檢查 Python 可執行
python3 -m local_llm_mcp.server
# 應該看到：
# INFO - 啟動 Local LLM MCP Server
# INFO - ✅ 載入 3 個 Skills...

# 方案 C：重啟 Claude Code
# 完全退出（Cmd+Q）後重新開啟
```

---

### 問題 9: MCP 工具呼叫失敗

**症狀**：
```
RuntimeError: LLM Client 未初始化
```

**原因**：MCP Server 啟動失敗或模型載入失敗

**解決方案**：

```bash
# 1. 查看 MCP Server 日誌
# Claude Code → Developer Tools → Console → 搜尋 "local-llm-mcp"

# 2. 手動測試模型
python3 test_model_direct.py

# 3. 檢查環境變數
cat ~/.claude.json | grep -A 5 "env"
```

---

### 問題 10: Skills 未載入

**症狀**：
```
⚠️  未找到任何 Skills（將使用內建 prompts）
```

**原因**：
- Skills 目錄不存在
- Skills 檔案格式錯誤
- 權限問題

**解決方案**：

```bash
# 1. 檢查 Skills 目錄
ls -la ~/.claude/skills/

# 2. 確認檔案存在
ls ~/.claude/skills/*.md

# 3. 檢查檔案格式
head ~/.claude/skills/dev.md
# 應該包含有效的 Markdown

# 4. 檢查權限
chmod -R 755 ~/.claude/skills/

# 5. 自訂 Skills 路徑（可選）
# 修改 ~/.claude.json:
"env": {
  "CLAUDE_SKILLS_DIR": "/custom/path"
}
```

---

## 🧪 測試相關問題

### 問題 11: 測試失敗

**症狀**：
```
pytest 顯示測試失敗
```

**診斷**：

```bash
# 運行詳細模式
pytest -vv

# 只運行失敗的測試
pytest --lf -vv

# 查看完整錯誤堆疊
pytest --tb=long
```

**常見失敗原因**：

| 失敗測試 | 原因 | 解決方案 |
|---------|------|---------|
| `test_model_*` | 模型未載入 | 運行 `python3 test_model_direct.py` |
| `test_llm_client_*` | Mock 問題 | 重新安裝依賴 `pip install -e .` |
| `test_tools_*` | Prompt 變更 | 檢查 prompts/ 目錄 |

---

### 問題 12: 端到端測試超時

**症狀**：
```
test_e2e.py 運行超過 10 分鐘
```

**原因**：模型推理確實需要時間

**解決方案**：

```bash
# 這是正常的！
# generate_tests 工具可能需要 3-5 分鐘生成完整測試
# 總執行時間：5-10 分鐘

# 如果超過 20 分鐘，檢查：
# 1. CPU 使用率
top -pid $(pgrep -f Python)

# 2. 記憶體使用
# 3. 是否卡在某個工具
```

---

## 🔍 除錯技巧

### 啟用詳細日誌

修改 `src/local_llm_mcp/server.py`:

```python
logging.basicConfig(
    level=logging.DEBUG,  # 從 INFO 改為 DEBUG
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
```

### 手動測試各元件

```bash
# 1. 測試 ModelSingleton
python3 -c "
import asyncio
from local_llm_mcp.model_singleton import ModelSingleton
async def test():
    s = await ModelSingleton.get_instance()
    await s.ensure_loaded()
    print('✅ ModelSingleton OK')
asyncio.run(test())
"

# 2. 測試 LLMClient
python3 -c "
import asyncio
from local_llm_mcp.llm_client import LLMClient
from local_llm_mcp.types import CompletionRequest
async def test():
    c = LLMClient()
    r = await c.complete(CompletionRequest(prompt='Hi', max_tokens=5))
    print(f'✅ LLMClient OK: {r.content}')
asyncio.run(test())
"

# 3. 測試工具
pytest tests/test_tools/ -v
```

---

## 📊 效能基準

如果你的效能數據與這些不符，可能有問題：

| 指標 | 正常範圍 | 異常閾值 |
|------|---------|---------|
| 模型載入 | 0.7-1.0s | > 5s |
| 簡單推理 | 0.5-1.5s | > 5s |
| 記憶體使用 | 24-26GB | > 35GB |
| generate_tests | 1-5min | > 10min |
| analyze_code | 30s-2min | > 5min |

---

## 🆘 仍然無法解決？

### 收集診斷資訊

```bash
# 建立診斷報告
cd /Users/sbu/local-llm-mcp

cat > diagnostic_report.txt <<EOF
=== 系統資訊 ===
Python: $(python3 --version)
macOS: $(sw_vers -productVersion)
Chip: $(uname -m)
RAM: $(sysctl hw.memsize | awk '{print $2/1024/1024/1024 "GB"}')

=== 模型狀態 ===
$(ls -lh ~/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit/)

=== 測試結果 ===
$(pytest -v 2>&1 | tail -20)

=== MCP 配置 ===
$(cat ~/.claude.json | grep -A 15 local-llm-mcp)
EOF

cat diagnostic_report.txt
```

### 提交 Issue

如果問題仍未解決，可以：

1. 複製 `diagnostic_report.txt` 內容
2. 提供錯誤訊息完整堆疊
3. 描述重現步驟

---

## ✅ 常見解決方案總結

| 問題類型 | 快速解決方案 |
|---------|-------------|
| 模型未載入 | `python3 download_model.py` |
| 記憶體不足 | 關閉其他應用程式 |
| 推理速度慢 | 等待首次預熱，第二次會快 |
| MCP 未啟動 | 重啟 Claude Code |
| Skills 未載入 | 檢查 `~/.claude/skills/` 目錄 |
| 測試失敗 | `pip install -e . --force-reinstall` |

---

**需要更多幫助？** 查看 [README.md](./README.md) 或 [QUICK_START.md](./QUICK_START.md)
