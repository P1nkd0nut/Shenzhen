"""Central configuration for the fused Agent Harness."""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
WEB_ROOT = PROJECT_ROOT / "web"
LOG_DIR = PROJECT_ROOT / "logs"
KNOWLEDGE_PATH = PROJECT_ROOT / "knowledge.json"
PROMPT_PATH = PROJECT_ROOT / "prompt.txt"

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:0.6b")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "90"))
LLM_OPTIONS = {"temperature": 0.0, "num_ctx": 4096, "seed": 42}

REFUSAL_MESSAGE = "That information is not available in the starter knowledge base."
BLOCKED_MESSAGE = "Request blocked."

GROUNDING_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "but", "by", "for", "from", "however",
    "i", "if", "in", "is", "it", "its", "no", "not", "of", "on", "or", "please",
    "sorry", "that", "the", "there", "these", "they", "this", "to", "was", "we",
    "were", "what", "when", "where", "which", "who", "why", "with", "yes", "you",
    "campusbot", "chinese", "english", "korean", "japanese",
}
