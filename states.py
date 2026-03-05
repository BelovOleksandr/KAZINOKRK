from aiogram.fsm.state import State, StatesGroup


class GameStates(StatesGroup):
    """Состояния для игр"""
    selecting_game = State()
    selecting_bet = State()
    playing = State()


class AdminStates(StatesGroup):
    """Состояния для админ-панели"""
    admin_menu = State()
    searching_user = State()
    selecting_user = State()
    setting_winrate = State()
    setting_balance = State()


class DepositStates(StatesGroup):
    """Состояния для пополнения"""
    selecting_amount = State()
    waiting_payment = State()
