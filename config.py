"""
Конфигурация бота из переменных окружения (.env).
Файл .env ищется в каталоге проекта (рядом с config.py).
"""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Путь к .env в корне проекта (не зависит от текущей рабочей директории)
_ENV_PATH = Path(__file__).resolve().parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_PATH,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Telegram
    bot_token: str = ""

    # 1C API (в .env задать ONE_C_BASE_URL)
    one_c_base_url: str = ""
    one_c_login: str = ""
    one_c_password: str = ""

    # Общее
    debug: bool = False

    @property
    def one_c_auth_headers(self) -> dict[str, str]:
        if self.one_c_login and self.one_c_password:
            import base64
            credentials = base64.b64encode(
                f"{self.one_c_login}:{self.one_c_password}".encode()
            ).decode()
            return {"Authorization": f"Basic {credentials}"}
        return {}


def get_settings() -> Settings:
    return Settings()
