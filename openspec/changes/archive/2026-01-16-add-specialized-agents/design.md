# add-specialized-agents Design Document

## Context

### 背景
目前 Claude Code 工作流系統有 6 個 agent：ARCHITECT、DESIGNER、DEVELOPER、REVIEWER、TESTER、DEBUGGER。Main Agent 經常親力親為而非調度，且只有單一 D→R→T 流程。

### 限制
- 必須向後相容現有 agents
- 不能破壞現有 D→R→T 流程
- 全域配置在 `~/.claude/` 目錄

### 利害關係人
- 用戶：期望更好的任務分工
- Main Agent：需要更清晰的調度邏輯
- 現有 Agents：不受影響

## Goals

1. **Main Agent 轉型**：從執行者轉為調度者
2. **多流程支援**：不只 D→R→T，還有 S→W、M→S→W→D→R→T
3. **Skill 品質保證**：透過 skill-standard.md 強制規範
4. **遷移專業化**：Migration Agent 專門處理工具替換

## Non-Goals

- 不重新設計 OpenSpec 結構
- 不改變現有 6 個 agent 的定義
- 不自動化流程（人工觸發）

## Decisions

### Decision 1: Agent 數量

**選擇**：新增 3 個 Agents（Skills、Workflow、Migration）

**替代方案**：
- 擴展 ARCHITECT 職責 → 違反單一職責
- 只新增 1 個「Meta Agent」→ 職責過重

**理由**：
- 每個 Agent 專注一個領域
- 可獨立演進
- 觸發條件清晰

### Decision 2: Skill 規範執行方式

**選擇**：透過 `skill-standard.md` 文檔 + Workflow Agent 驗證

**替代方案**：
- 用 Hook 自動檢查 → 實作複雜
- 純文檔指南 → 缺乏強制力

**理由**：
- 文檔提供規範
- S→W 流程提供驗證
- 平衡自動化與靈活性

### Decision 3: 流程命名

**選擇**：使用箭頭表示法（S→W、M→S→W→D→R→T）

**替代方案**：
- 命名法（skill-flow、migration-flow）→ 不直觀
- 編號法（Flow-1、Flow-2）→ 無意義

**理由**：
- 一目了然看出流程步驟
- 與現有 D→R→T 一致
- 易於擴展

### Decision 4: Model 分配

| Agent | Model | 理由 |
|-------|-------|------|
| Skills Agent | sonnet | 主要是撰寫文檔，不需要強推理 |
| Workflow Agent | opus | 流程設計需要全面分析和創造力 |
| Migration Agent | opus | 遷移規劃需要深度分析相容性和風險 |

## Architecture

### Agent 層級

```
┌─────────────────────────────────────────────────┐
│                  Main Agent                      │
│           (Supervisor & Dispatcher)              │
└────────────────────┬────────────────────────────┘
                     │
    ┌────────────────┼────────────────┐
    │                │                │
    ▼                ▼                ▼
┌────────┐    ┌────────────┐    ┌──────────┐
│ Skills │    │  Workflow  │    │Migration │
│ Agent  │    │   Agent    │    │  Agent   │
└────────┘    └────────────┘    └──────────┘
    │                │                │
    ▼                ▼                ▼
┌────────┐    ┌────────────┐    ┌──────────┐
│skills/ │    │ workflow/  │    │migration/│
│skills/ │    │(enhanced)  │    │          │
└────────┘    └────────────┘    └──────────┘
```

### 流程關係

```
┌─────────────────────────────────────────────────────────────┐
│                      Flow Registry                           │
├─────────────────┬─────────────────┬─────────────────────────┤
│  D→R→T          │  S→W            │  M→S→W→D→R→T            │
│  (existing)     │  (new)          │  (new)                  │
├─────────────────┼─────────────────┼─────────────────────────┤
│ Developer       │ Skills Agent    │ Migration Agent         │
│ Reviewer        │ Workflow Agent  │ Skills Agent            │
│ Tester          │                 │ Workflow Agent          │
│                 │                 │ Developer               │
│                 │                 │ Reviewer                │
│                 │                 │ Tester                  │
└─────────────────┴─────────────────┴─────────────────────────┘
```

### 目錄結構變更

```
~/.claude/
├── agents/
│   ├── architect.md      (existing)
│   ├── designer.md       (existing)
│   ├── developer.md      (existing)
│   ├── reviewer.md       (existing)
│   ├── tester.md         (existing)
│   ├── debugger.md       (existing)
│   ├── skills.md         (NEW)
│   ├── workflow.md       (NEW)
│   └── migration.md      (NEW)
│
├── skills/
│   ├── skills/           (NEW - 取代 skill-creator)
│   │   ├── SKILL.md
│   │   ├── references/
│   │   │   └── skill-standard.md
│   │   └── templates/
│   │       ├── SKILL.md.template
│   │       └── reference.md.template
│   │
│   ├── workflow/         (ENHANCED)
│   │   ├── SKILL.md      (更新)
│   │   └── references/
│   │       ├── flows/    (NEW)
│   │       │   ├── skill-creation.md
│   │       │   └── migration.md
│   │       └── ... (existing)
│   │
│   ├── migration/        (NEW)
│   │   ├── SKILL.md
│   │   └── references/
│   │       ├── patterns.md
│   │       └── checklist.md
│   │
│   └── skill-creator/    (DEPRECATED - 內容整合到 skills/skills/)
│
└── CLAUDE.md             (UPDATED - 新增流程識別區塊)
```

## Risks / Trade-offs

### Risk 1: 流程過於複雜
**風險**：M→S→W→D→R→T 步驟太多，可能降低效率

**緩解**：
- 每個步驟可選（如果不需要新 skill，跳過 S）
- 文檔清楚說明何時可跳過步驟

### Risk 2: Agent 觸發衝突
**風險**：關鍵字重疊導致錯誤觸發

**緩解**：
- 明確定義觸發關鍵字表
- 優先順序：Migration > Skills > Workflow
- 有歧義時詢問用戶

### Risk 3: 規範過於嚴格
**風險**：skill-standard.md 過於嚴格導致難以建立 skill

**緩解**：
- 規範分為 MUST（必須）和 SHOULD（建議）
- 提供範本降低門檻
- S→W 流程中 Workflow Agent 可提供修正建議

### Risk 4: skill-creator 整合
**風險**：整合過程可能遺漏內容

**緩解**：
- 建立 legacy-integration.md 記錄整合來源
- 保留 skill-creator 目錄一段時間（標記 deprecated）

## Migration Plan

### Phase 1: 建立新結構
1. 建立新 agents（skills.md, workflow.md, migration.md）
2. 建立新 skills（skills/skills/, migration/）
3. 強化 workflow skill

### Phase 2: 整合舊內容
1. 將 skill-creator 內容整合到 skills/skills/
2. 標記 skill-creator 為 deprecated
3. 更新 CLAUDE.md 引用

### Phase 3: 驗證與清理
1. 驗證所有新 agent 可正常觸發
2. 確認現有功能不受影響
3. （未來）移除 skill-creator 目錄

### Rollback Plan
如果發現問題：
1. 恢復 CLAUDE.md 到變更前版本
2. 刪除新增的 agents 和 skills
3. 恢復 skill-creator 為活躍狀態
