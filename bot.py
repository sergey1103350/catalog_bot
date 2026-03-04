import asyncio
import logging
import random
import string
from datetime import datetime
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from config import BOT_TOKEN, ADMIN_ID
from database import Database

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# Инициализация
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)
db = Database()

# Состояния для FSM
class AddChannel(StatesGroup):
    waiting_link = State()
    waiting_description = State()

class SearchState(StatesGroup):
    waiting_query = State()

# Генерация уникального ID
def generate_channel_id():
    return f"ch_{datetime.now().timestamp()}_{''.join(random.choices(string.ascii_lowercase + string.digits, k=5))}"

# Проверка ссылки
def validate_telegram_link(link):
    link = link.strip()
    if link.startswith('@'):
        return f"https://t.me/{link[1:]}"
    if 't.me/' in link:
        if not link.startswith('http'):
            link = f"https://{link}"
        return link
    return None

# ========== КОМАНДЫ ПОЛЬЗОВАТЕЛЯ ==========

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    text = (
        "👋 **Привет! Я бот-каталог Telegram каналов**\n\n"
        "📌 **Что я умею:**\n"
        "🔍 /search - найти каналы\n"
        "📋 /list - все каналы\n"
        "➕ /add - добавить свой канал\n"
        "❓ /help - помощь"
    )
    await message.answer(text)

@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    text = (
        "📚 **Как пользоваться ботом:**\n\n"
        "▪️ **Найти каналы**\n"
        "Нажми /search и введи ключевые слова\n\n"
        "▪️ **Добавить канал**\n"
        "Нажми /add и следуй инструкциям\n\n"
        "▪️ **Все каналы**\n"
        "Нажми /list\n\n"
        "▪️ **Для админов:**\n"
        "/pending - проверить новые\n"
        "/approve ID - одобрить\n"
        "/reject ID - отклонить"
    )
    await message.answer(text)

@dp.message(Command("add"))
async def cmd_add(message: types.Message, state: FSMContext):
    await state.set_state(AddChannel.waiting_link)
    await message.answer(
        "📝 **Добавление нового канала**\n\n"
        "**Шаг 1 из 2**\n"
        "Отправьте **ссылку** на канал\n"
        "(например: https://t.me/durov или @durov)"
    )

@dp.message(AddChannel.waiting_link)
async def process_link(message: types.Message, state: FSMContext):
    link = message.text.strip()
    valid_link = validate_telegram_link(link)
    
    if not valid_link:
        await message.answer(
            "❌ **Неправильная ссылка!**\n\n"
            "Нужно: https://t.me/durov или @durov\n"
            "Попробуйте ещё раз:"
        )
        return
    
    await state.update_data(link=valid_link)
    await state.set_state(AddChannel.waiting_description)
    await message.answer(
        "✅ **Ссылка сохранена!**\n\n"
        "**Шаг 2 из 2**\n"
        "Теперь напишите **ОПИСАНИЕ** канала\n"
        "(можно добавить ключевые слова через запятую)"
    )

@dp.message(AddChannel.waiting_description)
async def process_description(message: types.Message, state: FSMContext):
    description = message.text.strip()
    if len(description) < 5:
        await message.answer("❌ Описание слишком короткое. Напишите подробнее:")
        return
    
    data = await state.get_data()
    link = data.get('link')
    
    # Генерация ID
    channel_id = generate_channel_id()
    
    # Сохранение в БД
    channel_data = {
        'id': channel_id,
        'link': link,
        'description': description,
        'keywords': description.lower(),
        'user_id': message.from_user.id,
        'user_name': message.from_user.first_name or "Пользователь",
        'date': datetime.now().isoformat()
    }
    
    db.add_channel(channel_data)
    
    # Уведомление админу
    admin_text = (
        f"🔔 **Новый канал на модерацию**\n\n"
        f"👤 **От:** {message.from_user.first_name}\n"
        f"🔗 **Ссылка:** {link}\n"
        f"📝 **Описание:** {description[:100]}{'...' if len(description) > 100 else ''}\n\n"
        f"✅ /approve {channel_id}\n"
        f"❌ /reject {channel_id}"
    )
    try:
        await bot.send_message(ADMIN_ID, admin_text)
    except:
        pass
    
    await state.clear()
    await message.answer(
        "✅ **Канал отправлен на проверку!**\n\n"
        "Спасибо! После модерации он появится в поиске."
    )

@dp.message(Command("search"))
async def cmd_search(message: types.Message, state: FSMContext):
    await state.set_state(SearchState.waiting_query)
    await message.answer("🔍 **Введите ключевые слова для поиска**")

@dp.message(SearchState.waiting_query)
async def process_search(message: types.Message, state: FSMContext):
    query = message.text.strip().lower()
    if len(query) < 2:
        await message.answer("❌ Слишком короткий запрос. Введите хотя бы 2 символа:")
        return
    
    results = db.search_channels(query)
    
    if not results:
        await message.answer(
            "😕 **Ничего не найдено**\n\n"
            "Попробуйте другие слова или /list чтобы увидеть все каналы"
        )
    else:
        text = f"🔍 **НАЙДЕНО: {len(results)}**\n\n"
        for i, channel in enumerate(results[:5], 1):
            text += f"{i}. **{channel[2].split(',')[0]}**\n"
            text += f"   🔗 {channel[1]}\n"
            if len(channel[2]) > 50:
                text += f"   📝 {channel[2][:50]}...\n"
            else:
                text += f"   📝 {channel[2]}\n"
            text += "\n"
        
        if len(results) > 5:
            text += f"... и еще {len(results) - 5} каналов. Уточните поиск."
        
        await message.answer(text)
    
    await state.clear()

@dp.message(Command("list"))
async def cmd_list(message: types.Message):
    items, total = db.get_approved(page=1)
    
    if not items:
        await message.answer("📭 **Пока нет каналов.**\nБудь первым! /add")
        return
    
    text = f"📋 **ВСЕ КАНАЛЫ (страница 1 из {((total-1)//5)+1})**\n\n"
    for i, channel in enumerate(items, 1):
        text += f"{i}. **{channel[2].split(',')[0]}**\n"
        text += f"   🔗 {channel[1]}\n"
        if len(channel[2]) > 60:
            text += f"   📝 {channel[2][:60]}...\n"
        else:
            text += f"   📝 {channel[2]}\n"
        text += "\n"
    
    # Кнопки пагинации
    keyboard = []
    if total > 5:
        row = []
        if total > 5:
            row.append(InlineKeyboardButton(text="▶️ Вперед", callback_data="list_page_2"))
        keyboard.append(row)
    
    if keyboard:
        await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard))
    else:
        await message.answer(text)

@dp.callback_query(lambda c: c.data.startswith('list_page_'))
async def process_list_page(callback: types.CallbackQuery):
    page = int(callback.data.split('_')[2])
    items, total = db.get_approved(page=page)
    
    text = f"📋 **ВСЕ КАНАЛЫ (страница {page} из {((total-1)//5)+1})**\n\n"
    for i, channel in enumerate(items, 1):
        text += f"{i}. **{channel[2].split(',')[0]}**\n"
        text += f"   🔗 {channel[1]}\n\n"
    
    keyboard = []
    row = []
    if page > 1:
        row.append(InlineKeyboardButton(text="◀️ Назад", callback_data=f"list_page_{page-1}"))
    if page * 5 < total:
        row.append(InlineKeyboardButton(text="Вперед ▶️", callback_data=f"list_page_{page+1}"))
    
    if row:
        keyboard.append(row)
    
    await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard) if keyboard else None)
    await callback.answer()

# ========== АДМИНСКИЕ КОМАНДЫ ==========

@dp.message(Command("pending"))
async def cmd_pending(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔ **Только для админов**")
        return
    
    pending = db.get_pending()
    
    if not pending:
        await message.answer("✅ **Нет каналов на проверке**")
        return
    
    text = f"⏳ **ОЖИДАЮТ ПРОВЕРКИ: {len(pending)}**\n\n"
    for i, channel in enumerate(pending, 1):
        text += f"{i}. 👤 {channel[5]}\n"
        text += f"   🔗 {channel[1]}\n"
        text += f"   📝 {channel[2][:50]}{'...' if len(channel[2]) > 50 else ''}\n"
        text += f"   ✅ /approve {channel[0]}\n"
        text += f"   ❌ /reject {channel[0]}\n\n"
    
    await message.answer(text)

@dp.message(Command("approve"))
async def cmd_approve(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔ **Только для админов**")
        return
    
    parts = message.text.split()
    if len(parts) < 2:
        await message.answer("❌ **Используйте:** /approve ID_канала")
        return
    
    channel_id = parts[1]
    channel = db.get_channel_by_id(channel_id)
    
    if not channel:
        await message.answer("❌ **Канал не найден**")
        return
    
    if db.approve_channel(channel_id):
        await message.answer("✅ **Канал одобрен!**")
        
        # Уведомление пользователю
        try:
            await bot.send_message(
                channel[4],
                f"✅ **Ваш канал одобрен!**\n\n"
                f"🔗 {channel[1]}\n"
                f"Теперь он доступен в поиске."
            )
        except:
            pass
    else:
        await message.answer("❌ **Ошибка при одобрении**")

@dp.message(Command("reject"))
async def cmd_reject(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔ **Только для админов**")
        return
    
    parts = message.text.split()
    if len(parts) < 2:
        await message.answer("❌ **Используйте:** /reject ID_канала")
        return
    
    channel_id = parts[1]
    channel = db.get_channel_by_id(channel_id)
    
    if not channel:
        await message.answer("❌ **Канал не найден**")
        return
    
    if db.reject_channel(channel_id):
        await message.answer("❌ **Канал отклонен**")
        
        # Уведомление пользователю
        try:
            await bot.send_message(
                channel[4],
                f"❌ **Ваш канал не прошел модерацию**\n\n"
                f"🔗 {channel[1]}\n"
                f"Попробуйте добавить более подробное описание."
            )
        except:
            pass
    else:
        await message.answer("❌ **Ошибка при отклонении**")

@dp.message(Command("init"))
async def cmd_init(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔ **Только для админов**")
        return
    
    db.init_sample_data()
    await message.answer("✅ **База данных инициализирована тестовыми каналами!**")

# ========== ЗАПУСК ==========

async def main():
    print("🤖 Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())