# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Local LLM MCP Server** - A high-performance bridge between Claude Code and local LLM models, optimized for Apple Silicon using the MLX framework. Integrates IQuest-Coder-V1-40B-Instruct (40B parameter, 4-bit quantized) for local code intelligence.

**Key Achievement:** 770x faster model loading (0.78s vs 10+ min) through Direct API pattern.

## Commands

### Installation
```bash
pip install -e .                        # Install from pyproject.toml
pip install -e ".[dev]"                 # With dev dependencies
```

### Testing
```bash
pytest -v                               # Run all 88 tests
pytest tests/test_llm_client.py         # Specific test file
pytest -k "test_complete"               # Pattern matching
pytest --cov=src/local_llm_mcp          # With coverage
```

### Running
```bash
python3 -m local_llm_mcp.server         # Start MCP Server (stdio)
python3 tests/test_model_direct.py      # Direct model verification
python3 tests/test_e2e.py               # End-to-end integration test
```

### Model & Benchmarking
```bash
python3 scripts/download_model.py       # Download IQuest-40B model
python3 scripts/model_benchmark.py      # Performance benchmark
bash scripts/warmup_server.sh           # Pre-warm model
```

## Architecture

```
Claude Code
    ↓
MCP Server (server.py)
    ├─→ LLMClient (llm_client.py)
    │   └─→ ModelSingleton (model_singleton.py) ← Thread-safe, lazy loading
    │       └─→ mlx_lm.load/generate (Direct API)
    │           └─→ IQuest-40B (4-bit quantized, ~25GB RAM)
    │
    ├─→ SkillsLoader (skills_loader.py) → ~/.claude/skills/*.md
    │
    └─→ MCP Tools (tools/)
        ├─→ generate_tests  (test_generator.py)
        ├─→ analyze_code    (code_analyzer.py)
        └─→ explain_code    (code_explainer.py)
```

**Why Direct API?** IQuest-40B uses custom architecture incompatible with MLX HTTP Server. Direct API provides 770x faster loading and 100% success rate.

## Key Components

### ModelSingleton (`model_singleton.py`)
Thread-safe Singleton with double-check locking (asyncio.Lock). Handles lazy loading, model warming, and inference.

### LLMClient (`llm_client.py`)
Coordinates ModelSingleton with retry logic. Classifies errors into 5 types:
- `CONNECTION` / `INVALID_RESPONSE` / `RESOURCE_EXHAUSTED` → Non-retryable
- `TIMEOUT` / `RATE_LIMIT` → Retryable with exponential backoff

### Type System (`types.py`)
**All constants use Enums - no hardcoded strings/numbers.** Contains:
- `Language`, `TestingFramework`, `AnalysisType`, `DetailLevel`
- `LLMErrorType`, `FinishReason`, `ToolName`
- Dataclasses: `LLMConfig`, `RetryPolicy`, `CompletionRequest/Response`

### Tools (`tools/`)
| Tool | Purpose | Temperature |
|------|---------|-------------|
| `generate_tests` | Unit test generation (pytest/jest/vitest) | 0.3 |
| `analyze_code` | Code analysis (complexity/security/style) | 0.4 |
| `explain_code` | Natural language explanation | 0.7 |

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `LOCAL_LLM_MAX_TOKENS` | `4096` | Max generation tokens |
| `LOCAL_LLM_TEMPERATURE` | `0.7` | Generation temperature |
| `DISABLE_MODEL_WARMUP` | - | Skip model warmup if set |
| `CLAUDE_SKILLS_DIR` | `~/.claude/skills/` | Skills directory |

## Testing Strategy

- **Unit tests**: `test_llm_client.py`, `test_model_singleton.py`
- **Tool tests**: `tests/test_tools/` (all 3 tools)
- **Integration**: `test_server.py`, `test_llm_server.py`
- **End-to-end**: `test_e2e.py`, `test_model_direct.py`

Fixtures in `conftest.py` provide mocks for LLMClient and ModelSingleton.

## Hardware Requirements

- **Platform**: Apple Silicon (M1/M2/M3/M4)
- **RAM**: 32GB minimum, 64GB recommended
- **Model Size**: ~25GB (4-bit quantized)

## Project Status

✅ **Spec 1 Complete** - Model download, Direct API optimization, 88 tests passing

Future specs in `openspec/changes/`: Tester replacement, Developer augmentation, Monitoring dashboard, Tool expansion, Reviewer integration.
