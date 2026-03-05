# main.py
import asyncio
import logging
import random
import string
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Tuple
import hashlib

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton,
    CallbackQuery, Message
)
import aiosqlite

# Конфигурация
BOT_TOKEN = "8642780434:AAGolHyb1YeqvSMSoaMC7Ol4qg239BMXacA"  # Замените на ваш токен
ADMIN_IDS = [8137917041, 7781403648]  # ID администраторов
# ID чатов/каналов для публикации (бот должен быть админом). Один ID или список.
CHAT_IDS = [-1003524880485, -5244659152]
SUPPORT_USERNAME = "koner_garant"  # Юзернейм поддержки

# Реквизиты по умолчанию 
DEFAULT_SBP_CARD = "2200 0000 0000 0000"
DEFAULT_SBP_RECEIVER = "FRK CASINO"
DEFAULT_CRYPTOBOT_LINK = "https://t.me/CryptoBot?start=frk_casino"

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)
logging.basicConfig(level=logging.INFO)


# Состояния FSM
class PaymentStates(StatesGroup):
    waiting_for_sbp_amount = State()
    waiting_for_sbp_check = State()
    waiting_for_crypto_amount = State()
    waiting_for_crypto_check = State()
    waiting_for_gift_amount = State()
    waiting_for_gift_user = State()
    waiting_for_promo_activation = State()
    waiting_for_withdraw_method = State()
    waiting_for_withdraw_amount = State()
    waiting_for_withdraw_details = State()


class GameStates(StatesGroup):
    waiting_for_knb_bet = State()
    waiting_for_knb_choice = State()
    waiting_for_rr_bet = State()
    waiting_for_rr_confirm = State()
    waiting_for_21_bet = State()
    waiting_for_21_action = State()
    waiting_for_baccarat_bet = State()
    waiting_for_baccarat_action = State()
    waiting_for_room_bet = State()
    waiting_for_room_type = State()


class AdminStates(StatesGroup):
    waiting_for_user_id = State()
    waiting_for_amount = State()
    waiting_for_broadcast = State()
    waiting_for_promo_code = State()
    waiting_for_promo_amount = State()
    waiting_for_promo_uses = State()
    waiting_for_sbp_card = State()
    waiting_for_sbp_receiver = State()
    waiting_for_crypto_link = State()
    waiting_for_case_name = State()
    waiting_for_case_price = State()
    waiting_for_case_items = State()
    waiting_for_fake_game_bet = State()
    waiting_for_game_commission = State()
    waiting_for_deposit_commission = State()
    waiting_for_fake_event_type = State()
    waiting_for_rig_mode = State()


# Инициализация базы данных
async def init_db():
    async with aiosqlite.connect('casino.db') as db:
        # Пользователи
        await db.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                last_name TEXT,
                balance REAL DEFAULT 0,
                registered_date TEXT,
                referrer_id INTEGER DEFAULT NULL,
                ref_link TEXT UNIQUE,
                ref_count INTEGER DEFAULT 0,
                ref_earnings REAL DEFAULT 0,
                ref_deposits REAL DEFAULT 0,
                is_blocked INTEGER DEFAULT 0,
                is_admin INTEGER DEFAULT 0,
                total_wins INTEGER DEFAULT 0,
                total_losses INTEGER DEFAULT 0,
                total_games INTEGER DEFAULT 0,
                biggest_win REAL DEFAULT 0,
                cases_opened INTEGER DEFAULT 0
            )
        ''')

        # Миграция: добавляем недостающие колонки в существующей базе
        async with db.execute("PRAGMA table_info(users)") as cursor:
            columns_info = await cursor.fetchall()
        existing_columns = {col[1] for col in columns_info}

        user_columns_migration = [
            ("ref_deposits", "REAL DEFAULT 0"),
            ("total_wins", "INTEGER DEFAULT 0"),
            ("total_losses", "INTEGER DEFAULT 0"),
            ("total_games", "INTEGER DEFAULT 0"),
            ("biggest_win", "REAL DEFAULT 0"),
            ("cases_opened", "INTEGER DEFAULT 0"),
            ("rig_mode", "INTEGER DEFAULT 0"),
        ]

        for col_name, col_def in user_columns_migration:
            if col_name not in existing_columns:
                await db.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")

        # Платежи
        await db.execute('''
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                amount REAL,
                payment_method TEXT,
                comment TEXT UNIQUE,
                status TEXT DEFAULT 'pending',
                created_at TEXT,
                checked_at TEXT
            )
        ''')

        # Промокоды
        await db.execute('''
            CREATE TABLE IF NOT EXISTS promocodes (
                code TEXT PRIMARY KEY,
                amount REAL,
                max_uses INTEGER,
                used_count INTEGER DEFAULT 0,
                created_by INTEGER,
                created_at TEXT,
                expires_at TEXT
            )
        ''')

        # Использованные промокоды
        await db.execute('''
            CREATE TABLE IF NOT EXISTS promo_uses (
                user_id INTEGER,
                code TEXT,
                used_at TEXT,
                PRIMARY KEY (user_id, code)
            )
        ''')

        # Настройки
        await db.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        ''')

        # Кейсы
        await db.execute('''
            CREATE TABLE IF NOT EXISTS cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                price REAL,
                items TEXT,
                created_at TEXT
            )
        ''')

        # Комнаты
        await db.execute('''
            CREATE TABLE IF NOT EXISTS rooms (
                room_id TEXT PRIMARY KEY,
                game_type TEXT,
                creator_id INTEGER,
                creator_name TEXT,
                bet_amount REAL,
                max_players INTEGER DEFAULT 4,
                current_players INTEGER DEFAULT 1,
                players TEXT,
                status TEXT DEFAULT 'waiting',
                created_at TEXT,
                is_fake INTEGER DEFAULT 0
            )
        ''')

        # Статистика игр
        await db.execute('''
            CREATE TABLE IF NOT EXISTS game_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                game_type TEXT,
                result TEXT,
                amount REAL,
                played_at TEXT
            )
        ''')

        # Заявки на вывод средств
        await db.execute('''
            CREATE TABLE IF NOT EXISTS withdrawals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                amount REAL,
                method TEXT,
                details TEXT,
                status TEXT DEFAULT 'pending',
                created_at TEXT,
                processed_at TEXT,
                processed_by INTEGER
            )
        ''')

        # Добавляем настройки по умолчанию
        default_settings = [
            ('sbp_card', DEFAULT_SBP_CARD),
            ('sbp_receiver', DEFAULT_SBP_RECEIVER),
            ('crypto_link', DEFAULT_CRYPTOBOT_LINK),
            ('game_commission_percent', '10'),
            ('deposit_commission_percent', '10')
        ]

        for key, value in default_settings:
            await db.execute('''
                INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)
            ''', (key, value))

        await db.commit()


# Утилиты
def generate_comment() -> str:
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))


def generate_room_id() -> str:
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))


def generate_ref_link(user_id: int) -> str:
    unique = hashlib.md5(f"{user_id}_{datetime.now()}".encode()).hexdigest()[:8]
    return f"ref_{user_id}_{unique}"


async def get_user_balance(user_id: int) -> float:
    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('SELECT balance FROM users WHERE user_id = ?', (user_id,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0.0


async def update_balance(user_id: int, amount: float, operation: str = 'add'):
    async with aiosqlite.connect('casino.db') as db:
        if operation == 'add':
            await db.execute('UPDATE users SET balance = balance + ? WHERE user_id = ?', (amount, user_id))
        else:
            await db.execute('UPDATE users SET balance = balance - ? WHERE user_id = ?', (amount, user_id))
        await db.commit()


async def send_notification(user_id: int, text: str):
    try:
        await bot.send_message(user_id, text)
    except Exception:
        pass


async def send_to_channel(text: str, reply_markup=None):
    """Отправляет сообщение в канал/чаты. Не падает при chat not found."""
    ids = CHAT_IDS if isinstance(CHAT_IDS, list) else [CHAT_IDS]
    for chat_id in ids:
        try:
            await bot.send_message(chat_id, text, reply_markup=reply_markup)
        except Exception as e:
            logging.warning("send_to_channel %s: %s", chat_id, e)


async def check_blocked(user_id: int) -> bool:
    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('SELECT is_blocked FROM users WHERE user_id = ?', (user_id,)) as cursor:
            row = await cursor.fetchone()
            return row and row[0] == 1


async def get_setting(key: str) -> str:
    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('SELECT value FROM settings WHERE key = ?', (key,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else ''


async def get_commission_percent(key: str, default: float) -> float:
    value = await get_setting(key)
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


async def get_commission_percent_from_db(db: aiosqlite.Connection, key: str, default: float) -> float:
    async with db.execute('SELECT value FROM settings WHERE key = ?', (key,)) as cursor:
        row = await cursor.fetchone()
    try:
        return float(row[0]) if row and row[0] is not None else default
    except (TypeError, ValueError):
        return default


async def get_rig_mode(user_id: int) -> int:
    """0 - обычный, 1 - всегда выигрывает, -1 - всегда проигрывает"""
    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('SELECT rig_mode FROM users WHERE user_id = ?', (user_id,)) as cursor:
            row = await cursor.fetchone()
            if row and row[0] is not None:
                try:
                    return int(row[0])
                except (TypeError, ValueError):
                    return 0
    return 0


async def build_profile_text(user_id: int, username: str) -> tuple[Optional[str], Optional[InlineKeyboardMarkup]]:
    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('''
            SELECT balance, registered_date, ref_count, ref_earnings, ref_deposits,
                   total_wins, total_losses, total_games, biggest_win, cases_opened
            FROM users WHERE user_id = ?
        ''', (user_id,)) as cursor:
            user_data = await cursor.fetchone()

    if not user_data:
        return (
            "❌ **ПРОФИЛЬ НЕ НАЙДЕН**\n\nНажмите /start для регистрации.",
            InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="◀️ В МЕНЮ", callback_data="back_to_main")]
            ])
        )

    balance, reg_date, ref_count, ref_earnings, ref_deposits, wins, losses, games, biggest_win, cases = user_data
    win_rate = (wins / games * 100) if games > 0 else 0

    profile_text = (
        f"👤 **ПРОФИЛЬ ИГРОКА**\n\n"
        f"🆔 ID: `{user_id}`\n"
        f"📧 Username: @{username or 'не указан'}\n"
        f"📅 Регистрация: {reg_date}\n\n"
        f"💰 **БАЛАНС:** `{balance:.2f} RUB`\n\n"
        f"📊 **ИГРОВАЯ СТАТИСТИКА:**\n"
        f"🎮 Игр: {games}\n"
        f"✅ Побед: {wins}\n"
        f"❌ Поражений: {losses}\n"
        f"📈 Винрейт: {win_rate:.1f}%\n"
        f"🏆 Макс. выигрыш: {biggest_win:.2f} RUB\n"
        f"📦 Кейсов: {cases}\n\n"
        f"👥 **РЕФЕРАЛЫ:**\n"
        f"Приглашено: {ref_count}\n"
        f"Депозитов: {ref_deposits:.2f} RUB\n"
        f"Заработано: {ref_earnings:.2f} RUB"
    )

    return profile_text, get_profile_keyboard()


# Клавиатуры
def get_main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🎰 SPINS"), KeyboardButton(text="📦 КЕЙСЫ")],
            [KeyboardButton(text="ℹ️ ИНФО"), KeyboardButton(text="👤 ПРОФИЛЬ")],
            [KeyboardButton(text="📖 ИНСТРУКЦИЯ")]
        ],
        resize_keyboard=True
    )


def get_profile_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 ПОПОЛНИТЬ", callback_data="deposit"),
         InlineKeyboardButton(text="💸 ВЫВЕСТИ", callback_data="withdraw")],
        [InlineKeyboardButton(text="📊 СТАТИСТИКА", callback_data="stats"),
         InlineKeyboardButton(text="🎁 ПОДАРОК", callback_data="gift")],
        [InlineKeyboardButton(text="🔑 ПРОМОКОД", callback_data="promo"),
         InlineKeyboardButton(text="👥 РЕФЕРАЛЫ", callback_data="referral")],
        [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="back_to_main")]
    ])


def get_games_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🃏 БАККАРАТ", callback_data="game_baccarat"),
         InlineKeyboardButton(text="🎯 21 ОЧКО", callback_data="game_21")],
        [InlineKeyboardButton(text="🔫 РУССКАЯ РУЛЕТКА", callback_data="game_rr"),
         InlineKeyboardButton(text="✂️ КНБ", callback_data="game_knb")],
        [InlineKeyboardButton(text="🆕 СОЗДАТЬ КОМНАТУ", callback_data="create_room"),
         InlineKeyboardButton(text="📋 АКТИВНЫЕ КОМНАТЫ", callback_data="list_rooms")],
        [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="back_to_main")]
    ])


def get_payment_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 СБП", callback_data="pay_sbp"),
         InlineKeyboardButton(text="🤖 CRYPTO BOT", callback_data="pay_crypto")],
        [InlineKeyboardButton(text="🎉 ПОДДЕРЖКА", callback_data="pay_support")],
        [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="back_to_profile")]
    ])


def get_withdraw_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🤖 CRYPTO BOT (USDT TRC20)", callback_data="wd_crypto_trc20")],
        [InlineKeyboardButton(text="💳 СБП (КАРТА)", callback_data="wd_sbp_card")],
        [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="back_to_profile")]
    ])


def get_knb_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🪨 КАМЕНЬ", callback_data="knb_rock"),
         InlineKeyboardButton(text="✂️ НОЖНИЦЫ", callback_data="knb_scissors")],
        [InlineKeyboardButton(text="📄 БУМАГА", callback_data="knb_paper")],
        [InlineKeyboardButton(text="◀️ ОТМЕНА", callback_data="games")]
    ])


def get_admin_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 ВЫДАТЬ БАЛАНС", callback_data="admin_give"),
         InlineKeyboardButton(text="💸 ЗАБРАТЬ БАЛАНС", callback_data="admin_take")],
        [InlineKeyboardButton(text="🔨 ЗАБЛОКИРОВАТЬ", callback_data="admin_block"),
         InlineKeyboardButton(text="🔓 РАЗБЛОКИРОВАТЬ", callback_data="admin_unblock")],
        [InlineKeyboardButton(text="📢 РАССЫЛКА", callback_data="admin_broadcast"),
         InlineKeyboardButton(text="🎫 ПРОМОКОД", callback_data="admin_promo")],
        [InlineKeyboardButton(text="💳 РЕКВИЗИТЫ СБП", callback_data="admin_sbp"),
         InlineKeyboardButton(text="🤖 CRYPTO BOT", callback_data="admin_crypto")],
        [InlineKeyboardButton(text="🎮 ФЕЙК ИВЕНТ", callback_data="admin_fake"),
         InlineKeyboardButton(text="📊 СТАТИСТИКА", callback_data="admin_stats")],
        [InlineKeyboardButton(text="👥 СПИСОК ЮЗЕРОВ", callback_data="admin_users")],
        [InlineKeyboardButton(text="🎮 КОММ. ИГР", callback_data="admin_game_commission"),
         InlineKeyboardButton(text="💳 КОММ. ДЕПО", callback_data="admin_deposit_commission")],
        [InlineKeyboardButton(text="🎛 ПОДКРУТ", callback_data="admin_rig")]
    ])


# Команда /start
@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    user_id = message.from_user.id

    # Проверяем блокировку
    if await check_blocked(user_id):
        await message.answer("⛔ **ДОСТУП ЗАБЛОКИРОВАН**\n\nОбратитесь в поддержку: @{SUPPORT_USERNAME}")
        return

    username = message.from_user.username or ""
    first_name = message.from_user.first_name or ""

    # Проверка на реферала
    args = message.text.split()
    referrer_id = None
    if len(args) > 1 and args[1].startswith('ref_'):
        try:
            ref_parts = args[1].split('_')
            if len(ref_parts) >= 2:
                referrer_id = int(ref_parts[1])
        except:
            pass

    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('SELECT user_id FROM users WHERE user_id = ?', (user_id,)) as cursor:
            user_exists = await cursor.fetchone()

        if not user_exists:
            registered_date = datetime.now().strftime("%d.%m.%Y %H:%M")
            ref_link = generate_ref_link(user_id)

            await db.execute('''
                INSERT INTO users (user_id, username, first_name, registered_date, referrer_id, ref_link)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (user_id, username, first_name, registered_date, referrer_id, ref_link))

            # Приветственный бонус
            await db.execute('UPDATE users SET balance = balance + 10 WHERE user_id = ?', (user_id,))

            # Бонус рефереру
            if referrer_id:
                await db.execute('''
                    UPDATE users SET balance = balance + 5, ref_count = ref_count + 1,
                    ref_earnings = ref_earnings + 5 WHERE user_id = ?
                ''', (referrer_id,))

            await db.commit()

            if referrer_id:
                await send_notification(referrer_id,
                                        f"👥 **НОВЫЙ РЕФЕРАЛ!**\n\nПользователь @{username} зарегистрировался по вашей ссылке!\n💰 Бонус: +5 RUB")

            await message.answer(
                f"🎰 **ДОБРО ПОЖАЛОВАТЬ В FRK CASINO!**\n\n"
                f"👋 Привет, {first_name}!\n\n"
                f"🎁 **ПРИВЕТСТВЕННЫЙ БОНУС:** +10 RUB\n"
                f"🔑 **ПРОМОКОД:** WELCOME2026\n\n"
                f"💰 **ИГРАЙ И ВЫИГРЫВАЙ!**",
                reply_markup=get_main_keyboard()
            )
        else:
            await message.answer(f"🎰 **FRK CASINO**\n\nС возвращением, {first_name}!", reply_markup=get_main_keyboard())


# ПРОФИЛЬ - ИСПРАВЛЕНО
@dp.message(F.text == "👤 ПРОФИЛЬ")
async def show_profile(message: Message):
    user_id = message.from_user.id

    if await check_blocked(user_id):
        await message.answer("⛔ **ДОСТУП ЗАБЛОКИРОВАН**")
        return

    profile_text, keyboard = await build_profile_text(user_id, message.from_user.username or "")
    await message.answer(profile_text, reply_markup=keyboard)


# ИНФО - ИСПРАВЛЕНО
@dp.message(F.text == "ℹ️ ИНФО")
async def show_info(message: Message):
    info_text = (
        f"ℹ️ **ИНФОРМАЦИЯ О БОТЕ**\n\n"
        f"🎮 **ДОСТУПНЫЕ ИГРЫ:**\n"
        f"• 🃏 Баккарат\n"
        f"• 🎯 21 очко\n"
        f"• 🔫 Русская рулетка\n"
        f"• ✂️ Камень-ножницы-бумага\n\n"
        f"💰 **ЛИМИТЫ СТАВОК:**\n"
        f"• Минимум: 1 RUB\n"
        f"• Максимум: 10000 RUB\n\n"
        f"🎁 **БОНУСЫ:**\n"
        f"• Приветственный: 10 RUB\n"
        f"• За реферала: 5 RUB + 10% с депозитов\n"
        f"• К первому депозиту: +5%\n\n"
        f"📱 **КОНТАКТЫ:**\n"
        f"• Поддержка: @{SUPPORT_USERNAME}\n"
        f"• Канал: https://t.me/frk_casino\n"
        f"• Чат: https://t.me/frk_chat"
    )

    await message.answer(info_text)


# ИНСТРУКЦИЯ
INSTRUCTION_TEXT = """
📖 **ИНСТРУКЦИЯ ДЛЯ НОВИЧКОВ**

👋 **Как пользоваться ботом:**

1️⃣ **Главное меню** (кнопки внизу):
   • **🎰 SPINS** — выбор игры (Баккарат, 21, Рулетка, КНБ) или создание комнаты.
   • **📦 КЕЙСЫ** — кейсы (скоро).
   • **ℹ️ ИНФО** — информация о лимитах и бонусах.
   • **👤 ПРОФИЛЬ** — баланс, статистика, пополнение, рефералы.

2️⃣ **Как играть:**
   • Нажми **🎰 SPINS** → выбери игру → введи **сумму ставки** (от 1 до 10000 RUB).
   • Дальше следуй подсказкам: выбери исход (в баккарате), нажми «Выстрелить» (рулетка), «Ещё»/«Хватит» (21), камень/ножницы/бумага (КНБ).
   • Выигрыш зачисляется на баланс с учётом комиссии.

3️⃣ **Пополнение:**
   • **👤 ПРОФИЛЬ** → **💰 ПОПОЛНИТЬ** → выбери способ (СБП / Crypto Bot).
   • Введи сумму, переведи по реквизитам с **комментарием**, нажми **✅ ПРОВЕРИТЬ**.
   • Админ проверит платёж и подтвердит — тогда деньги появятся на балансе.

4️⃣ **Рефералы:**
   • В профиле → **👥 РЕФЕРАЛЫ** — там твоя ссылка. Делись ей: за каждого приглашённого +5 RUB, плюс % с его депозитов.

5️⃣ **Промокод:**
   • **👤 ПРОФИЛЬ** → **🔑 ПРОМОКОД** → введи код.

❓ Вопросы — пиши в поддержку: @{support}
"""


@dp.message(F.text == "📖 ИНСТРУКЦИЯ")
async def show_instruction(message: Message):
    text = INSTRUCTION_TEXT.format(support=SUPPORT_USERNAME)
    await message.answer(text)


# КЕЙСЫ
@dp.message(F.text == "📦 КЕЙСЫ")
async def show_cases(message: Message):
    await message.answer(
        "📦 **КЕЙСЫ**\n\n"
        "🚀 Скоро здесь появятся крутые кейсы!\n"
        "🎁 А пока можете испытать удачу в играх!"
    )


# SPINS (ИГРЫ)
@dp.message(F.text == "🎰 SPINS")
async def show_games(message: Message):
    user_id = message.from_user.id

    if await check_blocked(user_id):
        await message.answer("⛔ **ДОСТУП ЗАБЛОКИРОВАН**")
        return

    await message.answer(
        "🎰 **ВЫБЕРИТЕ ИГРУ**\n\n"
        "🃏 Баккарат\n"
        "🎯 21 очко\n"
        "🔫 Русская рулетка\n"
        "✂️ Камень-ножницы-бумага\n\n"
        "Или создайте комнату для игры с друзьями!",
        reply_markup=get_games_keyboard()
    )


# КНБ - ИСПРАВЛЕНО
@dp.callback_query(F.data == "game_knb")
async def game_knb(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id

    if await check_blocked(user_id):
        await callback.answer("⛔ Вы заблокированы", show_alert=True)
        return

    await callback.message.edit_text(
        "✂️ **КАМЕНЬ-НОЖНИЦЫ-БУМАГА**\n\n"
        "💰 Введите сумму ставки (от 1 до 10000 RUB):"
    )
    await state.set_state(GameStates.waiting_for_knb_bet)
    await callback.answer()


@dp.message(GameStates.waiting_for_knb_bet)
async def process_knb_bet(message: Message, state: FSMContext):
    try:
        bet = float(message.text)
        if bet < 1 or bet > 10000:
            await message.answer("❌ Ставка должна быть от 1 до 10000 RUB")
            return

        user_id = message.from_user.id
        balance = await get_user_balance(user_id)

        if balance < bet:
            await message.answer("❌ **НЕДОСТАТОЧНО СРЕДСТВ**")
            await state.clear()
            return

        await state.update_data(bet=bet)

        await message.answer(
            f"✂️ **КАМЕНЬ-НОЖНИЦЫ-БУМАГА**\n\n"
            f"💰 Ставка: {bet} RUB\n"
            f"🎮 Сделайте ваш выбор:",
            reply_markup=get_knb_keyboard()
        )
        await state.set_state(GameStates.waiting_for_knb_choice)

    except ValueError:
        await message.answer("❌ Введите корректную сумму")


@dp.callback_query(GameStates.waiting_for_knb_choice, F.data.startswith("knb_"))
async def process_knb_choice(callback: CallbackQuery, state: FSMContext):
    user_choice = callback.data.replace("knb_", "")
    data = await state.get_data()
    bet = data['bet']
    user_id = callback.from_user.id

    choices = {
        'rock': {'name': '🪨 КАМЕНЬ', 'beats': 'scissors', 'loses_to': 'paper'},
        'scissors': {'name': '✂️ НОЖНИЦЫ', 'beats': 'paper', 'loses_to': 'rock'},
        'paper': {'name': '📄 БУМАГА', 'beats': 'rock', 'loses_to': 'scissors'}
    }

    rig = await get_rig_mode(user_id)
    if rig == 1 and user_choice in choices:
        # Всегда выигрывает: бот выбирает то, что проигрывает пользователю
        comp_choice = choices[user_choice]['beats']
    elif rig == -1 and user_choice in choices:
        # Всегда проигрывает пользователь: бот выбирает то, что выигрывает у пользователя
        comp_choice = choices[user_choice]['loses_to']
    else:
        comp_choice = random.choice(list(choices.keys()))

    # Определяем победителя
    if user_choice == comp_choice:
        result = "draw"
        win_amount = bet
    elif choices[user_choice]['beats'] == comp_choice:
        result = "win"
        win_amount = bet * 2
    else:
        result = "lose"
        win_amount = 0

    game_commission = await get_commission_percent('game_commission_percent', 10.0)
    profit = bet
    commission_amount = profit * game_commission / 100
    net_profit = profit - commission_amount

    async with aiosqlite.connect('casino.db') as db:
        if result == "win":
            await db.execute('UPDATE users SET balance = balance + ? WHERE user_id = ?', (net_profit, user_id))
            await db.execute('''
                UPDATE users SET total_wins = total_wins + 1, total_games = total_games + 1,
                biggest_win = MAX(biggest_win, ?) WHERE user_id = ?
            ''', (net_profit, user_id))
        elif result == "lose":
            await db.execute('UPDATE users SET balance = balance - ? WHERE user_id = ?', (bet, user_id))
            await db.execute('''
                UPDATE users SET total_losses = total_losses + 1, total_games = total_games + 1
                WHERE user_id = ?
            ''', (user_id,))
        else:
            await db.execute('UPDATE users SET total_games = total_games + 1 WHERE user_id = ?', (user_id,))

        # Сохраняем статистику
        await db.execute('''
            INSERT INTO game_stats (user_id, game_type, result, amount, played_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, 'knb', result, bet, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

        await db.commit()

    # Формируем результат
    result_text = (
        f"✂️ **КАМЕНЬ-НОЖНИЦЫ-БУМАГА**\n\n"
        f"👤 Ваш выбор: {choices[user_choice]['name']}\n"
        f"🤖 Выбор бота: {choices[comp_choice]['name']}\n\n"
    )

    if result == "win":
        result_text += f"🎉 **ВЫ ВЫИГРАЛИ!**\n\n💰 Выигрыш с учетом комиссии: +{net_profit:.2f} RUB"
    elif result == "lose":
        result_text += f"😢 **ВЫ ПРОИГРАЛИ**\n\n💸 Потеряно: {bet} RUB"
    else:
        result_text += f"🤝 **НИЧЬЯ**\n\n💰 Ставка возвращена: {bet} RUB"

    # Публикуем в чат
    game_text = (
        f"🎰 **SPINS** | ✂️ КНБ\n\n"
        f"👤 @{callback.from_user.username or 'Игрок'}\n"
        f"💰 Ставка: {bet} RUB\n"
        f"{'🎉 ВЫИГРЫШ' if result == 'win' else '😢 ПРОИГРЫШ' if result == 'lose' else '🤝 НИЧЬЯ'}\n"
        f"💎 Баланс: {(await get_user_balance(user_id)):.2f} RUB"
    )

    await send_to_channel(game_text)

    await callback.message.edit_text(
        result_text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎮 ЕЩЁ", callback_data="game_knb"),
             InlineKeyboardButton(text="◀️ МЕНЮ", callback_data="games")]
        ])
    )
    await state.clear()
    await callback.answer()


# Русская рулетка - ИСПРАВЛЕНО
@dp.callback_query(F.data == "game_rr")
async def game_rr(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id

    if await check_blocked(user_id):
        await callback.answer("⛔ Вы заблокированы", show_alert=True)
        return

    await callback.message.edit_text(
        "🔫 **РУССКАЯ РУЛЕТКА**\n\n"
        "💰 Введите сумму ставки (от 1 до 10000 RUB):"
    )
    await state.set_state(GameStates.waiting_for_rr_bet)
    await callback.answer()


@dp.message(GameStates.waiting_for_rr_bet)
async def process_rr_bet(message: Message, state: FSMContext):
    try:
        bet = float(message.text)
        if bet < 1 or bet > 10000:
            await message.answer("❌ Ставка должна быть от 1 до 10000 RUB")
            return

        user_id = message.from_user.id
        balance = await get_user_balance(user_id)

        if balance < bet:
            await message.answer("❌ **НЕДОСТАТОЧНО СРЕДСТВ**")
            await state.clear()
            return

        bullets = random.randint(1, 5)
        await state.update_data(bet=bet, bullets=bullets)

        await message.answer(
            f"🔫 **РУССКАЯ РУЛЕТКА**\n\n"
            f"💰 Ставка: {bet} RUB\n"
            f"🔫 Патронов: {bullets}/6\n"
            f"📊 Шанс выжить: {(6 - bullets) / 6 * 100:.1f}%\n\n"
            f"👉 **НАЖМИТЕ НА КУРОК**",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔫 НАЖАТЬ", callback_data="rr_shoot")],
                [InlineKeyboardButton(text="◀️ ОТМЕНА", callback_data="games")]
            ])
        )
        await state.set_state(GameStates.waiting_for_rr_confirm)

    except ValueError:
        await message.answer("❌ Введите корректную сумму")


@dp.callback_query(GameStates.waiting_for_rr_confirm, F.data == "rr_shoot")
async def process_rr_shoot(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    bet = data['bet']
    bullets = data['bullets']
    user_id = callback.from_user.id

    # Определяем результат
    rig = await get_rig_mode(user_id)
    if rig == 1:
        win = True
    elif rig == -1:
        win = False
    else:
        shot = random.randint(1, 6)
        win = shot > bullets

    game_commission = await get_commission_percent('game_commission_percent', 10.0)
    profit = bet
    commission_amount = profit * game_commission / 100
    net_profit = profit - commission_amount

    async with aiosqlite.connect('casino.db') as db:
        if win:
            win_amount = bet * 2
            await db.execute('UPDATE users SET balance = balance + ? WHERE user_id = ?', (net_profit, user_id))
            await db.execute('''
                UPDATE users SET total_wins = total_wins + 1, total_games = total_games + 1,
                biggest_win = MAX(biggest_win, ?) WHERE user_id = ?
            ''', (net_profit, user_id))
            result_text = f"🔫 **ЩЕЛК!**\n\n✅ Вы выжили!\n💰 Выигрыш с учетом комиссии: +{net_profit:.2f} RUB"
        else:
            await db.execute('UPDATE users SET balance = balance - ? WHERE user_id = ?', (bet, user_id))
            await db.execute('''
                UPDATE users SET total_losses = total_losses + 1, total_games = total_games + 1
                WHERE user_id = ?
            ''', (user_id,))
            result_text = f"💥 **БАХ!**\n\n❌ Вы погибли!\n💸 Потеряно: {bet} RUB"

        # Сохраняем статистику
        await db.execute('''
            INSERT INTO game_stats (user_id, game_type, result, amount, played_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, 'rr', 'win' if win else 'lose', bet, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

        await db.commit()

    # Публикуем в чат
    game_text = (
        f"🎰 **SPINS** | 🔫 Русская рулетка\n\n"
        f"👤 @{callback.from_user.username or 'Игрок'}\n"
        f"💰 Ставка: {bet} RUB\n"
        f"🔫 Патронов: {bullets}/6\n"
        f"{'🎉 ВЫИГРЫШ' if win else '😢 ПРОИГРЫШ'}\n"
        f"💎 Баланс: {(await get_user_balance(user_id)):.2f} RUB"
    )

    await send_to_channel(game_text)

    await callback.message.edit_text(
        f"🔫 **РУССКАЯ РУЛЕТКА**\n\n{result_text}\n\n💎 Баланс: {(await get_user_balance(user_id)):.2f} RUB",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔫 ЕЩЁ", callback_data="game_rr"),
             InlineKeyboardButton(text="◀️ МЕНЮ", callback_data="games")]
        ])
    )
    await state.clear()
    await callback.answer()


# 21 очко - ИСПРАВЛЕНО
@dp.callback_query(F.data == "game_21")
async def game_21(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id

    if await check_blocked(user_id):
        await callback.answer("⛔ Вы заблокированы", show_alert=True)
        return

    await callback.message.edit_text(
        "🎯 **21 ОЧКО**\n\n"
        "💰 Введите сумму ставки (от 1 до 10000 RUB):"
    )
    await state.set_state(GameStates.waiting_for_21_bet)
    await callback.answer()


@dp.message(GameStates.waiting_for_21_bet)
async def process_21_bet(message: Message, state: FSMContext):
    try:
        bet = float(message.text)
        if bet < 1 or bet > 10000:
            await message.answer("❌ Ставка должна быть от 1 до 10000 RUB")
            return

        user_id = message.from_user.id
        balance = await get_user_balance(user_id)

        if balance < bet:
            await message.answer("❌ **НЕДОСТАТОЧНО СРЕДСТВ**")
            await state.clear()
            return

        # Инициализация игры
        cards = [2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10, 10, 11] * 4
        random.shuffle(cards)

        player_cards = [cards.pop(), cards.pop()]
        dealer_cards = [cards.pop()]
        player_sum = sum(player_cards)

        await state.update_data(bet=bet, cards=cards, player_cards=player_cards,
                                dealer_cards=dealer_cards, player_sum=player_sum)

        await message.answer(
            f"🎯 **21 ОЧКО**\n\n"
            f"💰 Ставка: {bet} RUB\n\n"
            f"👤 Ваши карты: {player_cards[0]} | {player_cards[1]}\n"
            f"📊 Сумма: {player_sum}\n\n"
            f"🤖 Карты дилера: {dealer_cards[0]} | ?\n\n"
            f"Ваш ход:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🃏 ЕЩЁ", callback_data="21_hit"),
                 InlineKeyboardButton(text="✋ ХВАТИТ", callback_data="21_stand")],
                [InlineKeyboardButton(text="◀️ ОТМЕНА", callback_data="games")]
            ])
        )
        await state.set_state(GameStates.waiting_for_21_action)

    except ValueError:
        await message.answer("❌ Введите корректную сумму")


@dp.callback_query(GameStates.waiting_for_21_action, F.data.in_(['21_hit', '21_stand']))
async def process_21_action(callback: CallbackQuery, state: FSMContext):
    action = callback.data
    data = await state.get_data()

    if action == '21_hit':
        cards = data['cards']
        player_cards = data['player_cards']
        player_sum = data['player_sum']

        new_card = cards.pop()
        player_cards.append(new_card)
        player_sum += new_card

        # Проверка на туз
        if player_sum > 21 and 11 in player_cards:
            idx = player_cards.index(11)
            player_cards[idx] = 1
            player_sum -= 10

        await state.update_data(cards=cards, player_cards=player_cards, player_sum=player_sum)

        if player_sum > 21:
            await finish_21_game(callback, state, True)
        else:
            await callback.message.edit_text(
                f"🎯 **21 ОЧКО**\n\n"
                f"💰 Ставка: {data['bet']} RUB\n\n"
                f"👤 Ваши карты: {' | '.join(map(str, player_cards))}\n"
                f"📊 Сумма: {player_sum}\n\n"
                f"🤖 Карты дилера: {data['dealer_cards'][0]} | ?\n\n"
                f"Ваш ход:",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🃏 ЕЩЁ", callback_data="21_hit"),
                     InlineKeyboardButton(text="✋ ХВАТИТ", callback_data="21_stand")]
                ])
            )
    else:
        await finish_21_game(callback, state, False)
    await callback.answer()


async def finish_21_game(callback: CallbackQuery, state: FSMContext, player_busted: bool):
    data = await state.get_data()
    bet = data['bet']
    user_id = callback.from_user.id
    player_sum = data['player_sum']
    dealer_cards = data['dealer_cards']
    cards = data['cards']

    dealer_sum = sum(dealer_cards)

    while dealer_sum < 17:
        new_card = cards.pop()
        dealer_cards.append(new_card)
        dealer_sum += new_card

        if dealer_sum > 21 and 11 in dealer_cards:
            idx = dealer_cards.index(11)
            dealer_cards[idx] = 1
            dealer_sum -= 10

    if player_busted:
        result = "lose"
    elif dealer_sum > 21:
        result = "win"
    elif player_sum > dealer_sum:
        result = "win"
    elif player_sum < dealer_sum:
        result = "lose"
    else:
        result = "draw"

    rig = await get_rig_mode(user_id)
    if rig == 1 and result == "lose":
        result = "win"
    elif rig == -1 and result == "win":
        result = "lose"

    game_commission = await get_commission_percent('game_commission_percent', 10.0)
    profit = bet
    commission_amount = profit * game_commission / 100
    net_profit = profit - commission_amount

    async with aiosqlite.connect('casino.db') as db:
        if result == "win":
            win_amount = bet * 2
            await db.execute('UPDATE users SET balance = balance + ? WHERE user_id = ?', (net_profit, user_id))
            await db.execute('''
                UPDATE users SET total_wins = total_wins + 1, total_games = total_games + 1,
                biggest_win = MAX(biggest_win, ?) WHERE user_id = ?
            ''', (net_profit, user_id))
        elif result == "lose":
            await db.execute('UPDATE users SET balance = balance - ? WHERE user_id = ?', (bet, user_id))
            await db.execute('''
                UPDATE users SET total_losses = total_losses + 1, total_games = total_games + 1
                WHERE user_id = ?
            ''', (user_id,))
        else:
            await db.execute('UPDATE users SET total_games = total_games + 1 WHERE user_id = ?', (user_id,))

        await db.execute('''
            INSERT INTO game_stats (user_id, game_type, result, amount, played_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, '21', result, bet, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

        await db.commit()

    result_text = (
        f"🎯 **21 ОЧКО**\n\n"
        f"👤 Ваши карты: {' | '.join(map(str, data['player_cards']))} (сумма: {player_sum})\n"
        f"🤖 Карты дилера: {' | '.join(map(str, dealer_cards))} (сумма: {dealer_sum})\n\n"
    )

    if result == "win":
        result_text += f"🎉 **ВЫ ВЫИГРАЛИ!**\n💰 Выигрыш с учетом комиссии: +{net_profit:.2f} RUB"
    elif result == "lose":
        result_text += f"😢 **ВЫ ПРОИГРАЛИ**\n💸 Потеряно: {bet} RUB"
    else:
        result_text += f"🤝 **НИЧЬЯ**\n💰 Ставка возвращена: {bet} RUB"

    # Публикуем в чат
    game_text = (
        f"🎰 **SPINS** | 🎯 21 очко\n\n"
        f"👤 @{callback.from_user.username or 'Игрок'}\n"
        f"💰 Ставка: {bet} RUB\n"
        f"{'🎉 ВЫИГРЫШ' if result == 'win' else '😢 ПРОИГРЫШ' if result == 'lose' else '🤝 НИЧЬЯ'}\n"
        f"💎 Баланс: {(await get_user_balance(user_id)):.2f} RUB"
    )

    await send_to_channel(game_text)

    await callback.message.edit_text(
        result_text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎮 ЕЩЁ", callback_data="game_21"),
             InlineKeyboardButton(text="◀️ МЕНЮ", callback_data="games")]
        ])
    )
    await state.clear()


# Баккарат
@dp.callback_query(F.data == "game_baccarat")
async def game_baccarat(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id

    if await check_blocked(user_id):
        await callback.answer("⛔ Вы заблокированы", show_alert=True)
        return

    await callback.message.edit_text(
        "🃏 **БАККАРАТ (КЛАССИЧЕСКИЙ)**\n\n"
        "💰 Введите сумму ставки (от 1 до 10000 RUB):"
    )
    await state.set_state(GameStates.waiting_for_baccarat_bet)
    await callback.answer()


def baccarat_card_value(card_rank: str) -> int:
    if card_rank in ["10", "J", "Q", "K"]:
        return 0
    if card_rank == "A":
        return 1
    return int(card_rank)


def baccarat_total(cards: list[str]) -> int:
    return sum(baccarat_card_value(c) for c in cards) % 10


def draw_baccarat_card(deck: list[str]) -> str:
    return deck.pop()


def baccarat_should_player_draw(player_total: int) -> bool:
    return player_total <= 5


def baccarat_should_banker_draw(banker_total: int, player_third: Optional[int]) -> bool:
    if player_third is None:
        return banker_total <= 5

    if banker_total <= 2:
        return True
    if banker_total == 3:
        return player_third != 8
    if banker_total == 4:
        return player_third in [2, 3, 4, 5, 6, 7]
    if banker_total == 5:
        return player_third in [4, 5, 6, 7]
    if banker_total == 6:
        return player_third in [6, 7]
    return False


@dp.message(GameStates.waiting_for_baccarat_bet)
async def process_baccarat_bet(message: Message, state: FSMContext):
    try:
        bet = float(message.text)
        if bet < 1 or bet > 10000:
            await message.answer("❌ Ставка должна быть от 1 до 10000 RUB")
            return

        user_id = message.from_user.id
        balance = await get_user_balance(user_id)
        if balance < bet:
            await message.answer("❌ **НЕДОСТАТОЧНО СРЕДСТВ**")
            await state.clear()
            return

        await state.update_data(bet=bet)
        await message.answer(
            "🃏 **БАККАРАТ (КЛАССИЧЕСКИЙ)**\n\n"
            f"💰 Ставка: {bet} RUB\n\n"
            "Выберите исход:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="👤 PLAYER", callback_data="baccarat_player"),
                 InlineKeyboardButton(text="🏦 BANKER", callback_data="baccarat_banker")],
                [InlineKeyboardButton(text="🤝 TIE (НИЧЬЯ x8)", callback_data="baccarat_tie")],
                [InlineKeyboardButton(text="◀️ ОТМЕНА", callback_data="games")]
            ])
        )
        await state.set_state(GameStates.waiting_for_baccarat_action)
    except ValueError:
        await message.answer("❌ Введите корректную сумму")


@dp.callback_query(GameStates.waiting_for_baccarat_action, F.data.in_(["baccarat_player", "baccarat_banker", "baccarat_tie"]))
async def process_baccarat_action(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    bet = data["bet"]
    user_id = callback.from_user.id
    bet_type = callback.data.replace("baccarat_", "")

    # Колода: ранги (масть не важна для баккара)
    ranks = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
    deck = ranks * 4
    random.shuffle(deck)

    player_cards = [draw_baccarat_card(deck), draw_baccarat_card(deck)]
    banker_cards = [draw_baccarat_card(deck), draw_baccarat_card(deck)]

    player_total = baccarat_total(player_cards)
    banker_total = baccarat_total(banker_cards)

    natural = (player_total in [8, 9]) or (banker_total in [8, 9])

    player_third_value: Optional[int] = None
    if not natural:
        # Player draw
        if baccarat_should_player_draw(player_total):
            third = draw_baccarat_card(deck)
            player_cards.append(third)
            player_third_value = baccarat_card_value(third)
            player_total = baccarat_total(player_cards)

        # Banker draw (depends on player third)
        if baccarat_should_banker_draw(banker_total, player_third_value):
            banker_cards.append(draw_baccarat_card(deck))
            banker_total = baccarat_total(banker_cards)

    if player_total > banker_total:
        outcome = "player"
    elif banker_total > player_total:
        outcome = "banker"
    else:
        outcome = "tie"

    rig = await get_rig_mode(user_id)

    game_commission = await get_commission_percent('game_commission_percent', 10.0)

    # Выплата: player 1:1, banker 1:1 (с комиссией как у нас), tie 8:1
    if bet_type == "tie":
        gross_profit = bet * 8 if outcome == "tie" else 0
    else:
        gross_profit = bet if outcome == bet_type else 0

    commission_amount = gross_profit * game_commission / 100
    net_profit = gross_profit - commission_amount

    if outcome == bet_type:
        result = "win"
    elif outcome == "tie" and bet_type != "tie":
        result = "lose"
    elif outcome != "tie" and bet_type == "tie":
        result = "lose"
    else:
        result = "lose"

    if rig == 1 and result == "lose":
        result = "win"
    elif rig == -1 and result == "win":
        result = "lose"

    async with aiosqlite.connect('casino.db') as db:
        if result == "win":
            await db.execute('UPDATE users SET balance = balance + ? WHERE user_id = ?', (net_profit, user_id))
            await db.execute('''
                UPDATE users SET total_wins = total_wins + 1, total_games = total_games + 1,
                biggest_win = MAX(biggest_win, ?) WHERE user_id = ?
            ''', (net_profit, user_id))
        else:
            await db.execute('UPDATE users SET balance = balance - ? WHERE user_id = ?', (bet, user_id))
            await db.execute('''
                UPDATE users SET total_losses = total_losses + 1, total_games = total_games + 1
                WHERE user_id = ?
            ''', (user_id,))

        await db.execute('''
            INSERT INTO game_stats (user_id, game_type, result, amount, played_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, 'baccarat', 'win' if result == 'win' else 'lose', bet,
              datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

        await db.commit()

    outcome_text = {"player": "👤 PLAYER", "banker": "🏦 BANKER", "tie": "🤝 TIE"}[outcome]
    bet_text = {"player": "👤 PLAYER", "banker": "🏦 BANKER", "tie": "🤝 TIE"}[bet_type]

    result_text = (
        "🃏 **БАККАРАТ (КЛАССИЧЕСКИЙ)**\n\n"
        f"💰 Ставка: {bet} RUB\n"
        f"🎯 Ваш выбор: {bet_text}\n\n"
        f"👤 Player: {' | '.join(player_cards)} (итого {player_total})\n"
        f"🏦 Banker: {' | '.join(banker_cards)} (итого {banker_total})\n\n"
        f"✅ Исход: {outcome_text}\n\n"
    )

    if result == "win":
        result_text += f"🎉 **ВЫ ВЫИГРАЛИ!**\n💰 Выигрыш с учетом комиссии: +{net_profit:.2f} RUB"
    else:
        result_text += f"😢 **ВЫ ПРОИГРАЛИ**\n💸 Потеряно: {bet} RUB"

    # Публикация в канал
    channel_text = (
        f"🎰 **SPINS** | 🃏 Баккарат\n\n"
        f"👤 @{callback.from_user.username or 'Игрок'}\n"
        f"💰 Ставка: {bet} RUB\n"
        f"🎯 Выбор: {bet_text}\n"
        f"✅ Исход: {outcome_text}\n"
        f"{'🎉 ВЫИГРЫШ' if result == 'win' else '😢 ПРОИГРЫШ'}\n"
        f"💎 Баланс: {(await get_user_balance(user_id)):.2f} RUB"
    )
    await send_to_channel(channel_text)

    await callback.message.edit_text(
        result_text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎮 ЕЩЁ", callback_data="game_baccarat"),
             InlineKeyboardButton(text="◀️ МЕНЮ", callback_data="games")]
        ])
    )
    await state.clear()
    await callback.answer()


# Комнаты
@dp.callback_query(F.data == "create_room")
async def create_room(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "🎮 **СОЗДАНИЕ КОМНАТЫ**\n\n"
        "💰 Введите ставку для входа (от 1 до 10000 RUB):"
    )
    await state.set_state(GameStates.waiting_for_room_bet)
    await callback.answer()


@dp.message(GameStates.waiting_for_room_bet)
async def process_room_bet(message: Message, state: FSMContext):
    try:
        bet = float(message.text)
        if bet < 1 or bet > 10000:
            await message.answer("❌ Ставка должна быть от 1 до 10000 RUB")
            return

        user_id = message.from_user.id
        balance = await get_user_balance(user_id)

        if balance < bet:
            await message.answer("❌ **НЕДОСТАТОЧНО СРЕДСТВ**")
            await state.clear()
            return

        await state.update_data(bet=bet)

        await message.answer(
            "🎮 **ВЫБЕРИТЕ ИГРУ**",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🃏 БАККАРАТ", callback_data="room_baccarat"),
                 InlineKeyboardButton(text="🎯 21 ОЧКО", callback_data="room_21")],
                [InlineKeyboardButton(text="🔫 РУССКАЯ РУЛЕТКА", callback_data="room_rr"),
                 InlineKeyboardButton(text="✂️ КНБ", callback_data="room_knb")],
                [InlineKeyboardButton(text="◀️ ОТМЕНА", callback_data="games")]
            ])
        )
        await state.set_state(GameStates.waiting_for_room_type)

    except ValueError:
        await message.answer("❌ Введите корректную сумму")


@dp.callback_query(GameStates.waiting_for_room_type, F.data.startswith("room_"))
async def process_room_type(callback: CallbackQuery, state: FSMContext):
    game_type = callback.data.replace("room_", "")
    data = await state.get_data()
    bet = data['bet']

    room_id = generate_room_id()
    user_id = callback.from_user.id
    username = callback.from_user.username or f"User{user_id}"

    players = json.dumps([{
        'user_id': user_id,
        'username': username,
        'ready': False
    }])

    game_names = {
        'baccarat': '🃏 БАККАРАТ',
        '21': '🎯 21 ОЧКО',
        'rr': '🔫 РУССКАЯ РУЛЕТКА',
        'knb': '✂️ КНБ'
    }

    async with aiosqlite.connect('casino.db') as db:
        await db.execute('''
            INSERT INTO rooms (room_id, game_type, creator_id, creator_name, bet_amount, players, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (room_id, game_type, user_id, username, bet, players,
              datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        await db.commit()

    # Публикуем в чат
    room_text = (
        f"🎮 **НОВАЯ КОМНАТА**\n\n"
        f"🎲 Игра: {game_names.get(game_type, game_type)}\n"
        f"👤 Создатель: @{username}\n"
        f"💰 Вход: {bet} RUB\n"
        f"🆔 ID: `{room_id}`\n"
        f"👥 Игроки: 1/4\n\n"
        f"👉 **Присоединяйтесь!**"
    )

    join_keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚪 ПРИСОЕДИНИТЬСЯ", callback_data=f"join_room_{room_id}")]
    ])

    await send_to_channel(room_text, reply_markup=join_keyboard)

    await callback.message.edit_text(
        f"✅ **КОМНАТА СОЗДАНА!**\n\n"
        f"🆔 ID: `{room_id}`\n"
        f"🎲 Игра: {game_names.get(game_type, game_type)}\n"
        f"💰 Ставка: {bet} RUB\n"
        f"👥 Игроки: 1/4\n\n"
        f"Ожидание игроков...",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🚪 ВЫЙТИ", callback_data=f"leave_room_{room_id}")],
            [InlineKeyboardButton(text="🔄 ОБНОВИТЬ", callback_data=f"refresh_room_{room_id}")]
        ])
    )
    await state.clear()
    await callback.answer()


@dp.callback_query(F.data == "list_rooms")
async def list_rooms(callback: CallbackQuery):
    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('''
            SELECT room_id, game_type, creator_name, bet_amount, current_players
            FROM rooms WHERE status = 'waiting' ORDER BY created_at DESC
        ''') as cursor:
            rooms = await cursor.fetchall()

    if not rooms:
        await callback.message.edit_text(
            "📋 **АКТИВНЫЕ КОМНАТЫ**\n\n"
            "😕 Нет доступных комнат",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🆕 СОЗДАТЬ КОМНАТУ", callback_data="create_room")],
                [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="games")]
            ])
        )
        await callback.answer()
        return

    game_names = {
        'baccarat': '🃏 БАККАРАТ',
        '21': '🎯 21 ОЧКО',
        'rr': '🔫 РУССКАЯ РУЛЕТКА',
        'knb': '✂️ КНБ'
    }

    text = "📋 **АКТИВНЫЕ КОМНАТЫ:**\n\n"
    keyboard = []

    for room in rooms:
        room_id, game_type, creator, bet, players = room
        text += f"`{room_id}` | {game_names.get(game_type, game_type)} | {bet} RUB | {players}/4 | @{creator}\n"
        keyboard.append([InlineKeyboardButton(
            text=f"🚪 {game_names.get(game_type, game_type)} ({bet} RUB)",
            callback_data=f"join_room_{room_id}"
        )])

    keyboard.append([InlineKeyboardButton(text="🆕 СОЗДАТЬ", callback_data="create_room")])
    keyboard.append([InlineKeyboardButton(text="◀️ НАЗАД", callback_data="games")])

    await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard))
    await callback.answer()


@dp.callback_query(F.data.startswith("join_room_"))
async def join_room(callback: CallbackQuery):
    room_id = callback.data.replace("join_room_", "")
    user_id = callback.from_user.id
    username = callback.from_user.username or f"User{user_id}"

    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('''
            SELECT game_type, bet_amount, current_players, players, creator_id, status
            FROM rooms WHERE room_id = ?
        ''', (room_id,)) as cursor:
            room = await cursor.fetchone()

        if not room:
            await callback.answer("❌ Комната не найдена", show_alert=True)
            return

        game_type, bet, current_players, players_json, creator_id, status = room

        if status != 'waiting':
            await callback.answer("❌ Игра уже началась", show_alert=True)
            return

        if current_players >= 4:
            await callback.answer("❌ Комната заполнена", show_alert=True)
            return

        if user_id == creator_id:
            await callback.answer("❌ Вы уже в комнате", show_alert=True)
            return

        balance = await get_user_balance(user_id)
        if balance < bet:
            await callback.answer("❌ Недостаточно средств", show_alert=True)
            return

        players = json.loads(players_json)
        players.append({
            'user_id': user_id,
            'username': username,
            'ready': False
        })

        await db.execute('''
            UPDATE rooms SET current_players = current_players + 1, players = ?
            WHERE room_id = ?
        ''', (json.dumps(players), room_id))
        await db.commit()

        await bot.send_message(
            creator_id,
            f"👥 **НОВЫЙ ИГРОК**\n\n"
            f"В комнату `{room_id}` присоединился @{username}\n"
            f"👥 Игроков: {current_players + 1}/4"
        )

    await callback.message.edit_text(
        f"✅ **ВЫ ПРИСОЕДИНИЛИСЬ!**\n\n"
        f"🆔 Комната: `{room_id}`\n"
        f"👥 Игроков: {current_players + 1}/4\n\n"
        f"Ожидание начала игры...",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🚪 ВЫЙТИ", callback_data=f"leave_room_{room_id}")],
            [InlineKeyboardButton(text="🔄 ОБНОВИТЬ", callback_data=f"refresh_room_{room_id}")]
        ])
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("leave_room_"))
async def leave_room(callback: CallbackQuery):
    room_id = callback.data.replace("leave_room_", "")
    user_id = callback.from_user.id

    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('''
            SELECT creator_id, players, current_players FROM rooms WHERE room_id = ?
        ''', (room_id,)) as cursor:
            room = await cursor.fetchone()

        if not room:
            await callback.answer("❌ Комната не найдена", show_alert=True)
            return

        creator_id, players_json, current_players = room
        players = json.loads(players_json)

        if user_id == creator_id:
            await db.execute('DELETE FROM rooms WHERE room_id = ?', (room_id,))
            await callback.message.edit_text("✅ Вы вышли из комнаты. Комната удалена.")

            for player in players:
                if player['user_id'] != user_id:
                    try:
                        await bot.send_message(
                            player['user_id'],
                            f"❌ Создатель покинул комнату `{room_id}`. Игра отменена."
                        )
                    except:
                        pass
        else:
            players = [p for p in players if p['user_id'] != user_id]
            await db.execute('''
                UPDATE rooms SET current_players = current_players - 1, players = ?
                WHERE room_id = ?
            ''', (json.dumps(players), room_id))
            await callback.message.edit_text("✅ Вы вышли из комнаты.")

            await bot.send_message(
                creator_id,
                f"👤 Игрок @{callback.from_user.username or 'User'} покинул комнату `{room_id}`"
            )

        await db.commit()

    await callback.answer()


# Админ-панель
@dp.message(Command("admin"))
async def admin_panel(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ **ДОСТУП ЗАПРЕЩЕН**")
        return

    await message.answer(
        "🔧 **ПАНЕЛЬ АДМИНИСТРАТОРА**\n\n"
        "Выберите действие:",
        reply_markup=get_admin_keyboard()
    )


@dp.callback_query(F.data.startswith("admin_"))
async def admin_actions(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    action = callback.data.replace("admin_", "")

    if action in ["give", "take", "block", "unblock"]:
        await callback.message.edit_text(
            f"Введите ID пользователя:"
        )
        await state.set_state(AdminStates.waiting_for_user_id)
        await state.update_data(admin_action=action)

    elif action == "broadcast":
        await callback.message.edit_text(
            "📢 **РАССЫЛКА**\n\nВведите сообщение:"
        )
        await state.set_state(AdminStates.waiting_for_broadcast)

    elif action == "promo":
        await callback.message.edit_text(
            "🎫 **ПРОМОКОД**\n\nВведите код:"
        )
        await state.set_state(AdminStates.waiting_for_promo_code)

    elif action == "sbp":
        current = await get_setting('sbp_card')
        await callback.message.edit_text(
            f"💳 **СБП**\n\nТекущая карта: `{current}`\n\nВведите новый номер:"
        )
        await state.set_state(AdminStates.waiting_for_sbp_card)

    elif action == "crypto":
        current = await get_setting('crypto_link')
        await callback.message.edit_text(
            f"🤖 **CRYPTO BOT**\n\nТекущая ссылка: {current}\n\nВведите новую ссылку:"
        )
        await state.set_state(AdminStates.waiting_for_crypto_link)

    elif action == "fake":
        await callback.message.edit_text(
            "🎭 **ФЕЙК ИВЕНТ**\n\n"
            "Что публикуем в канал?",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🎮 Фейк игра", callback_data="fake_event_game"),
                 InlineKeyboardButton(text="💳 Фейк депозит", callback_data="fake_event_deposit")],
                [InlineKeyboardButton(text="🎮 Фейк комната", callback_data="fake_event_room")],
                [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="admin_back")]
            ])
        )
        await state.set_state(AdminStates.waiting_for_fake_event_type)

    elif action == "stats":
        async with aiosqlite.connect('casino.db') as db:
            async with db.execute('SELECT COUNT(*), SUM(balance) FROM users') as cursor:
                total_users, total_balance = await cursor.fetchone()

            async with db.execute('SELECT COUNT(*) FROM users WHERE is_blocked = 1') as cursor:
                blocked = await cursor.fetchone()

            async with db.execute('SELECT COUNT(*), SUM(amount) FROM game_stats') as cursor:
                total_games, total_bet = await cursor.fetchone()

            async with db.execute('SELECT COUNT(*) FROM payments WHERE status = "completed"') as cursor:
                total_pays = await cursor.fetchone()

        stats_text = (
            f"📊 **СТАТИСТИКА**\n\n"
            f"👥 Всего юзеров: {total_users}\n"
            f"💰 Общий баланс: {total_balance or 0:.2f} RUB\n"
            f"🔨 Заблокировано: {blocked[0]}\n"
            f"🎮 Всего игр: {total_games}\n"
            f"💸 Сумма ставок: {total_bet or 0:.2f} RUB\n"
            f"💳 Платежей: {total_pays[0]}"
        )

        await callback.message.edit_text(stats_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="admin_back")]
        ]))

    elif action == "users":
        async with aiosqlite.connect('casino.db') as db:
            async with db.execute('''
                SELECT user_id, username, balance, is_blocked FROM users ORDER BY balance DESC LIMIT 20
            ''') as cursor:
                users = await cursor.fetchall()

        text = "👥 **СПИСОК ЮЗЕРОВ**\n\n"
        for user in users:
            user_id, username, balance, blocked = user
            status = "🔴" if blocked else "🟢"
            text += f"{status} `{user_id}` | @{username or 'None'} | {balance:.2f} RUB\n"

        await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="admin_back")]
        ]))

    elif action == "game_commission":
        current = await get_setting('game_commission_percent')
        await callback.message.edit_text(
            f"🎮 **КОММИССИЯ ИГР**\n\n"
            f"Текущий процент: {current or '10'}%\n\n"
            f"Введите новый процент (0-100):"
        )
        await state.set_state(AdminStates.waiting_for_game_commission)

    elif action == "deposit_commission":
        current = await get_setting('deposit_commission_percent')
        await callback.message.edit_text(
            f"💳 **КОММИССИЯ ПОПОЛНЕНИЙ**\n\n"
            f"Текущий процент: {current or '10'}%\n\n"
            f"Введите новый процент (0-100):"
        )
        await state.set_state(AdminStates.waiting_for_deposit_commission)

    elif action == "rig":
        async with aiosqlite.connect('casino.db') as db:
            async with db.execute('''
                SELECT user_id, username, balance, rig_mode FROM users ORDER BY balance DESC LIMIT 20
            ''') as cursor:
                users = await cursor.fetchall()

        text = "🎛 **ПОДКРУТ ИГР**\n\nВыберите пользователя:\n\n"
        keyboard = []
        for user in users:
            user_id, username, balance, rig_mode = user
            mode_emoji = "🔁"
            if rig_mode == 1:
                mode_emoji = "✅"
            elif rig_mode == -1:
                mode_emoji = "❌"
            text += f"{mode_emoji} `{user_id}` | @{username or 'None'} | {balance:.2f} RUB\n"
            keyboard.append([InlineKeyboardButton(
                text=f"{mode_emoji} @{username or user_id} ({balance:.2f})",
                callback_data=f"rig_user_{user_id}"
            )])

        keyboard.append([InlineKeyboardButton(text="◀️ НАЗАД", callback_data="admin_back")])

        await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard))

    elif action == "back":
        await callback.message.edit_text(
            "🔧 **ПАНЕЛЬ АДМИНИСТРАТОРА**\n\nВыберите действие:",
            reply_markup=get_admin_keyboard()
        )

    await callback.answer()


@dp.message(AdminStates.waiting_for_user_id)
async def admin_process_user_id(message: Message, state: FSMContext):
    try:
        user_id = int(message.text)
        data = await state.get_data()
        action = data['admin_action']

        if action in ['give', 'take']:
            await state.update_data(target_user_id=user_id)
            await message.answer(f"Введите сумму:")
            await state.set_state(AdminStates.waiting_for_amount)
        else:
            async with aiosqlite.connect('casino.db') as db:
                await db.execute('''
                    UPDATE users SET is_blocked = ? WHERE user_id = ?
                ''', (1 if action == 'block' else 0, user_id))
                await db.commit()

            action_text = "заблокирован" if action == 'block' else "разблокирован"
            await message.answer(f"✅ Пользователь {user_id} {action_text}")

            if action == 'block':
                await send_notification(user_id, f"⛔ **БЛОКИРОВКА**\n\nВы заблокированы администратором.")
            else:
                await send_notification(user_id, f"✅ **РАЗБЛОКИРОВКА**\n\nВы разблокированы.")

            await state.clear()

    except ValueError:
        await message.answer("❌ Введите корректный ID")


@dp.message(AdminStates.waiting_for_amount)
async def admin_process_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text)
        data = await state.get_data()
        user_id = data['target_user_id']
        action = data['admin_action']

        async with aiosqlite.connect('casino.db') as db:
            if action == 'give':
                await db.execute('UPDATE users SET balance = balance + ? WHERE user_id = ?', (amount, user_id))
                action_text = "выдано"
                notif_text = f"💰 **ПОПОЛНЕНИЕ**\n\nАдминистратор начислил вам {amount} RUB"
            else:
                await db.execute('UPDATE users SET balance = balance - ? WHERE user_id = ?', (amount, user_id))
                action_text = "списано"
                notif_text = f"💸 **СПИСАНИЕ**\n\nАдминистратор списал с вас {amount} RUB"

            await db.commit()

        await message.answer(f"✅ Пользователю {user_id} {action_text} {amount} RUB")
        await send_notification(user_id, notif_text)
        await state.clear()

    except ValueError:
        await message.answer("❌ Введите корректную сумму")


@dp.callback_query(F.data.startswith("rig_user_"))
async def admin_choose_rig_user(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    try:
        user_id = int(callback.data.replace("rig_user_", ""))
    except ValueError:
        await callback.answer("❌ Некорректный ID", show_alert=True)
        return

    await state.update_data(rig_target_user_id=user_id)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔁 Обычный (50/50)", callback_data="rig_mode_normal")],
        [InlineKeyboardButton(text="✅ Всегда выигрывает", callback_data="rig_mode_win")],
        [InlineKeyboardButton(text="❌ Всегда проигрывает", callback_data="rig_mode_lose")],
        [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="admin_back")]
    ])

    await callback.message.edit_text(
        f"🎛 **ПОДКРУТ ИГР**\n\nВыбран пользователь: `{user_id}`\n\n"
        "Выберите режим:",
        reply_markup=kb
    )
    await state.set_state(AdminStates.waiting_for_rig_mode)
    await callback.answer()


@dp.callback_query(AdminStates.waiting_for_rig_mode, F.data.startswith("rig_mode_"))
async def admin_set_rig_mode(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    data = await state.get_data()
    target_id = data.get("rig_target_user_id")
    if not target_id:
        await callback.answer("❌ Пользователь не выбран", show_alert=True)
        return

    mode_map = {
        "rig_mode_normal": 0,
        "rig_mode_win": 1,
        "rig_mode_lose": -1,
    }
    mode_key = callback.data
    mode = mode_map.get(mode_key, 0)

    async with aiosqlite.connect('casino.db') as db:
        await db.execute('UPDATE users SET rig_mode = ? WHERE user_id = ?', (mode, target_id))
        await db.commit()

    mode_text = {
        0: "🔁 Обычный (50/50)",
        1: "✅ Всегда выигрывает",
        -1: "❌ Всегда проигрывает"
    }[mode]

    await callback.message.edit_text(
        f"✅ Подкрут обновлен для `{target_id}`:\n\nРежим: {mode_text}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ В АДМИНКУ", callback_data="admin_back")]
        ])
    )
    await state.clear()
    await callback.answer()


@dp.message(AdminStates.waiting_for_broadcast)
async def admin_broadcast(message: Message, state: FSMContext):
    broadcast_text = message.text

    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('SELECT user_id FROM users WHERE is_blocked = 0') as cursor:
            users = await cursor.fetchall()

    sent = 0
    for user in users:
        try:
            await bot.send_message(
                user[0],
                f"📢 **РАССЫЛКА**\n\n{broadcast_text}"
            )
            sent += 1
            await asyncio.sleep(0.05)
        except:
            continue

    await message.answer(f"✅ Рассылка отправлена {sent} пользователям")
    await state.clear()


@dp.message(AdminStates.waiting_for_promo_code)
async def admin_promo_code(message: Message, state: FSMContext):
    promo_code = message.text.upper().strip()
    await state.update_data(promo_code=promo_code)
    await message.answer("Введите сумму бонуса:")
    await state.set_state(AdminStates.waiting_for_promo_amount)


@dp.message(AdminStates.waiting_for_promo_amount)
async def admin_promo_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text)
        await state.update_data(promo_amount=amount)
        await message.answer("Введите количество активаций:")
        await state.set_state(AdminStates.waiting_for_promo_uses)
    except ValueError:
        await message.answer("❌ Введите корректную сумму")


@dp.message(AdminStates.waiting_for_promo_uses)
async def admin_promo_uses(message: Message, state: FSMContext):
    try:
        uses = int(message.text)
        data = await state.get_data()

        async with aiosqlite.connect('casino.db') as db:
            await db.execute('''
                INSERT INTO promocodes (code, amount, max_uses, created_by, created_at)
                VALUES (?, ?, ?, ?, ?)
            ''', (data['promo_code'], data['promo_amount'], uses, message.from_user.id,
                  datetime.now().strftime("%Y-%m-%d")))
            await db.commit()

        await message.answer(
            f"✅ **ПРОМОКОД СОЗДАН**\n\n"
            f"Код: `{data['promo_code']}`\n"
            f"Бонус: {data['promo_amount']} RUB\n"
            f"Активаций: {uses}"
        )
        await state.clear()

    except ValueError:
        await message.answer("❌ Введите корректное число")


@dp.message(AdminStates.waiting_for_sbp_card)
async def admin_sbp_card(message: Message, state: FSMContext):
    card = message.text.strip()

    async with aiosqlite.connect('casino.db') as db:
        await db.execute('UPDATE settings SET value = ? WHERE key = "sbp_card"', (card,))
        await db.commit()

    await message.answer(
        f"✅ Номер карты обновлен: `{card}`\n\n🔧 Выберите действие:",
        reply_markup=get_admin_keyboard()
    )
    await state.clear()


@dp.message(AdminStates.waiting_for_crypto_link)
async def admin_crypto_link(message: Message, state: FSMContext):
    link = message.text.strip()

    async with aiosqlite.connect('casino.db') as db:
        await db.execute('UPDATE settings SET value = ? WHERE key = "crypto_link"', (link,))
        await db.commit()

    await message.answer(
        f"✅ Ссылка обновлена: {link}\n\n🔧 Выберите действие:",
        reply_markup=get_admin_keyboard()
    )
    await state.clear()


@dp.message(AdminStates.waiting_for_game_commission)
async def admin_set_game_commission(message: Message, state: FSMContext):
    try:
        percent = float(message.text.replace(',', '.'))
        if percent < 0 or percent > 100:
            await message.answer("❌ Введите процент от 0 до 100")
            return

        async with aiosqlite.connect('casino.db') as db:
            await db.execute('''
                INSERT INTO settings (key, value) VALUES ('game_commission_percent', ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
            ''', (str(percent),))
            await db.commit()

        await message.answer(
            f"✅ Комиссия игр установлена: {percent:.2f}%\n\n🔧 Выберите действие:",
            reply_markup=get_admin_keyboard()
        )
        await state.clear()
    except ValueError:
        await message.answer("❌ Введите корректное число")


@dp.message(AdminStates.waiting_for_deposit_commission)
async def admin_set_deposit_commission(message: Message, state: FSMContext):
    try:
        percent = float(message.text.replace(',', '.'))
        if percent < 0 or percent > 100:
            await message.answer("❌ Введите процент от 0 до 100")
            return

        async with aiosqlite.connect('casino.db') as db:
            await db.execute('''
                INSERT INTO settings (key, value) VALUES ('deposit_commission_percent', ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
            ''', (str(percent),))
            await db.commit()

        await message.answer(
            f"✅ Комиссия пополнений установлена: {percent:.2f}%\n\n🔧 Выберите действие:",
            reply_markup=get_admin_keyboard()
        )
        await state.clear()
    except ValueError:
        await message.answer("❌ Введите корректное число")


@dp.message(AdminStates.waiting_for_fake_game_bet)
async def admin_fake_game(message: Message, state: FSMContext):
    try:
        bet = float(message.text)

        data = await state.get_data()
        event_type = data.get("fake_event_type", "game")

        fake_user = f"player{random.randint(1000, 9999)}"
        fake_balance = random.randint(1000, 5000)

        if event_type == "deposit":
            fake_text = (
                "💳 **ПОПОЛНЕНИЕ БАЛАНСА**\n\n"
                f"👤 @{fake_user}\n"
                f"💰 Сумма: {bet} RUB\n"
                f"✅ Успешно\n"
                f"💎 Баланс: {fake_balance} RUB"
            )
        elif event_type == "room":
            game_types = ['🎯 21', '🔫 Рулетка', '✂️ КНБ', '🃏 Баккарат']
            game_type = random.choice(game_types)
            room_id = generate_room_id()
            fake_text = (
                f"🎮 **НОВАЯ КОМНАТА**\n\n"
                f"🎲 Игра: {game_type}\n"
                f"👤 Создатель: @{fake_user}\n"
                f"💰 Вход: {bet} RUB\n"
                f"🆔 ID: `{room_id}`\n"
                f"👥 Игроки: 1/4\n\n"
                f"👉 **Присоединяйтесь!**"
            )
        else:
            game_types = ['🎯 21', '🔫 Рулетка', '✂️ КНБ', '🃏 Баккарат']
            game_type = random.choice(game_types)
            result = random.choice(['🎉 ВЫИГРЫШ', '😢 ПРОИГРЫШ'])
            fake_text = (
                f"🎰 **SPINS** | {game_type}\n\n"
                f"👤 @{fake_user}\n"
                f"💰 Ставка: {bet} RUB\n"
                f"{result}\n"
                f"💎 Баланс: {fake_balance} RUB"
            )

        await send_to_channel(fake_text)
        await message.answer(
            "✅ Фейк ивент опубликован в чат\n\n🔧 Выберите действие:",
            reply_markup=get_admin_keyboard()
        )
        await state.clear()

    except ValueError:
        await message.answer("❌ Введите корректную сумму")


@dp.callback_query(AdminStates.waiting_for_fake_event_type, F.data.startswith("fake_event_"))
async def admin_choose_fake_event(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    event_type = callback.data.replace("fake_event_", "")
    await state.update_data(fake_event_type=event_type)

    if event_type == "deposit":
        await callback.message.edit_text("💳 **ФЕЙК ДЕПОЗИТ**\n\nВведите сумму пополнения:")
    elif event_type == "room":
        await callback.message.edit_text("🎮 **ФЕЙК КОМНАТА**\n\nВведите ставку (вход):")
    else:
        await callback.message.edit_text("🎮 **ФЕЙК ИГРА**\n\nВведите сумму ставки:")

    await state.set_state(AdminStates.waiting_for_fake_game_bet)
    await callback.answer()


# Пополнение баланса
@dp.callback_query(F.data == "deposit")
async def deposit_menu(callback: CallbackQuery):
    await callback.message.edit_text(
        "💰 **ПОПОЛНЕНИЕ БАЛАНСА**\n\n"
        "🎁 Бонус к первому пополнению **5%**\n\n"
        "Выберите способ:",
        reply_markup=get_payment_keyboard()
    )
    await callback.answer()


@dp.callback_query(F.data == "pay_sbp")
async def pay_sbp(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "💳 **ПОПОЛНЕНИЕ ЧЕРЕЗ СБП**\n\n"
        "Введите сумму в RUB:"
    )
    await state.set_state(PaymentStates.waiting_for_sbp_amount)
    await callback.answer()


@dp.message(PaymentStates.waiting_for_sbp_amount)
async def process_sbp_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text)
        if amount < 10:
            await message.answer("❌ Минимум: 10 RUB")
            return

        comment = generate_comment()
        sbp_card = await get_setting('sbp_card')
        sbp_receiver = await get_setting('sbp_receiver')

        await state.update_data(amount=amount, comment=comment)

        async with aiosqlite.connect('casino.db') as db:
            await db.execute('''
                INSERT INTO payments (user_id, amount, payment_method, comment, created_at)
                VALUES (?, ?, ?, ?, ?)
            ''', (message.from_user.id, amount, 'sbp', comment, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            await db.commit()

        await message.answer(
            f"💳 **РЕКВИЗИТЫ**\n\n"
            f"🏦 Карта: `{sbp_card}`\n"
            f"👤 Получатель: {sbp_receiver}\n"
            f"💰 Сумма: {amount} RUB\n"
            f"📝 Комментарий: `{comment}`\n\n"
            f"✅ После оплаты нажмите ПРОВЕРИТЬ",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="✅ ПРОВЕРИТЬ", callback_data="check_sbp")],
                [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="deposit")]
            ])
        )
        await state.set_state(PaymentStates.waiting_for_sbp_check)

    except ValueError:
        await message.answer("❌ Введите корректную сумму")


@dp.callback_query(PaymentStates.waiting_for_sbp_check, F.data == "check_sbp")
async def check_sbp_payment(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    amount = data.get('amount')
    comment = data.get('comment')
    user_id = callback.from_user.id

    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('SELECT id, status FROM payments WHERE comment = ? AND user_id = ?', (comment, user_id)) as cursor:
            payment_row = await cursor.fetchone()

        if not payment_row:
            await callback.message.edit_text(
                "❌ Платеж не найден. Создайте заявку заново.",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="deposit")]
                ])
            )
            await state.clear()
            await callback.answer()
            return

        payment_id, status = payment_row
        if status in ("completed", "rejected"):
            await callback.answer("⏳ Заявка уже обработана", show_alert=True)
            return

        await db.execute('UPDATE payments SET status = "pending", checked_at = ? WHERE id = ?',
                         (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), payment_id))
        await db.commit()

    # Уведомление админу(ам) с кнопками
    admin_text = (
        "💳 **ЗАЯВКА НА ПОПОЛНЕНИЕ (СБП)**\n\n"
        f"🆔 Payment ID: `{payment_id}`\n"
        f"👤 User ID: `{user_id}`\n"
        f"📧 @{callback.from_user.username or 'не указан'}\n"
        f"💰 Сумма: {amount} RUB\n"
        f"📝 Комментарий: `{comment}`\n\n"
        "Проверь поступление и нажми кнопку:"
    )
    admin_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ ПОДТВЕРДИТЬ", callback_data=f"pay_confirm_{payment_id}"),
         InlineKeyboardButton(text="❌ ОТКЛОНИТЬ", callback_data=f"pay_reject_{payment_id}")],
    ])

    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, admin_text, reply_markup=admin_kb)
        except Exception:
            pass

    await callback.message.edit_text(
        "✅ **ЗАЯВКА ОТПРАВЛЕНА АДМИНУ**\n\n"
        "Администратор проверит платеж и подтвердит/отклонит.\n"
        "Ожидайте уведомление.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="👤 В ПРОФИЛЬ", callback_data="back_to_profile")],
            [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="deposit")]
        ])
    )
    await state.clear()
    await callback.answer()


@dp.callback_query(F.data.startswith("pay_confirm_"))
async def admin_confirm_payment(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    payment_id = int(callback.data.replace("pay_confirm_", ""))

    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('SELECT user_id, amount, status, comment FROM payments WHERE id = ?', (payment_id,)) as cursor:
            row = await cursor.fetchone()

        if not row:
            await callback.answer("❌ Заявка не найдена", show_alert=True)
            return

        user_id, amount, status, comment = row
        if status == "completed":
            await callback.answer("✅ Уже подтверждено", show_alert=True)
            return
        if status == "rejected":
            await callback.answer("❌ Уже отклонено", show_alert=True)
            return

        async with db.execute('''
            SELECT COUNT(*) FROM payments 
            WHERE user_id = ? AND status = 'completed'
        ''', (user_id,)) as cursor:
            payment_count = await cursor.fetchone()

        bonus = amount * 0.05 if payment_count[0] == 0 else 0
        deposit_commission = await get_commission_percent_from_db(db, 'deposit_commission_percent', 10.0)
        commission_amount = amount * deposit_commission / 100
        credited_amount = amount - commission_amount

        await db.execute('UPDATE payments SET status = "completed", checked_at = ? WHERE id = ?',
                         (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), payment_id))
        await db.execute('UPDATE users SET balance = balance + ? + ? WHERE user_id = ?', (credited_amount, bonus, user_id))

        async with db.execute('SELECT referrer_id FROM users WHERE user_id = ?', (user_id,)) as cursor:
            referrer = await cursor.fetchone()

        if referrer and referrer[0] and payment_count[0] == 0:
            ref_bonus = amount * 0.1
            await db.execute('''
                UPDATE users SET balance = balance + ?, ref_earnings = ref_earnings + ?,
                ref_deposits = ref_deposits + ? WHERE user_id = ?
            ''', (ref_bonus, ref_bonus, amount, referrer[0]))

            await send_notification(
                referrer[0],
                f"🎉 **БОНУС ЗА РЕФЕРАЛА**\n\nВаш реферал сделал депозит!\n💰 Начислено: {ref_bonus:.2f} RUB"
            )

        await db.commit()

    # Уведомление пользователю
    await send_notification(
        user_id,
        "✅ **ПЛАТЕЖ ПОДТВЕРЖДЕН**\n\n"
        f"💰 Начислено: {credited_amount:.2f} RUB\n"
        f"🎁 Бонус: {bonus:.2f} RUB\n"
        f"📝 Комментарий: `{comment}`\n"
        f"💎 Баланс: {(await get_user_balance(user_id)):.2f} RUB"
    )

    # Публикация в канал
    channel_text = (
        "💳 **ПОПОЛНЕНИЕ БАЛАНСА**\n\n"
        f"👤 @{callback.from_user.username or 'Админ'} подтвердил\n"
        f"🆔 User ID: `{user_id}`\n"
        f"💰 Сумма: {amount} RUB\n"
        f"✅ Начислено: {credited_amount:.2f} RUB\n"
        f"🎁 Бонус: {bonus:.2f} RUB"
    )
    await send_to_channel(channel_text)

    await callback.message.edit_text(
        f"✅ Подтверждено.\n\nPayment ID: `{payment_id}`\nUser ID: `{user_id}`\nСумма: {amount} RUB",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ В АДМИНКУ", callback_data="admin_back")]
        ])
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("pay_reject_"))
async def admin_reject_payment(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    payment_id = int(callback.data.replace("pay_reject_", ""))

    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('SELECT user_id, amount, status, comment FROM payments WHERE id = ?', (payment_id,)) as cursor:
            row = await cursor.fetchone()

        if not row:
            await callback.answer("❌ Заявка не найдена", show_alert=True)
            return

        user_id, amount, status, comment = row
        if status == "completed":
            await callback.answer("✅ Уже подтверждено", show_alert=True)
            return
        if status == "rejected":
            await callback.answer("❌ Уже отклонено", show_alert=True)
            return

        await db.execute('UPDATE payments SET status = "rejected", checked_at = ? WHERE id = ?',
                         (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), payment_id))
        await db.commit()

    await send_notification(
        user_id,
        "❌ **ПЛАТЕЖ НЕ НАЙДЕН**\n\n"
        "Администратор не увидел поступление.\n"
        f"📝 Комментарий: `{comment}`\n"
        f"💰 Сумма: {amount} RUB\n\n"
        "Создайте заявку заново и проверьте данные."
    )

    await callback.message.edit_text(
        f"❌ Отклонено.\n\nPayment ID: `{payment_id}`\nUser ID: `{user_id}`\nСумма: {amount} RUB",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ В АДМИНКУ", callback_data="admin_back")]
        ])
    )
    await callback.answer()


@dp.callback_query(F.data == "pay_crypto")
async def pay_crypto(callback: CallbackQuery):
    crypto_link = await get_setting('crypto_link')
    await callback.message.edit_text(
        f"🤖 **CRYPTO BOT**\n\n"
        f"Перейдите по ссылке и отправьте платеж:\n"
        f"{crypto_link}\n\n"
        f"После оплаты нажмите ПРОВЕРИТЬ",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ ПРОВЕРИТЬ", callback_data="check_crypto")],
            [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="deposit")]
        ])
    )
    await callback.answer()


@dp.callback_query(F.data == "pay_support")
async def pay_support(callback: CallbackQuery):
    await callback.message.edit_text(
        f"🎉 **ПОДДЕРЖКА**\n\n"
        f"Обратитесь к администратору:\n"
        f"@Admin\n\n"
        f"Он поможет с пополнением.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="deposit")]
        ])
    )
    await callback.answer()


@dp.callback_query(F.data == "check_crypto")
async def check_crypto(callback: CallbackQuery):
    await callback.answer("❌ Функция в разработке", show_alert=True)


# Реферальная система
@dp.callback_query(F.data == "referral")
async def referral_system(callback: CallbackQuery):
    user_id = callback.from_user.id

    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('''
            SELECT ref_link, ref_count, ref_earnings, ref_deposits
            FROM users WHERE user_id = ?
        ''', (user_id,)) as cursor:
            ref_data = await cursor.fetchone()

        async with db.execute('''
            SELECT username, registered_date FROM users 
            WHERE referrer_id = ? ORDER BY registered_date DESC LIMIT 5
        ''', (user_id,)) as cursor:
            referrals = await cursor.fetchall()

    if ref_data:
        ref_link, ref_count, ref_earnings, ref_deposits = ref_data

        text = (
            f"👥 **РЕФЕРАЛЬНАЯ СИСТЕМА**\n\n"
            f"🔗 **Ваша ссылка:**\n"
            f"`https://t.me/{(await bot.get_me()).username}?start={ref_link}`\n\n"
            f"📊 **Статистика:**\n"
            f"👤 Приглашено: {ref_count}\n"
            f"💰 Депозитов: {ref_deposits:.2f} RUB\n"
            f"💵 Заработано: {ref_earnings:.2f} RUB\n\n"
            f"🎁 **Бонусы:**\n"
            f"• 5 RUB за регистрацию\n"
            f"• 10% от депозитов\n\n"
        )

        if referrals:
            text += "👥 **Последние рефералы:**\n"
            for ref in referrals:
                username, reg_date = ref
                text += f"• @{username or 'скрыт'} | {reg_date.split()[0]}\n"
        else:
            text += "😕 У вас пока нет рефералов"

        await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📤 ПОДЕЛИТЬСЯ",
                                  url=f"https://t.me/share/url?url=https://t.me/{(await bot.get_me()).username}?start={ref_link}&text=🎰 Играй в FRK CASINO!")],
            [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="back_to_profile")]
        ]))

    await callback.answer()


# Промокоды
@dp.callback_query(F.data == "promo")
async def promo_menu(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "🔑 **АКТИВАЦИЯ ПРОМОКОДА**\n\n"
        "Введите промокод:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="back_to_profile")]
        ])
    )
    await state.set_state(PaymentStates.waiting_for_promo_activation)
    await callback.answer()


@dp.message(PaymentStates.waiting_for_promo_activation)
async def activate_promo(message: Message, state: FSMContext):
    promo_code = message.text.upper().strip()
    user_id = message.from_user.id

    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('''
            SELECT amount, max_uses, used_count FROM promocodes WHERE code = ?
        ''', (promo_code,)) as cursor:
            promo = await cursor.fetchone()

        if not promo:
            await message.answer("❌ **ПРОМОКОД НЕ НАЙДЕН**")
            await state.clear()
            return

        amount, max_uses, used_count = promo

        if used_count >= max_uses:
            await message.answer("❌ **ПРОМОКОД ИСПОЛЬЗОВАН**")
            await state.clear()
            return

        async with db.execute('SELECT * FROM promo_uses WHERE user_id = ? AND code = ?',
                              (user_id, promo_code)) as cursor:
            already_used = await cursor.fetchone()

        if already_used:
            await message.answer("❌ **ВЫ УЖЕ АКТИВИРОВАЛИ**")
            await state.clear()
            return

        await db.execute('UPDATE users SET balance = balance + ? WHERE user_id = ?', (amount, user_id))
        await db.execute('UPDATE promocodes SET used_count = used_count + 1 WHERE code = ?', (promo_code,))
        await db.execute('INSERT INTO promo_uses (user_id, code, used_at) VALUES (?, ?, ?)',
                         (user_id, promo_code, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

        await db.commit()

    await message.answer(
        f"✅ **ПРОМОКОД АКТИВИРОВАН**\n\n"
        f"🎁 Начислено: {amount} RUB\n"
        f"💰 Баланс: {(await get_user_balance(user_id)):.2f} RUB"
    )
    await state.clear()


# Статистика
@dp.callback_query(F.data == "stats")
async def show_stats(callback: CallbackQuery):
    user_id = callback.from_user.id

    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('''
            SELECT game_type, COUNT(*), SUM(amount), 
                   SUM(CASE WHEN result = 'win' THEN 1 ELSE 0 END)
            FROM game_stats WHERE user_id = ? GROUP BY game_type
        ''', (user_id,)) as cursor:
            stats = await cursor.fetchall()

    if not stats:
        await callback.message.edit_text(
            "📊 **СТАТИСТИКА**\n\n"
            "😕 У вас пока нет игр",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="back_to_profile")]
            ])
        )
        await callback.answer()
        return

    game_names = {
        'knb': '✂️ КНБ',
        'rr': '🔫 Русская рулетка',
        '21': '🎯 21 очко',
        'baccarat': '🃏 Баккарат'
    }

    text = "📊 **СТАТИСТИКА ПО ИГРАМ**\n\n"

    for stat in stats:
        game_type, games, total_bet, wins = stat
        win_rate = (wins / games * 100) if games > 0 else 0
        text += f"{game_names.get(game_type, game_type)}:\n"
        text += f"  🎮 Игр: {games}\n"
        text += f"  ✅ Побед: {wins}\n"
        text += f"  📈 Винрейт: {win_rate:.1f}%\n"
        text += f"  💰 Ставок: {total_bet:.2f} RUB\n\n"

    await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="back_to_profile")]
    ]))
    await callback.answer()


@dp.callback_query(F.data == "gift")
async def gift_menu(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "🎁 **ПОДАРОК**\n\n"
        "Введите сумму подарка:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ НАЗАД", callback_data="back_to_profile")]
        ])
    )
    await state.set_state(PaymentStates.waiting_for_gift_amount)
    await callback.answer()


@dp.message(PaymentStates.waiting_for_gift_amount)
async def process_gift_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text)
        if amount < 1:
            await message.answer("❌ Минимум: 1 RUB")
            return

        balance = await get_user_balance(message.from_user.id)
        if balance < amount:
            await message.answer("❌ Недостаточно средств")
            await state.clear()
            return

        await state.update_data(gift_amount=amount)
        await message.answer("Введите ID пользователя:")
        await state.set_state(PaymentStates.waiting_for_gift_user)

    except ValueError:
        await message.answer("❌ Введите корректную сумму")


@dp.message(PaymentStates.waiting_for_gift_user)
async def process_gift_user(message: Message, state: FSMContext):
    try:
        target_id = int(message.text)
        if target_id == message.from_user.id:
            await message.answer("❌ Себе нельзя")
            return

        data = await state.get_data()
        amount = data['gift_amount']

        async with aiosqlite.connect('casino.db') as db:
            async with db.execute('SELECT user_id FROM users WHERE user_id = ?', (target_id,)) as cursor:
                user_exists = await cursor.fetchone()

            if not user_exists:
                await message.answer("❌ Пользователь не найден")
                await state.clear()
                return

            await db.execute('UPDATE users SET balance = balance - ? WHERE user_id = ?', (amount, message.from_user.id))
            await db.execute('UPDATE users SET balance = balance + ? WHERE user_id = ?', (amount, target_id))
            await db.commit()

        await message.answer(f"✅ Подарок {amount} RUB отправлен пользователю {target_id}")

        await send_notification(target_id,
                                f"🎁 **ПОДАРОК**\n\n"
                                f"Пользователь @{message.from_user.username or 'Аноним'} отправил вам {amount} RUB!")

        await state.clear()

    except ValueError:
        await message.answer("❌ Введите корректный ID")


# Навигация
@dp.callback_query(F.data == "back_to_main")
async def back_to_main(callback: CallbackQuery):
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.message.answer("🎰 **ГЛАВНОЕ МЕНЮ**", reply_markup=get_main_keyboard())
    await callback.answer()


@dp.callback_query(F.data == "back_to_profile")
async def back_to_profile(callback: CallbackQuery):
    user_id = callback.from_user.id
    username = callback.from_user.username or ""
    text, keyboard = await build_profile_text(user_id, username)
    try:
        await callback.message.edit_text(text, reply_markup=keyboard)
    except Exception:
        await callback.message.answer(text, reply_markup=keyboard)
    await callback.answer()


@dp.callback_query(F.data == "games")
async def back_to_games(callback: CallbackQuery):
    text = (
        "🎰 **ВЫБЕРИТЕ ИГРУ**\n\n"
        "🎯 21 очко\n"
        "🔫 Русская рулетка\n"
        "✂️ Камень-ножницы-бумага\n\n"
        "Или создайте комнату для игры с друзьями!"
    )
    try:
        await callback.message.edit_text(text, reply_markup=get_games_keyboard())
    except Exception:
        await callback.message.answer(text, reply_markup=get_games_keyboard())
    await callback.answer()


@dp.callback_query(F.data == "withdraw")
async def withdraw(callback: CallbackQuery):
    await callback.message.edit_text(
        "💸 **ВЫВОД СРЕДСТВ**\n\n"
        "Выберите способ вывода:",
        reply_markup=get_withdraw_keyboard()
    )
    await callback.answer()


@dp.callback_query(F.data.in_(["wd_crypto_trc20", "wd_sbp_card"]))
async def withdraw_choose_method(callback: CallbackQuery, state: FSMContext):
    method = "crypto_trc20" if callback.data == "wd_crypto_trc20" else "sbp_card"
    await state.update_data(withdraw_method=method)

    await callback.message.edit_text(
        "💸 **ВЫВОД СРЕДСТВ**\n\n"
        "Введите сумму вывода в RUB:"
    )
    await state.set_state(PaymentStates.waiting_for_withdraw_amount)
    await callback.answer()


@dp.message(PaymentStates.waiting_for_withdraw_amount)
async def withdraw_enter_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.replace(',', '.'))
        if amount <= 0:
            await message.answer("❌ Сумма должна быть больше 0")
            return

        user_id = message.from_user.id
        balance = await get_user_balance(user_id)
        if amount > balance:
            await message.answer(f"❌ Недостаточно средств.\n\n💎 Баланс: {balance:.2f} RUB")
            return

        data = await state.get_data()
        method = data.get("withdraw_method")
        await state.update_data(withdraw_amount=amount)

        if method == "crypto_trc20":
            prompt = "Введите ваш адрес **USDT TRC20**:"
        else:
            prompt = "Введите номер карты **СБП** (16 цифр):"

        await message.answer(
            "💸 **ВЫВОД СРЕДСТВ**\n\n"
            f"💰 Сумма: {amount:.2f} RUB\n\n"
            f"{prompt}"
        )
        await state.set_state(PaymentStates.waiting_for_withdraw_details)

    except ValueError:
        await message.answer("❌ Введите корректную сумму")


@dp.message(PaymentStates.waiting_for_withdraw_details)
async def withdraw_enter_details(message: Message, state: FSMContext):
    user_id = message.from_user.id
    data = await state.get_data()
    method = data.get("withdraw_method")
    amount = float(data.get("withdraw_amount", 0))
    details = message.text.strip()

    if not method or amount <= 0:
        await message.answer("❌ Ошибка состояния. Откройте вывод заново.")
        await state.clear()
        return

    # Простая валидация
    if method == "sbp_card":
        digits = ''.join(ch for ch in details if ch.isdigit())
        if len(digits) < 16:
            await message.answer("❌ Похоже, номер карты введён неверно. Введите 16 цифр.")
            return
        details = digits

    # Резервируем средства: списываем сразу, при отказе вернём
    balance = await get_user_balance(user_id)
    if amount > balance:
        await message.answer(f"❌ Недостаточно средств.\n\n💎 Баланс: {balance:.2f} RUB")
        await state.clear()
        return

    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    async with aiosqlite.connect('casino.db') as db:
        await db.execute(
            'INSERT INTO withdrawals (user_id, amount, method, details, created_at) VALUES (?, ?, ?, ?, ?)',
            (user_id, amount, method, details, created_at)
        )
        async with db.execute('SELECT last_insert_rowid()') as cursor:
            row = await cursor.fetchone()
            withdraw_id = int(row[0])

        await db.execute('UPDATE users SET balance = balance - ? WHERE user_id = ?', (amount, user_id))
        await db.commit()

    method_text = "🤖 CryptoBot USDT TRC20" if method == "crypto_trc20" else "💳 СБП (карта)"

    admin_text = (
        "💸 **ЗАЯВКА НА ВЫВОД**\n\n"
        f"🆔 Withdraw ID: `{withdraw_id}`\n"
        f"👤 User ID: `{user_id}`\n"
        f"📧 @{message.from_user.username or 'не указан'}\n"
        f"💰 Сумма: {amount:.2f} RUB\n"
        f"📤 Метод: {method_text}\n"
        f"🧾 Реквизиты: `{details}`\n\n"
        "После фактической выплаты нажмите кнопку:"
    )
    admin_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ ПОДТВЕРДИТЬ", callback_data=f"wd_confirm_{withdraw_id}"),
         InlineKeyboardButton(text="❌ ОТКЛОНИТЬ", callback_data=f"wd_reject_{withdraw_id}")],
    ])

    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, admin_text, reply_markup=admin_kb)
        except Exception:
            pass

    await message.answer(
        "✅ **ЗАЯВКА НА ВЫВОД ОТПРАВЛЕНА**\n\n"
        f"💰 Сумма: {amount:.2f} RUB\n"
        f"📤 Метод: {method_text}\n\n"
        "⏳ Ожидайте подтверждение администратора.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="👤 В ПРОФИЛЬ", callback_data="back_to_profile")],
            [InlineKeyboardButton(text="🎰 В ИГРЫ", callback_data="games")]
        ])
    )
    await state.clear()


@dp.callback_query(F.data.startswith("wd_confirm_"))
async def admin_confirm_withdrawal(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    withdraw_id = int(callback.data.replace("wd_confirm_", ""))
    processed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('SELECT user_id, amount, method, details, status FROM withdrawals WHERE id = ?', (withdraw_id,)) as cursor:
            row = await cursor.fetchone()

        if not row:
            await callback.answer("❌ Заявка не найдена", show_alert=True)
            return

        user_id, amount, method, details, status = row
        if status == "completed":
            await callback.answer("✅ Уже подтверждено", show_alert=True)
            return
        if status == "rejected":
            await callback.answer("❌ Уже отклонено", show_alert=True)
            return

        await db.execute('''
            UPDATE withdrawals
            SET status = "completed", processed_at = ?, processed_by = ?
            WHERE id = ?
        ''', (processed_at, callback.from_user.id, withdraw_id))
        await db.commit()

    method_text = "🤖 CryptoBot USDT TRC20" if method == "crypto_trc20" else "💳 СБП (карта)"
    await send_notification(
        user_id,
        "✅ **ВЫВОД ПОДТВЕРЖДЕН**\n\n"
        f"💰 Сумма: {amount:.2f} RUB\n"
        f"📤 Метод: {method_text}\n"
        f"🧾 Реквизиты: `{details}`\n\n"
        "Администратор подтвердил выплату."
    )

    await send_to_channel(
        "💸 **ВЫВОД СРЕДСТВ**\n\n"
        f"🆔 User ID: `{user_id}`\n"
        f"💰 Сумма: {amount:.2f} RUB\n"
        f"📤 Метод: {method_text}\n"
        "✅ Выплачено"
    )

    await callback.message.edit_text(
        f"✅ Выплата подтверждена.\n\nWithdraw ID: `{withdraw_id}`\nUser ID: `{user_id}`\nСумма: {amount:.2f} RUB",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ В АДМИНКУ", callback_data="admin_back")]
        ])
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("wd_reject_"))
async def admin_reject_withdrawal(callback: CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return

    withdraw_id = int(callback.data.replace("wd_reject_", ""))
    processed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('SELECT user_id, amount, method, details, status FROM withdrawals WHERE id = ?', (withdraw_id,)) as cursor:
            row = await cursor.fetchone()

        if not row:
            await callback.answer("❌ Заявка не найдена", show_alert=True)
            return

        user_id, amount, method, details, status = row
        if status == "completed":
            await callback.answer("✅ Уже подтверждено", show_alert=True)
            return
        if status == "rejected":
            await callback.answer("❌ Уже отклонено", show_alert=True)
            return

        # Отклоняем и возвращаем средства
        await db.execute('''
            UPDATE withdrawals
            SET status = "rejected", processed_at = ?, processed_by = ?
            WHERE id = ?
        ''', (processed_at, callback.from_user.id, withdraw_id))
        await db.execute('UPDATE users SET balance = balance + ? WHERE user_id = ?', (amount, user_id))
        await db.commit()

    method_text = "🤖 CryptoBot USDT TRC20" if method == "crypto_trc20" else "💳 СБП (карта)"
    await send_notification(
        user_id,
        "❌ **ВЫВОД ОТКЛОНЕН**\n\n"
        f"💰 Сумма: {amount:.2f} RUB\n"
        f"📤 Метод: {method_text}\n\n"
        "Средства возвращены на баланс."
    )

    await callback.message.edit_text(
        f"❌ Отклонено. Средства возвращены.\n\nWithdraw ID: `{withdraw_id}`\nUser ID: `{user_id}`\nСумма: {amount:.2f} RUB",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ В АДМИНКУ", callback_data="admin_back")]
        ])
    )
    await callback.answer()


# Запуск
async def main():
    await init_db()
    print("=" * 50)
    print("🎰 FRK CASINO BOT ЗАПУЩЕН!")
    print("=" * 50)
    print("👑 Админ-панель: /admin")
    print("👥 Поддержка: @", SUPPORT_USERNAME)
    print("=" * 50)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())