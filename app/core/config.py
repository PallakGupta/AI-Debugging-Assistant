from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str
    APP_VERSION: str
    APP_ENV: str
    DEBUG: bool

    HOST: str
    PORT: int

    SECRET_KEY: str

    DATABASE_URL: str

    GEMINI_API_KEY: str = ""

    CHROMA_DB_PATH: str

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True
    )


settings = Settings()