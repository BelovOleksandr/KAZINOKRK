#!/usr/bin/env python3
"""
Быстрый запуск казино бота
"""

import os
import sys

def main():
    print("🎰 КАЗИНО БОТ - ЗАПУСК")
    print("=" * 30)

    # Проверяем наличие файлов
    required_files = [
        "app/main.py",
        "app/database.py",
        "app/games.py",
        "app/keyboards.py",
        "app/states.py",
        "app/game_handlers.py",
        "app/admin_handlers.py"
    ]

    missing_files = []
    for file in required_files:
        if not os.path.exists(file):
            missing_files.append(file)

    if missing_files:
        print("❌ Отсутствуют файлы:")
        for file in missing_files:
            print(f"  - {file}")
        return

    print("✅ Все файлы найдены")

    # Проверяем .env файл
    if not os.path.exists(".env"):
        print("⚠️  Файл .env не найден")
        print("Создай .env файл с BOT_TOKEN=твой_токен")
        return

    print("✅ Конфигурация найдена")

    # Запускаем бота
    print("🚀 Запускаю бота...")
    print("Нажми Ctrl+C для остановки")
    print("-" * 30)

    # Импортируем и запускаем
    try:
        from app.main import main as bot_main
        import asyncio
        asyncio.run(bot_main())
    except KeyboardInterrupt:
        print("\n🛑 Бот остановлен")
    except Exception as e:
        print(f"❌ Ошибка запуска: {e}")

if __name__ == "__main__":
    main()