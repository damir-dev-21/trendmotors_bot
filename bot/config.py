"""
Конфигурация из .env (реэкспорт для удобства из пакета bot).
"""
from config import get_settings

__all__ = ["get_settings"]
