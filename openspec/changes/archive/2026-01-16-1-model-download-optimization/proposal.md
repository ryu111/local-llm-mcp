# Spec 1: Model Download & Optimization

> **Status**: READY FOR EXECUTION (Loop Mode)
> **Priority**: HIGH - Foundation for all subsequent specs
> **Estimated Time**: 5-7 hours (1 day with loop mode)

---

## Why

### Problem Statement

1. **Claude Code 訂閱成本高**：$47/月（含超額費用），年成本 $564
2. **配額限制**：5 小時滾動窗口限制影響開發效率
3. **隱私考量**：程式碼需上傳到雲端

### Opportunity

**IQuest-Coder-V1-40B-Instruct-4bit** 是 2026 年 1 月 SOTA 程式碼模型：

| 指標 | IQuest-40B | Claude Sonnet 4.5 | 結論 |
|------|-----------|-------------------|------|
| **SWE-Bench** | 76.2% | ~70% | 本地更優 |
| **HumanEval** | 94.1% | 92.3% | 本地更優 |
| **LiveCodeBench** | 81.1% | N/A | SOTA |
| **速度** | 12-20 tok/s | 77 tok/s | 雲端較快 |
| **成本** | ~$2/月（電費） | $47/月 | 節省 96% |

**結論**：犧牲速度換取品質 + 成本節省 + 隱私保護

---

## What Changes

### 1. Download IQuest-40B Model
- 使用 Python API 下載（`download_model.py`）
- 驗證模型完整性
- 目標大小：~25GB

### 2. Configure LLM Server
- 啟動 MLX server（`local_llm_launcher.py`）
- 調整 timeout 參數（本地模型較慢）
- 測試連接（`http://localhost:1234`）

### 3. Optimize MCP Server
- 調整 `server.py` timeout 參數
- 驗證 Skills 自動載入
- 確認 3 個工具正常運作

### 4. Benchmark Testing (NEW)
- 測試推理速度（目標：12-20 tok/s）
- 測試記憶體使用（目標：< 30GB）
- 測試生成品質（與 Claude 對比）

### 5. E2E Verification
- LLM Server -> MCP Server -> Claude Code
- Skills 正確載入到 prompts
- 端到端測試（generate_tests / analyze_code / explain_code）

### 6. Documentation (NEW)
- 更新 README（新模型資訊）
- 建立 Quick Start 指南
- 建立 Troubleshooting 指南

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Claude Code CLI                           │
│                    (Main Agent / Sub Agents)                     │
└──────────────────────────┬──────────────────────────────────────┘
                           │ MCP Protocol
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                      MCP Server (FastMCP)                        │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │generate_tests│  │analyze_code│  │explain_code │              │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘              │
│         │                │                │                      │
│         └────────────────┼────────────────┘                      │
│                          ▼                                       │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │                    Skills Loader                             ││
│  │  ┌────────┐  ┌────────┐  ┌────────┐  ┌────────┐            ││
│  │  │ dev.md │  │review.md│  │testing.md│ │ ... .md│            ││
│  │  └────────┘  └────────┘  └────────┘  └────────┘            ││
│  └─────────────────────────────────────────────────────────────┘│
│                          │                                       │
│                          ▼                                       │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │                    LLM Client (httpx)                        ││
│  │              OpenAI-compatible API calls                     ││
│  └──────────────────────────┬──────────────────────────────────┘│
└─────────────────────────────┼───────────────────────────────────┘
                              │ HTTP POST /v1/chat/completions
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     MLX LLM Server                               │
│                   localhost:1234                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │           IQuest-Coder-V1-40B-Instruct-4bit                 ││
│  │                    (~25GB RAM)                               ││
│  │              Speed: 12-20 tok/s                              ││
│  │            SWE-Bench: 76.2% SOTA                             ││
│  └─────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
```

---

## Components

### 1. Model Layer

| Component | File | Description |
|-----------|------|-------------|
| **Model Download** | `download_model.py` | Python API 下載腳本 |
| **Model Storage** | `~/.cache/huggingface/mlx-models/` | 模型存儲位置 |
| **Model Spec** | IQuest-Coder-V1-40B-Instruct-4bit | 25GB, 4-bit 量化 |

### 2. Server Layer

| Component | File | Description |
|-----------|------|-------------|
| **LLM Launcher** | `local_llm_launcher.py` | MLX server 啟動腳本 |
| **MCP Server** | `server.py` | FastMCP 實作 |
| **Skills Loader** | `skills_loader.py` | Skills 自動載入系統 |

### 3. Tool Layer

| Tool | File | Skills Used |
|------|------|-------------|
| **generate_tests** | `prompts/test_generation.py` | testing.md + dev.md |
| **analyze_code** | `tools/analyze.py` | review.md + dev.md |
| **explain_code** | `tools/explain.py` | dev.md |

### 4. Documentation Layer

| Document | Description |
|----------|-------------|
| **README.md** | 專案總覽與新模型資訊 |
| **QUICK_START.md** | 5 分鐘快速啟動指南 |
| **TROUBLESHOOTING.md** | 常見問題與解決方案 |

---

## Configuration

### MCP Server Configuration

```json
// ~/.config/claude-code/mcp.json
{
  "mcpServers": {
    "local-llm-mcp": {
      "command": "python",
      "args": ["-m", "local_llm_mcp.server"],
      "env": {
        "CLAUDE_SKILLS_DIR": "~/.claude/skills",
        "LLM_TIMEOUT": "120",
        "LLM_BASE_URL": "http://localhost:1234/v1"
      }
    }
  }
}
```

### LLM Server Configuration

```yaml
# local_llm_launcher.py 參數
model: IQuest-Coder-V1-40B-Instruct-4bit
port: 1234
host: localhost
max_tokens: 4096
temperature: 0.1  # 程式碼生成建議低溫度
```

### Timeout Configuration

| Operation | Current | Recommended | Reason |
|-----------|---------|-------------|--------|
| **LLM Request** | 30s | 120s | 本地模型較慢 |
| **MCP Tool** | 60s | 180s | 長程式碼生成 |
| **Health Check** | 5s | 10s | 模型載入時間 |

---

## Success Criteria

### Functional Requirements

- [ ] **F1**: IQuest-40B 成功下載並驗證完整性
- [ ] **F2**: MLX LLM Server 成功啟動並回應請求
- [ ] **F3**: MCP Server 成功連接 LLM Server
- [ ] **F4**: 3 個 MCP 工具端到端測試通過
- [ ] **F5**: Skills 自動載入並注入 prompts

### Performance Requirements

- [ ] **P1**: 推理速度 >= 12 tok/s
- [ ] **P2**: 記憶體使用 < 30GB (64GB 的 47%)
- [ ] **P3**: TTFT (Time To First Token) < 1s

### Quality Requirements

- [ ] **Q1**: 生成測試與 Claude 品質對比（主觀評估）
- [ ] **Q2**: Skills 知識正確整合到輸出

### Documentation Requirements

- [ ] **D1**: README.md 更新完成
- [ ] **D2**: QUICK_START.md 建立完成
- [ ] **D3**: TROUBLESHOOTING.md 建立完成

---

## Rollback Plan

### Level 1: Model Download Failure

```
觸發：下載超時、網路中斷、磁碟空間不足
緩解：使用備選模型 DeepSeek-R1-32B-4bit
指令：python download_model.py --model deepseek-r1-32b-4bit
```

### Level 2: Speed Below Target

```
觸發：速度 < 12 tok/s
緩解：嘗試不同量化版本
選項：
  - 5-bit 量化（更準確但更慢）
  - 6-bit 量化（平衡）
  - 更小模型（Qwen2.5-Coder-14B）
```

### Level 3: Skills Integration Failure

```
觸發：Skills 無法載入或品質下降
緩解：使用內建 prompts
設定：CLAUDE_SKILLS_DIR="" (空值)
```

### Level 4: Memory Overflow

```
觸發：RAM 使用 > 50GB 或系統不穩定
緩解：降級到更小模型
選項：
  - Qwen2.5-Coder-32B (~20GB)
  - Qwen2.5-Coder-14B (~10GB)
```

---

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| 模型下載失敗 | Low | Medium | 備選模型 |
| 速度不達標 | Low | Medium | 調整量化 |
| Skills 整合失敗 | Very Low | Low | 內建 prompts |
| 記憶體超限 | Very Low | High | 降級模型 |
| 品質不達標 | Low | Medium | 優化 prompts |

---

## Key Files

### Primary Files (Will Be Modified)

| File | Purpose |
|------|---------|
| `/Users/sbu/local-llm-mcp/download_model.py` | 模型下載腳本 |
| `/Users/sbu/local-llm-mcp/src/local_llm_mcp/server.py` | MCP Server |
| `/Users/sbu/local-llm-mcp/README.md` | 專案文檔 |

### Secondary Files (Reference Only)

| File | Purpose |
|------|---------|
| `/Users/sbu/local-llm-mcp/local_llm_launcher.py` | LLM 啟動腳本 |
| `/Users/sbu/local-llm-mcp/src/local_llm_mcp/skills_loader.py` | Skills 載入 |

### New Files (Will Be Created)

| File | Purpose |
|------|---------|
| `/Users/sbu/local-llm-mcp/QUICK_START.md` | 快速啟動指南 |
| `/Users/sbu/local-llm-mcp/TROUBLESHOOTING.md` | 故障排除指南 |
| `/Users/sbu/local-llm-mcp/benchmark_speed.sh` | 速度測試腳本 |
| `/Users/sbu/local-llm-mcp/test_quality_comparison.sh` | 品質對比腳本 |

---

## References

- [Plan File](/Users/sbu/.claude/plans/peppy-tumbling-creek.md)
- [Phase Comparison](/Users/sbu/local-llm-mcp/PHASES_COMPARISON.md)
- [Speed & Quality Comparison](/Users/sbu/local-llm-mcp/SPEED_QUALITY_COMPARISON.md)
- [Skills Integration Guide](/Users/sbu/local-llm-mcp/SKILLS_INTEGRATION_README.md)
