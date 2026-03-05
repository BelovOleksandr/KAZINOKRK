import random
import asyncio
from typing import Tuple
from app.database import db


class GameEngine:
    """Движок для игр с учетом win_rate пользователя"""

    @staticmethod
    def determine_win(user_id: int) -> bool:
        """Определяет выигрыш/проигрыш на основе win_rate_type пользователя"""
        win_rate_type = db.get_win_rate(user_id)

        if win_rate_type == "always_win":
            return True
        elif win_rate_type == "always_lose":
            return False
        else:  # normal
            # 50/50 шанс при обычном режиме
            return random.choice([True, False])

    @staticmethod
    async def play_coin_flip(user_id: int, bet_amount: float) -> Tuple[bool, float, str]:
        """
        Орел или решка
        Возвращает: (win, amount_won, message)
        """
        user = db.get_user(user_id)
        if not user or user.balance < bet_amount:
            return False, 0, "❌ Недостаточно средств!"

        # Определяем исход
        win = GameEngine.determine_win(user_id)

        # Обновляем баланс
        if win:
            amount_won = bet_amount * 2
            db.update_balance(user_id, amount_won)
            db.add_game(user_id, "coin_flip", bet_amount, True, amount_won)
            return True, amount_won, "🎉 Ты выиграл! Получил +💰"
        else:
            db.update_balance(user_id, -bet_amount)
            db.add_game(user_id, "coin_flip", bet_amount, False, 0)
            return False, 0, "😞 Ты проиграл! -💰"

    @staticmethod
    async def play_dice(user_id: int, bet_amount: float) -> Tuple[bool, float, str, int]:
        """
        Бросок костей (1-6)
        Выигрыш если >= 4
        Возвращает: (win, amount_won, message, dice_result)
        """
        user = db.get_user(user_id)
        if not user or user.balance < bet_amount:
            return False, 0, "❌ Недостаточно средств!", 0

        dice_roll = random.randint(1, 6)

        # Определяем исход на основе win_rate
        win = GameEngine.determine_win(user_id)

        # Но если win_rate = normal, то результат зависит от костей
        if db.get_win_rate(user_id) == "normal":
            win = dice_roll >= 4

        if win:
            amount_won = bet_amount * 1.5
            db.update_balance(user_id, amount_won)
            db.add_game(user_id, "dice", bet_amount, True, amount_won)
            return True, amount_won, f"🎲 Выпало {dice_roll}! Ты выиграл! +💰", dice_roll
        else:
            db.update_balance(user_id, -bet_amount)
            db.add_game(user_id, "dice", bet_amount, False, 0)
            return False, 0, f"🎲 Выпало {dice_roll}... Ты проиграл! -💰", dice_roll

    @staticmethod
    async def play_roulette(user_id: int, bet_amount: float) -> Tuple[bool, float, str, int]:
        """
        Рулетка (1-37)
        Выигрыш если четное число
        Возвращает: (win, amount_won, message, number)
        """
        user = db.get_user(user_id)
        if not user or user.balance < bet_amount:
            return False, 0, "❌ Недостаточно средств!", 0

        number = random.randint(1, 37)

        # Определяем исход на основе win_rate
        win = GameEngine.determine_win(user_id)

        # Но если win_rate = normal, то результат зависит от числа
        if db.get_win_rate(user_id) == "normal":
            win = number % 2 == 0

        if win:
            amount_won = bet_amount * 2
            db.update_balance(user_id, amount_won)
            db.add_game(user_id, "roulette", bet_amount, True, amount_won)
            return True, amount_won, f"🎡 Выпало {number}! Ты выиграл! +💰", number
        else:
            db.update_balance(user_id, -bet_amount)
            db.add_game(user_id, "roulette", bet_amount, False, 0)
            return False, 0, f"🎡 Выпало {number}... Ты проиграл! -💰", number

    @staticmethod
    async def play_cards(user_id: int, bet_amount: float) -> Tuple[bool, float, str, str]:
        """
        Карточная игра (красное/черное)
        Возвращает: (win, amount_won, message, color)
        """
        user = db.get_user(user_id)
        if not user or user.balance < bet_amount:
            return False, 0, "❌ Недостаточно средств!", ""

        colors = ["♥️ Красное", "♦️ Красное", "♣️ Черное", "♠️ Черное"]
        card_color = random.choice(colors)

        # Определяем исход на основе win_rate
        win = GameEngine.determine_win(user_id)

        if win:
            amount_won = bet_amount * 2
            db.update_balance(user_id, amount_won)
            db.add_game(user_id, "cards", bet_amount, True, amount_won)
            return True, amount_won, f"🎴 {card_color}! Ты выиграл! +💰", card_color
        else:
            db.update_balance(user_id, -bet_amount)
            db.add_game(user_id, "cards", bet_amount, False, 0)
            return False, 0, f"🎴 {card_color}... Ты проиграл! -💰", card_color
