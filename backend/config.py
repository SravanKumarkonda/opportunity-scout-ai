import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Settings:
    api_key: str
    base_url: str
    deployment: str
    model_version: str
    api_version: str
    search_tool: str

    @classmethod
    def load(cls):
        values = {**dotenv_values(ROOT / ".env"), **os.environ}
        return cls(
            api_key=values.get("AZURE_OPENAI_API_KEY", "") or "",
            base_url=values.get("AZURE_OPENAI_BASE_URL", "https://techwizard-foundry.services.ai.azure.com/openai/v1/").rstrip("/") + "/",
            deployment=values.get("AZURE_OPENAI_DEPLOYMENT", "gpt-6-luna"),
            model_version=values.get("AZURE_OPENAI_MODEL_VERSION", "2026-09-22"),
            api_version=values.get("AZURE_OPENAI_API_VERSION", ""),
            search_tool=values.get("AZURE_OPENAI_WEB_SEARCH_TOOL", "web_search"),
        )

    def public(self):
        return {
            "configured": bool(self.api_key.strip()),
            "base_url": self.base_url,
            "deployment": self.deployment,
            "model_version": self.model_version,
            "search_tool": self.search_tool,
        }

    def validate(self):
        if not self.api_key.strip():
            raise ValueError("Add AZURE_OPENAI_API_KEY to the local .env file, then test the connection again.")
        parsed = urlsplit(self.base_url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("AZURE_OPENAI_BASE_URL must be a clean HTTPS API base URL.")
        if self.search_tool not in {"web_search", "web_search_preview"}:
            raise ValueError("Use web_search or web_search_preview for AZURE_OPENAI_WEB_SEARCH_TOOL.")
