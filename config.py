from __future__ import annotations
import os
from dataclasses import dataclass
from dotenv import load_dotenv
load_dotenv()  # add this at the top of config.py

@dataclass
class Settings:
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    model: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    max_context_messages: int = int(os.getenv("MAX_CONTEXT_MESSAGES", "6"))

    @property
    def is_valid(self) -> bool:
        return bool(self.gemini_api_key)

settings = Settings()
