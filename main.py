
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

# активные ответы администратора
waiting_for_reply = {}


def user_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="написать в поддержку",
                callback_data="support"
            )
        ]
    ])


def admin_keyboard(user_id: int):
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="ответить пользователю",
                callback_data=f"reply:{user_id}"
            )
        ]
    ])


@dp.message(CommandStart())
async def start(message: Message):
    if message.from_user.id == ADMIN_ID:
        await message.answer(
            "<b>LUNEX SUPPORT</b>\n\n"
            "у вас пока нет новых сообщений"
        )
        return

    await message.answer(
        "<b>LUNEX SUPPORT</b>\n\n"
        "добро пожаловать в службу поддержки\n"
        "нажми кнопку ниже чтобы отправить обращение",
        reply_markup=user_keyboard()
    )


@dp.callback_query(F.data == "support")
async def support(callback: CallbackQuery):
    await callback.message.answer(
        "отправь своё обращение следующим сообщением"
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("reply:"))
async def reply_button(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("нет доступа", show_alert=True)
        return

    user_id = int(callback.data.split(":")[1])
    waiting_for_reply[ADMIN_ID] = user_id

    await callback.message.answer(
        f"напиши ответ пользователю с id <code>{user_id}</code>"
    )
    await callback.answer()


@dp.message(F.from_user.id == ADMIN_ID)
async def admin_message(message: Message, bot: Bot):
    user_id = waiting_for_reply.pop(ADMIN_ID, None)

    if user_id is None:
        return

    try:
        await bot.send_message(
            user_id,
            "<b>сообщение от администрации LUNEX</b>\n\n"
            + (message.text or message.caption or "вам отправлено сообщение")
        )

        # если администратор отправил фото или документ
        if message.photo or message.document:
            await bot.copy_message(
                chat_id=user_id,
                from_chat_id=message.chat.id,
                message_id=message.message_id
            )

        await message.answer("ответ отправлен пользователю")

    except Exception:
        logging.exception("ошибка ответа")
        await message.answer("не удалось отправить ответ")


@dp.message(F.from_user.id != ADMIN_ID)
async def user_message(message: Message, bot: Bot):
    if message.text and message.text.startswith("/"):
        return

    try:
        username = (
            f"@{message.from_user.username}"
            if message.from_user.username
            else "отсутствует"
        )

        await bot.send_message(
            ADMIN_ID,
            "<b>НОВОЕ ОБРАЩЕНИЕ LUNEX</b>\n\n"
            f"от пользователя: {username}\n"
            f"id: <code>{message.from_user.id}</code>",
            reply_markup=admin_keyboard(message.from_user.id)
        )

        await bot.copy_message(
            chat_id=ADMIN_ID,
            from_chat_id=message.chat.id,
            message_id=message.message_id
        )

        await message.answer(
            "обращение отправлено администрации LUNEX"
        )

    except Exception:
        logging.exception("ошибка обращения")
        await message.answer("не удалось отправить обращение")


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
