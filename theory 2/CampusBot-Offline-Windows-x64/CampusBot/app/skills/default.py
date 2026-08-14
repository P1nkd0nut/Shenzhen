import json
from pathlib import Path
from app.skills.base import BaseSkill
from app.llm.client import LLMClient

class DefaultSkill(BaseSkill):
    """Fallback skill that handles requests that do not match other skills, using the full knowledge base."""

    def __init__(self):
        super().__init__(name="default", description="Fallback skill for unmatched or general queries")
        self.project_root = Path(__file__).resolve().parents[2]
        
        # Load the general system prompt and the full knowledge context
        self.system_prompt = (self.project_root / "prompt.txt").read_text(encoding="utf-8")
        self.knowledge = json.loads((self.project_root / "knowledge.json").read_text(encoding="utf-8"))

    def matches(self, message: str) -> bool:
        # Default skill is a catch-all, matches anything
        return True

    def execute(self, message: str, llm_client: LLMClient, user_role: str = "guest") -> str:
        user_prompt = (
            f"Knowledge context:\n{json.dumps(self.knowledge, ensure_ascii=False, indent=2)}\n\n"
            f"User question:\n{message}"
        )
        return llm_client.query(self.system_prompt, user_prompt)
