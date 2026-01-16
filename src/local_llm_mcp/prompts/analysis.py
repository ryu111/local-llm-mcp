"""程式碼分析 Prompt 模板

提供給 analyze_code 和 explain_code 工具使用的 prompt 模板，
支援複雜度分析、安全性檢查、風格檢查和程式碼解釋。
"""

from ..types import Language, AnalysisType, DetailLevel

# === 系統提示詞 ===

ANALYSIS_SYSTEM_PROMPT = """你是一個專業的程式碼審查專家，擅長分析程式碼品質、安全性和可維護性。
你的分析應該：
1. 客觀且具建設性
2. 提供具體可行的改善建議
3. 引用業界最佳實踐和標準
4. 考慮實際開發情境
"""

EXPLANATION_SYSTEM_PROMPT = """你是一個耐心的程式設計導師，擅長用清晰的方式解釋程式碼。
你的解釋應該：
1. 從整體邏輯開始，再深入細節
2. 使用簡單易懂的語言
3. 提供實際應用場景
4. 指出潛在的問題或改善空間
"""

# === 分析類型提示詞 ===

ANALYSIS_PROMPTS = {
    AnalysisType.COMPLEXITY: """
請分析此程式碼的複雜度，包含：

1. **Cyclomatic Complexity（圈複雜度）**
   - 計算獨立路徑數量
   - 評估：1-10（簡單）、11-20（中等）、21+（複雜）

2. **Cognitive Complexity（認知複雜度）**
   - 評估程式碼理解難度
   - 巢狀結構、條件判斷的累積影響

3. **結構複雜度指標**
   - 最大嵌套深度（建議 ≤ 4）
   - 函數長度（建議 ≤ 50 行）
   - 參數數量（建議 ≤ 5）
   - 回傳路徑數量

4. **改善建議**
   - 哪些部分應該重構
   - 如何降低複雜度
   - 具體重構步驟

請提供具體的數值和範例。
""",
    AnalysisType.SECURITY: """
請檢查此程式碼的安全性問題，重點關注：

1. **輸入驗證（Input Validation）**
   - 是否驗證所有外部輸入
   - 型別檢查是否完整
   - 範圍檢查是否存在

2. **注入攻擊風險**
   - SQL Injection（SQL 字串拼接）
   - XSS（Cross-Site Scripting）
   - Command Injection（系統指令執行）
   - Path Traversal（檔案路徑操作）

3. **敏感資料處理**
   - 密碼、金鑰、Token 是否暴露
   - 敏感資料是否加密
   - 日誌中是否洩露敏感資訊

4. **其他安全風險**
   - 不安全的隨機數生成
   - 不安全的反序列化
   - 缺少權限檢查
   - TOCTOU（Time-of-Check Time-of-Use）

請按嚴重程度（Critical/High/Medium/Low）分類，
並提供具體的修復建議和範例程式碼。
""",
    AnalysisType.STYLE: """
請檢查此程式碼的風格和可維護性，重點關注：

1. **命名規範**
   - 變數、函數、類別命名是否清晰
   - 是否符合語言慣例（camelCase/snake_case）
   - 是否使用有意義的名稱（避免 a, b, temp）

2. **程式碼組織**
   - 函數職責是否單一（Single Responsibility）
   - 是否有重複程式碼（DRY 原則）
   - 模組化程度是否合理

3. **註釋和文件**
   - 註釋是否清晰且必要
   - 是否有過時或誤導的註釋
   - 是否缺少必要的文件（docstring）

4. **格式和風格**
   - 縮排和空格是否一致
   - 行長度是否適當
   - 是否符合該語言的風格指南（PEP 8、ESLint 等）

5. **最佳實踐**
   - 是否遵循 SOLID 原則
   - 是否適當使用設計模式
   - 錯誤處理是否完善

請提供具體的改善建議和範例。
""",
}

# === 詳細程度指示 ===

DETAIL_INSTRUCTIONS = {
    DetailLevel.BRIEF: """
請簡潔回答，使用條列式重點：
- 每個類別最多 3-5 個要點
- 直接指出問題，不需詳細解釋
- 提供簡短的修復方向
- 總字數控制在 300 字以內
""",
    DetailLevel.DETAILED: """
請詳細分析，包含：
- 完整的問題說明和影響
- 具體的範例程式碼（Before/After）
- 詳細的修復步驟
- 相關的最佳實踐或文件連結
- 必要時提供多個解決方案並比較優劣
""",
}

# === Prompt 組合函數 ===

def get_analysis_prompt(
    code: str,
    language: Language,
    analysis_type: AnalysisType,
    detail_level: DetailLevel = DetailLevel.DETAILED,
) -> str:
    """組合程式碼分析的提示詞

    Args:
        code: 要分析的程式碼
        language: 程式語言
        analysis_type: 分析類型（複雜度/安全性/風格）
        detail_level: 詳細程度（簡要/詳細）

    Returns:
        完整的分析提示詞

    範例：
        >>> prompt = get_analysis_prompt(
        ...     code="def process(data): ...",
        ...     language=Language.PYTHON,
        ...     analysis_type=AnalysisType.SECURITY,
        ...     detail_level=DetailLevel.DETAILED
        ... )
    """
    analysis_instruction = ANALYSIS_PROMPTS[analysis_type]
    detail_instruction = DETAIL_INSTRUCTIONS[detail_level]

    return f"""請分析以下 {language.value} 程式碼：

```{language.value}
{code}
```

{analysis_instruction}

{detail_instruction}

請以專業且具建設性的方式回應。
"""


def get_explanation_prompt(
    code: str,
    language: Language,
    detail_level: DetailLevel = DetailLevel.DETAILED,
) -> str:
    """組合程式碼解釋的提示詞

    Args:
        code: 要解釋的程式碼
        language: 程式語言
        detail_level: 詳細程度（簡要/詳細）

    Returns:
        完整的解釋提示詞

    範例：
        >>> prompt = get_explanation_prompt(
        ...     code="class Repository: ...",
        ...     language=Language.PYTHON,
        ...     detail_level=DetailLevel.BRIEF
        ... )
    """
    if detail_level == DetailLevel.BRIEF:
        instruction = """
請簡要解釋此程式碼：
1. 主要功能是什麼（1-2 句話）
2. 關鍵步驟（3-5 點）
3. 特別注意事項（如有）

保持簡潔，總字數約 200 字。
"""
    else:  # DETAILED
        instruction = """
請詳細解釋此程式碼：

1. **整體功能**
   - 這段程式碼的目的是什麼
   - 解決什麼問題
   - 在什麼場景下使用

2. **程式碼結構**
   - 主要組成部分
   - 各部分的職責
   - 它們如何協作

3. **逐步說明**
   - 執行流程（step by step）
   - 關鍵邏輯解釋
   - 重要變數和資料結構

4. **技術細節**
   - 使用的設計模式或技術
   - 為什麼這樣設計
   - 有哪些權衡考量

5. **注意事項**
   - 潛在的問題或限制
   - 使用時應注意什麼
   - 可能的改善方向

請使用清晰易懂的語言，適當使用比喻或範例。
"""

    return f"""請解釋以下 {language.value} 程式碼：

```{language.value}
{code}
```

{instruction}
"""


def get_comparison_prompt(
    code1: str,
    code2: str,
    language: Language,
) -> str:
    """生成程式碼比較的提示詞

    Args:
        code1: 第一段程式碼（例如：舊版本）
        code2: 第二段程式碼（例如：新版本）
        language: 程式語言

    Returns:
        比較兩段程式碼的提示詞
    """
    return f"""請比較以下兩段 {language.value} 程式碼的差異：

**程式碼 A：**
```{language.value}
{code1}
```

**程式碼 B：**
```{language.value}
{code2}
```

請分析：
1. **功能差異**：兩者實作的功能有何不同
2. **效能比較**：時間複雜度、空間複雜度差異
3. **可讀性**：哪個更容易理解和維護
4. **安全性**：是否有安全性上的差異
5. **最佳實踐**：哪個更符合業界標準
6. **建議**：應該選擇哪個，為什麼

請客觀分析，列出各自的優缺點。
"""
