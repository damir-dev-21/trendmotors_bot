"""
Обработка inline-кнопок из 1С уведомлений (Подтвердить / Отклонить).
"""

import logging
from aiogram import Router, F
from aiogram.types import CallbackQuery, BufferedInputFile

from bot.services.one_c import OneCClient

logger = logging.getLogger(__name__)
router = Router(name="handlers_1c")

_one_c = OneCClient()


@router.callback_query(F.data.startswith("approve:"))
async def handle_approve(callback: CallbackQuery):
    document_id = callback.data.split(":", 1)[1]

    success, msg, pdf_bytes = await _one_c.doc_approve(document_id)

    if success:
        await callback.message.edit_text(
            callback.message.text
            + "\n\n"
            + "━━━━━━━━━━━━━━━\n"
            + "✅ *Подтверждено* / *Tasdiqlangan*\n"
            + f"Пользователь: {callback.from_user.full_name}",
            parse_mode="Markdown",
        )

        # Отправляем PDF-файл, если 1С вернула его
        if pdf_bytes:
            doc_file = BufferedInputFile(
                pdf_bytes,
                filename=f"ПКО_{document_id}.pdf",
            )
            await callback.message.answer_document(doc_file)

        await callback.answer("✅ Подтверждено / Tasdiqlangan")
    else:
        logger.error("doc_approve failed for %s: %s", document_id, msg)
        await callback.answer(f"Ошибка: {msg[:180]}", show_alert=True)


@router.callback_query(F.data.startswith("reject:"))
async def handle_reject(callback: CallbackQuery):
    document_id = callback.data.split(":", 1)[1]

    # TODO: отправить в 1С информацию об отклонении
    # await _one_c.doc_reject(document_id)

    await callback.message.edit_text(
        callback.message.text
        + "\n\n"
        + "━━━━━━━━━━━━━━━\n"
        + "❌ *Отклонено* / *Rad etilgan*\n"
        + f"Пользователь: {callback.from_user.full_name}",
        parse_mode="Markdown",
    )
    await callback.answer("❌ Отклонено / Rad etilgan")
