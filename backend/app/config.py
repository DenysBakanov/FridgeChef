from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://postgres:YOUR_POSTGRES_PASSWORD@localhost:5432/fridge_chef_b"
    jwt_secret: str = "fridgechef_b_dev_jwt_secret_change_in_prod"
    jwt_expire_hours: int = 24
    port: int = 8000

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
