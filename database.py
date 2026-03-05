import sqlite3
import json
from pathlib import Path
from typing import Optional, Dict, List
from dataclasses import dataclass

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "bot_database.db"


@dataclass
class User:
    user_id: int
    username: Optional[str] = None
    balance: float = 0.0
    total_deposited: float = 0.0
    win_rate_type: str = "normal"  # normal, always_win, always_lose
    is_admin: bool = False
    created_at: str = None
    updated_at: str = None


@dataclass
class Game:
    game_id: int
    user_id: int
    game_type: str
    bet_amount: float
    win: bool
    amount_won: float
    created_at: str = None


class Database:
    def __init__(self):
        self.db_path = DB_PATH
        self.init_db()

    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        """Инициализирует базу данных"""
        conn = self.get_connection()
        cursor = conn.cursor()

        # Таблица пользователей
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                balance REAL DEFAULT 0.0,
                total_deposited REAL DEFAULT 0.0,
                win_rate_type TEXT DEFAULT 'normal',
                is_admin BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Таблица игр
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS games (
                game_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                game_type TEXT NOT NULL,
                bet_amount REAL NOT NULL,
                win BOOLEAN NOT NULL,
                amount_won REAL NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (user_id)
            )
        """)

        # Таблица пополнений
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS deposits (
                deposit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                bonus_amount REAL DEFAULT 0.0,
                total_amount REAL NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (user_id)
            )
        """)

        conn.commit()
        conn.close()

    def get_or_create_user(self, user_id: int, username: Optional[str] = None) -> User:
        """Получает или создает пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()

        if row:
            user = User(
                user_id=row["user_id"],
                username=row["username"],
                balance=row["balance"],
                total_deposited=row["total_deposited"],
                win_rate_type=row["win_rate_type"],
                is_admin=bool(row["is_admin"]),
                created_at=row["created_at"],
                updated_at=row["updated_at"]
            )
            conn.close()
            return user
        else:
            cursor.execute("""
                INSERT INTO users (user_id, username, balance)
                VALUES (?, ?, ?)
            """, (user_id, username, 100.0))  # 100 рублей стартовый баланс
            conn.commit()
            conn.close()
            return self.get_or_create_user(user_id, username)

    def get_user(self, user_id: int) -> Optional[User]:
        """Получает пользователя по ID"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        conn.close()

        if row:
            return User(
                user_id=row["user_id"],
                username=row["username"],
                balance=row["balance"],
                total_deposited=row["total_deposited"],
                win_rate_type=row["win_rate_type"],
                is_admin=bool(row["is_admin"]),
                created_at=row["created_at"],
                updated_at=row["updated_at"]
            )
        return None

    def update_balance(self, user_id: int, amount: float):
        """Обновляет баланс пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE users 
            SET balance = balance + ?, updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
        """, (amount, user_id))

        conn.commit()
        conn.close()

    def set_balance(self, user_id: int, balance: float):
        """Устанавливает баланс пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE users 
            SET balance = ?, updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
        """, (balance, user_id))

        conn.commit()
        conn.close()

    def add_deposit(self, user_id: int, amount: float) -> float:
        """Добавляет депозит с бонусом (+50%)"""
        bonus = amount * 0.5  # 50% бонус
        total = amount + bonus

        conn = self.get_connection()
        cursor = conn.cursor()

        # Добавляем запись о депозите
        cursor.execute("""
            INSERT INTO deposits (user_id, amount, bonus_amount, total_amount)
            VALUES (?, ?, ?, ?)
        """, (user_id, amount, bonus, total))

        # Обновляем баланс и total_deposited
        cursor.execute("""
            UPDATE users 
            SET balance = balance + ?, 
                total_deposited = total_deposited + ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
        """, (total, amount, user_id))

        conn.commit()
        conn.close()

        return total

    def set_win_rate(self, user_id: int, win_rate_type: str):
        """Устанавливает тип победоносности для пользователя"""
        if win_rate_type not in ["normal", "always_win", "always_lose"]:
            raise ValueError("Invalid win_rate_type")

        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE users 
            SET win_rate_type = ?, updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
        """, (win_rate_type, user_id))

        conn.commit()
        conn.close()

    def get_win_rate(self, user_id: int) -> str:
        """Получает тип победоносности пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT win_rate_type FROM users WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        conn.close()

        return row["win_rate_type"] if row else "normal"

    def add_game(self, user_id: int, game_type: str, bet: float, win: bool, amount_won: float):
        """Добавляет запись об игре"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO games (user_id, game_type, bet_amount, win, amount_won)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, game_type, bet, win, amount_won))

        conn.commit()
        conn.close()

    def get_user_stats(self, user_id: int) -> Dict:
        """Получает статистику игр пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT 
                COUNT(*) as total_games,
                SUM(CASE WHEN win = 1 THEN 1 ELSE 0 END) as wins,
                SUM(CASE WHEN win = 0 THEN 1 ELSE 0 END) as losses,
                SUM(CASE WHEN win = 1 THEN amount_won ELSE -bet_amount END) as total_profit
            FROM games
            WHERE user_id = ?
        """, (user_id,))

        row = cursor.fetchone()
        conn.close()

        if not row or row["total_games"] == 0:
            return {
                "total_games": 0,
                "wins": 0,
                "losses": 0,
                "win_rate": 0,
                "total_profit": 0
            }

        win_rate = (row["wins"] / row["total_games"] * 100) if row["total_games"] > 0 else 0

        return {
            "total_games": row["total_games"],
            "wins": row["wins"],
            "losses": row["losses"],
            "win_rate": win_rate,
            "total_profit": row["total_profit"] or 0
        }

    def set_admin(self, user_id: int, is_admin: bool):
        """Устанавливает администратора"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE users 
            SET is_admin = ?, updated_at = CURRENT_TIMESTAMP
            WHERE user_id = ?
        """, (1 if is_admin else 0, user_id))

        conn.commit()
        conn.close()

    def get_all_users(self) -> List[User]:
        """Получает всех пользователей"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM users ORDER BY created_at DESC")
        rows = cursor.fetchall()
        conn.close()

        users = []
        for row in rows:
            users.append(User(
                user_id=row["user_id"],
                username=row["username"],
                balance=row["balance"],
                total_deposited=row["total_deposited"],
                win_rate_type=row["win_rate_type"],
                is_admin=bool(row["is_admin"]),
                created_at=row["created_at"],
                updated_at=row["updated_at"]
            ))
        return users

    def search_users(self, username: str) -> List[User]:
        """Ищет пользователей по имени"""
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE username LIKE ? ORDER BY username",
            (f"%{username}%",)
        )
        rows = cursor.fetchall()
        conn.close()

        users = []
        for row in rows:
            users.append(User(
                user_id=row["user_id"],
                username=row["username"],
                balance=row["balance"],
                total_deposited=row["total_deposited"],
                win_rate_type=row["win_rate_type"],
                is_admin=bool(row["is_admin"]),
                created_at=row["created_at"],
                updated_at=row["updated_at"]
            ))
        return users


# Глобальный экземпляр БД
db = Database()
