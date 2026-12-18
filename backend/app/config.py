import secrets

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")
    database_url: str = "sqlite+aiosqlite:///./ops.db"
    demo_mode: bool = True
    jwt_secret: str = ""
    registration_code: str = ""
    secure_cookie: bool = False
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_chat_deployment: str = ""
    azure_embedding_deployment: str = ""
    openai_api_version: str = "2024-10-21"
    pinecone_api_key: str = ""
    pinecone_host: str = ""
    github_token: str = ""
    github_repos: str = ""

    @property
    def repositories(self):
        if self.demo_mode:
            return ["demo/storefront", "demo/platform"]
        return [r.strip() for r in self.github_repos.split(",") if r.strip()]


settings = Settings()
if not settings.jwt_secret and settings.demo_mode:
    settings.jwt_secret = secrets.token_urlsafe(48)
if len(settings.jwt_secret) < 32:
    raise ValueError("JWT_SECRET must contain at least 32 characters")
