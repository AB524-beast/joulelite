import os
from dataclasses import dataclass

@dataclass(frozen=True)
class Settings:
    app_env: str
    jwt_secret: str
    token_pepper: str
    access_token_minutes: int
    refresh_token_days: int
    frontend_origins: list[str]
    erp_db_path: str
    auth_db_path: str
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_pass: str
    smtp_from: str
    app_base_url: str
    gemini_api_key: str
    openai_base_url: str
    llm_model: str

def load_settings() -> Settings:
    origins_raw = os.getenv("FRONTEND_ORIGINS", "http://127.0.0.1:5173")
    origins = [o.strip() for o in origins_raw.split(",") if o.strip()]
    return Settings(
        app_env=os.getenv("APP_ENV", "development"),
        jwt_secret=os.getenv("JWT_SECRET", "dev-only-change-me"),
        token_pepper=os.getenv("TOKEN_PEPPER", "dev-pepper-change-me"),
        access_token_minutes=int(os.getenv("ACCESS_TOKEN_MINUTES", "15")),
        refresh_token_days=int(os.getenv("REFRESH_TOKEN_DAYS", "7")),
        frontend_origins=origins,
        erp_db_path=os.getenv("ERP_DB_PATH", r"D:\projects\joulelite\erp-core-cap\erp.db"),
        auth_db_path=os.getenv("AUTH_DB_PATH", r"D:\projects\joulelite\ai-copilot-engine\auth.db"),
        smtp_host=os.getenv("SMTP_HOST", "").strip(),
        smtp_port=int(os.getenv("SMTP_PORT", "587")),
        smtp_user=os.getenv("SMTP_USER", "").strip(),
        smtp_pass=os.getenv("SMTP_PASS", "").strip(),
        smtp_from=os.getenv("SMTP_FROM", "noreply@joulelite.local").strip(),
        app_base_url=os.getenv("APP_BASE_URL", "http://127.0.0.1:5173").rstrip("/"),
        gemini_api_key=(os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip(),
        openai_base_url=os.getenv("OPENAI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/").strip(),
        llm_model=os.getenv("LLM_MODEL", "gemini-3.5-flash-lite").strip(),
    )

settings = load_settings()
