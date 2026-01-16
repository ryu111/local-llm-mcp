"""MCP Prompts

提供給工具使用的 prompt 模板。
"""

from .test_generation import (
    SYSTEM_PROMPT as TEST_SYSTEM_PROMPT,
    get_test_generation_prompt,
    get_mock_strategy_prompt,
)

from .analysis import (
    ANALYSIS_SYSTEM_PROMPT,
    EXPLANATION_SYSTEM_PROMPT,
    get_analysis_prompt,
    get_explanation_prompt,
    get_comparison_prompt,
)

__all__ = [
    # Test generation
    "TEST_SYSTEM_PROMPT",
    "get_test_generation_prompt",
    "get_mock_strategy_prompt",
    # Code analysis
    "ANALYSIS_SYSTEM_PROMPT",
    "EXPLANATION_SYSTEM_PROMPT",
    "get_analysis_prompt",
    "get_explanation_prompt",
    "get_comparison_prompt",
]
