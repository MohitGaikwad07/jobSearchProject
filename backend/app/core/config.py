from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]
STORAGE_DIR = BACKEND_DIR / "storage"
RESUMES_DIR = STORAGE_DIR / "resumes"
UPLOADS_DIR = STORAGE_DIR / "uploads"

RESUMES_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=[str(ROOT_DIR / ".env"), str(BACKEND_DIR / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    APP_NAME: str = "JobPilot AI"
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_URL: str = "http://localhost:8000"
    SECRET_KEY: str = "dev-only-change-me-in-production-jobpilot-ai-secret-key"

    # MongoDB configuration
    MONGODB_URI: str = "mongodb://localhost:27017"
    MONGODB_DB_NAME: str = "jobpilot_ai"

    TOKEN_ENCRYPTION_KEY: str = ""

    # LLM providers
    DEFAULT_LLM_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_VISION_MODEL: str = "gemini-3.5-flash-lite"

    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"

    # Gmail OAuth 2.0
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/gmail/oauth/callback"

    # Uploads
    MAX_RESUME_SIZE_MB: int = 10
    MAX_SCREENSHOT_SIZE_MB: int = 10
    MAX_SCREENSHOTS_PER_SUBMISSION: int = 8

    # Optional Celery / Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    USE_CELERY: bool = False

    # Scraping
    PLAYWRIGHT_ENABLED: bool = True
    PLAYWRIGHT_TIMEOUT_MS: int = 20000
    SCRAPE_TIMEOUT_SECONDS: int = 15

    # Follow-ups
    FOLLOW_UP_AFTER_DAYS: int = 7
    MAX_FOLLOW_UPS_PER_APPLICATION: int = 2

    # Optional strict auth
    REQUIRE_AUTH: bool = False
    ADMIN_EMAIL: str = "mohit@jobpilot.local"
    ADMIN_PASSWORD: str = ""

    @property
    def gmail_configured(self) -> bool:
        return bool(self.GOOGLE_CLIENT_ID.strip() and self.GOOGLE_CLIENT_SECRET.strip())

    @property
    def available_llm_providers(self) -> list[str]:
        providers = []
        if self.GEMINI_API_KEY.strip():
            providers.append("gemini")
        if self.GROQ_API_KEY.strip():
            providers.append("groq")
        if self.OPENAI_API_KEY.strip():
            providers.append("openai")
        return providers

    @property
    def vision_configured(self) -> bool:
        return bool(self.GEMINI_API_KEY.strip() or self.OPENAI_API_KEY.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
