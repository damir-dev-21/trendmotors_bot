"""
Регистрация: контакт → серия паспорта → номер паспорта → дата выдачи → проверка в 1С.
"""
import logging
import re
from datetime import datetime

from aiogram import Router, F
from aiogram.types import Message, Contact, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext

from bot.keyboards import get_contact_keyboard, get_main_menu_keyboard
from bot.states import RegistrationStates
from bot.storage import registered_storage
from bot.services import OneCClient

logger = logging.getLogger(__name__)

router = Router(name="registration")
one_c = OneCClient()

# Серия паспорта: 2 или 3 буквы (латиница или кириллица)
PASSPORT_SERIES_RE = re.compile(r"^\s*([A-Za-zА-Яа-яЁё]{2,3})\s*$", re.IGNORECASE)
# Номер паспорта: только цифры (6–10 цифр)
PASSPORT_NUMBER_RE = re.compile(r"^\s*(\d{6,10})\s*$")
# Дата выдачи паспорта: ДД.ММ.ГГГГ (например 01.01.2026)
PASSPORT_ISSUE_DATE_RE = re.compile(r"^\s*(\d{2})\.(\d{2})\.(\d{4})\s*$")


def validate_passport_issue_date(text: str) -> str | None:
    """
    Проверяет формат ДД.ММ.ГГГГ и корректность даты.
    Возвращает строку "DD.MM.YYYY" при успехе, иначе None.
    """
    text = (text or "").strip()
    match = PASSPORT_ISSUE_DATE_RE.match(text)
    if not match:
        return None
    day, month, year = match.group(1), match.group(2), match.group(3)
    try:
        d = datetime(int(year), int(month), int(day))
        # Разумный диапазон: например 1990–2030
        if 1990 <= d.year <= 2030:
            return f"{day}.{month}.{year}"
    except ValueError:
        pass
    return None


def normalize_phone_uz(contact: Contact) -> str | None:
    """
    Нормализация номера для Узбекистана: +998 XX XXX XX XX.
    Возвращает строку +998XXXXXXXXX (9 цифр после 998) или None, если номер не узбекский.
    """
    raw = (contact.phone_number or "").strip()
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 9 and digits.startswith("9"):
        # 90 123 45 67 → 998 + 901234567
        digits = "998" + digits
    elif len(digits) == 12 and digits.startswith("998"):
        pass
    elif len(digits) >= 12:
        digits = digits[:12]
    else:
        return None
    if not digits.startswith("998") or len(digits) != 12:
        return None
    return "+" + digits


# ——— Контакт ———
@router.message(RegistrationStates.waiting_contact, F.contact)
async def registration_contact(message: Message, state: FSMContext) -> None:
    contact = message.contact
    if not contact or not contact.phone_number:
        await message.answer("Не удалось получить номер телефона. Пожалуйста, нажмите «Отправить контакт».")
        return

    phone = normalize_phone_uz(contact)
    if not phone:
        await message.answer(
            "Принимаются только номера телефонов Узбекистана в формате <b>+998 XX XXX XX XX</b>.\n"
            "Пожалуйста, поделитесь контактом с номером +998.",
            reply_markup=get_contact_keyboard(),
        )
        return

    await state.update_data(phone=phone)
    await state.set_state(RegistrationStates.waiting_passport_series)
    await message.answer(
        "✅ Контакт получен.\n\n"
        "Введите <b>серию паспорта</b> (2 или 3 буквы):",
        reply_markup=ReplyKeyboardRemove(),
    )


@router.message(RegistrationStates.waiting_contact, F.text, ~F.text.startswith("/"))
async def registration_contact_invalid(message: Message) -> None:
    """Любой текст, кроме команд (/, /cancel и т.д.), чтобы /cancel обработал start_router."""
    await message.answer(
        "Пожалуйста, нажмите кнопку «📱 Отправить контакт» ниже, чтобы поделиться номером телефона.",
        reply_markup=get_contact_keyboard(),
    )


# ——— Серия паспорта ———
@router.message(RegistrationStates.waiting_passport_series, F.text, ~F.text.startswith("/"))
async def registration_passport_series(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    match = PASSPORT_SERIES_RE.match(text)
    if not match:
        await message.answer("Введите серию паспорта — 2 или 3 буквы (например: AB или АБВ).")
        return

    series = match.group(1)
    await state.update_data(passport_series=series)
    await state.set_state(RegistrationStates.waiting_passport_number)
    await message.answer("Введите <b>номер паспорта</b> (только цифры):")


# ——— Номер паспорта ———
@router.message(RegistrationStates.waiting_passport_number, F.text, ~F.text.startswith("/"))
async def registration_passport_number(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    match = PASSPORT_NUMBER_RE.match(text)
    if not match:
        await message.answer("Введите номер паспорта — только цифры (от 6 до 10 цифр).")
        return

    await state.update_data(passport_number=match.group(1))
    await state.set_state(RegistrationStates.waiting_passport_issue_date)
    await message.answer(
        "Введите <b>дату выдачи паспорта</b> в формате ДД.ММ.ГГГГ\n"
        "(например: 01.01.2026):"
    )


# ——— Дата выдачи паспорта и проверка в 1С ———
@router.message(RegistrationStates.waiting_passport_issue_date, F.text, ~F.text.startswith("/"))
async def registration_passport_issue_date(message: Message, state: FSMContext) -> None:
    issue_date = validate_passport_issue_date(message.text or "")
    if not issue_date:
        await message.answer(
            "Неверный формат даты. Введите дату выдачи паспорта в формате <b>ДД.ММ.ГГГГ</b>\n"
            "(например: 01.01.2026)."
        )
        return

    data = await state.get_data()
    phone = data.get("phone", "")
    series = data.get("passport_series", "")
    number = data.get("passport_number", "")

    if not phone or not series or not number:
        await state.clear()
        await message.answer("Сессия сброшена. Начните снова: /start")
        return

    await message.answer("Проверяю данные в базе 1С…")

    user_id = message.from_user.id if message.from_user else 0
    username = message.from_user.username if message.from_user else None

    result, error_message = await one_c.check_user(
        phone=phone,
        passport_series=series,
        passport_number=number,
        passport_issue_date=issue_date,
        telegram_id=user_id,
        telegram_username=username,
    )

    if not result:
        text = (
            "❌ Регистрация не удалась.\n\n"
            + (f"Ошибка от сервера: {error_message}\n\n" if error_message else "")
            + "Попробуйте ещё раз: /start"
        )
        await message.answer(text)
        await state.clear()
        return

    registered_storage.mark_registered(user_id, result.counterparty_id)

    await state.clear()
    await message.answer(
        f"✅ Регистрация успешна!\n\n"
        f"Добро пожаловать, {result.name}.\n\n"
        f"Выберите действие в меню ниже:",
        reply_markup=get_main_menu_keyboard(),
    )
