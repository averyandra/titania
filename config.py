from pydantic_settings import SettingsConfigDict, BaseSettings


class Settings(BaseSettings):
    app_version: str = "0.2.0"
    debug: bool = False
    db_user: str
    db_pass: str
    db_name: str
    db_srv: str

    # Google AI Studio
    gemini_api_key: str = ""
    ai_model_daily: str = "gemini-3.5-flash-lite"
    ai_model_fallback: str = "gemini-3.1-flash-lite"
    ai_model_deep: str = "gemini-3.8-flash"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()