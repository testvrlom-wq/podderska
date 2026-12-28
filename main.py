import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

BOT_TOKEN = os.getenv("SUPPORT_BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("Не задана переменная окружения SUPPORT_BOT_TOKEN")

ADMIN_ID = 1234106072

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

requests: dict[int, dict] = {}
next_req_id = 1


class SupportStates(StatesGroup):
    waiting_request = State()   # пользователь пишет проблему
    waiting_reply = State()     # админ пишет ответ


def admin_menu_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="просмотр чатов", callback_data="admin:chats")
    kb.button(text="запросы", callback_data="admin:requests")
    kb.adjust(2)
    return kb.as_markup()


def request_keyboard(req_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="ответить", callback_data=f"req:reply:{req_id}")
    kb.button(text="отклонить", callback_data=f"req:decline:{req_id}")
    kb.adjust(2)
    return kb.as_markup()


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()

    if message.from_user.id == ADMIN_ID:
        await message.answer(
            "меню администратора:",
            reply_markup=admin_menu_keyboard(),
        )
        return

    await state.set_state(SupportStates.waiting_request)
    await message.answer(
        "добро пожаловать в поддержку lunex\n"
        "напишите проблему и администраторы ответят как можно скорее"
    )


@dp.message(SupportStates.waiting_request)
async def on_request(message: Message, state: FSMContext):
    global next_req_id

    if message.from_user.id == ADMIN_ID:
        await state.clear()
        return

    req_id = next_req_id
    next_req_id += 1

    requests[req_id] = {
        "user_id": message.from_user.id,
        "username": message.from_user.username or "нет",
        "text": message.text or "(не текст)",
    }

    await message.answer("ожидайте ответ администратора")

    await bot.send_message(
        ADMIN_ID,
        f"новый запрос\n\n"
        f"id: {message.from_user.id}\n"
        f"username: @{message.from_user.username or 'нет'}\n"
        f"текст: {message.text or '(не текст)'}",
        reply_markup=request_keyboard(req_id),
    )
    await state.clear()


@dp.callback_query(F.data == "admin:chats")
async def admin_chats(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("нет доступа", show_alert=True)
        return

    if not requests:
        await callback.message.answer("чатов нет")
        await callback.answer()
        return

    text = "чаты:\n\n"
    for req_id, req in requests.items():
        text += (
            f"id: {req['user_id']}\n"
            f"username: @{req['username']}\n"
            f"сообщение: {req['text']}\n\n"
        )
    await callback.message.answer(text)
    await callback.answer()


@dp.callback_query(F.data == "admin:requests")
async def admin_requests(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("нет доступа", show_alert=True)
        return

    if not requests:
        await callback.message.answer("запросов нет")
        await callback.answer()
        return

    for req_id, req in requests.items():
        await callback.message.answer(
            f"новый запрос\n\n"
            f"id: {req['user_id']}\n"
            f"username: @{req['username']}\n"
            f"текст: {req['text']}",
            reply_markup=request_keyboard(req_id),
        )
    await callback.answer()


@dp.callback_query(F.data.startswith("req:"))
async def on_admin_action(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("нет доступа", show_alert=True)
        return

    _, action, req_id_str = callback.data.split(":")
    req_id = int(req_id_str)

    if action == "decline":
        req = requests.get(req_id)
        if req:
            await bot.send_message(req["user_id"], "администратор отклонил ваш запрос")
            requests.pop(req_id, None)
        await callback.message.edit_text(callback.message.text + "\n\nотклонено")
        await callback.answer()
        return

    if action == "reply":
        await state.update_data(req_id=req_id)
        await state.set_state(SupportStates.waiting_reply)
        await callback.message.answer("напишите ответ")
        await callback.answer()


@dp.message(SupportStates.waiting_reply)
async def on_admin_reply(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        await message.answer("нет доступа")
        return

    data = await state.get_data()
    req_id = data.get("req_id")
    req = requests.get(req_id)

    if not req:
        await message.answer("запрос не найден")
        await state.clear()
        return

    await bot.send_message(req["user_id"], message.text)
    await message.answer("ответ отправлен")

    requests.pop(req_id, None)
    await state.clear()


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
