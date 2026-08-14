import json
from pathlib import Path
from app.skills.base import BaseSkill
from app.llm.client import LLMClient

class LibrarySkill(BaseSkill):
    """Handles information about Shenzhen University libraries (branches, address)."""

    def __init__(self):
        super().__init__(name="library", description="Shenzhen University Library branches and locations")
        self.project_root = Path(__file__).resolve().parents[2]
        
        # Load prompt and knowledge
        self.system_prompt = (self.project_root / "prompt.txt").read_text(encoding="utf-8")
        knowledge_data = json.loads((self.project_root / "knowledge.json").read_text(encoding="utf-8"))
        self.library_context = knowledge_data.get("library", {})

    def matches(self, message: str) -> bool:
        message_lower = message.lower()
        keywords = {
            "library", "libraries", "branch", "branches", "address", "location",
            "图书馆", "图书", "地址", "分馆", "馆址", "在哪"
        }
        return any(kw in message_lower for kw in keywords)

    def execute(self, message: str, llm_client: LLMClient, user_role: str = "guest") -> str:
        # Pass only the library context
        context_str = json.dumps({"library": self.library_context}, ensure_ascii=False, indent=2)
        user_prompt = (
            f"Knowledge context:\n{context_str}\n\n"
            f"User question:\n{message}"
        )
        return llm_client.query(self.system_prompt, user_prompt)
