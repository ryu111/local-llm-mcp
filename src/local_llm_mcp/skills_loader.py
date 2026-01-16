"""Skills 載入器

從 ~/.claude/skills/ 目錄載入 Claude Code 的專業知識，
並注入到本地 LLM 的 prompts 中。
"""

import logging
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger(__name__)


class SkillsLoader:
    """載入並管理 Claude Code Skills"""

    def __init__(self, skills_dir: Optional[Path] = None):
        """初始化 Skills Loader

        Args:
            skills_dir: Skills 目錄路徑（預設：~/.claude/skills）
        """
        self.skills_dir = skills_dir or (Path.home() / ".claude/skills")
        self._skills: Dict[str, str] = {}
        self._loaded = False

    def load(self) -> Dict[str, str]:
        """載入所有 skills 檔案

        Returns:
            skill_name -> skill_content 的字典
        """
        if self._loaded:
            return self._skills

        logger.info(f"載入 Skills 從: {self.skills_dir}")

        if not self.skills_dir.exists():
            logger.warning(f"Skills 目錄不存在: {self.skills_dir}")
            return {}

        skills = {}
        skill_files = list(self.skills_dir.glob("*.md"))

        if not skill_files:
            logger.warning(f"在 {self.skills_dir} 中找不到任何 .md 檔案")
            return {}

        for skill_file in skill_files:
            skill_name = skill_file.stem
            try:
                with open(skill_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    skills[skill_name] = content
                    logger.info(f"  ✅ 載入: {skill_name}.md ({len(content)} chars)")
            except Exception as e:
                logger.error(f"  ❌ 載入失敗: {skill_name}.md - {e}")

        self._skills = skills
        self._loaded = True

        logger.info(f"成功載入 {len(skills)} 個 skills")
        return skills

    def get(self, skill_name: str, default: str = "") -> str:
        """取得指定的 skill 內容

        Args:
            skill_name: Skill 名稱（不含 .md 副檔名）
            default: 找不到時的預設值

        Returns:
            Skill 內容
        """
        if not self._loaded:
            self.load()

        return self._skills.get(skill_name, default)

    def get_multiple(self, *skill_names: str) -> str:
        """取得多個 skills 並合併

        Args:
            skill_names: 多個 skill 名稱

        Returns:
            合併後的內容（以分隔線區隔）
        """
        if not self._loaded:
            self.load()

        parts = []
        for name in skill_names:
            content = self._skills.get(name)
            if content:
                parts.append(f"# === {name.upper()} SKILL ===\n\n{content}")

        return "\n\n" + "="*60 + "\n\n".join(parts) if parts else ""

    def reload(self) -> Dict[str, str]:
        """重新載入所有 skills

        Returns:
            更新後的 skills 字典
        """
        self._loaded = False
        self._skills = {}
        return self.load()

    @property
    def available_skills(self) -> list[str]:
        """取得所有可用的 skill 名稱"""
        if not self._loaded:
            self.load()
        return list(self._skills.keys())

    def __repr__(self) -> str:
        return f"SkillsLoader(dir={self.skills_dir}, loaded={len(self._skills)} skills)"


# 全域 skills loader 實例
_global_loader: Optional[SkillsLoader] = None


def get_skills_loader(skills_dir: Optional[Path] = None) -> SkillsLoader:
    """取得全域 SkillsLoader 實例（單例模式）

    Args:
        skills_dir: Skills 目錄路徑（僅首次呼叫時有效）

    Returns:
        SkillsLoader 實例
    """
    global _global_loader

    if _global_loader is None:
        _global_loader = SkillsLoader(skills_dir)
        _global_loader.load()

    return _global_loader


# 便利函數
def get_skill(skill_name: str, default: str = "") -> str:
    """便利函數：取得指定 skill"""
    return get_skills_loader().get(skill_name, default)


def get_skills(*skill_names: str) -> str:
    """便利函數：取得多個 skills"""
    return get_skills_loader().get_multiple(*skill_names)
