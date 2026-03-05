from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder
from app.database import db


def get_main_menu(user_id: int = None) -> ReplyKeyboardMarkup:
    """Главное меню"""
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="🎮 Играть"))
    builder.row(KeyboardButton(text="💰 Мой баланс"), KeyboardButton(text="📊 Статистика"))
    builder.row(KeyboardButton(text="💳 Пополнить"), KeyboardButton(text="⚙️ Настройки"))
    
    # Добавляем админ-кнопку если пользователь админ
    if user_id and db.get_user(user_id) and db.get_user(user_id).is_admin:
        builder.row(KeyboardButton(text="🔧 Админ Панель"))
    
    return builder.as_markup(resize_keyboard=True)


def get_games_menu() -> InlineKeyboardMarkup:
    """Меню выбора игр"""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🪙 Орел/Решка", callback_data="game:coin_flip"),
        InlineKeyboardButton(text="🎲 Кости", callback_data="game:dice")
    )
    builder.row(
        InlineKeyboardButton(text="🎡 Рулетка", callback_data="game:roulette"),
        InlineKeyboardButton(text="🎴 Карты", callback_data="game:cards")
    )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="back:main")
    )
    return builder.as_markup()


def get_bet_keyboard(game_type: str) -> InlineKeyboardMarkup:
    """Клавиатура выбора ставки"""
    builder = InlineKeyboardBuilder()
    bets = [10, 25, 50, 100, 250, 500]
    for bet in bets:
        builder.row(InlineKeyboardButton(text=f"{bet} 💰", callback_data=f"bet:{game_type}:{bet}"))
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="game:back"))
    return builder.as_markup()


def get_play_again_keyboard(game_type: str) -> InlineKeyboardMarkup:
    """Клавиатура "Играть еще"/"Вернуться в меню"""""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🔄 Еще раз!", callback_data=f"game:{game_type}"),
        InlineKeyboardButton(text="🏠 Меню", callback_data="back:main")
    )
    return builder.as_markup()


def get_deposit_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора суммы пополнения"""
    builder = InlineKeyboardBuilder()
    amounts = [50, 100, 250, 500, 1000]
    for amount in amounts:
        bonus = amount * 0.5
        builder.row(
            InlineKeyboardButton(
                text=f"{amount}₽ (+{bonus:.0f}₽ бонус)",
                callback_data=f"deposit:{amount}"
            )
        )
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="back:main"))
    return builder.as_markup()


def get_admin_keyboard() -> ReplyKeyboardMarkup:
    """Админ меню"""
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="👥 Управление юзерами"))
    builder.row(KeyboardButton(text="📊 Статистика сервера"))
    builder.row(KeyboardButton(text="🔧 Назначить админов"))
    builder.row(KeyboardButton(text="◀️ Назад в меню"))
    return builder.as_markup(resize_keyboard=True)


def get_user_management_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура управления пользователями"""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🔍 Найти пользователя", callback_data="admin:search_user")
    )
    builder.row(
        InlineKeyboardButton(text="📋 Список всех", callback_data="admin:list_users")
    )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="admin:back")
    )
    return builder.as_markup()


def get_win_rate_keyboard(user_id: int) -> InlineKeyboardMarkup:
    """Клавиатура выбора win_rate для пользователя"""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="⚖️ 50/50", callback_data=f"winrate:{user_id}:normal"),
        InlineKeyboardButton(text="✅ Всегда выигрыш", callback_data=f"winrate:{user_id}:always_win")
    )
    builder.row(
        InlineKeyboardButton(text="❌ Всегда проигрыш", callback_data=f"winrate:{user_id}:always_lose")
    )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="admin:back")
    )
    return builder.as_markup()


def format_balance(balance: float) -> str:
    """Форматирует баланс красиво"""
    return f"{balance:.2f}₽".replace(".00", "")


def get_welcome_text(username: str = None) -> str:
    """Красивый приветственный текст"""
    text = """
╔══════════════════════════════╗
║   🎰 КАЗИНО ВЫСОКОЙ СТАВКИ 🎰  ║
║                              ║
║  Добро пожаловать в казино!   ║
║  Выигрывай, играй, побеждай! ║
║                              ║
║  🎁 +50% к каждому пополнению ║
║  🎮 4 вида увлекательных игр  ║
║  💰 100₽ в подарок при входе  ║
║                              ║
╚══════════════════════════════╝
"""
    return text


def get_balance_text(balance: float, username: str = None) -> str:
    """Красивый текст баланса"""
    emoji = "💸" if balance < 50 else "💰" if balance < 500 else "🤑"
    return f"""
{emoji} <b>Твой баланс</b>
━━━━━━━━━━━━━━━━━━
<b>{format_balance(balance)}₽</b>

Готов к игре? Нажми "🎮 Играть"!
"""


def get_stats_text(stats: dict, balance: float) -> str:
    """Красивый текст статистики"""
    total_games = stats.get("total_games", 0)
    wins = stats.get("wins", 0)
    losses = stats.get("losses", 0)
    win_rate = stats.get("win_rate", 0)
    total_profit = stats.get("total_profit", 0)

    profit_emoji = "📈" if total_profit > 0 else "📉" if total_profit < 0 else "➡️"

    text = f"""
📊 <b>ТВО СТАТИСТИКА</b>
━━━━━━━━━━━━━━━━━━━━
🎮 Всего игр: <b>{total_games}</b>
✅ Побед: <b>{wins}</b>
❌ Поражений: <b>{losses}</b>
📈 Винрейт: <b>{win_rate:.1f}%</b>

{profit_emoji} Общий профит: <b>{format_balance(total_profit)}₽</b>
💰 Текущий баланс: <b>{format_balance(balance)}₽</b>
"""
    return text


def get_game_start_text(game_type: str) -> str:
    """Красивый текст начала игры"""
    games = {
        "coin_flip": {
            "name": "🪙 ОРЕЛ РЕШКА",
            "desc": "Выбери сторону - орел или решка!\nВыигрыш: x2 от ставки"
        },
        "dice": {
            "name": "🎲 КОСТИ",
            "desc": "Выпадет 4, 5 или 6 - ты выиграл!\nВыигрыш: x1.5 от ставки"
        },
        "roulette": {
            "name": "🎡 РУЛЕТКА",
            "desc": "Четное число - ты выиграл!\nВыигрыш: x2 от ставки"
        },
        "cards": {
            "name": "🎴 КАРТЫ",
            "desc": "Красная или черная карта?\nВыигрыш: x2 от ставки"
        }
    }

    game_info = games.get(game_type, games["coin_flip"])

    return f"""
{game_info['name']}
━━━━━━━━━━━━━━━━━━━━━━━━

{game_info['desc']}

⬇️ Выбери размер ставки:
"""


def get_win_text(game_type: str, amount_won: float, new_balance: float) -> str:
    """Красивый текст победы"""
    return f"""
╔════════════════════╗
║  🎉 ТЫ ВЫИГРАЛ! 🎉  ║
╚════════════════════╝

💰 Ты получил: <b>+{format_balance(amount_won)}₽</b>
💵 Новый баланс: <b>{format_balance(new_balance)}₽</b>

Удачи в следующей игре!
"""


def get_lose_text(bet_amount: float, new_balance: float) -> str:
    """Красивый текст проигрыша"""
    return f"""
╔════════════════════╗
║  😞 ТЫ ПРОИГРАЛ 😞  ║
╚════════════════════╝

💸 Ты потерял: <b>-{format_balance(bet_amount)}₽</b>
💵 Новый баланс: <b>{format_balance(new_balance)}₽</b>

Не сдавайся, попробуй еще!
"""


def get_deposit_success_text(amount: float, bonus: float) -> str:
    """Красивый текст успешного пополнения"""
    total = amount + bonus
    return f"""
╔════════════════════════════╗
║  ✅ ПОПОЛНЕНИЕ УСПЕШНО! ✅   ║
╚════════════════════════════╝

💳 Ты пополнил: <b>{format_balance(amount)}₽</b>
🎁 Бонус +50%: <b>+{format_balance(bonus)}₽</b>
━━━━━━━━━━━━━━━━━━━━━━━━━
💰 Всего на баланс: <b>{format_balance(total)}₽</b>

Спасибо за пополнение! Играй и выигрывай! 🎮
"""


def get_admin_user_text(user) -> str:
    """Текст пользователя для админа"""
    win_rate_emoji = {
        "normal": "⚖️",
        "always_win": "✅",
        "always_lose": "❌"
    }
    emoji = win_rate_emoji.get(user.win_rate_type, "⚖️")
    
    return f"""
👤 <b>{user.username or f'User {user.user_id}'}</b>
━━━━━━━━━━━━━━━━━━━
ID: <code>{user.user_id}</code>
💰 Баланс: {format_balance(user.balance)}₽
💳 Всего пополнено: {format_balance(user.total_deposited)}₽
{emoji} Режим: {user.win_rate_type}
"""
