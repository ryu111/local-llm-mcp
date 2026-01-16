# Spec 6: REVIEWER Agent Integration（可選）

**Status**: ⏳ 數據驅動實作
**Created**: 2026-01-16
**Trigger Condition**: Spec 2-4 成功，系統穩定運行

---

## Why（動機）

### 問題
- **REVIEWER 仍使用 API**：審查任務頻繁但相對固定
- **審查規則可本地化**：Code smells、OWASP 檢查表等可離線執行
- **成本優化最後一塊拼圖**：DEVELOPER + TESTER 本地化後，REVIEWER 成為主要成本來源

### 機會
- **Spec 2-4 驗證**：Fallback Pattern 已成熟
- **審查 Skill 完善**：`review` skill 包含完整檢查表
- **可結合靜態分析**：ESLint、Pylint 等工具輔助
- **IQuest-40B**：SWE-Bench 76.2%，理解程式碼邏輯

---

## What（核心內容）

### 1. 設計 `reviewer-local.md`

```yaml
# ~/.claude/agents/reviewer-local.md
model: local-llm-mcp:iquest-40b  # 透過 MCP Server
fallback_model: claude-sonnet-4.5
fallback_conditions:
  - security_critical: true     # 安全審查用 API
  - architectural_review: true  # 架構審查用 API
  - file_count > 3              # 多檔案審查用 API
max_retries: 2
timeout: 90s
```

**路由規則**：
- 簡單審查（單檔案、非安全）→ 本地 MCP
- 複雜審查（多檔案、架構、安全）→ API
- 本地失敗 → Fallback API

### 2. 新增 MCP 工具：`review_code`

```python
# 新增至 local-llm-mcp
from local_llm_mcp.tools import review_code

result = await review_code(
    code=source_code,
    language="python",
    review_type="general",  # or "security", "style"
    checklist="code_smells"  # 使用內建檢查表
)
```

**審查類型**：
- `general` - 一般程式碼審查
- `security` - 安全審查（OWASP）
- `style` - 風格審查（Clean Code）
- `complexity` - 複雜度審查

### 3. 整合 `review` Skill

**本地審查流程**：
```
1. 載入 review skill 檢查表
2. 執行靜態分析工具（ESLint/Pylint）
3. 本地模型執行審查（參考檢查表）
4. 合併結果 → 審查報告
```

**檢查表**（來自 `~/.claude/skills/review/`）：
- Code Smells（22 種）
- OWASP Top 10
- SOLID 原則
- Clean Code 規範

### 4. 靜態分析整合（可選）

**工具**：
```yaml
static_analysis:
  python:
    - pylint
    - mypy
    - bandit  # 安全檢查
  typescript:
    - eslint
    - typescript-eslint
    - semgrep  # 安全檢查
```

**整合方式**：
```python
# 虛擬碼
def review_with_local(code, language):
    # 1. 靜態分析
    static_issues = run_static_analysis(code, language)

    # 2. MCP 工具審查
    mcp_review = await review_code(
        code=code,
        language=language,
        checklist=load_review_skill()
    )

    # 3. 合併結果
    return merge_reviews(static_issues, mcp_review)
```

### 5. 智能路由

```python
# 虛擬碼
def classify_review_task(task):
    if task.is_security_critical:
        return API_MODEL  # 安全審查用 API

    if task.is_architectural:
        return API_MODEL  # 架構審查用 API

    if task.file_count > 3:
        return API_MODEL  # 多檔案用 API

    return LOCAL_MCP_WITH_FALLBACK
```

---

## Success Criteria（驗收標準）

### 功能驗收
- [ ] `reviewer-local.md` 正確載入
- [ ] `review_code` MCP 工具正常運作
- [ ] 智能路由正確判斷任務類型
- [ ] 靜態分析正確整合（如啟用）
- [ ] Fallback 機制正常運作
- [ ] 所有現有審查任務通過（回歸測試）

### 效能驗收
- [ ] 簡單審查本地成功率 ≥ 75%
- [ ] 複雜審查正確路由至 API（誤判率 < 5%）
- [ ] 平均執行時間 < API 版本的 70%（靜態分析有開銷）

### 成本驗收
- [ ] 審查任務 API 呼叫減少 > 30%
- [ ] 總成本節省 > 5-10%（在 Spec 2-5 基礎上）

### 質量驗收（關鍵）
- [ ] 本地審查發現 bug 率 ≥ API 版本的 80%
- [ ] 無重大安全漏洞遺漏（透過測試驗證）
- [ ] 開發者滿意度不降低

---

## 觸發條件（何時開始實作）

### 必要條件（AND）
1. **Spec 2-4 成功**：
   - TESTER 本地成功率 > 80%
   - DEVELOPER 本地成功率 > 80%
   - Monitoring Dashboard 穩定運行
2. **系統穩定**：
   - 整體運行 > 2 個月
   - Fallback 頻率 < 15%
   - 無重大質量事件

### 充分條件（OR）
- 審查任務佔總 API 成本 > 20%
- 用戶反饋希望進一步降低成本

### 決策流程
```
Spec 2-4 運行 2 個月
    ↓
數據分析：審查任務佔比、審查類型分佈
    ↓
風險評估：質量影響、安全風險
    ↓
[佔比 > 20% AND 風險可控] → 啟動 Spec 6
[否則] → 保持現狀或等待更好時機
```

---

## Dependencies

### 前置依賴
- Spec 2 + 3 成功並穩定運行
- Spec 4 Monitoring Dashboard 可用
- `review` skill 完善

### 技術依賴
- `local-llm-mcp` MCP Server 支援 `review_code` 工具
- 靜態分析工具（Pylint, ESLint, Bandit, Semgrep）
- Agent routing 支援智能路由
- Hooks 系統支援審查事件

### 硬體需求
- Apple Silicon (M1/M2/M3/M4)
- RAM ≥ 32GB（建議 64GB）
- 模型佔用 ~25GB

---

## Risks & Mitigation

| 風險 | 機率 | 影響 | 緩解措施 |
|------|------|------|----------|
| 本地審查遺漏安全漏洞 | 中 | **極高** | 安全審查強制用 API |
| 審查品質不穩定 | 中 | 高 | Fallback + 質量監控 |
| 靜態分析誤報過多 | 低 | 中 | 可配置規則 |
| 開發者不信任本地審查 | 低 | 中 | A/B 測試，逐步推廣 |

---

## Design Considerations

### 1. 保守策略（質量優先）

**原則**：寧可多用 API，不可犧牲質量

**強制 API 場景**：
```yaml
ALWAYS_API:
  - Security-critical code (authentication, authorization, crypto)
  - Payment/financial logic
  - Architectural decisions
  - Multi-module refactoring
  - Database migration
```

### 2. 靜態分析 vs 模型

**選擇**：兩者結合

**理由**：
- 靜態分析：確定性高、速度快、無成本
- IQuest-40B：理解語意、發現邏輯問題
- API Fallback：處理複雜/安全問題

**權重**：
```
靜態分析: 40%（格式、常見 bug）
本地模型: 40%（邏輯、設計）
API Fallback: 20%（複雜/安全）
```

### 3. 審查類型分類

**簡單審查（可本地化）**：
- 單檔案修改
- Code style 檢查
- 簡單 bug 檢查
- 命名規範

**複雜審查（必須 API）**：
- 安全審查
- 架構審查
- 多檔案關聯審查
- 效能優化建議

### 4. 與 Skill 整合

**`review` skill 提供**：
- Code Smells 檢查表
- OWASP 檢查表
- SOLID 原則指南

**MCP 工具使用**：
```python
# 透過 MCP 呼叫
result = await review_code(
    code=code,
    language="python",
    review_type="general",
    checklist="code_smells,owasp,solid"
)
```

---

## Quality Assurance（質量保證）

### 測試策略

**對比測試**：
```python
# 同一組程式碼，分別用本地和 API 審查
test_cases = [
    "simple_function.py",
    "class_with_bug.py",
    "security_vulnerable.py",
    ...
]

for case in test_cases:
    local_review = await review_code(case)  # MCP
    api_review = await review_with_api(case)

    # 比較發現的問題數量和類型
    compare_reviews(local_review, api_review)
```

**安全測試**：
```python
# 故意引入 OWASP Top 10 漏洞
vulnerable_code = [
    sql_injection_example,
    xss_example,
    ...
]

for code in vulnerable_code:
    review = await review_code(code, review_type="security")
    assert "security issue" in review.findings
```

### 持續監控

**Spec 4 Dashboard 新增指標**：
```yaml
reviewer_metrics:
  - local_success_rate
  - bugs_found_rate  # 本地 vs API
  - security_miss_rate  # 遺漏安全問題比例
  - developer_satisfaction
```

**告警**：
```yaml
alerts:
  - name: security_miss
    condition: security_miss_rate > 0.05
    action: 切回全 API

  - name: quality_drop
    condition: bugs_found_rate < 0.8
    action: 增加 API 使用比例
```

---

## TODO

**⏳ 待 Spec 2-4 成功後根據數據決定實作時機**

實作前需要：
1. Spec 2-4 穩定運行 2 個月以上
2. 分析審查任務類型分佈
3. 實作 `review_code` MCP 工具
4. 設計安全保障機制（強制 API 規則）
5. 準備質量對比測試集
6. 更新 `tasks.md` 和 `test_manifest.md`

---

## Related Specs

- **Spec 2**: TESTER Replacement（前置依賴，Fallback Pattern）
- **Spec 3**: DEVELOPER Augmentation（前置依賴，路由經驗）
- **Spec 4**: Monitoring Dashboard（質量監控）
- **Spec 5**: Tool Expansion（靜態分析工具可共用）

---

## Notes

- 本 spec 是**可選且高風險**，質量影響最大
- **必須有質量保障機制**（強制 API、監控、Fallback）
- 建議最後實作，確保其他 spec 穩定後再考慮
- 成功標準：成本節省 > 5% **且** 質量不降低
- 若質量無法保證，**放棄本 spec**，保持 REVIEWER 全 API
- 可能需要 A/B 測試，逐步推廣（如 10% → 30% → 50%）
- IQuest-40B 在程式碼理解上表現優異，適合審查任務
