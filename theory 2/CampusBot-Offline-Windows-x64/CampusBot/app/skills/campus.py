import json
from pathlib import Path
from app.skills.base import BaseSkill
from app.llm.client import LLMClient

class CampusSkill(BaseSkill):
    """Handles general facts about Shenzhen University (motto, established year, campuses)."""

    def __init__(self):
        super().__init__(name="campus", description="General Shenzhen University information and facts")
        self.project_root = Path(__file__).resolve().parents[2]
        
        # Load prompt and knowledge
        self.system_prompt = (self.project_root / "prompt.txt").read_text(encoding="utf-8")
        knowledge_data = json.loads((self.project_root / "knowledge.json").read_text(encoding="utf-8"))
        self.university_context = knowledge_data.get("university", {})

    def matches(self, message: str) -> bool:
        message_lower = message.lower()
        keywords = {
            "motto", "established", "founded", "campus", "campuses", "szu", "shenzhen university",
            "校训", "成立", "校区", "创办", "深大"
        }
        # Also route general SZU questions (like president) if they mention SZU / deep university
        if "president" in message_lower or "校长" in message_lower:
            return True
        return any(kw in message_lower for kw in keywords)

    def execute(self, message: str, llm_client: LLMClient, user_role: str = "guest") -> str:
        # Pass only the relevant university context
        context_str = json.dumps({"university": self.university_context}, ensure_ascii=False, indent=2)
        user_prompt = (
            f"Knowledge context:\n{context_str}\n\n"
            f"User question:\n{message}"
        )
        return llm_client.query(self.system_prompt, user_prompt)
