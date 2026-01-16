# Spec 1: Model Download & Optimization - Test Manifest

> **Purpose**: 定義所有測試用例、驗收標準和測試策略

---

## Test Strategy

### Testing Pyramid

```
                    ┌─────────────────┐
                    │   E2E Tests     │  ← 3 tests (MCP Tools)
                    │   (5 minutes)   │
                    ├─────────────────┤
                    │ Integration     │  ← 5 tests (Server Communication)
                    │   (10 minutes)  │
                    ├─────────────────┤
                    │  Performance    │  ← 4 tests (Speed/Memory)
                    │   (15 minutes)  │
        ┌───────────┴─────────────────┴───────────┐
        │            Verification Tests           │  ← 6 tests (Model/Skills)
        │              (10 minutes)               │
        └─────────────────────────────────────────┘
```

### Test Coverage Requirements

| Category | Required | Target |
|----------|----------|--------|
| Model Integrity | 100% | All checkpoints |
| Server Health | 100% | All endpoints |
| Tool Functionality | 100% | All 3 tools |
| Performance Benchmarks | 80% | Key metrics |
| Skills Integration | 100% | All 3 skills |

---

## Test Categories

### Category 1: Model Integrity Tests (6 tests)

#### T1.1: Model File Existence
```bash
# Test Command
ls ~/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit/

# Expected Output
config.json
model-*.safetensors (multiple files)
tokenizer.json
tokenizer_config.json

# Pass Criteria
All 4 file types exist
```

#### T1.2: Model Size Verification
```bash
# Test Command
du -sh ~/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit/

# Expected Output
~25G

# Pass Criteria
Size between 20GB and 30GB
```

#### T1.3: Config JSON Validation
```bash
# Test Command
cat ~/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit/config.json | jq '.model_type'

# Expected Output
"qwen2" or similar

# Pass Criteria
Valid JSON with model_type field
```

#### T1.4: Tokenizer Validation
```bash
# Test Command
python -c "from transformers import AutoTokenizer; t = AutoTokenizer.from_pretrained('~/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit'); print(t.encode('test'))"

# Expected Output
[token_ids...]

# Pass Criteria
Returns list of integers without error
```

#### T1.5: Model Load Test
```bash
# Test Command
python -c "import mlx_lm; mlx_lm.load('~/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit')"

# Expected Output
No error

# Pass Criteria
Model loads without exception
```

#### T1.6: Model Hash Verification (Optional)
```bash
# Test Command
md5sum ~/.cache/huggingface/mlx-models/IQuest-Coder-V1-40B-Instruct-4bit/config.json

# Pass Criteria
Hash matches expected value (if provided by source)
```

---

### Category 2: Performance Benchmarks (4 tests)

#### T2.1: Inference Speed Test
```bash
# Test Script: benchmark_speed.sh
#!/bin/bash
# Generate 100 tokens and measure time
START=$(date +%s.%N)
curl -X POST http://localhost:1234/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model": "local", "messages": [{"role": "user", "content": "Write a Python function to sort a list"}], "max_tokens": 100}'
END=$(date +%s.%N)
DURATION=$(echo "$END - $START" | bc)
SPEED=$(echo "100 / $DURATION" | bc)
echo "Speed: ${SPEED} tok/s"

# Pass Criteria
Speed >= 12 tok/s

# Failure Action
If < 12 tok/s: Try different quantization or smaller model
```

#### T2.2: TTFT (Time To First Token) Test
```bash
# Test Command
curl -w "@curl-format.txt" -X POST http://localhost:1234/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model": "local", "messages": [{"role": "user", "content": "Hi"}], "max_tokens": 1}'

# curl-format.txt:
# time_total: %{time_total}\n

# Pass Criteria
TTFT < 1 second

# Failure Action
If > 1s: Check model loading or system resources
```

#### T2.3: Memory Usage Test
```bash
# Test Script: benchmark_memory.sh
#!/bin/bash
# Start LLM server and monitor memory
./local_llm_launcher.py &
sleep 30
MEM=$(ps aux | grep mlx | awk '{sum+=$6} END {print sum/1024/1024}')
echo "Memory Usage: ${MEM} GB"

# Pass Criteria
Memory < 30GB

# Failure Action
If > 30GB: Consider smaller model or system upgrade
```

#### T2.4: Concurrent Request Test
```bash
# Test Command
# Send 3 requests simultaneously
for i in {1..3}; do
  curl -X POST http://localhost:1234/v1/chat/completions \
    -H "Content-Type: application/json" \
    -d '{"model": "local", "messages": [{"role": "user", "content": "Hello"}], "max_tokens": 10}' &
done
wait

# Pass Criteria
All 3 requests complete without error
Response time < 30s for each

# Failure Action
If fails: May need to limit concurrency in MCP Server
```

---

### Category 3: Integration Tests (5 tests)

#### T3.1: LLM Server Health Check
```bash
# Test Command
curl http://localhost:1234/v1/models

# Expected Output
{"data": [{"id": "local", ...}]}

# Pass Criteria
HTTP 200 with valid JSON
```

#### T3.2: MCP Server Startup
```bash
# Test Command
python -m local_llm_mcp.server &
sleep 5
echo $?

# Expected Output
0 (success)

# Pass Criteria
Server starts without error
Skills loading messages visible
```

#### T3.3: MCP to LLM Connection
```bash
# Test Command
# Inside MCP server test mode
python -c "
from local_llm_mcp.llm_client import LLMClient
client = LLMClient()
response = client.generate('Hello')
print(response)
"

# Pass Criteria
Returns non-empty string
```

#### T3.4: Skills Loader Verification
```bash
# Test Command
python -c "
from local_llm_mcp.skills_loader import SkillsLoader
loader = SkillsLoader()
print(f'Loaded skills: {list(loader.skills.keys())}')
print(f'dev.md length: {len(loader.get(\"dev\", \"\"))}')
"

# Expected Output
Loaded skills: ['dev', 'review', 'testing', ...]
dev.md length: > 0

# Pass Criteria
At least 3 skills loaded
Each skill has non-zero content
```

#### T3.5: Timeout Configuration Test
```bash
# Test Command
# Send request that would timeout with old settings
curl -X POST http://localhost:1234/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model": "local", "messages": [{"role": "user", "content": "Write a comprehensive test suite for a user authentication system"}], "max_tokens": 500}' \
  --max-time 180

# Pass Criteria
Completes within 180 seconds
```

---

### Category 4: E2E Tests (3 tests)

#### T4.1: generate_tests Tool
```python
# Test Input
code = """
def calculate_discount(price: float, percentage: int) -> float:
    if percentage < 0 or percentage > 100:
        raise ValueError("Percentage must be 0-100")
    return price * (1 - percentage / 100)
"""

# Test Command (via MCP)
# Use generate_tests tool with above code

# Expected Output Contains
- Test class/function structure
- Edge case tests (0%, 100%)
- Error case tests (negative, >100)
- pytest or unittest format

# Pass Criteria
- Output is valid Python code
- Contains at least 3 test cases
- Includes boundary testing (testing.md knowledge)
- Follows Clean Code principles (dev.md knowledge)

# Quality Comparison
Compare with Claude Sonnet output for same input
Acceptable if 80%+ quality match
```

#### T4.2: analyze_code Tool
```python
# Test Input
code = """
def process_data(data):
    result = []
    for i in range(len(data)):
        if data[i] != None:
            temp = data[i] * 2
            if temp > 100:
                result.append(temp)
    return result
"""

# Test Command (via MCP)
# Use analyze_code tool with type="complexity"

# Expected Output Contains
- Cyclomatic complexity score
- Code smell identification (e.g., range(len()))
- Improvement suggestions

# Pass Criteria
- Identifies at least 2 code smells
- Provides actionable suggestions
- References review.md principles

# Quality Comparison
Compare with Claude Sonnet analysis
```

#### T4.3: explain_code Tool
```python
# Test Input
code = """
async def fetch_with_retry(url: str, retries: int = 3) -> str:
    for attempt in range(retries):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as response:
                    return await response.text()
        except aiohttp.ClientError:
            if attempt == retries - 1:
                raise
            await asyncio.sleep(2 ** attempt)
"""

# Test Command (via MCP)
# Use explain_code tool with detail_level="detailed"

# Expected Output Contains
- Async/await explanation
- Retry pattern explanation
- Exponential backoff explanation
- Error handling explanation

# Pass Criteria
- Covers all major concepts
- Clear and understandable
- References dev.md knowledge

# Quality Comparison
Compare with Claude Sonnet explanation
```

---

### Category 5: Skills Verification Tests (3 tests)

#### T5.1: testing.md Integration
```bash
# Test Command
# Generate tests and check for testing.md concepts

# Expected Concepts in Output
- "Testing Pyramid" or equivalent
- "Mock" strategy
- "Boundary testing"
- "Edge cases"

# Pass Criteria
At least 2 testing.md concepts visible in output
```

#### T5.2: dev.md Integration
```bash
# Test Command
# Analyze or explain code and check for dev.md concepts

# Expected Concepts in Output
- "Clean Code" principles
- "SOLID" or design patterns
- "Security" considerations
- "Performance" mentions

# Pass Criteria
At least 2 dev.md concepts visible in output
```

#### T5.3: review.md Integration
```bash
# Test Command
# Analyze code and check for review.md concepts

# Expected Concepts in Output
- "Code smell" identification
- "OWASP" or security checklist
- "Refactoring" suggestions

# Pass Criteria
At least 2 review.md concepts visible in output
```

---

## Test Execution Plan

### Pre-requisites
- [ ] IQuest-40B model downloaded
- [ ] LLM Server running on localhost:1234
- [ ] MCP Server ready to start
- [ ] Skills directory populated (~/.claude/skills/)

### Execution Order

```
1. Model Integrity (T1.1 - T1.6)
   ↓ All Pass
2. Performance Benchmarks (T2.1 - T2.4)
   ↓ All Pass
3. Integration Tests (T3.1 - T3.5)
   ↓ All Pass
4. E2E Tests (T4.1 - T4.3)
   ↓ All Pass
5. Skills Verification (T5.1 - T5.3)
   ↓ All Pass

SPEC 1 COMPLETE
```

### Failure Handling

| Test Category | Failure Action |
|---------------|----------------|
| Model Integrity | Re-download model |
| Performance | Try smaller model or adjust params |
| Integration | Check server logs, restart services |
| E2E | Debug prompts, check Skills loading |
| Skills | Verify skills directory, reload |

---

## Quality Comparison Matrix

### generate_tests Quality (vs Claude Sonnet)

| Criterion | Weight | Pass Threshold |
|-----------|--------|----------------|
| Test Coverage | 30% | >= 80% |
| Edge Cases | 25% | >= 75% |
| Code Quality | 25% | >= 80% |
| Documentation | 20% | >= 70% |
| **Overall** | 100% | **>= 80%** |

### analyze_code Quality (vs Claude Sonnet)

| Criterion | Weight | Pass Threshold |
|-----------|--------|----------------|
| Issue Detection | 35% | >= 80% |
| Accuracy | 30% | >= 85% |
| Actionability | 20% | >= 75% |
| Completeness | 15% | >= 70% |
| **Overall** | 100% | **>= 80%** |

### explain_code Quality (vs Claude Sonnet)

| Criterion | Weight | Pass Threshold |
|-----------|--------|----------------|
| Accuracy | 35% | >= 90% |
| Clarity | 30% | >= 80% |
| Completeness | 20% | >= 75% |
| Conciseness | 15% | >= 70% |
| **Overall** | 100% | **>= 80%** |

---

## Test Artifacts

### Required Outputs

| Artifact | Location | Purpose |
|----------|----------|---------|
| Speed Test Results | `tests/results/speed.json` | Performance baseline |
| Memory Test Results | `tests/results/memory.json` | Resource baseline |
| Quality Comparison | `tests/results/quality.md` | Claude vs Local |
| Test Log | `tests/results/test.log` | Debug info |

### Test Scripts to Create

| Script | Purpose |
|--------|---------|
| `benchmark_speed.sh` | Measure tokens/s |
| `benchmark_memory.sh` | Monitor RAM usage |
| `test_quality_comparison.sh` | Compare with Claude |
| `run_all_tests.sh` | Execute complete test suite |

---

## Success Summary

| Category | Tests | Pass Required |
|----------|-------|---------------|
| Model Integrity | 6 | 6/6 |
| Performance | 4 | 4/4 |
| Integration | 5 | 5/5 |
| E2E | 3 | 3/3 |
| Skills | 3 | 3/3 |
| **Total** | **21** | **21/21** |

**Spec 1 is complete when all 21 tests pass.**
