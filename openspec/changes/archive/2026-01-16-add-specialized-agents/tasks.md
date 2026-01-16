# add-specialized-agents Implementation Tasks

## Progress
- Total: 18 tasks
- Completed: 18 (全部完成 ✅)
- Status: COMPLETED - All phases finished

## 📝 Execution Notes
- Task 1.1 已完成但有前向引用（引用 Task 1.2-1.4 建立的檔案）
- 這是 sequential tasks 的正常現象
- Phase 1 完成後會整體重測

---

## 1. Skills Agent Foundation (sequential)

建立 Skills Agent 及其 skill 的基礎架構。

- [x] 1.1 建立 Skills Agent 定義 | files: ~/.claude/agents/skills.md (需重測)
- [x] 1.2 建立 skills/skills/ 目錄結構 | files: ~/.claude/skills/skills/SKILL.md
- [x] 1.3 建立嚴格規範文檔 | files: ~/.claude/skills/skills/references/skill-standard.md
- [x] 1.4 建立範本系統 | files: ~/.claude/skills/skills/templates/SKILL.md.template, ~/.claude/skills/skills/templates/reference.md.template

## 2. Workflow Agent Foundation (sequential, depends: 1)

建立 Workflow Agent 及強化 workflow skill。

- [x] 2.1 建立 Workflow Agent 定義 | files: ~/.claude/agents/workflow.md
- [x] 2.2 新增 S→W 流程定義 | files: ~/.claude/skills/workflow/references/flows/skill-creation.md
- [x] 2.3 新增 M→S→W→D→R→T 流程定義 | files: ~/.claude/skills/workflow/references/flows/migration.md
- [x] 2.4 更新 workflow SKILL.md 流程索引 | files: ~/.claude/skills/workflow/SKILL.md

## 3. Migration Agent Foundation (sequential, depends: 1)

建立 Migration Agent 及其 skill。

- [x] 3.1 建立 Migration Agent 定義 | files: ~/.claude/agents/migration.md
- [x] 3.2 建立 migration skill 基礎 | files: ~/.claude/skills/migration/SKILL.md
- [x] 3.3 建立遷移模式庫 | files: ~/.claude/skills/migration/references/patterns.md
- [x] 3.4 建立遷移檢查清單 | files: ~/.claude/skills/migration/references/checklist.md

## 4. Integration (sequential, depends: 2, 3)

整合所有變更並更新 Main Agent 配置。

- [x] 4.1 更新 CLAUDE.md 流程識別區塊 | files: ~/.claude/CLAUDE.md
- [x] 4.2 新增流程觸發關鍵字表 | files: ~/.claude/CLAUDE.md
- [x] 4.3 整合 skill-creator 內容到 skills/skills/ | files: ~/.claude/skills/skills/references/legacy-integration.md

## 5. Documentation & Validation (parallel, depends: 4)

文檔驗證與收尾。

- [x] 5.1 驗證 Skills Agent 可正常觸發 | files: (manual test) ✅ PASS 100%
- [x] 5.2 驗證 Workflow Agent 可正常觸發 | files: (manual test) ✅ PASS 100%
- [x] 5.3 驗證 Migration Agent 可正常觸發 | files: (manual test) ✅ PASS 100%

---

## Task Details

### Phase 1: Skills Agent Foundation

#### 1.1 建立 Skills Agent 定義
```yaml
Agent: skills.md
職責: 建立和維護 Claude Skills
觸發: 建立 skill, 新增 skill, skill 規範
Skills: skills (self-referential)
Model: sonnet
```

#### 1.2 建立 skills/skills/ 目錄結構
```
skills/skills/
├── SKILL.md                    # 主指南
├── references/
│   └── skill-standard.md       # 嚴格規範
└── templates/
    ├── SKILL.md.template       # SKILL.md 範本
    └── reference.md.template   # reference 檔案範本
```

#### 1.3 嚴格規範文檔內容
- 必須遵守的規則（MUST）
- 禁止事項（MUST NOT）
- 驗證檢查清單
- 違規範例與修正

#### 1.4 範本系統
- SKILL.md 標準範本
- Reference 檔案範本
- Templates 目錄範本

### Phase 2: Workflow Agent Foundation

#### 2.1 建立 Workflow Agent 定義
```yaml
Agent: workflow.md
職責: 設計和維護工作流程
觸發: 設計流程, 新增工作流, 流程優化
Skills: workflow
Model: opus (流程設計需要強推理)
```

#### 2.2 S→W 流程（Skill Creation Flow）
```
Skills Agent 建立 skill
    ↓
Workflow Agent 驗證
    ↓
    ├─ PASS → 完成
    └─ FAIL → 返回 Skills Agent 修正
```

#### 2.3 M→S→W→D→R→T 流程（Migration Flow）
```
Migration Agent 規劃遷移
    ↓
Skills Agent 建立新工具 skill（如需要）
    ↓
Workflow Agent 設計執行流程
    ↓
D→R→T 實作循環
```

### Phase 3: Migration Agent Foundation

#### 3.1 建立 Migration Agent 定義
```yaml
Agent: migration.md
職責: 規劃工具/框架遷移
觸發: 遷移, 替換, 升級, migrate
Skills: migration
Model: opus (遷移規劃需要全面分析)
```

#### 3.2 migration skill 內容
- 遷移策略選擇（Big Bang vs Strangler Fig vs Branch by Abstraction）
- 相容性分析方法
- 回滾計劃範本

#### 3.3 遷移模式庫
- Database Migration Patterns
- API Version Migration
- Framework Upgrade Patterns
- Dependency Replacement Patterns

#### 3.4 遷移檢查清單
- Pre-migration checklist
- During-migration checklist
- Post-migration checklist
- Rollback decision matrix

### Phase 4: Integration

#### 4.1 更新 CLAUDE.md
新增區塊：
```markdown
## 流程識別與調度

Main Agent 遇到任務時，先識別應使用的流程：

| 任務類型 | 流程 | Agent |
|----------|------|-------|
| 建立 skill | S→W | Skills → Workflow |
| 遷移工具 | M→S→W→D→R→T | Migration → Skills → ... |
| 一般開發 | D→R→T | Developer → Reviewer → Tester |
```

#### 4.2 流程觸發關鍵字表
| 關鍵字 | 觸發 Agent | 流程 |
|--------|------------|------|
| 建立 skill, 新增 skill | Skills Agent | S→W |
| 遷移, 替換, 升級 | Migration Agent | M→S→W→D→R→T |
| 設計流程, 新增工作流 | Workflow Agent | (custom) |

### Phase 5: Validation

手動測試每個新 Agent 是否可以正確觸發和執行。

---

## Execution Notes

### 並行策略
- Phase 1 必須先完成（foundation）
- Phase 2 和 Phase 3 可以並行（無依賴）
- Phase 4 需要 Phase 2, 3 完成
- Phase 5 可以並行（獨立測試）

### D→R→T 循環
- 每個 task 完成後需要 R→T 驗證
- 預估總循環數：18 tasks = 18 個 D→R→T

### 特殊注意
- 這是修改 `~/.claude/` 全域配置的任務
- 必須小心不影響現有功能
- 每個 task 完成後測試現有 agents 是否正常
