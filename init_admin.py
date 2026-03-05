#!/usr/bin/env python3
"""
Скрипт для инициализации администратора в БД
Используй этот скрипт чтобы сделать себя администратором

Запуск: python init_admin.py YOUR_USER_ID
"""

import sys
from app.database import db

def main():
    if len(sys.argv) < 2:
        print("❌ Использование: python init_admin.py YOUR_USER_ID")
        print("\nПример: python init_admin.py 123456789")
        sys.exit(1)
    
    try:
        user_id = int(sys.argv[1])
    except ValueError:
        print("❌ USER_ID должен быть числом!")
        sys.exit(1)
    
    # Проверяем существует ли пользователь
    user = db.get_user(user_id)
    
    if not user:
        print(f"❌ Пользователь с ID {user_id} не найден.")
        print("Сначала напиши боту /start чтобы создать профиль")
        sys.exit(1)
    
    # Делаем администратором
    db.set_admin(user_id, True)
    
    print(f"""
✅ АДМИНИСТРАТОР НАЗНАЧЕН!
━━━━━━━━━━━━━━━━━━━━━━━
👤 Username: {user.username or 'не указан'}
🆔 ID: {user.user_id}
👑 Статус: АДМИНИСТРАТОР
    """)
    
    print("Теперь ты можешь использовать команду: 🔧 Админ Панель")


if __name__ == "__main__":
    main()
