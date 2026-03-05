#!/usr/bin/env python3
"""
Создание тестовых пользователей для casino.db
"""

import asyncio
import aiosqlite
from datetime import datetime

async def create_test_users():
    print("Создаю тестовых пользователей в casino.db...")

    users = [
        (123456789, "@testuser1", "Test User 1"),
        (987654321, "@testuser2", "Test User 2"),
        (555666777, "@testuser3", "Test User 3"),
        (111222333, "@testuser4", "Test User 4"),
        (444555666, "@testuser5", "Test User 5"),
    ]

    async with aiosqlite.connect('casino.db') as db:
        for user_id, username, first_name in users:
            # Проверяем, существует ли пользователь
            async with db.execute('SELECT user_id FROM users WHERE user_id = ?', (user_id,)) as cursor:
                exists = await cursor.fetchone()

            if not exists:
                registered_date = datetime.now().strftime("%d.%m.%Y %H:%M")
                ref_link = f"ref_{user_id}"

                await db.execute('''
                    INSERT INTO users (user_id, username, first_name, registered_date, ref_link, balance)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (user_id, username, first_name, registered_date, ref_link, 100.0))

                print(f"✅ Создан пользователь: {username} (ID: {user_id})")
            else:
                print(f"⚠️ Пользователь {username} уже существует")

        await db.commit()

    # Проверяем результат
    async with aiosqlite.connect('casino.db') as db:
        async with db.execute('SELECT COUNT(*) FROM users') as cursor:
            count = await cursor.fetchone()
            print(f"\nВсего пользователей в БД: {count[0]}")

        async with db.execute('SELECT user_id, username, balance, rig_mode FROM users LIMIT 10') as cursor:
            users = await cursor.fetchall()
            print("\nПользователи:")
            for user in users:
                user_id, username, balance, rig_mode = user
                mode_text = {0: "🔁", 1: "✅", -1: "❌"}.get(rig_mode, "🔁")
                print(f"  {mode_text} {username} (ID: {user_id}) - Баланс: {balance}₽")

if __name__ == "__main__":
    asyncio.run(create_test_users())