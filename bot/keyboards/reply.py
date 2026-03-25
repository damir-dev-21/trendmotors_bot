"""
Reply-клавиатуры для регистрации и главного меню.
"""
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove


def get_contact_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура с кнопкой «Поделиться контактом»."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="📱 Отправить контакт",
                    request_contact=True,
                ),
            ],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="Нажмите кнопку ниже",
    )


def get_main_menu_keyboard() -> ReplyKeyboardMarkup:
    """Главное меню после успешной регистрации."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="📋 Акт сверки"),
            ],
            [
                KeyboardButton(text="💰 Получить остаток"),
            ],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выберите действие",
    )


def remove_keyboard() -> ReplyKeyboardRemove:
    """Убрать клавиатуру."""
    return ReplyKeyboardRemove(selective=True)
