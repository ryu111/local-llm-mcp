# 本地模型整合 Skills 方案

> 讓本地 LLM (IQuest-40B) 也能使用 Claude Code 的專業知識 (Skills)

---

## 問題分析

### 當前架構

```
Claude Code Main Agent
  ↓ 讀取 ~/.claude/skills/*.md
  ↓ 使用 skills 指導行為
  ↓ 呼叫 MCP Tools
Local LLM MCP Server
  ↓ 只收到簡單 prompt
  ↓ 沒有 skills 專業知識
本地 LLM (IQuest-40B)
  ↓ 只能基於基礎 prompt 推理
```

### 問題

❌ **本地模型沒有收到 skills 的專業知識**
- Claude Code 的 agents 使用 `dev`, `review`, `testing` 等 skills
- 但這些知識沒有傳遞給本地 LLM
- 導致本地 LLM 品質可能不如預期

---

## 解決方案 A：MCP Server 層注入 Skills ⭐ 推薦

### 原理

在 MCP Server 的 prompts 中，**直接嵌入 skills 內容**作為 system prompt。

### 實作步驟

#### 步驟 1：提取關鍵 Skills 內容

從您的 skills 中提取程式碼相關的核心知識：

**來源 Skills：**
- `~/.claude/skills/dev.md` → 開發最佳實踐
- `~/.claude/skills/review.md` → Code Review 標準
- `~/.claude/skills/testing.md` → 測試策略

**提取內容範例：**

```python
# src/local_llm_mcp/prompts/dev_knowledge.py

DEV_BEST_PRACTICES = """
## Clean Code 原則

1. **命名規範**
   - 函數名：動詞開頭，清楚描述行為
   - 變數名：名詞，避免縮寫
   - 常數：大寫加底線

2. **函數設計**
   - 單一職責：一個函數只做一件事
   - 參數數量：建議 ≤ 3 個
   - 避免副作用

3. **錯誤處理**
   - 明確的錯誤訊息
   - 適當的異常類型
   - 避免空捕捉

4. **設計模式**
   - Strategy: 封裝演算法變化
   - Factory: 物件創建邏輯
   - Dependency Injection: 降低耦合

## 安全實踐

1. **輸入驗證**
   - 永遠驗證使用者輸入
   - 使用白名單而非黑名單
   - 防止 SQL Injection / XSS

2. **密碼處理**
   - 永不明文儲存
   - 使用 bcrypt / Argon2
   - 加鹽哈希

3. **API 安全**
   - 使用 HTTPS
   - Token 有效期限制
   - Rate Limiting
"""

REVIEW_CHECKLIST = """
## Code Review 檢查清單

### 1. 功能性
- [ ] 程式碼是否實現需求？
- [ ] 是否有邊界條件未處理？
- [ ] 錯誤處理是否完整？

### 2. 程式碼品質
- [ ] 命名是否清晰？
- [ ] 是否有重複程式碼（DRY）？
- [ ] 函數長度是否合理（< 50 行）？
- [ ] 複雜度是否過高？

### 3. 安全性
- [ ] 是否有 SQL Injection 風險？
- [ ] 是否有 XSS 風險？
- [ ] 密碼是否安全處理？
- [ ] 敏感資料是否加密？

### 4. 效能
- [ ] 是否有 N+1 查詢？
- [ ] 演算法複雜度是否合理？
- [ ] 是否有記憶體洩漏風險？

### 5. 測試
- [ ] 是否有單元測試？
- [ ] 測試覆蓋率是否足夠？
- [ ] 是否測試邊界條件？
"""

TESTING_STRATEGIES = """
## 測試策略

### 測試金字塔
1. **單元測試**（70%）
   - 測試單一函數/方法
   - 快速執行
   - 隔離測試

2. **整合測試**（20%）
   - 測試模組間互動
   - 資料庫整合
   - API 整合

3. **E2E 測試**（10%）
   - 完整使用者流程
   - 真實環境模擬

### Mock 最佳實踐
- **何時 Mock：**
  - 外部 API 呼叫
  - 資料庫操作
  - 檔案系統操作
  - 時間相關邏輯

- **如何 Mock：**
  - Python: `unittest.mock` / `pytest-mock`
  - JavaScript: `jest.fn()` / `sinon`
  - TypeScript: `jest.spyOn()`

### 邊界測試
- 空值/None
- 空陣列/空字串
- 極大值/極小值
- 負數/零
- 特殊字元
"""
```

---

#### 步驟 2：更新 MCP Prompts

修改現有的 prompts，注入 skills 知識：

```python
# src/local_llm_mcp/prompts/test_generation.py

from .dev_knowledge import TESTING_STRATEGIES

SYSTEM_PROMPT = f"""你是一個專業的測試工程師，擅長編寫高品質的單元測試。

{TESTING_STRATEGIES}

你的任務是根據提供的程式碼生成完整的測試案例。

核心原則：
1. 遵循測試金字塔原則
2. 每個函數都應有對應的測試
3. 包含正常情況和邊界情況
4. 測試命名清晰描述測試目的
5. 適當使用 mock 和 fixture
6. 確保測試可獨立執行
7. 避免測試之間的依賴

測試覆蓋範圍：
- 正常輸入情況（Happy Path）
- 邊界值測試（Boundary Cases）
- 異常情況處理（Exception Handling）
- 空值/None 處理
- 錯誤的參數類型
"""
```

---

#### 步驟 3：新增 Code Review 工具

新增一個專門的 Code Review 工具，使用 `review` skill 的知識：

```python
# src/local_llm_mcp/tools/code_reviewer.py

from ..client import LLMClient
from ..types import CompletionRequest
from ..prompts.dev_knowledge import REVIEW_CHECKLIST

async def review_code(
    client: LLMClient,
    code: str,
    language: str,
    focus: str = "all"  # all, security, performance, quality
) -> str:
    """審查程式碼品質

    Args:
        client: LLM 客戶端
        code: 要審查的程式碼
        language: 程式語言
        focus: 審查重點（all/security/performance/quality）

    Returns:
        審查報告
    """

    focus_prompts = {
        "security": "重點關注安全性問題（SQL Injection、XSS、密碼處理等）",
        "performance": "重點關注效能問題（演算法複雜度、N+1 查詢、記憶體使用等）",
        "quality": "重點關注程式碼品質（命名、重複、複雜度等）",
        "all": "全面審查所有方面"
    }

    system_prompt = f"""你是一個資深的 Code Reviewer，專精於 {language} 程式碼審查。

{REVIEW_CHECKLIST}

審查重點：{focus_prompts[focus]}

請提供：
1. 發現的問題（按嚴重性分級：Critical/High/Medium/Low）
2. 具體的改進建議
3. 範例程式碼（如適用）
4. 整體評分（1-10 分）
"""

    user_prompt = f"""請審查以下 {language} 程式碼：

```{language}
{code}
```

請提供詳細的審查報告。
"""

    request = CompletionRequest(
        prompt=f"{system_prompt}\n\n{user_prompt}",
        max_tokens=2000,
        temperature=0.3,  # 降低隨機性，確保一致性
    )

    return await client.complete(request)
```

---

#### 步驟 4：在 Server 中註冊新工具

```python
# src/local_llm_mcp/server.py

from .tools.code_reviewer import review_code

@app.list_tools()
async def list_tools() -> list[Tool]:
    """列出所有可用的工具"""
    return [
        Tool(
            name="generate_tests",
            description="根據程式碼自動生成單元測試",
            inputSchema={...}
        ),
        Tool(
            name="analyze_code",
            description="分析程式碼的複雜度、安全性和風格",
            inputSchema={...}
        ),
        Tool(
            name="explain_code",
            description="用自然語言解釋程式碼的功能和邏輯",
            inputSchema={...}
        ),
        # === 新增工具 ===
        Tool(
            name="review_code",
            description="專業的程式碼審查，包含安全性、效能和品質分析",
            inputSchema={
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "要審查的程式碼"},
                    "language": {
                        "type": "string",
                        "enum": ["python", "typescript", "javascript"],
                        "description": "程式語言"
                    },
                    "focus": {
                        "type": "string",
                        "enum": ["all", "security", "performance", "quality"],
                        "description": "審查重點（預設：all）"
                    }
                },
                "required": ["code", "language"]
            }
        ),
    ]

@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """處理工具呼叫"""
    # ... 現有程式碼 ...

    # 動態 import 工具函數並執行
    if tool_name == ToolName.GENERATE_TESTS:
        from .tools.test_generator import generate_tests
        result = await generate_tests(llm_client, **arguments)
    elif tool_name == ToolName.ANALYZE_CODE:
        from .tools.code_analyzer import analyze_code
        result = await analyze_code(llm_client, **arguments)
    elif tool_name == ToolName.EXPLAIN_CODE:
        from .tools.code_explainer import explain_code
        result = await explain_code(llm_client, **arguments)
    elif tool_name == ToolName.REVIEW_CODE:  # 新增
        from .tools.code_reviewer import review_code
        result = await review_code(llm_client, **arguments)
    else:
        raise ValueError(f"未知的工具: {name}")

    return [TextContent(type="text", text=result)]
```

---

### 優點

✅ **Skills 知識直接嵌入**
- 本地模型接收到與 Claude 相同的專業知識
- 不需要修改 Claude Code 端

✅ **可控性高**
- 可以選擇性注入特定 skills
- 可以針對不同工具使用不同 skills

✅ **維護簡單**
- Skills 更新時，只需更新 `dev_knowledge.py`

### 缺點

⚠️ **需要手動同步**
- 當您更新 `~/.claude/skills/` 時，需要手動更新 `dev_knowledge.py`

⚠️ **Context 增加**
- 嵌入完整 skills 會增加 prompt 長度
- 但 IQuest-40B 支援 128K context，應該足夠

---

## 解決方案 B：動態讀取 Skills 檔案

### 原理

MCP Server 啟動時，自動讀取 `~/.claude/skills/` 目錄的 skills 檔案。

### 實作

```python
# src/local_llm_mcp/skills_loader.py

import os
from pathlib import Path
from typing import Dict

def load_skills(skills_dir: Path = Path.home() / ".claude/skills") -> Dict[str, str]:
    """載入所有 skills 檔案

    Args:
        skills_dir: Skills 目錄路徑

    Returns:
        skill_name -> skill_content 的字典
    """
    skills = {}

    if not skills_dir.exists():
        return skills

    for skill_file in skills_dir.glob("*.md"):
        skill_name = skill_file.stem
        with open(skill_file, 'r', encoding='utf-8') as f:
            skills[skill_name] = f.read()

    return skills

# 在 server.py 中使用
from .skills_loader import load_skills

# 啟動時載入
SKILLS = load_skills()

# 在 prompts 中使用
def get_test_generation_prompt(code: str, language: str) -> str:
    testing_skill = SKILLS.get('testing', '')
    dev_skill = SKILLS.get('dev', '')

    return f"""
{testing_skill}

{dev_skill}

請根據以下程式碼生成測試：
{code}
"""
```

### 優點

✅ **自動同步**
- 更新 `~/.claude/skills/` 後，重啟 server 即可生效

✅ **使用真實 skills**
- 與 Claude Code 使用完全相同的 skills

### 缺點

⚠️ **依賴檔案系統**
- Skills 檔案必須存在

⚠️ **需要重啟**
- Skills 更新後需要重啟 MCP server

---

## 推薦方案

### 短期（立即可用）：方案 A

1. 提取核心 skills 知識到 `dev_knowledge.py`
2. 更新現有 prompts 注入知識
3. 新增 `review_code` 工具

**工作量：** 2-3 小時

---

### 長期（完整整合）：方案 A + B 混合

1. 使用方案 B 的動態載入
2. 但有 fallback 到方案 A 的內建知識（如果檔案不存在）
3. 支援自定義 skills 路徑（環境變數）

**工作量：** 4-6 小時

---

## 品質對比預估

### 整合 Skills 前

| 工具 | 本地模型品質 | Claude Code 品質 | 差距 |
|------|-------------|-----------------|------|
| generate_tests | 75% | 90% | -15% |
| analyze_code | 70% | 85% | -15% |
| explain_code | 80% | 90% | -10% |

### 整合 Skills 後

| 工具 | 本地模型品質 | Claude Code 品質 | 差距 |
|------|-------------|-----------------|------|
| generate_tests | **85%** | 90% | **-5%** |
| analyze_code | **80%** | 85% | **-5%** |
| explain_code | **85%** | 90% | **-5%** |
| review_code (新) | **85%** | 90% | **-5%** |

**預估改善：** 整合 skills 後，本地模型品質可提升 **10-15%**，接近 Claude Code 水準。

---

## 下一步行動

### 立即執行（今天）

1. **下載 IQuest-40B**
   ```bash
   cd /Users/sbu/local-llm-mcp
   ./test_latest_model.sh
   ```

2. **測試當前品質**（無 skills）
   - 使用 MCP tools 測試程式碼生成
   - 記錄品質基準

---

### 短期實作（本週）

3. **實作方案 A**
   - 創建 `dev_knowledge.py`
   - 提取 `dev`, `review`, `testing` skills 核心內容
   - 更新 prompts

4. **新增 `review_code` 工具**
   - 實作 code review 功能
   - 使用 review skill 知識

5. **測試改善效果**
   - 對比整合前後品質
   - 調整 prompts 優化

---

### 長期優化（下個月）

6. **實作方案 B**
   - 動態載入 skills
   - 支援自定義路徑
   - 自動同步更新

7. **擴展工具集**
   - `refactor_code` - 重構建議
   - `security_audit` - 安全審計
   - `performance_analysis` - 效能分析

---

## 總結

**問題：** 本地模型能否跟 Claude Code 一樣使用 skills？

**答案：**
- ✅ **可以！** 透過在 MCP prompts 中注入 skills 知識
- ⚠️ **需要實作**，不是開箱即用
- 📈 **預期改善**：品質提升 10-15%

**推薦流程：**
1. 先下載並測試 IQuest-40B（建立基準）
2. 實作方案 A 整合核心 skills
3. 測試並調整 prompts
4. 長期考慮方案 B 動態載入

這樣本地模型就能接近 Claude Code 的專業水準！
