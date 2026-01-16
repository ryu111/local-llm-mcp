# add-specialized-agents Proposal

## Why

目前 Main Agent 經常親力親為執行任務，而非扮演監督者與調度者的角色。缺乏專門的 Skills Agent、Workflow Agent 和 Migration Agent，導致：
1. 新建 skill 缺乏統一規範，品質參差不齊
2. 工作流類型單一（只有 D→R→T），無法應對不同場景
3. 工具/框架遷移缺乏系統性規劃流程

需要新增 3 個專門 agents 及對應 skills，讓系統支援更多專業化流程。

## What Changes

### 1. Skills Agent + skills/skills/
- 新增 `~/.claude/agents/skills.md` - Skills 專家 Agent
- 新增 `~/.claude/skills/skills/SKILL.md` - Skills 建立指南
- 新增 `~/.claude/skills/skills/references/skill-standard.md` - **嚴格規範**
- 新增 `~/.claude/skills/skills/templates/` - 各類範本
- 整合現有 `skill-creator` skill 內容

### 2. Workflow Agent（強化）+ workflow/ 強化
- 強化 `~/.claude/agents/workflow.md` - Workflow 專家 Agent（新增）
- 強化 `~/.claude/skills/workflow/SKILL.md` - 新增多種流程定義
- 新增流程類型：
  - `S→W` - Skill 建立流程（Skills Agent → Workflow Agent 驗證）
  - `M→S→W→D→R→T` - 遷移流程（Migration → Skills → Workflow → 實作）
  - 現有 `D→R→T` 保持不變

### 3. Migration Agent + skills/migration/
- 新增 `~/.claude/agents/migration.md` - Migration 專家 Agent
- 新增 `~/.claude/skills/migration/SKILL.md` - 遷移專業知識
- 新增 `~/.claude/skills/migration/references/patterns.md` - 遷移模式庫
- 新增 `~/.claude/skills/migration/references/checklist.md` - 遷移檢查清單

### 4. Main Agent 角色轉變
- 更新 `~/.claude/CLAUDE.md` - 強調調度者角色
- 新增流程識別邏輯文檔

## Impact

### Affected specs
- `~/.claude/CLAUDE.md` - 核心配置
- `~/.claude/skills/workflow/` - 工作流 skill
- `~/.claude/skills/skill-creator/` - 將被整合到新的 `skills/skills/`

### Affected code/files
- `~/.claude/agents/` - 新增 3 個 agent 定義
- `~/.claude/skills/` - 新增 2 個 skill 目錄，強化 1 個

## Data Contracts

### Main Agent → Specialized Agent
```
觸發條件：
- 遇到「建立 skill」關鍵字 → Skills Agent
- 遇到「遷移/替換/升級」關鍵字 → Migration Agent
- 遇到「設計流程/新增工作流」關鍵字 → Workflow Agent
```

### Skills Agent → Workflow Agent (S→W Flow)
```markdown
Skills Agent 產出：
├── skills/[name]/SKILL.md
├── skills/[name]/references/*.md
└── skills/[name]/templates/*.md

Workflow Agent 驗證：
- [ ] SKILL.md < 500 行
- [ ] description 包含觸發條件
- [ ] references 單層連結
- [ ] 無多餘文檔
```

### Migration Agent → Skills Agent → Workflow Agent (M→S→W Flow)
```markdown
Migration Agent 產出：
├── migration-plan.md     # 遷移計劃
├── compatibility.md      # 相容性分析
└── rollback.md           # 回滾方案

Skills Agent 產出（如需新 skill）：
└── skills/[new-tool]/    # 新工具的 skill

Workflow Agent 產出：
└── 執行 D→R→T 流程
```

## Architecture Decision

### 為何新增 Workflow Agent 而非擴展 ARCHITECT

| 方案 | 優點 | 缺點 |
|------|------|------|
| **擴展 ARCHITECT** | 不新增 agent | 職責過重，違反單一職責 |
| **新增 Workflow Agent** | 專注流程設計 | 新增一個 agent |

選擇新增 Workflow Agent，因為：
1. ARCHITECT 專注「系統架構」
2. Workflow Agent 專注「流程架構」
3. 分工明確，各司其職

### 為何整合 skill-creator 到 skills/skills/

現有 `skill-creator` 只有基本指南，缺乏：
- 嚴格規範（強制執行）
- 範本系統（確保一致性）
- 驗證流程（S→W）

新的 `skills/skills/` 將成為「Skill 品質管理中心」。

## Non-Goals

- 不重新設計現有 D→R→T 流程
- 不修改現有 6 個 agent（architect, designer, developer, reviewer, tester, debugger）
- 不改變 OpenSpec 目錄結構
