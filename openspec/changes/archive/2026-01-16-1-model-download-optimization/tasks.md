# Spec 1: Model Download & Optimization - Tasks

> **Execution Mode**: Loop Mode (Immediate)
> **Total Estimated Time**: 5-7 hours

---

## Progress

- **Total Tasks**: 18
- **Completed**: 2
- **Status**: IN_PROGRESS (Phase 2)

---

## Phase 1: Model Download (sequential) | Est: 1-2h ✅ COMPLETED

> **Note**: 模型已成功下載完成（20.85 GB）

- [x] **1.1** 監控模型下載進度 | files: download_model.py | time: 10-15min
  - ✅ IQuest-Coder-V1-40B-Instruct-4bit 下載完成
  - ✅ 下載時間：22 分鐘

- [x] **1.2** 驗證模型完整性 | time: 5min
  - ✅ config.json 存在
  - ✅ 模型檔案大小：20.85 GB
  - ✅ 驗證通過

---

## Phase 2: LLM Server Setup (sequential, depends: 1) | Est: 30min

- [ ] **2.1** 啟動 MLX LLM Server | files: local_llm_launcher.py | time: 10min
  - 執行：`./local_llm_launcher.py`
  - 確認 Server 啟動訊息
  - 確認監聽 `http://localhost:1234`

- [ ] **2.2** 測試 LLM Server 基本功能 | time: 10min
  - 發送測試請求到 `/v1/chat/completions`
  - 確認回應正常
  - 記錄 TTFT (Time To First Token)

- [ ] **2.3** 調整 Server 參數（如需要）| files: local_llm_launcher.py | time: 10min
  - 根據測試結果調整 timeout
  - 調整 temperature（建議 0.1）
  - 調整 max_tokens

---

## Phase 3: MCP Server Optimization (sequential, depends: 2) | Est: 30min

- [ ] **3.1** 調整 MCP Server timeout 參數 | files: server.py | time: 10min
  - LLM Request timeout: 30s -> 120s
  - MCP Tool timeout: 60s -> 180s

- [ ] **3.2** 驗證 Skills 自動載入 | time: 10min
  - 啟動 MCP Server
  - 確認 Skills 載入日誌
  - 預期：`INFO - 載入 3 個 Skills: dev, review, testing`

- [ ] **3.3** 測試 Skills 注入 prompts | time: 10min
  - 使用 debug 模式查看實際 prompt
  - 確認 testing.md / dev.md 內容被注入

---

## Phase 4: Benchmark Testing (parallel, depends: 3) | Est: 1h

> **Note**: 這些測試可以並行執行

- [ ] **4.1** 建立速度測試腳本 | output: benchmark_speed.sh | time: 15min
  - 測量 tokens/s
  - 測量 TTFT
  - 多次測試取平均
  - 目標：12-20 tok/s

- [ ] **4.2** 建立記憶體測試腳本 | output: benchmark_memory.sh | time: 15min
  - 監控 RAM 使用
  - 使用 `top` 或 `htop`
  - 目標：< 30GB

- [ ] **4.3** 執行速度測試 | time: 15min
  - 執行 benchmark_speed.sh
  - 記錄結果
  - 與目標對比

- [ ] **4.4** 執行記憶體測試 | time: 15min
  - 執行 benchmark_memory.sh
  - 記錄結果
  - 與目標對比

---

## Phase 5: E2E Verification (sequential, depends: 4) | Est: 1h

- [ ] **5.1** 測試 generate_tests 工具 | time: 20min
  - 使用真實程式碼測試
  - 驗證輸出格式
  - 確認 Skills 知識整合

- [ ] **5.2** 測試 analyze_code 工具 | time: 20min
  - 分析複雜度測試
  - 分析安全性測試
  - 分析風格測試

- [ ] **5.3** 測試 explain_code 工具 | time: 20min
  - 簡短解釋測試
  - 詳細解釋測試
  - 確認 dev.md 知識整合

---

## Phase 6: Documentation (parallel, depends: 5) | Est: 1-2h

> **Note**: 這些文檔可以並行撰寫

- [ ] **6.1** 更新 README.md | files: README.md | time: 30min
  - 新模型資訊（IQuest-40B）
  - 效能數據（速度、記憶體、品質）
  - 架構圖更新

- [ ] **6.2** 建立 QUICK_START.md | output: QUICK_START.md | time: 30min
  - 5 分鐘快速啟動
  - 步驟：下載 -> 啟動 -> 驗證
  - 包含所有必要指令

- [ ] **6.3** 建立 TROUBLESHOOTING.md | output: TROUBLESHOOTING.md | time: 30min
  - 常見問題清單
  - 解決方案
  - 回滾方案
  - 聯絡方式

---

## Task Dependencies Graph

```
Phase 1 (Download)
    │
    ▼
Phase 2 (LLM Server)
    │
    ▼
Phase 3 (MCP Server)
    │
    ▼
Phase 4 (Benchmarks) ──┬── 4.1 Speed Script ──┐
                       │                       │
                       ├── 4.2 Memory Script ──┤
                       │                       │
                       ├── 4.3 Speed Test ─────┤
                       │                       │
                       └── 4.4 Memory Test ────┘
                                  │
                                  ▼
Phase 5 (E2E Verification) ── Sequential
    │
    ▼
Phase 6 (Documentation) ──┬── 6.1 README
                          ├── 6.2 QUICK_START
                          └── 6.3 TROUBLESHOOTING
```

---

## Parallel Execution Opportunities

### Within Phase 4 (Benchmark Testing)
```
4.1 + 4.2  →  同時建立腳本
4.3 + 4.4  →  同時執行測試（需要足夠資源）
```

### Within Phase 6 (Documentation)
```
6.1 + 6.2 + 6.3  →  全部可並行撰寫
```

---

## Estimated Time Breakdown

| Phase | Sequential Tasks | Parallel Opportunities | Est. Time |
|-------|------------------|----------------------|-----------|
| Phase 1 | 2 | 0 | 20min |
| Phase 2 | 3 | 0 | 30min |
| Phase 3 | 3 | 0 | 30min |
| Phase 4 | 4 | 2 sets | 30min (parallel) |
| Phase 5 | 3 | 0 | 1h |
| Phase 6 | 3 | 3 | 30min (parallel) |
| **Total** | **18** | **5** | **3.5-4h** |

**With buffer for issues**: 5-7h

---

## Exit Criteria

### Per Task
- Task marked complete only when:
  - [ ] Output verified manually
  - [ ] No error messages
  - [ ] Meets success criteria from proposal.md

### Per Phase
- Phase marked complete only when:
  - [ ] All tasks in phase completed
  - [ ] Phase-level verification passed

### Overall Spec
- Spec marked complete only when:
  - [ ] All 7 Success Criteria passed (from proposal.md)
  - [ ] All documentation updated
  - [ ] No known blocking issues

---

## Notes for Loop Execution

1. **Model Download is Blocking**: Phase 1 必須等待完成才能繼續
2. **Keep LLM Server Running**: Phase 2 完成後保持 Server 運行
3. **Parallel When Possible**: Phase 4 和 6 盡量並行執行
4. **Record All Metrics**: 記錄所有效能數據供後續分析
5. **Document Issues Immediately**: 遇到問題立即記錄到 TROUBLESHOOTING.md
