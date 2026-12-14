import os
from dataclasses import dataclass
from pathlib import Path


def _load_local_env() -> None:
    """Load simple KEY=VALUE entries without overriding shell environment."""
    env_file = Path.cwd() / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


_load_local_env()


@dataclass
class Settings:
    app_env: str = os.getenv("APP_ENV", "development")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./data/research.db")
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY")
    openai_model: str | None = os.getenv("OPENAI_MODEL")
    agent_reach_enabled: bool = os.getenv("AGENT_REACH_ENABLED", "true").lower() == "true"
    agent_reach_command: str = os.getenv("AGENT_REACH_COMMAND", "agent-reach")
    apify_api_token: str | None = os.getenv("APIFY_API_TOKEN")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

settings = Settings()
