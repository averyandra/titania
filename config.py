from pydantic_settings import SettingsConfigDict, BaseSettings

class Settings(BaseSettings):
    app_version: str
    debug: bool
    db_user: str
    db_pass: str
    db_name: str
    db_srv: str

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()