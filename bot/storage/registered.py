"""
Локальное хранилище зарегистрированных пользователей (telegram_id → counterparty_id).
Используется для быстрой проверки при /start без запроса к 1С.
"""
import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

_STORAGE_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "registered_users.json"


def _ensure_data_dir() -> None:
    _STORAGE_PATH.parent.mkdir(parents=True, exist_ok=True)


def _load() -> dict[str, str]:
    _ensure_data_dir()
    if not _STORAGE_PATH.exists():
        return {}
    try:
        with open(_STORAGE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.warning("Не удалось загрузить хранилище регистраций: %s", e)
        return {}


def _save(data: dict[str, str]) -> None:
    _ensure_data_dir()
    try:
        with open(_STORAGE_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError as e:
        logger.error("Не удалось сохранить хранилище регистраций: %s", e)


class RegisteredStorage:
    """Хранилище: telegram_id (str) -> counterparty_id (str)."""

    def is_registered(self, telegram_id: int) -> bool:
        return str(telegram_id) in _load()

    def mark_registered(self, telegram_id: int, counterparty_id: str) -> None:
        data = _load()
        data[str(telegram_id)] = counterparty_id
        _save(data)

    def get_counterparty_id(self, telegram_id: int) -> str | None:
        return _load().get(str(telegram_id))

    def unregister(self, telegram_id: int) -> bool:
        """Удалить пользователя из зарегистрированных. Возвращает True, если был зарегистрирован."""
        data = _load()
        if str(telegram_id) not in data:
            return False
        del data[str(telegram_id)]
        _save(data)
        return True


registered_storage = RegisteredStorage()
