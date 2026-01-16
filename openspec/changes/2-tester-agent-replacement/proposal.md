# Spec 2: TESTER Agent 本地模型整合

**Status**: ✅ Phase 1-3 完成，Phase 4 待數據收集
**Created**: 2026-01-16
**Updated**: 2026-01-16

---

## Why（動機）

### 問題
- Claude API 呼叫成本高昂（測試階段頻繁呼叫）
- 網路延遲影響測試執行速度
- 測試任務相對簡單，不需要雲端模型複雜推理

### 機會
- **MLX + IQuest-40B 本地模型**：零成本、低延遲、Apple Silicon 優化
- **MCP 工具整合**：透過 `local-llm-mcp` 提供測試生成能力
- **成本節省潛力**：測試佔總 API 呼叫 30-40%

---

## What（核心內容）

### 核心概念

**不需要建立新的 `tester-local.md` agent！**

```
┌────────────────────────────────────────────────────────────┐
│  現有 tester.md (model: haiku) 保持不變                    │
│                                                            │
│  變更：                                                    │
│  1. tester.md 新增指令：優先使用 MCP 工具生成測試          │
│  2. MCP 工具內部使用本地模型 (IQuest-40B)                  │
│  3. MCP 工具失敗時，tester agent 自行處理                  │
└────────────────────────────────────────────────────────────┘
```

### 架構

```
TESTER Agent (haiku)
    │
    ├─ 1. 嘗試 MCP 工具 ───────────────────────┐
    │      generate_tests(code, language)      │
    │                 │                        │
    │                 ▼                        │
    │      local-llm-mcp MCP Server            │
    │      (MLX + IQuest-40B)                  │
    │                 │                        │
    │      ┌─────────┴─────────┐               │
    │      ▼                   ▼               │
    │   成功 ✅             失敗 ❌            │
    │   返回測試程式碼      返回錯誤           │
    │                                          │
    ├─ 2. MCP 失敗時，Agent 自行生成 ──────────┘
    │      (使用 haiku，作為 fallback)
    │
    └─ 3. 執行測試並報告結果
```

### 1. 修改 `tester.md` 新增 MCP 工具指令

```yaml
# ~/.claude/agents/tester.md 修改部分
# model 保持 haiku 不變

## MCP 工具優先原則（新增）

測試生成時，**必須先嘗試 MCP 工具**：

1. 呼叫 `generate_tests` MCP 工具
   - 使用本地 IQuest-40B 模型
   - 零成本、低延遲

2. 如果 MCP 工具失敗
   - 記錄失敗原因
   - 自行生成測試（使用 haiku）

3. 執行測試並報告結果
```

### 2. MCP 工具內部邏輯

```python
# local-llm-mcp/tools/generate_tests.py

async def generate_tests(
    code: str,
    language: str,
    framework: str = "pytest"
) -> TestResult:
    """
    使用本地 IQuest-40B 生成測試。

    成功：返回測試程式碼
    失敗：返回錯誤訊息，讓 agent 自行處理
    """
    try:
        # 使用本地模型
        result = await llm_client.complete(
            prompt=build_test_prompt(code, language, framework)
        )
        return TestResult(success=True, tests=result)
    except Exception as e:
        # 不在這裡做 fallback，讓 agent 決定
        return TestResult(
            success=False,
            error=str(e),
            fallback_hint="Agent should generate tests directly"
        )
```

### 3. 測試生成流程

```
TESTER 收到任務：為 calculate_sharpe() 生成測試
    │
    ▼
Step 1: 呼叫 MCP 工具
    generate_tests(
        code=source_code,
        language="python",
        framework="pytest"
    )
    │
    ├── 成功 → 取得測試程式碼 → Step 3
    │
    └── 失敗 → Step 2

Step 2: Agent 自行生成（Fallback）
    使用 haiku 模型自行撰寫測試
    │
    ▼
Step 3: 執行測試
    pytest tests/test_xxx.py -v
    │
    ▼
Step 4: 報告結果
```

### 4. 監控指標

在 `local-llm-mcp` MCP Server 記錄：

| 指標 | 說明 | 目標 |
|------|------|------|
| `mcp_tool_calls` | MCP 工具被呼叫次數 | 追蹤使用量 |
| `mcp_success_rate` | MCP 工具成功率 | > 70% |
| `mcp_latency` | MCP 工具執行時間 | < 3s |
| `fallback_count` | Agent fallback 次數 | < 30% |

---

## 與現有架構的差異

### 原方案（不採用）

```yaml
# ❌ 不需要建立這個
# ~/.claude/agents/tester-local.md
model: local-llm-mcp:iquest-40b  # Claude Code 不支援這種 model 值
fallback_model: claude-sonnet-4.5
```

**問題**：
- Claude Code 的 `model` 欄位只支援 `opus` / `sonnet` / `haiku`
- 不支援自定義 MCP 模型
- 不支援 `fallback_model` 語法

### 新方案（採用）

```yaml
# ✅ 保持現有 tester.md
model: haiku  # 維持不變

# 透過指令讓 agent 使用 MCP 工具
# MCP 工具內部使用本地模型
```

**優點**：
- 不需要修改 Claude Code 核心功能
- 利用現有 MCP 工具機制
- Fallback 邏輯由 agent 自然處理
- 符合現有架構

---

## Success Criteria（驗收標準）

### 功能驗收
- [ ] `tester.md` 包含 MCP 工具優先指令
- [ ] `generate_tests` MCP 工具正確運作
- [ ] Agent 正確呼叫 MCP 工具
- [ ] MCP 失敗時 Agent 自行生成（Fallback）
- [ ] 所有現有測試套件通過（回歸測試）

### 效能驗收
- [ ] MCP 工具成功率 ≥ 70%
- [ ] MCP 平均執行時間 < 3 秒
- [ ] 整體測試生成時間不增加

### 成本驗收
- [ ] MCP 成功的任務零 API 成本
- [ ] 總體 API Token 減少 > 30%

---

## 實作步驟

### Phase 1: MCP 工具準備
1. 確認 `generate_tests` 工具已實作
2. 測試工具獨立運作
3. 新增監控指標記錄

### Phase 2: tester.md 修改
1. 新增 MCP 工具優先指令
2. 定義 Fallback 行為
3. 測試指令是否被遵循

### Phase 3: 整合測試
1. 端到端測試：TESTER agent 使用 MCP
2. Fallback 測試：模擬 MCP 失敗
3. 回歸測試：現有測試套件

### Phase 4: 監控與調整
1. 收集 2 週數據
2. 分析成功率和成本節省
3. 調整 MCP 工具或指令

---

## Dependencies

### 前置依賴
- `local-llm-mcp` MCP Server 已安裝並運行
- IQuest-Coder-V1-40B-Instruct-4bit 模型已下載
- `generate_tests` MCP 工具已實作

### 技術依賴
- Claude Code 支援 MCP 工具呼叫（已支援）
- Agent 可讀取並遵循 markdown 指令（已支援）

### 硬體需求
- Apple Silicon (M1/M2/M3/M4)
- RAM ≥ 32GB（建議 64GB）
- 模型佔用 ~25GB

---

## Risks & Mitigation

| 風險 | 機率 | 影響 | 緩解措施 |
|------|------|------|----------|
| Agent 不遵循 MCP 優先指令 | 中 | 中 | 強化指令措辭、加入範例 |
| MCP 成功率 < 70% | 中 | 中 | Fallback 確保可靠性 |
| 測試品質不穩定 | 低 | 高 | Fallback + 人工審核 |

---

## Related Specs

- **Spec 3**: DEVELOPER Agent Augmentation（相同模式）
- **Spec 4**: Monitoring Dashboard（監控需求）
- **Spec 6**: REVIEWER Agent Integration（相同模式）

---

## Notes

- **核心洞察**：不需要新 agent，只需讓現有 agent 使用 MCP 工具
- MCP 工具成為「本地模型的入口」
- Fallback 是自然的：MCP 失敗 → Agent 自行處理
- 此模式可複製到 DEVELOPER、REVIEWER
