from app.llm.client import LLMClient

class BaseSkill:
    """Abstract base class for all modular skills in CampusBot."""

    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description

    def matches(self, message: str) -> bool:
        """Determines if the user request matches this skill based on rules."""
        raise NotImplementedError("Skills must implement matches()")

    def execute(self, message: str, llm_client: LLMClient, user_role: str = "guest") -> str:
        """Executes the skill business and prompting logic."""
        raise NotImplementedError("Skills must implement execute()")
