"""Application configuration, loaded from environment variables and `.env`."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings, read from environment variables and `.env`.

    With `pydantic_settings.BaseSettings`, each setting is read from the
    environment variable of the same name (case-insensitive). Values
    missing from the environment are read from `.env`, if it exists.
    """

    # Lee `.env` del directorio de trabajo, si existe. Las variables de entorno tienen prioridad:
    # [pydantic-settings, Dotenv (.env) support](https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/#dotenv-env-support).
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_version: str = "dev"
    # Autenticación básica. Valores por defecto de la práctica; en despliegue real
    # se sobreescriben con las variables AUTH_USER / AUTH_PASSWORD (secretos).
    auth_user: str = "admin"
    auth_password: str = "12345678"
    db_url: str = "sqlite:///./tasks.db"
    cors_origins: str = "*"
    log_level: str = "INFO"


settings = Settings()
