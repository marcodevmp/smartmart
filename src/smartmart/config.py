from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    smartmart_llm_api_key: str = ""
    smartmart_llm_base_url: str = "https://api.groq.com/openai/v1"
    smartmart_llm_model: str = "openai/gpt-oss-20b"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


def get_settings():
    return Settings()
