"""
Состояния FSM для регистрации пользователя и акта сверки.
"""
from aiogram.fsm.state import State, StatesGroup


class RegistrationStates(StatesGroup):
    """Шаги регистрации: контакт → паспорт → дата выдачи → проверка в 1С."""

    waiting_contact = State()
    waiting_passport_series = State()
    waiting_passport_number = State()
    waiting_passport_issue_date = State()


class ActSverkiStates(StatesGroup):
    """Шаги запроса акта сверки: начало периода → конец периода."""

    waiting_start_period = State()
    waiting_end_period = State()
