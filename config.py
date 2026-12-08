from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_secret: str = "dev-only-change-this"
    admin_token: str = "dev-only-change-this"
    database_url: str = "sqlite:///./ytam.db"
    google_client_secrets_file: str = "client_secret.json"
    youtube_oauth_redirect_uri: str = "http://localhost:8000/auth/youtube/callback"
    youtube_api_key: str = ""
    token_encryption_key: str = ""
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-7-sonnet-latest"
settings = Settings()
