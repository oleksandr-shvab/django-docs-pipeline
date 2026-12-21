from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str = "postgresql+psycopg2://devdocs:devdocs@localhost:5435/devdocs"
    test_database_url: str = "postgresql+psycopg2://devdocs:devdocs@localhost:5435/devdocs_test"


settings = Settings()
