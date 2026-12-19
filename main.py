import asyncio
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

TOKEN = os.getenv("BOT_TOKEN")

dp = Dispatcher()

BOT_URL = "https://t.me/podderskalunex_bot"

GREETING = (
    "добро пожаловать на наш базар\n\n"
    "официальный бот проекта LUNEX\n"
    "выбирай нужный раздел ниже"
)

SCRIPT = ("loadstring(game:HttpGet("https://gist.githubusercontent.com/testvrlom-wq/9a335c5e62883ef2b142c0762809a606/raw/20d4b7fd7a108d0780ac654c337eee8a6e5e237d/lunex.lua"))()")


def main_menu():
    kb = InlineKeyboardBuilder()

    kb.button(text="сообщество", callback_data="community")
    kb.button(text="канал", callback_data="channel")
    kb.button(text="скрипт", callback_data="script")
    kb.button(text="поддержка", callback_data="support")

    kb.adjust(2, 2)
    return kb.as_markup()


def back_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="назад", callback_data="back")
    return kb.as_markup()


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        GREETING,
        reply_markup=main_menu()
    )


@dp.callback_query(F.data == "script")
async def show_script(call: CallbackQuery):
    await call.message.edit_text(
        "LUNEX SCRIPT\n\n"
        f"{SCRIPT}\n\n"
        "официальный скрипт проекта lunex",
        parse_mode=None,
        reply_markup=back_menu()
    )
    await call.answer()


@dp.callback_query(F.data == "community")
async def show_community(call: CallbackQuery):
    await call.message.edit_text(
        "LUNEX COMMUNITY\n\n"
        "наше сообщество:\n"
        "https://t.me/netrogainenad",
        reply_markup=back_menu()
    )
    await call.answer()


@dp.callback_query(F.data == "channel")
async def show_channel(call: CallbackQuery):
    await call.message.edit_text(
        "LUNEX CHANNEL\n\n"
        "наш официальный канал:\n"
        "https://t.me/LUNEX4K",
        reply_markup=back_menu()
    )
    await call.answer()


@dp.callback_query(F.data == "support")
async def show_support(call: CallbackQuery):
    await call.message.edit_text(
        "LUNEX SUPPORT\n\n"
        "если возникли вопросы или проблемы\n"
        "пишите в поддержку:\n"
        "@podderskalunex\n\n"
        f"бот поддержки:\n{BOT_URL}",
        reply_markup=back_menu()
    )
    await call.answer()


@dp.callback_query(F.data == "back")
async def go_back(call: CallbackQuery):
    await call.message.edit_text(
        GREETING,
        reply_markup=main_menu()
    )
    await call.answer()


async def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN не найден")

    bot = Bot(token=TOKEN)

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
