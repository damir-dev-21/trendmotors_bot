"""
Обработчик команды /start, /cancel, /reset.
"""
import logging

from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext

from bot.keyboards import get_contact_keyboard, get_main_menu_keyboard
from bot.states import RegistrationStates
from bot.storage import registered_storage

logger = logging.getLogger(__name__)

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    user = message.from_user
    if not user:
        return

    if registered_storage.is_registered(user.id):
        await state.clear()
        await message.answer(
            "👋 Снова здравствуйте!\n\n"
            "Вы уже зарегистрированы. Выберите действие в меню ниже.",
            reply_markup=get_main_menu_keyboard(),
        )
        return

    await state.clear()
    await state.set_state(RegistrationStates.waiting_contact)
    await message.answer(
        "👋 Добро пожаловать!\n\n"
        "Для доступа к боту необходимо пройти регистрацию.\n"
        "📱 Пожалуйста, нажмите кнопку ниже и поделитесь контактом:",
        reply_markup=get_contact_keyboard(),
    )


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    """Отменить текущую регистрацию (выйти из шагов ввода данных)."""
    await state.clear()
    await message.answer(
        "Регистрация отменена.\n\nНажмите /start, чтобы начать заново."
    )


@router.message(Command("reset"))
async def cmd_reset(message: Message, state: FSMContext) -> None:
    """Сбросить регистрацию: выйти из аккаунта и пройти регистрацию заново."""
    user = message.from_user
    if not user:
        return
    await state.clear()
    if registered_storage.unregister(user.id):
        await message.answer(
            "Регистрация сброшена. Вы вышли из аккаунта.\n\n"
            "Нажмите /start для повторной регистрации."
        )
    else:
        await message.answer("Вы и так не зарегистрированы. Нажмите /start для регистрации.")
