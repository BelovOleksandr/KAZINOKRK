from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.states import AdminStates
from app.keyboards import (
    get_admin_keyboard, get_user_management_keyboard, get_win_rate_keyboard,
    get_admin_user_text, get_main_menu
)
from app.database import db

router = Router()

# ADMIN_IDS - список ID администраторов
ADMIN_IDS = []  # Можно добавить свой ID сюда или получать из БД


def is_admin(user_id: int) -> bool:
    """Проверяет, является ли пользователь админом"""
    user = db.get_user(user_id)
    return user and user.is_admin


# ==================== АДМИН МЕНЮ ====================

@router.message(F.text == "🔧 Админ Панель")
async def admin_menu(msg: Message):
    """Админ меню"""
    # Создаем пользователя если его нет
    user = db.get_or_create_user(msg.from_user.id, msg.from_user.username)
    
    if not is_admin(msg.from_user.id):
        await msg.answer("❌ У тебя нет доступа к админ-панели.")
        return
    
    admin_text = """
🔧 <b>АДМИН-ПАНЕЛЬ</b>
━━━━━━━━━━━━━━━━━━
Выбери, что хочешь сделать:
"""
    
    await msg.answer(admin_text, reply_markup=get_admin_keyboard())


# ==================== УПРАВЛЕНИЕ ПОЛЬЗОВАТЕЛЯМИ ====================

@router.message(F.text == "👥 Управление юзерами")
async def user_management(msg: Message):
    """Меню управления пользователями"""
    # Создаем пользователя если его нет
    user = db.get_or_create_user(msg.from_user.id, msg.from_user.username)
    
    if not is_admin(msg.from_user.id):
        await msg.answer("❌ У тебя нет доступа к админ-панели.")
        return
    
    await msg.answer(
        "👥 <b>УПРАВЛЕНИЕ ПОЛЬЗОВАТЕЛЯМИ</b>\n\nВыбери действие:",
        reply_markup=get_user_management_keyboard()
    )


@router.callback_query(F.data == "admin:search_user")
async def search_user_prompt(callback: CallbackQuery, state: FSMContext):
    """Запрашивает username для поиска"""
    # Создаем пользователя если его нет
    user = db.get_or_create_user(callback.from_user.id, callback.from_user.username)
    
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа", show_alert=True)
        return
    
    await state.set_state(AdminStates.searching_user)
    await callback.message.edit_text(
        "🔍 Введи username (или часть) пользователя для поиска:"
    )
    await callback.answer()


@router.message(AdminStates.searching_user)
async def search_user_result(msg: Message, state: FSMContext):
    """Показывает результаты поиска"""
    # Создаем пользователя если его нет
    user = db.get_or_create_user(msg.from_user.id, msg.from_user.username)
    
    if not is_admin(msg.from_user.id):
        await msg.answer("❌ Нет доступа")
        return
    
    search_query = msg.text.strip()
    users = db.search_users(search_query)
    
    if not users:
        await msg.answer(
            f"❌ Пользователей с именем '{search_query}' не найдено.",
            reply_markup=get_user_management_keyboard()
        )
        await state.clear()
        return
    
    # Показываем первых 10 результатов
    users_list = users[:10]
    
    response = f"🔍 Найдено <b>{len(users)}</b> пользователей:\n\n"
    
    for user in users_list:
        response += get_admin_user_text(user) + "\n"
    
    # Создаем кнопки для выбора пользователя
    builder = InlineKeyboardBuilder()
    
    for user in users_list:
        username = user.username or f"ID {user.user_id}"
        builder.row(
            InlineKeyboardButton(
                text=f"👤 {username} ({user.user_id})",
                callback_data=f"admin:select_user:{user.user_id}"
            )
        )
    
    builder.row(
        InlineKeyboardButton(text="🔍 Новый поиск", callback_data="admin:search_user"),
        InlineKeyboardButton(text="◀️ Назад", callback_data="admin:back")
    )
    
    await msg.answer(response, reply_markup=builder.as_markup())
    await state.clear()


@router.callback_query(F.data == "admin:list_users")
async def list_all_users(callback: CallbackQuery):
    """Показывает всех пользователей"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа", show_alert=True)
        return
    
    users = db.get_all_users()[:20]  # Показываем первых 20
    
    if not users:
        response = """
❌ <b>Пользователей не найдено</b>

Чтобы пользователи появились в списке, они должны:
1. Написать боту <code>/start</code>
2. Зарегистрироваться в системе

После этого они появятся здесь для управления.
"""
        await callback.message.edit_text(response, reply_markup=get_user_management_keyboard())
        await callback.answer()
        return
    
    response = f"📋 <b>Всего пользователей:</b> {len(db.get_all_users())}\n\n"
    
    for user in users:
        response += get_admin_user_text(user) + "\n"
    
    # Создаем кнопки для выбора пользователя
    builder = InlineKeyboardBuilder()
    
    for user in users[:10]:  # Кнопки для первых 10
        username = user.username or f"ID {user.user_id}"
        builder.row(
            InlineKeyboardButton(
                text=f"👤 {username}",
                callback_data=f"admin:select_user:{user.user_id}"
            )
        )
    
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="admin:back")
    )
    
    await callback.message.edit_text(response, reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(F.data.startswith("admin:select_user:"))
async def select_user(callback: CallbackQuery, state: FSMContext):
    """Выбор пользователя для управления"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа", show_alert=True)
        return
    
    user_id = int(callback.data.split(":")[2])
    user = db.get_user(user_id)
    
    if not user:
        await callback.answer("❌ Пользователь не найден", show_alert=True)
        return
    
    await state.set_state(AdminStates.setting_winrate)
    await state.update_data(selected_user_id=user_id)
    
    response = f"""
👤 <b>Управление пользователем</b>
━━━━━━━━━━━━━━━━━━━━━━━━

{get_admin_user_text(user)}

━━━━━━━━━━━━━━━━━━━━━━━━
⚙️ <b>Выбери действие:</b>
"""
    
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🎯 Изменить win_rate", callback_data=f"admin:change_winrate:{user_id}")
    )
    builder.row(
        InlineKeyboardButton(text="💰 Изменить баланс", callback_data=f"admin:change_balance:{user_id}")
    )
    builder.row(
        InlineKeyboardButton(text="👑 Сделать админом", callback_data=f"admin:make_admin:{user_id}")
    )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="admin:back")
    )
    
    await callback.message.edit_text(response, reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(F.data.startswith("admin:change_winrate:"))
async def change_winrate_menu(callback: CallbackQuery):
    """Меню изменения win_rate"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа", show_alert=True)
        return
    
    user_id = int(callback.data.split(":")[2])
    user = db.get_user(user_id)
    
    response = f"""
🎯 <b>Изменение режима побед</b>
━━━━━━━━━━━━━━━━━━━━━━━━

{get_admin_user_text(user)}

━━━━━━━━━━━━━━━━━━━━━━━━
Выбери новый режим:
"""
    
    await callback.message.edit_text(response, reply_markup=get_win_rate_keyboard(user_id))
    await callback.answer()


@router.callback_query(F.data.startswith("winrate:"))
async def apply_winrate(callback: CallbackQuery):
    """Применяет новый win_rate"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа", show_alert=True)
        return
    
    parts = callback.data.split(":")
    user_id = int(parts[1])
    winrate_type = parts[2]
    
    db.set_win_rate(user_id, winrate_type)
    user = db.get_user(user_id)
    
    winrate_names = {
        "normal": "⚖️ 50/50",
        "always_win": "✅ Всегда выигрыш",
        "always_lose": "❌ Всегда проигрыш"
    }
    
    success_text = f"""
✅ <b>РЕЖИМ ИЗМЕНЕН</b>
━━━━━━━━━━━━━━━━━━━

{get_admin_user_text(user)}

📝 Новый режим: {winrate_names[winrate_type]}
"""
    
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🔙 К пользователю", callback_data=f"admin:select_user:{user_id}")
    )
    builder.row(
        InlineKeyboardButton(text="◀️ В меню", callback_data="admin:back")
    )
    
    await callback.message.edit_text(success_text, reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(F.data.startswith("admin:change_balance:"))
async def change_balance_prompt(callback: CallbackQuery, state: FSMContext):
    """Запрашивает новый баланс"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа", show_alert=True)
        return
    
    user_id = int(callback.data.split(":")[2])
    await state.set_state(AdminStates.setting_balance)
    await state.update_data(selected_user_id=user_id)
    
    await callback.message.edit_text(
        "💰 Введи новый баланс (в рублях):"
    )
    await callback.answer()


@router.message(AdminStates.setting_balance)
async def apply_balance(msg: Message, state: FSMContext):
    """Применяет новый баланс"""
    if not is_admin(msg.from_user.id):
        await msg.answer("❌ Нет доступа")
        return
    
    try:
        new_balance = float(msg.text.strip())
        data = await state.get_data()
        user_id = data["selected_user_id"]
        
        db.set_balance(user_id, new_balance)
        user = db.get_user(user_id)
        
        success_text = f"""
✅ <b>БАЛАНС ИЗМЕНЕН</b>
━━━━━━━━━━━━━━━━━━━

{get_admin_user_text(user)}
"""
        
        await msg.answer(success_text, reply_markup=get_admin_keyboard())
        await state.clear()
    except ValueError:
        await msg.answer("❌ Введи корректное число!")


@router.callback_query(F.data.startswith("admin:make_admin:"))
async def make_admin(callback: CallbackQuery):
    """Назначает администратора"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа", show_alert=True)
        return
    
    user_id = int(callback.data.split(":")[2])
    user = db.get_user(user_id)
    
    if user.is_admin:
        await callback.answer("⚠️ Пользователь уже администратор", show_alert=True)
        return
    
    db.set_admin(user_id, True)
    user = db.get_user(user_id)
    
    success_text = f"""
✅ <b>АДМИНИСТРАТОР НАЗНАЧЕН</b>
━━━━━━━━━━━━━━━━━━━

{get_admin_user_text(user)}

👑 Теперь это администратор!
"""
    
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="admin:back")
    )
    
    await callback.message.edit_text(success_text, reply_markup=builder.as_markup())
    await callback.answer()


# ==================== СТАТИСТИКА СЕРВЕРА ====================

@router.message(F.text == "📊 Статистика сервера")
async def server_stats(msg: Message):
    """Показывает статистику сервера"""
    if not is_admin(msg.from_user.id):
        await msg.answer("❌ У тебя нет доступа к админ-панели.")
        return
    
    all_users = db.get_all_users()
    total_balance = sum(user.balance for user in all_users)
    total_deposited = sum(user.total_deposited for user in all_users)
    
    stats_text = f"""
📊 <b>СТАТИСТИКА СЕРВЕРА</b>
━━━━━━━━━━━━━━━━━━━━━━━
👥 Всего пользователей: <b>{len(all_users)}</b>
💰 Общий баланс: <b>{total_balance:.2f}₽</b>
💳 Всего пополнено: <b>{total_deposited:.2f}₽</b>

👑 Администраторов: <b>{len([u for u in all_users if u.is_admin])}</b>
"""
    
    await msg.answer(stats_text, reply_markup=get_admin_keyboard())


# ==================== НАЗНАЧЕНИЕ АДМИНОВ ====================

@router.message(F.text == "🔧 Назначить админов")
async def set_admin_menu(msg: Message):
    """Меню назначения админов"""
    if not is_admin(msg.from_user.id):
        await msg.answer("❌ У тебя нет доступа к админ-панели.")
        return
    
    await msg.answer(
        "👑 <b>НАЗНАЧЕНИЕ АДМИНИСТРАТОРОВ</b>\n\nВыбери действие:",
        reply_markup=get_user_management_keyboard()
    )


# ==================== ВОЗВРАТ В МЕНЮ ====================

@router.callback_query(F.data == "admin:back")
async def admin_back(callback: CallbackQuery):
    """Возврат в админ-меню"""
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Нет доступа", show_alert=True)
        return
    
    admin_text = """
🔧 <b>АДМИН-ПАНЕЛЬ</b>
━━━━━━━━━━━━━━━━━━
Выбери, что хочешь сделать:
"""
    
    await callback.message.edit_text(admin_text, reply_markup=get_admin_keyboard())
    await callback.answer()


@router.message(F.text == "◀️ Назад в меню")
async def back_to_main(msg: Message):
    """Возврат в главное меню"""
    from app.keyboards import get_main_menu, get_balance_text
    user = db.get_user(msg.from_user.id)
    balance_text = get_balance_text(user.balance, user.username)
    await msg.answer(balance_text, reply_markup=get_main_menu(msg.from_user.id))
