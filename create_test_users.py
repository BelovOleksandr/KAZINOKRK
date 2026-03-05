#!/usr/bin/env python3
"""
Создание тестовых пользователей для проверки админ-панели
"""

from app.database import db

def main():
    print("Создаю тестовых пользователей...")

    # Создаем несколько тестовых пользователей
    test_users = [
        (123456789, "@testuser1"),
        (987654321, "@testuser2"),
        (555666777, "@testuser3"),
    ]

    for user_id, username in test_users:
        user = db.get_or_create_user(user_id, username)
        print(f"Создан пользователь: {username} (ID: {user_id}) - Баланс: {user.balance}₽")

    # Проверяем общее количество
    all_users = db.get_all_users()
    print(f"\nВсего пользователей в БД: {len(all_users)}")

    for user in all_users:
        print(f"- {user.username or f'ID {user.user_id}'} - Баланс: {user.balance}₽ - Win rate: {user.win_rate_type}")

if __name__ == "__main__":
    main()