
import asyncio
import logging
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 1234106072

dp = Dispatcher()

# связь сообщений администрации с пользователями
user_messages = {}


def start_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="написать в поддержку",
                callback_data="support"
            )
        ]
    ])


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "<b>LUNEX SUPPORT</b>\n\n"
        "добро пожаловать в службу поддержки\n"
        "опиши свою проблему одним сообщением\n\n"
        "наша администрация рассмотрит обращение",
        reply_markup=start_keyboard()
    )


@dp.callback_query(F.data == "support")
async def support(callback: CallbackQuery):
    await callback.message.answer(
        "отправь своё обращение следующим сообщением"
    )
    await callback.answer()


@dp.message(F.from_user.id == ADMIN_ID, F.reply_to_message)
async def admin_reply(message: Message, bot: Bot):
    admin_message_id = message.reply_to_message.message_id

    user_id = user_messages.get(admin_message_id)

    if not user_id:
        await message.answer("пользователь не найден")
        return

    try:
        await bot.copy_message(
            chat_id=user_id,
            from_chat_id=message.chat.id,
            message_id=message.message_id
        )
        await message.answer("ответ отправлен пользователю")
    except Exception:
        await message.answer("не удалось отправить ответ")


@dp.message(F.from_user.id != ADMIN_ID)
async def user_message(message: Message, bot: Bot):
    if message.text and message.text.startswith("/"):
        return

    try:
        sent = await bot.send_message(
            ADMIN_ID,
            "<b>новое обращение LUNEX</b>\n\n"
            f"пользователь: {message.from_user.full_name}\n"
            f"id: <code>{message.from_user.id}</code>\n"
            f"username: @{message.from_user.username or 'отсутствует'}"
        )

        copied = await bot.copy_message(
            chat_id=ADMIN_ID,
            from_chat_id=message.chat.id,
            message_id=message.message_id
        )

        user_messages[copied.message_id] = message.from_user.id

        await message.answer(
            "обращение отправлено администрации lunex"
        )

    except Exception:
        logging.exception("ошибка отправки обращения")
        await message.answer(
            "не удалось отправить обращение попробуй позже"
        )


async def main():
    if not TOKEN:
        raise RuntimeError("не задан BOT_TOKEN")

    logging.basicConfig(level=logging.INFO)

    bot = Bot(
        token=TOKEN,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML
        )
    )

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
