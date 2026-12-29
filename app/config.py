"""Application configuration, loaded from environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """
    Application settings, read from environment variables.

    With `pydantic_settings.BaseSettings`, each setting is read from the
    environment variable of the same name (case-insensitive).
    """

    app_version: str = "dev"
    # Autenticación básica. Valores por defecto de la práctica; en despliegue real
    # se sobreescriben con las variables AUTH_USER / AUTH_PASSWORD (secretos).
    auth_user: str = "admin"
    auth_password: str = "12345678"
    db_url: str = "sqlite:///./tasks.db"
    cors_origins: str = "*"


settings = Settings()
