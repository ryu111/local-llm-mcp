# Spec 5: Tool Expansion（可選）

**Status**: ⏳ 數據驅動實作
**Created**: 2026-01-16
**Trigger Condition**: Spec 2 + 3 成功，本地成功率 > 85%

---

## Why（動機）

### 問題
- **重複性任務浪費 Token**：boilerplate、docstring、型別定義等
- **簡單任務仍需呼叫模型**：即使是本地模型也有延遲
- **成本優化瓶頸**：Spec 2 + 3 後，剩餘可優化空間在工具化

### 機會
- **Spec 2 + 3 驗證**：local-llm-mcp 已證明可靠
- **MCP 工具生態**：可新增專用工具替代模型呼叫
- **極致優化**：將成本節省推向 70-80%

---

## What（核心內容）

### 1. 擴展 `local-llm-mcp` MCP 工具

**現有工具**（Spec 1 已實作）：
- `generate_tests` - 單元測試生成
- `analyze_code` - 程式碼分析
- `explain_code` - 程式碼解釋

**新增工具**：

**Tool 4: `generate_boilerplate`**
```python
# 無需模型，純模板生成
generate_boilerplate(
    type="fastapi_endpoint",
    name="get_user",
    params={"user_id": "str"}
)
# → 生成標準 FastAPI endpoint 程式碼
```

**Tool 5: `generate_docstring`**
```python
# 使用 IQuest-40B，低溫度確保一致性
generate_docstring(
    code="""
    def calculate_sharpe(returns, risk_free_rate):
        ...
    """,
    style="google"
)
# → 生成 Google style docstring
```

**Tool 6: `generate_types`**
```python
# 靜態分析 + 模型輔助
generate_types(
    file="src/services/user.py",
    style="TypedDict"  # or "dataclass"
)
# → 生成 TypedDict/dataclass 定義
```

**Tool 7: `add_error_handling`**
```python
# 程式碼轉換工具
add_error_handling(
    code="""
    def fetch_user(id):
        return db.query(...)
    """,
    style="try_except"  # or "result_type"
)
# → 加入標準錯誤處理
```

### 2. 整合至 DEVELOPER Agent

**修改 `developer-local.md`**：
```yaml
tools:
  # 現有工具
  - generate_tests
  - analyze_code
  - explain_code
  # 新增工具
  - generate_boilerplate
  - generate_docstring
  - generate_types
  - add_error_handling

workflow:
  # 優先使用工具，失敗才用完整模型
  1. Check if task matches tool pattern
  2. If yes: Use MCP tool
  3. If no or tool fails: Use local model (IQuest-40B)
  4. If local fails: Fallback to API
```

### 3. 工具路由邏輯

```python
# 虛擬碼
def handle_developer_task(task):
    # Level 1: 檢查是否有對應 MCP 工具
    if tool := find_matching_mcp_tool(task):
        result = await call_mcp_tool(tool, task)
        if result.success:
            return result

    # Level 2: 本地模型（完整推理）
    result = await call_local_model(task)  # IQuest-40B
    if result.success:
        return result

    # Level 3: API Fallback
    return await call_api_model(task)
```

---

## Success Criteria（驗收標準）

### 功能驗收
- [ ] 4 個新工具正確實作並通過測試
- [ ] 工具路由邏輯正確判斷
- [ ] 工具失敗時正確 Fallback 至模型
- [ ] 所有現有開發任務通過（回歸測試）

### 效能驗收
- [ ] 工具執行時間 < 500ms（對比模型 1-3s）
- [ ] 工具成功率 > 90%（對於匹配的任務）
- [ ] 工具使用率 > 20%（佔所有開發任務）

### 成本驗收
- [ ] 工具覆蓋的任務零成本（無 token 消耗）
- [ ] 總成本節省 > 10%（在 Spec 2 + 3 基礎上）

### 質量驗收
- [ ] 工具生成程式碼符合專案規範（通過 REVIEWER）
- [ ] Docstring 品質可接受（人工抽樣 20 個）

---

## 觸發條件（何時開始實作）

### 必要條件（AND）
1. **Spec 2 + 3 成功**：
   - TESTER 本地成功率 > 80%
   - DEVELOPER 本地成功率 > 80%
   - 總成本節省 > 40%
2. **使用數據支持**：
   - Boilerplate 類任務 > 15%（可工具化）
   - Docstring 任務 > 10%

### 充分條件（OR）
- 整體本地成功率 > 85%（模型能力足夠）
- 重複性任務導致成本仍高

### 決策流程
```
Spec 2 + 3 運行 1 個月
    ↓
數據分析：任務類型分佈、重複性任務佔比
    ↓
[成功率 > 85% AND 重複性任務 > 20%] → 啟動 Spec 5
[否則] → 繼續優化 Spec 2/3 或等待
```

---

## Dependencies

### 前置依賴
- Spec 2 + 3 成功並穩定運行
- `local-llm-mcp` MCP Server 支援新增工具

### 技術依賴
- 程式碼解析工具（如 `ast` 模組）
- 模板引擎（如 Jinja2）
- IQuest-40B 用於 docstring 生成

---

## Risks & Mitigation

| 風險 | 機率 | 影響 | 緩解措施 |
|------|------|------|----------|
| 工具生成品質不穩定 | 中 | 中 | Fallback 至模型 |
| 任務匹配誤判 | 中 | 低 | 保守匹配規則 |
| 維護成本增加 | 低 | 中 | 模板化，減少自定義邏輯 |
| 專案規範變化導致工具失效 | 低 | 低 | 版本化模板 |

---

## Design Considerations

### 1. 工具 vs 模型權衡

| 維度 | MCP 工具 | IQuest-40B |
|------|----------|------------|
| 速度 | 快（< 500ms） | 中（1-3s） |
| 成本 | 零 | 零（本地） |
| 靈活性 | 低（模板化） | 高 |
| 品質穩定性 | 高（確定性） | 中（隨機性） |

**結論**：
- 標準化任務 → MCP 工具
- 需要創意/複雜任務 → IQuest-40B

### 2. 工具優先級

**Phase 1（必須）**：
1. `generate_boilerplate`：高頻、零成本
2. `generate_docstring`：高頻、可用低溫度模型

**Phase 2（可選）**：
3. `generate_types`：中頻、有價值
4. `add_error_handling`：低頻、但標準化

**實作策略**：先做 Phase 1，驗證後再做 Phase 2

---

## Tool Specifications

### `generate_boilerplate`

**輸入**：
```json
{
  "type": "fastapi_endpoint",
  "name": "get_user",
  "params": {"user_id": "str"},
  "return_type": "User"
}
```

**輸出**：
```python
@app.get("/users/{user_id}")
async def get_user(user_id: str) -> User:
    """Get user by ID."""
    try:
        user = await user_service.get_by_id(user_id)
        if not user:
            raise HTTPException(404, "User not found")
        return user
    except Exception as e:
        logger.error(f"Failed to get user: {e}")
        raise HTTPException(500, "Internal server error")
```

### `generate_docstring`

**輸入**：
```json
{
  "code": "def calculate_sharpe(returns, risk_free_rate): ...",
  "style": "google"
}
```

**輸出**：
```python
"""Calculate Sharpe ratio.

Args:
    returns: Array of returns
    risk_free_rate: Risk-free rate (annualized)

Returns:
    float: Sharpe ratio

Raises:
    ValueError: If returns is empty
"""
```

---

## TODO

**⏳ 待 Spec 2 + 3 成功後根據數據決定實作時機**

實作前需要：
1. Spec 2 + 3 穩定運行 1 個月以上
2. 分析任務類型分佈（找出可工具化任務）
3. 設計工具模板（可能需要收集專案規範）
4. 擴展 `local-llm-mcp` 工具註冊
5. 更新 `tasks.md` 和 `test_manifest.md`

---

## Related Specs

- **Spec 2**: TESTER Replacement（前置依賴）
- **Spec 3**: DEVELOPER Augmentation（前置依賴）
- **Spec 4**: Monitoring Dashboard（追蹤工具使用率）

---

## Notes

- 本 spec 是**可選優化**，非必要
- 僅在 Spec 2 + 3 成功且數據支持時實作
- 工具生成品質必須達標，否則保持模型方案
- 可分階段實作（先做 1-2 個工具驗證）
- 成功標準：成本節省 > 維護成本
- 所有新工具都整合進 `local-llm-mcp` MCP Server
