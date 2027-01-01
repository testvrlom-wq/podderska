import asyncio
import html
import logging
import os
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.storage.memory import MemoryStorage

SUPPORT_BOT_TOKEN = os.getenv("SUPPORT_BOT_TOKEN")
if not SUPPORT_BOT_TOKEN:
    raise RuntimeError("Не задана переменная окружения SUPPORT_BOT_TOKEN")

ADMIN_ID = 1234106072

logging.basicConfig(level=logging.INFO)

bot = Bot(token=SUPPORT_BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# Заявки: ticket_id -> dict
tickets: dict[int, dict] = {}
ticket_counter = 0

# Кому сейчас отвечает админ: admin_id -> ticket_id
admin_reply_target: dict[int, int] = {}


class SupportStates(StatesGroup):
    waiting_question = State()


class AdminStates(StatesGroup):
    replying_ticket = State()


# ---------- Клавиатуры ----------

def ticket_action_keyboard(ticket_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Отклонить", callback_data=f"ticket:reject:{ticket_id}"),
            InlineKeyboardButton(text="Ответить", callback_data=f"ticket:reply:{ticket_id}"),
        ],
    ])


def admin_panel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="1. Чаты", callback_data="admin:chats"),
            InlineKeyboardButton(text="2. Заявка", callback_data="admin:tickets"),
        ],
    ])


# ---------- Хелперы ----------

def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


def open_tickets_count() -> int:
    return sum(1 for t in tickets.values() if t["status"] == "open")


# ---------- Пользовательские хендлеры ----------

@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    user_id = message.from_user.id

    if is_admin(user_id):
        await state.clear()
        await message.answer(
            f"Привет, {message.from_user.first_name} у вас {open_tickets_count()} заявок"
        )
        return

    await state.clear()
    await message.answer(
        f"Здравствуй, {message.from_user.first_name}, это чат поддержки. "
        f"Опишите ваш вопрос или проблему, и я перенаправлю вас."
    )
    await state.set_state(SupportStates.waiting_question)


@dp.message(SupportStates.waiting_question)
async def support_question(message: Message, state: FSMContext):
    global ticket_counter

    user = message.from_user
    text = message.text or ""

    ticket_counter += 1
    tid = ticket_counter
    tickets[tid] = {
        "user_id": user.id,
        "username": f"@{user.username}" if user.username else "нет username",
        "name": user.first_name or "",
        "text": text,
        "status": "open",
    }

    await message.answer("✅ Ваш вопрос отправлен в поддержку. Ожидайте ответа.")

    admin_text = (
        f"📩 <b>Новая заявка #{tid}</b>\n"
        f"ID: <code>{user.id}</code>\n"
        f"Юз: {html.escape(tickets[tid]['username'])}\n"
        f"Имя: {html.escape(user.first_name or '')}\n"
        f"Вопрос:\n{html.escape(text)}"
    )

    try:
        await bot.send_message(
            ADMIN_ID,
            admin_text,
            parse_mode="HTML",
            reply_markup=ticket_action_keyboard(tid),
        )
    except Exception as e:
        logging.error(f"Не удалось отправить заявку админу: {e}")

    await state.clear()


# ---------- Админ-панель ----------

@dp.message(Command("adminpanel"))
async def cmd_adminpanel(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    await message.answer("Выберите кнопки:", reply_markup=admin_panel_keyboard())


@dp.callback_query(F.data == "admin:chats")
async def cb_admin_chats(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Недостаточно прав", show_alert=True)
        return

    open_tickets = [(tid, t) for tid, t in tickets.items() if t["status"] == "open"]
    if not open_tickets:
        await call.message.answer("Активных чатов нет.")
    else:
        lines = [f"💬 <b>Активные чаты ({len(open_tickets)})</b>"]
        for tid, t in open_tickets:
            lines.append(
                f"#{tid} — {html.escape(t['name'])} ({html.escape(t['username'])}, ID: {t['user_id']})"
            )
        await call.message.answer("\n".join(lines), parse_mode="HTML")
    await call.answer()


@dp.callback_query(F.data == "admin:tickets")
async def cb_admin_tickets(call: CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("Недостаточно прав", show_alert=True)
        return

    if not tickets:
        await call.message.answer("Заявок пока нет.")
    else:
        lines = [f"📋 <b>Все заявки ({len(tickets)})</b>"]
        for tid, t in tickets.items():
            status = "🟢 открыта" if t["status"] == "open" else (
                "🔴 отклонена" if t["status"] == "rejected" else "🟡 отвечена"
            )
            lines.append(
                f"#{tid} — {html.escape(t['name'])} ({html.escape(t['username'])}) — {status}\n"
                f"   {html.escape(t['text'][:60])}"
            )
        await call.message.answer("\n".join(lines), parse_mode="HTML")
    await call.answer()


@dp.callback_query(F.data.startswith("ticket:"))
async def cb_ticket_action(call: CallbackQuery, state: FSMContext):
    if not is_admin(call.from_user.id):
        await call.answer("Недостаточно прав", show_alert=True)
        return

    parts = call.data.split(":")
    action = parts[1]
    tid = int(parts[2])

    if tid not in tickets:
        await call.answer("Заявка не найдена", show_alert=True)
        return

    ticket = tickets[tid]

    if action == "reject":
        ticket["status"] = "rejected"
        await call.message.edit_reply_markup(reply_markup=None)
        await call.message.answer(f"❌ Заявка #{tid} отклонена.")
        try:
            await bot.send_message(
                ticket["user_id"],
                "❌ Ваша заявка в поддержку была отклонена.",
            )
        except Exception:
            pass
        await call.answer()

    elif action == "reply":
        admin_reply_target[call.from_user.id] = tid
        await call.message.edit_reply_markup(reply_markup=None)
        await call.message.answer(
            f"✏️ Напишите ответ для заявки #{tid} ({ticket['name']}):"
        )
        await state.set_state(AdminStates.replying_ticket)
        await call.answer()


@dp.message(AdminStates.replying_ticket)
async def admin_reply_send(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return

    tid = admin_reply_target.get(message.from_user.id)
    if not tid or tid not in tickets:
        await message.answer("Заявка не найдена.")
        await state.clear()
        return

    ticket = tickets[tid]
    reply_text = message.text or ""

    try:
        await bot.send_message(
            ticket["user_id"],
            f"📨 <b>Ответ поддержки по заявке #{tid}:</b>\n\n{html.escape(reply_text)}",
            parse_mode="HTML",
        )
        ticket["status"] = "answered"
        await message.answer(f"✅ Ответ отправлен пользователю (заявка #{tid}).")
    except Exception as e:
        await message.answer(f"❌ Не удалось отправить: {e}")

    admin_reply_target.pop(message.from_user.id, None)
    await state.clear()


# ---------- Запуск ----------

async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
