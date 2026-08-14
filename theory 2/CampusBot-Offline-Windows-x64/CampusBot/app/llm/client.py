import os
import httpx
from fastapi import HTTPException

class LLMClient:
    """Handles communication with the local Ollama API."""

    def __init__(self):
        self.url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
        self.model = os.getenv("OLLAMA_MODEL", "qwen3:0.6b")

    def query(self, system_prompt: str, user_prompt: str) -> str:
        """Sends a system and user prompt to Ollama and returns the text response."""
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "think": False,
            "options": {
                "temperature": 0.0,
                "num_ctx": 4096,
                "seed": 42,
            },
        }

        try:
            # Using client block or simple post with generous timeout (90s)
            response = httpx.post(self.url, json=payload, timeout=90)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=503,
                detail=(
                    "The local model is unavailable. Start Ollama and check the "
                    f"configured model: {self.model}."
                ),
            ) from exc

        answer = response.json().get("message", {}).get("content", "").strip()
        if not answer:
            raise HTTPException(
                status_code=502,
                detail="The model returned an empty response."
            )
        return answer
