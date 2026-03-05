from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.filters import StateFilter

from app.states import GameStates, DepositStates
from app.keyboards import (
    get_games_menu, get_bet_keyboard, get_play_again_keyboard,
    get_deposit_keyboard, get_game_start_text, get_win_text, get_lose_text,
    get_deposit_success_text, get_balance_text, get_stats_text, get_main_menu
)
from app.database import db
from app.games import GameEngine

router = Router()


# ==================== ОСНОВНОЕ МЕНЮ ====================

@router.message(F.text == "🎮 Играть")
async def start_games(msg: Message, state: FSMContext):
    """Переводит в меню выбора игр"""
    user = db.get_or_create_user(msg.from_user.id, msg.from_user.username)
    
    await state.set_state(GameStates.selecting_game)
    await msg.answer(
        "🎮 <b>ВЫБЕРИ ИГРУ</b>\n\n"
        f"💰 Твой баланс: <b>{db.get_user(msg.from_user.id).balance:.2f}₽</b>\n\n"
        "Выбери интересующую тебя игру:",
        reply_markup=get_games_menu()
    )


@router.callback_query(F.data.startswith("game:"))
async def game_selected(callback: CallbackQuery, state: FSMContext):
    """Обработчик выбора игры"""
    game_type = callback.data.split(":")[1]
    
    if game_type == "back":
        await callback.message.delete()
        await state.set_state(GameStates.selecting_game)
        await callback.message.answer(
            "🎮 <b>ВЫБЕРИ ИГРУ</b>\n\n"
            f"💰 Твой баланс: <b>{db.get_user(callback.from_user.id).balance:.2f}₽</b>\n\n"
            "Выбери интересующую тебя игру:",
            reply_markup=get_games_menu()
        )
        return
    
    await state.set_state(GameStates.selecting_bet)
    await state.update_data(game_type=game_type)
    
    await callback.message.delete()
    await callback.message.answer(
        get_game_start_text(game_type),
        reply_markup=get_bet_keyboard(game_type)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("bet:"))
async def bet_selected(callback: CallbackQuery, state: FSMContext):
    """Обработчик выбора ставки"""
    parts = callback.data.split(":")
    game_type = parts[1]
    bet_amount = float(parts[2])
    
    user = db.get_user(callback.from_user.id)
    
    if user.balance < bet_amount:
        await callback.answer("❌ Недостаточно средств!", show_alert=True)
        return
    
    await state.set_state(GameStates.playing)
    await state.update_data(game_type=game_type, bet_amount=bet_amount)
    
    await callback.message.delete()
    
    # Обновляем баланс (вычитаем ставку)
    db.update_balance(callback.from_user.id, -bet_amount)
    
    # Запускаем игру в зависимости от типа
    if game_type == "coin_flip":
        win, amount_won, message = await GameEngine.play_coin_flip(callback.from_user.id, bet_amount)
    elif game_type == "dice":
        win, amount_won, message, dice_result = await GameEngine.play_dice(callback.from_user.id, bet_amount)
    elif game_type == "roulette":
        win, amount_won, message, number = await GameEngine.play_roulette(callback.from_user.id, bet_amount)
    elif game_type == "cards":
        win, amount_won, message, color = await GameEngine.play_cards(callback.from_user.id, bet_amount)
    
    new_balance = db.get_user(callback.from_user.id).balance
    
    if win:
        result_text = get_win_text(game_type, amount_won, new_balance)
    else:
        result_text = get_lose_text(bet_amount, new_balance)
    
    await callback.message.answer(
        result_text,
        reply_markup=get_play_again_keyboard(game_type)
    )
    
    await callback.answer()


@router.callback_query(F.data.startswith("back:"))
async def back_to_menu(callback: CallbackQuery, state: FSMContext):
    """Возврат в главное меню"""
    destination = callback.data.split(":")[1]
    
    if destination == "main":
        await state.clear()
        user = db.get_user(callback.from_user.id)
        balance_text = get_balance_text(user.balance, user.username)
        await callback.message.delete()
        await callback.message.answer(
            balance_text,
            reply_markup=get_main_menu(callback.from_user.id)
        )
    
    await callback.answer()


# ==================== БАЛАНС И СТАТИСТИКА ====================

@router.message(F.text == "💰 Мой баланс")
async def show_balance(msg: Message):
    """Показывает баланс"""
    user = db.get_or_create_user(msg.from_user.id, msg.from_user.username)
    balance_text = get_balance_text(user.balance, user.username)
    await msg.answer(balance_text, reply_markup=get_main_menu(msg.from_user.id))


@router.message(F.text == "📊 Статистика")
async def show_stats(msg: Message):
    """Показывает статистику"""
    user = db.get_or_create_user(msg.from_user.id, msg.from_user.username)
    stats = db.get_user_stats(msg.from_user.id)
    stats_text = get_stats_text(stats, user.balance)
    await msg.answer(stats_text, reply_markup=get_main_menu(msg.from_user.id))


# ==================== ПОПОЛНЕНИЕ ====================

@router.message(F.text == "💳 Пополнить")
async def start_deposit(msg: Message, state: FSMContext):
    """Начинает процесс пополнения"""
    await state.set_state(DepositStates.selecting_amount)
    
    deposit_text = """
💳 <b>ПОПОЛНЕНИЕ БАЛАНСА</b>
━━━━━━━━━━━━━━━━━━━━━
🎁 СПЕЦИАЛЬНОЕ ПРЕДЛОЖЕНИЕ:
<b>+50% БОНУС ко всем пополнениям!</b>

Выбери сумму:
"""
    
    await msg.answer(deposit_text, reply_markup=get_deposit_keyboard())


@router.callback_query(F.data.startswith("deposit:"))
async def process_deposit(callback: CallbackQuery, state: FSMContext):
    """Обрабатывает пополнение"""
    amount = float(callback.data.split(":")[1])
    
    # Добавляем депозит с бонусом
    total = db.add_deposit(callback.from_user.id, amount)
    bonus = amount * 0.5
    
    success_text = get_deposit_success_text(amount, bonus)
    
    await callback.message.delete()
    await callback.message.answer(success_text, reply_markup=get_main_menu(callback.from_user.id))
    await state.clear()
    await callback.answer()


# ==================== НАСТРОЙКИ ====================

@router.message(F.text == "⚙️ Настройки")
async def settings_menu(msg: Message):
    """Показывает меню настроек"""
    settings_text = """
⚙️ <b>НАСТРОЙКИ</b>
━━━━━━━━━━━━━━━━━
📱 Username: @{username}
🆔 ID: <code>{user_id}</code>

Здесь скоро будут доступны:
• Язык
• Уведомления
• Двухфакторная аутентификация

Возвращайся позже!
""".format(
        username=msg.from_user.username or "не указан",
        user_id=msg.from_user.id
    )
    
    await msg.answer(settings_text, reply_markup=get_main_menu(msg.from_user.id))
