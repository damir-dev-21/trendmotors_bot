"""
Обработчик кнопки «Акт сверки» — запрос PDF из 1С и отправка пользователю.
Пользователь поэтапно вводит начало и конец периода (ДД.ММ.ГГГГ).
"""
import logging
import re
from datetime import datetime

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, Message

from bot.services.one_c import OneCClient
from bot.states.registration import ActSverkiStates
from bot.storage import registered_storage

logger = logging.getLogger(__name__)

router = Router(name="act_sverki")

_one_c = OneCClient()

DATE_PATTERN = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")


def _validate_date(text: str) -> str | None:
    """Проверяет формат ДД.ММ.ГГГГ и возвращает дату или None."""
    if not DATE_PATTERN.match(text):
        return None
    try:
        datetime.strptime(text, "%d.%m.%Y")
    except ValueError:
        return None
    return text


@router.message(F.text == "📋 Акт сверки")
async def handle_act_sverki(message: Message, state: FSMContext) -> None:
    user = message.from_user
    if not user:
        return

    counterparty_id = registered_storage.get_counterparty_id(user.id)
    if not counterparty_id:
        await message.answer("Вы не зарегистрированы. Нажмите /start для регистрации.")
        return

    await state.set_state(ActSverkiStates.waiting_start_period)
    await message.answer(
        "📅 Введите *Начало периода* в формате ДД.ММ.ГГГГ\n"
        "Например: `01.01.2025`",
        parse_mode="Markdown",
    )


@router.message(ActSverkiStates.waiting_start_period)
async def handle_start_period(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    date = _validate_date(text)
    if not date:
        await message.answer(
            "❌ Неверный формат. Введите дату в формате ДД.ММ.ГГГГ\n"
            "Например: `01.01.2025`",
            parse_mode="Markdown",
        )
        return

    await state.update_data(start_period=date)
    await state.set_state(ActSverkiStates.waiting_end_period)
    await message.answer(
        "📅 Введите *Конец периода* в формате ДД.ММ.ГГГГ\n"
        "Например: `31.12.2025`",
        parse_mode="Markdown",
    )


@router.message(ActSverkiStates.waiting_end_period)
async def handle_end_period(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    date = _validate_date(text)
    if not date:
        await message.answer(
            "❌ Неверный формат. Введите дату в формате ДД.ММ.ГГГГ\n"
            "Например: `31.12.2025`",
            parse_mode="Markdown",
        )
        return

    data = await state.get_data()
    start_period = data["start_period"]
    end_period = date
    await state.clear()

    user = message.from_user
    if not user:
        return

    counterparty_id = registered_storage.get_counterparty_id(user.id)
    if not counterparty_id:
        await message.answer("Вы не зарегистрированы. Нажмите /start для регистрации.")
        return

    await message.answer("⏳ Формирую акт сверки, подождите...")

    pdf_bytes, error = await _one_c.get_act_sverki(counterparty_id, start_period, end_period)

    if error or not pdf_bytes:
        await message.answer(f"❌ Не удалось получить акт сверки:\n{error or 'Неизвестная ошибка'}")
        return

    doc = BufferedInputFile(pdf_bytes, filename="act_sverki.pdf")
    await message.answer_document(doc, caption="📋 Акт сверки")
