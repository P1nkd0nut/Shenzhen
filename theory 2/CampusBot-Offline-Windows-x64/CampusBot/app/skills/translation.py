from app.skills.base import BaseSkill
from app.llm.client import LLMClient

class TranslationSkill(BaseSkill):
    """Handles translating text between English and Chinese or other languages."""

    def __init__(self):
        super().__init__(name="translation", description="Translation services between English and Chinese")
        self.system_prompt = (
            "You are a translation assistant. For translation requests, translate only the text "
            "requested by the user. Do not add conversational intro/outro or explanations. "
            "Reply in the language requested by the user. Keep each answer concise and use plain "
            "text without Markdown formatting."
        )

    def matches(self, message: str) -> bool:
        message_lower = message.lower()
        keywords = {
            "translate", "translation", "into chinese", "into english", "into modern chinese",
            "翻译", "译成", "英文", "中文"
        }
        return any(kw in message_lower for kw in keywords)

    def execute(self, message: str, llm_client: LLMClient, user_role: str = "guest") -> str:
        # Pass the message directly to the translation prompt
        user_prompt = f"Please translate the following text:\n{message}"
        return llm_client.query(self.system_prompt, user_prompt)
