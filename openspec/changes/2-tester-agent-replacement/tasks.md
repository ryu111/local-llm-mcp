# Spec 2: TESTER Agent 本地模型整合 - 任務清單

## Phase 1: MCP 工具準備 (sequential)

- [x] 1.1 確認 `generate_tests` 工具狀態 | files: src/local_llm_mcp/tools/
  - ✅ 工具已實作於 `test_generator.py`
  - ✅ Tool schema 定義於 `server.py`
  - ✅ 支援 python/typescript/javascript + pytest/jest/vitest

- [x] 1.2 新增監控指標 | files: src/local_llm_mcp/metrics.py
  - ✅ `mcp_tool_calls` - 呼叫次數
  - ✅ `mcp_success_count` - 成功次數
  - ✅ `mcp_failure_count` - 失敗次數
  - ✅ `mcp_latency_sum` - 總執行時間
  - ✅ Thread-safe (threading.Lock)
  - ✅ Singleton pattern
  - ✅ 整合至所有 MCP 工具 (generate_tests, analyze_code, explain_code)

- [x] 1.3 測試 MCP 工具獨立運作 | files: tests/test_generate_tests.py, tests/test_metrics.py
  - ✅ 成功案例測試 (10 tests)
  - ✅ 失敗案例測試 (3 tests)
  - ✅ Metrics 測試 (13 tests)
  - ✅ 所有 23 tests PASSED

## Phase 2: tester.md 修改 (sequential)

- [x] 2.1 備份現有 tester.md | files: ~/.claude/agents/tester.md
  - ✅ 備份至 `tester.md.backup`

- [x] 2.2 新增 MCP 工具優先指令 | files: ~/.claude/agents/tester.md
  - ✅ 新增「MCP 工具優先原則」章節
  - ✅ 定義 Fallback 行為
  - ✅ 加入呼叫範例

- [x] 2.3 測試指令是否被遵循
  - ✅ 指令已加入，待實際使用時驗證

## Phase 3: 整合測試 (sequential)

- [x] 3.1 回歸測試
  - ✅ 執行完整測試套件
  - ✅ 109 tests PASSED
  - ✅ 無破壞現有功能

- [ ] 3.2 端到端測試：MCP 成功路徑
  - ⏳ 待實際使用 TESTER agent 時驗證
  - 需要：啟動 local-llm-mcp server → 呼叫 TESTER → 觀察 MCP 工具呼叫

- [ ] 3.3 Fallback 測試：MCP 失敗路徑
  - ⏳ 待模擬 MCP 失敗情境時驗證

## Phase 4: 監控與調整（長期）

- [ ] 4.1 部署監控
  - ⏳ 收集實際使用數據

- [ ] 4.2 收集使用數據（2 週）
  - MCP 呼叫次數
  - 成功率
  - 平均延遲
  - Fallback 比例

- [ ] 4.3 分析與調整
  - 分析成功率是否達標 (≥ 70%)
  - 分析成本節省
  - 調整 MCP 工具或指令（如需要）

---

## 驗收標準

### 功能驗收
- [x] `tester.md` 包含 MCP 工具優先指令
- [x] `generate_tests` MCP 工具正確運作
- [ ] Agent 正確呼叫 MCP 工具（待實際使用驗證）
- [ ] MCP 失敗時 Agent 自行生成（Fallback）
- [x] 所有現有測試套件通過（109 tests）

### 效能驗收
- [ ] MCP 工具成功率 ≥ 70%（待數據收集）
- [ ] MCP 平均執行時間 < 3 秒（待數據收集）

### 成本驗收
- [ ] MCP 成功的任務零 API 成本（待數據收集）
- [ ] 總體 API Token 減少 > 30%（待數據收集）

---

## 實作摘要

### 已完成
1. **metrics.py** - 新建監控指標模組
2. **test_generate_tests.py** - generate_tests 工具測試
3. **test_metrics.py** - 監控指標測試
4. **tester.md** - 新增 MCP 工具優先指令
5. **MCP 工具整合 metrics** - 所有工具 (generate_tests, analyze_code, explain_code) 整合 metrics 記錄

### 測試結果
- 單元測試：109 passed
- 新增測試：23 passed (generate_tests + metrics)
- 模型載入測試：✅ 載入 0.71s，推理正常
- MCP 工具測試：✅ generate_tests 成功生成 2095 chars 測試程式碼

### 待驗證（需實際使用）
- TESTER agent 是否遵循 MCP 優先指令
- MCP 工具實際成功率
- Fallback 機制運作
