import config
import logging
import asyncio
from aiogram import Bot, Dispatcher, types
from aiogram.types import ReplyKeyboardRemove, \
    ReplyKeyboardMarkup, KeyboardButton, \
    InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart
from datetime import datetime, timedelta
import re
from aiogram.client.session.aiohttp import AiohttpSession
logging.basicConfig(level=logging.INFO)

session = AiohttpSession(proxy='http://proxy.server:3128')
bot = Bot(token=config.TOKEN, session=session)
dp = Dispatcher()

reminders = []

kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📝 Создать напоминание")],
        [KeyboardButton(text="📋 Мои напоминания")],
        [KeyboardButton(text="❌ Отменить напоминание")],
        [KeyboardButton(text="📊 Статистика")],
        [KeyboardButton(text="🆘 Помощь")]
    ],
    resize_keyboard=True
)

cancel_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="❌ Отмена")]
    ],
    resize_keyboard=True
)

time_type_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="в минутах")],
        [KeyboardButton(text="в часах")],
        [KeyboardButton(text="по дате")],
        [KeyboardButton(text="❌ Отмена")]
    ],
    resize_keyboard=True
)

user_states = {}
user_reminders = {}


def parse_time(time_type, value):
    now = datetime.now()

    if time_type == "minutes":
        return now + timedelta(minutes=int(value))
    elif time_type == "hours":
        return now + timedelta(hours=int(value))
    return None


async def check_reminders():
    while True:
        try:
            now = datetime.now()
            to_remove = []

            for i, reminder in enumerate(reminders):
                if reminder["time"] <= now:
                    try:
                        await bot.send_message(
                            reminder["chat_id"],
                            f"🔔 НАПОМИНАНИЕ! 🔔\n\n📝 {reminder['text']}\n\n⏰ Время: {reminder['time'].strftime('%d.%m.%Y %H:%M')}"
                        )
                    except:
                        pass
                    to_remove.append(i)

            for i in reversed(to_remove):
                reminders.pop(i)

            await asyncio.sleep(60)
        except Exception as e:
            print(f"Ошибка в check_reminders: {e}")
            await asyncio.sleep(60)


@dp.message(CommandStart())
async def start(message: types.Message):
    await message.answer("Привет! Я бот", reply_markup=kb)


@dp.message(lambda message: message.text == "📝 Создать напоминание")
async def create_reminder(message: types.Message):
    user_id = message.from_user.id
    user_states[user_id] = "waiting_for_text"
    await message.answer(
        "✏️ Введите текст напоминания:",
        reply_markup=cancel_kb
    )


@dp.message(lambda message: message.text == "📋 Мои напоминания")
async def my_reminders(message: types.Message):
    user_id = message.from_user.id
    user_reminders_list = [r for r in reminders if r["user_id"] == user_id]

    if not user_reminders_list:
        await message.answer("📋 У вас нет активных напоминаний")
        return

    text = "📋 Ваши напоминания:\n\n"
    for i, r in enumerate(user_reminders_list, 1):
        text += f"{i}. {r['text']}\n   ⏰ {r['time'].strftime('%d.%m.%Y %H:%M')}\n\n"

    await message.answer(text)


@dp.message(lambda message: message.text == "❌ Отменить напоминание")
async def cancel_reminder(message: types.Message):
    user_id = message.from_user.id
    user_reminders_list = [r for r in reminders if r["user_id"] == user_id]

    if not user_reminders_list:
        await message.answer("❌ У вас нет активных напоминаний")
        return

    buttons = []
    for r in user_reminders_list:
        buttons.append([InlineKeyboardButton(
            text=f"{r['text'][:20]} - {r['time'].strftime('%d.%m %H:%M')}",
            callback_data=f"cancel_{r['id']}"
        )])

    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    await message.answer("❌ Выберите напоминание для отмены:", reply_markup=keyboard)


@dp.callback_query(lambda c: c.data.startswith("cancel_"))
async def cancel_reminder_callback(callback: types.CallbackQuery):
    reminder_id = int(callback.data.split("_")[1])

    for i, r in enumerate(reminders):
        if r["id"] == reminder_id:
            reminders.pop(i)
            await callback.message.edit_text("✅ Напоминание отменено!")
            break

    await callback.answer()


@dp.message(lambda message: message.text == "📊 Статистика")
async def statistics(message: types.Message):
    user_id = message.from_user.id
    user_reminders_list = [r for r in reminders if r["user_id"] == user_id]
    await message.answer(f"📊 Статистика:\n\nАктивных напоминаний: {len(user_reminders_list)}")


@dp.message(lambda message: message.text == "🆘 Помощь")
async def help_message(message: types.Message):
    await message.answer(
        '📋 Мои напоминания: посмотреть свои напоминания\n\n'
        '➕ Создать напоминание: создать новое напоминание\n\n'
        '❌ Отменить напоминание: отменить активное напоминание\n\n'
        '📊 Статистика: посмотреть статистику напоминаний'
    )


@dp.message(lambda message: user_states.get(message.from_user.id) == "waiting_for_text")
async def get_reminder_text(message: types.Message):
    user_id = message.from_user.id

    if message.text == "❌ Отмена":
        del user_states[user_id]
        await message.answer(
            "❌ Создание напоминания отменено",
            reply_markup=kb
        )
        return

    user_reminders[user_id] = {"text": message.text}
    user_states[user_id] = "waiting_for_time_type"

    await message.answer(
        "⏰ В чем вы хотите создать напоминание?",
        reply_markup=time_type_kb
    )


@dp.message(lambda message: user_states.get(message.from_user.id) == "waiting_for_time_type")
async def get_time_type(message: types.Message):
    user_id = message.from_user.id

    if message.text == "❌ Отмена":
        del user_states[user_id]
        if user_id in user_reminders:
            del user_reminders[user_id]
        await message.answer(
            "❌ Создание напоминания отменено",
            reply_markup=kb
        )
        return

    if message.text == "в минутах":
        user_reminders[user_id]["time_type"] = "minutes"
        user_states[user_id] = "waiting_for_minutes"
        await message.answer(
            "⏰ Через сколько минут напомнить?\n\nВведите число:",
            reply_markup=cancel_kb
        )
    elif message.text == "в часах":
        user_reminders[user_id]["time_type"] = "hours"
        user_states[user_id] = "waiting_for_hours"
        await message.answer(
            "⏰ Через сколько часов напомнить?\n\nВведите число:",
            reply_markup=cancel_kb
        )
    elif message.text == "по дате":
        user_reminders[user_id]["time_type"] = "date"
        user_states[user_id] = "waiting_for_date"
        await message.answer(
            "📅 Напишите дату и время в формате:\n\n1.01.2027 15:30\n\nИли нажмите ❌ Отмена",
            reply_markup=cancel_kb
        )
    else:
        await message.answer(
            "❌ Пожалуйста, выберите один из вариантов:",
            reply_markup=time_type_kb
        )


@dp.message(lambda message: user_states.get(message.from_user.id) == "waiting_for_minutes")
async def get_minutes(message: types.Message):
    user_id = message.from_user.id

    if message.text == "❌ Отмена":
        del user_states[user_id]
        if user_id in user_reminders:
            del user_reminders[user_id]
        await message.answer(
            "❌ Создание напоминания отменено",
            reply_markup=kb
        )
        return

    if not message.text.isdigit():
        await message.answer(
            "❌ Введите число (количество минут):",
            reply_markup=cancel_kb
        )
        return

    minutes = int(message.text)
    reminder_time = parse_time("minutes", minutes)
    reminder_text = user_reminders[user_id]["text"]

    reminders.append({
        "id": len(reminders),
        "user_id": user_id,
        "chat_id": message.chat.id,
        "text": reminder_text,
        "time": reminder_time
    })

    del user_states[user_id]
    del user_reminders[user_id]

    await message.answer(
        f"✅ Напоминание создано!\n\n"
        f"📝 {reminder_text}\n"
        f"⏰ Через {minutes} минут\n"
        f"🕐 {reminder_time.strftime('%d.%m.%Y %H:%M')}",
        reply_markup=kb
    )


@dp.message(lambda message: user_states.get(message.from_user.id) == "waiting_for_hours")
async def get_hours(message: types.Message):
    user_id = message.from_user.id

    if message.text == "❌ Отмена":
        del user_states[user_id]
        if user_id in user_reminders:
            del user_reminders[user_id]
        await message.answer(
            "❌ Создание напоминания отменено",
            reply_markup=kb
        )
        return

    if not message.text.isdigit():
        await message.answer(
            "❌ Введите число (количество часов):",
            reply_markup=cancel_kb
        )
        return

    hours = int(message.text)
    reminder_time = parse_time("hours", hours)
    reminder_text = user_reminders[user_id]["text"]

    reminders.append({
        "id": len(reminders),
        "user_id": user_id,
        "chat_id": message.chat.id,
        "text": reminder_text,
        "time": reminder_time
    })

    del user_states[user_id]
    del user_reminders[user_id]

    await message.answer(
        f"✅ Напоминание создано!\n\n"
        f"📝 {reminder_text}\n"
        f"⏰ Через {hours} часов\n"
        f"🕐 {reminder_time.strftime('%d.%m.%Y %H:%M')}",
        reply_markup=kb
    )


@dp.message(lambda message: user_states.get(message.from_user.id) == "waiting_for_date")
async def get_date(message: types.Message):
    user_id = message.from_user.id

    if message.text == "❌ Отмена":
        del user_states[user_id]
        if user_id in user_reminders:
            del user_reminders[user_id]
        await message.answer(
            "❌ Создание напоминания отменено",
            reply_markup=kb
        )
        return

    try:
        reminder_time = datetime.strptime(message.text, '%d.%m.%Y %H:%M')

        if reminder_time < datetime.now():
            await message.answer(
                "❌ Время не может быть в прошлом!\n\nНапишите дату и время в формате:\n1.01.2027 15:30\n\nИли нажмите ❌ Отмена",
                reply_markup=cancel_kb
            )
            return

        reminder_text = user_reminders[user_id]["text"]

        reminders.append({
            "id": len(reminders),
            "user_id": user_id,
            "chat_id": message.chat.id,
            "text": reminder_text,
            "time": reminder_time
        })

        del user_states[user_id]
        del user_reminders[user_id]

        await message.answer(
            f"✅ Напоминание создано!\n\n"
            f"📝 {reminder_text}\n"
            f"⏰ {reminder_time.strftime('%d.%m.%Y %H:%M')}",
            reply_markup=kb
        )

    except:
        await message.answer(
            "❌ Неверный формат!\n\nНапишите дату и время в формате:\n1.01.2027 15:30\n\nИли нажмите ❌ Отмена",
            reply_markup=cancel_kb
        )


@dp.message()
async def other_messages(message: types.Message):
    if message.from_user.id not in user_states:
        await message.answer(
            "Используйте кнопки меню:",
            reply_markup=kb
        )


async def main():
    asyncio.create_task(check_reminders())
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())