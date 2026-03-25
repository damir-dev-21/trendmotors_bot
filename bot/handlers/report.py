"""
Обработчик кнопки «Получить остаток» — запрос данных из 1С и отправка пользователю.
"""
import logging

from aiogram import F, Router
from aiogram.types import Message

from bot.services.one_c import OneCClient
from bot.storage import registered_storage

logger = logging.getLogger(__name__)

router = Router(name="report")

_one_c = OneCClient()


@router.message(F.text == "💰 Получить остаток")
async def handle_report(message: Message) -> None:
    user = message.from_user
    if not user:
        return

    counterparty_id = registered_storage.get_counterparty_id(user.id)
    if not counterparty_id:
        await message.answer("Вы не зарегистрированы. Нажмите /start для регистрации.")
        return

    await message.answer("⏳ Загружаю данные, подождите...")

    result, error = await _one_c.get_report(counterparty_id)

    if error or not result:
        await message.answer(f"❌ Не удалось получить данные:\n{error or 'Неизвестная ошибка'}")
        return

    def fmt(value: str) -> str:
        try:
            n = int(float(value))
        except (ValueError, TypeError):
            return value
        return f"{n:,}".replace(",", ".")

    text = (
        f"💰 <b>Информация по остатку / Qoldiq haqida ma'lumot</b>\n\n"
        f"Сумма / Summa: <b>{fmt(result.summa)} сум</b>\n"
        f"Оплачено / To'langan: <b>{fmt(result.payed)} сум</b>\n"
        f"Остаток (Долг) / Qoldiq (Qarz): <b>{fmt(result.remind)} сум</b>"
    )
    await message.answer(text, parse_mode="HTML")
