# Spec 4: Monitoring & Analytics Dashboard

**Status**: ⏳ 數據驅動實作
**Created**: 2026-01-16
**Trigger Condition**: Spec 2 或 3 啟用後需要監控

---

## Why（動機）

### 問題
- **缺乏可見性**：不知道本地/API 使用比例
- **成本黑箱**：無法追蹤成本節省效果
- **質量盲區**：無法比較本地 vs API 質量差異
- **決策困難**：缺乏數據支持優化方向

### 機會
- Spec 2/3 啟用後會產生大量運行數據
- 統計資訊可指導後續優化（Spec 5/6）
- 成本分析可量化 ROI

---

## What（核心內容）

### 1. 統計收集層

**收集指標**：
```python
# 每次 agent 呼叫記錄
{
    "timestamp": "2026-01-16T10:30:00Z",
    "agent": "tester",
    "model": "local-llm-mcp:iquest-40b",  # 或 "claude-sonnet-4.5"
    "fallback": false,
    "success": true,
    "duration_ms": 1250,
    "token_count": 450,
    "task_type": "unit_test",
    "cost_usd": 0.0  # 本地為 0
}
```

**存儲方案**：
- SQLite（本地檔案，簡單快速）
- 或 JSON Lines（每日一檔）

### 2. 成本計算模組

**計算邏輯**：
```python
# API 成本（Claude Sonnet 4.5）
INPUT_COST = 0.003 / 1000   # $3 per 1M tokens
OUTPUT_COST = 0.015 / 1000  # $15 per 1M tokens

# 本地成本（MLX + IQuest-40B）
LOCAL_COST = 0.0  # 簡化模型（實際有電費但忽略）

# 計算節省
total_saved = sum(
    (INPUT_COST * record.input_tokens + OUTPUT_COST * record.output_tokens)
    for record in records if record.model.startswith("local-llm-mcp")
)
```

### 3. 儀表板（CLI 或 Web）

**選項 A：CLI Dashboard（優先）**
```bash
$ claude-stats

┌─────────────── Agent Statistics (Last 7 Days) ───────────────┐
│ Agent     │ Total │ Local │ API │ Fallback │ Success Rate │
├───────────┼───────┼───────┼─────┼──────────┼──────────────┤
│ TESTER    │  150  │  120  │  30 │    5     │    98.0%     │
│ DEVELOPER │  200  │  100  │ 100 │   15     │    95.5%     │
│ REVIEWER  │   80  │    0  │  80 │    0     │   100.0%     │
└───────────┴───────┴───────┴─────┴──────────┴──────────────┘

Model: MLX IQuest-Coder-V1-40B-Instruct-4bit
Status: Loaded (25GB RAM)

Cost Analysis:
  Total API Cost:    $12.50
  Estimated Original: $28.75
  Savings:           $16.25 (56.5%)

Performance:
  Avg Local Duration:  1.2s
  Avg API Duration:    3.5s
  Speedup:            2.9x
```

**選項 B：Web Dashboard（可選）**
- 圖表：成本趨勢、成功率、Fallback 頻率
- 過濾：按 agent、時間範圍、任務類型
- 導出：CSV/JSON

### 4. 告警機制

**觸發條件**：
```yaml
alerts:
  - name: high_fallback_rate
    condition: fallback_rate > 0.3
    message: "Fallback 頻率過高，檢查本地模型狀態"

  - name: low_success_rate
    condition: success_rate < 0.9
    message: "成功率過低，考慮暫時切回全 API"

  - name: cost_spike
    condition: daily_cost > avg_daily_cost * 1.5
    message: "成本異常升高"

  - name: model_not_loaded
    condition: model_status != "loaded"
    message: "MLX 模型未載入，請檢查 local-llm-mcp 狀態"
```

---

## Success Criteria（驗收標準）

### 功能驗收
- [ ] 統計收集正確記錄所有 agent 呼叫
- [ ] 正確區分 local-llm-mcp 和 API 呼叫
- [ ] 成本計算準確（對比手動計算）
- [ ] 儀表板正確顯示所有指標
- [ ] 告警機制正常觸發

### 效能驗收
- [ ] 統計收集延遲 < 10ms（不影響 agent 執行）
- [ ] 儀表板載入時間 < 2s
- [ ] 數據庫大小增長可控（< 100MB/月）

### 可用性驗收
- [ ] CLI 命令直觀易用
- [ ] 指標解釋清楚（有 help 文字）
- [ ] 支援常見時間範圍（今日、本週、本月）

---

## 觸發條件（何時開始實作）

### 必要條件（OR）
- Spec 2 啟用並運行 > 1 週
- Spec 3 啟用並運行 > 1 週

### 充分條件（OR）
- 需要量化成本節省效果（向管理層報告）
- 需要數據支持 Spec 5/6 決策
- Fallback 頻率異常，需要監控

### 決策流程
```
Spec 2 或 3 啟用
    ↓
運行 1 週
    ↓
[需要可見性] → 啟動 Spec 4
[暫時不需要] → 繼續觀察，記錄手動統計
```

---

## Dependencies

### 前置依賴
- Spec 2 或 3 至少一個啟用
- Hooks 系統支援 `on_agent_complete` 事件

### 技術依賴
- SQLite 或檔案系統（儲存）
- CLI 庫（如 Rich/Textual）

---

## Risks & Mitigation

| 風險 | 機率 | 影響 | 緩解措施 |
|------|------|------|----------|
| 統計收集影響效能 | 低 | 中 | 非同步記錄 |
| 數據量過大 | 中 | 低 | 定期清理舊數據 |
| 成本計算不準確 | 低 | 中 | 對比 Claude API 帳單 |

---

## Design Considerations

### 1. CLI vs Web

**初版選擇**：CLI Dashboard

**理由**：
- 快速實作
- 符合開發者習慣
- 無需額外部署

**後續可選**：Web Dashboard（若需要分享報告）

### 2. 存儲方案

**選擇**：SQLite

**理由**：
- 支援查詢（時間範圍、過濾）
- 檔案型，無需額外服務
- Python 原生支援

**Schema**：
```sql
CREATE TABLE agent_calls (
    id INTEGER PRIMARY KEY,
    timestamp TEXT,
    agent TEXT,
    model TEXT,  -- "local-llm-mcp:iquest-40b" 或 "claude-sonnet-4.5"
    fallback BOOLEAN,
    success BOOLEAN,
    duration_ms INTEGER,
    input_tokens INTEGER,
    output_tokens INTEGER,
    task_type TEXT,
    error_message TEXT
);

CREATE INDEX idx_timestamp ON agent_calls(timestamp);
CREATE INDEX idx_agent ON agent_calls(agent);
CREATE INDEX idx_model ON agent_calls(model);
```

### 3. 隱私考量

**不記錄**：
- 實際程式碼內容
- 檔案路徑（僅記錄檔案數量）
- 敏感資訊

**僅記錄**：
- 統計指標
- 成功/失敗狀態
- 時間和成本

---

## TODO

**⏳ 待 Spec 2 或 3 啟用後根據監控需求決定實作時機**

實作前需要：
1. Spec 2 或 3 至少一個運行 > 1 週
2. 確認需要哪些指標（可能需要用戶訪談）
3. 選擇 CLI 或 Web（或兩者）
4. 更新 `tasks.md` 和 `test_manifest.md`

---

## Related Specs

- **Spec 2**: TESTER Replacement（監控對象）
- **Spec 3**: DEVELOPER Augmentation（監控對象）
- **Spec 5**: Tool Expansion（數據支持決策）
- **Spec 6**: REVIEWER Integration（數據支持決策）

---

## Notes

- 本 spec 是**支持性基礎設施**，不直接節省成本，但提供決策數據
- 可與 Spec 2/3 並行開發（如果並行化資源足夠）
- CLI 版本優先，Web 版本可選
- 數據保留策略：預設 90 天，可配置
- 需整合 `local-llm-mcp` 的 ModelSingleton 狀態監控
