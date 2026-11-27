import asyncio
import logging
import os
import re
import shutil
import sys
import time
from typing import Any, Dict

from aiogram import Bot, Dispatcher, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import FSInputFile, Message

from opentele.api import API, UseCurrentSession
from opentele.td import TDesktop
from opentele.tl import TelegramClient
from telethon.errors import (
    FloodWaitError,
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    SessionPasswordNeededError,
)

# Настройка логирования для Railway
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - [%(levelname)s] - %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)

# Чтение переменных окружения
BOT_TOKEN = os.getenv("BOT_TOKEN")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
ADMIN_CONTACT = os.getenv("ADMIN_CONTACT", "@admin")

if not BOT_TOKEN or not OWNER_ID:
    logger.critical("Не заданы переменные окружения BOT_TOKEN или OWNER_ID!")
    sys.exit(1)

# Хранилище лицензий в оперативной памяти
allowed_ids: set[int] = set()
allowed_usernames: set[str] = set()

# Временное хранилище активных клиентов Telethon:
# {user_id: {"client": client, "temp_dir": path, "phone": phone}}
active_sessions: Dict[int, Dict[str, Any]] = {}

router = Router()


class AuthStates(StatesGroup):
    waiting_for_phone = State()
    waiting_for_code = State()
    waiting_for_password = State()


# --- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ---


def is_authorized(message: Message) -> bool:
    """Проверяет, есть ли у пользователя доступ к боту."""
    user = message.from_user
    if not user:
        return False
    if user.id == OWNER_ID:
        return True
    if user.id in allowed_ids:
        return True
    if user.username and user.username.lower() in allowed_usernames:
        # Привязываем числовой ID для надежности
        allowed_ids.add(user.id)
        return True
    return False


async def cleanup_session(user_id: int):
    """Закрывает соединение клиента и удаляет временные файлы пользователя."""
    session_data = active_sessions.pop(user_id, None)
    if session_data:
        client: TelegramClient = session_data.get("client")
        temp_dir: str = session_data.get("temp_dir")
        if client:
            try:
                await client.disconnect()
            except Exception as e:
                logger.warning(f"Ошибка при отключении клиента {user_id}: {e}")
        if temp_dir and os.path.exists(temp_dir):
            try:
                shutil.rmtree(temp_dir, ignore_errors=True)
            except Exception as e:
                logger.warning(f"Ошибка при удалении папки {temp_dir}: {e}")


# --- КОМАНДЫ АДМИНИСТРАТОРА (/license) ---


@router.message(Command("license"))
async def cmd_license(message: Message):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return  # Игнорируем обычных пользователей

    args = (message.text or "").split()
    if len(args) < 2:
        await message.answer(
            "⚙️ <b>Управление доступом:</b>\n\n"
            "<code>/license add ID_или_@username</code> — выдать доступ\n"
            "<code>/license del ID_или_@username</code> — забрать доступ\n"
            "<code>/license list</code> — список разрешенных"
        )
        return

    action = args[1].lower()

    if action == "list":
        ids_str = "\n".join([f"• <code>{uid}</code>" for uid in allowed_ids]) or "Нет"
        users_str = "\n".join([f"• @{uname}" for uname in allowed_usernames]) or "Нет"
        await message.answer(
            f"📋 <b>Список разрешенных пользователей:</b>\n\n"
            f"<b>По ID:</b>\n{ids_str}\n\n"
            f"<b>По Username:</b>\n{users_str}"
        )
        return

    if len(args) < 3:
        await message.answer("⚠️ Укажите ID или @username после команды.")
        return

    target = args[2].strip()

    if action == "add":
        if target.isdigit():
            uid = int(target)
            allowed_ids.add(uid)
            await message.answer(f"✅ Пользователь <code>{uid}</code> добавлен.")
        else:
            uname = target.lstrip("@").lower()
            allowed_usernames.add(uname)
            await message.answer(f"✅ Пользователь @{uname} добавлен.")

    elif action == "del":
        if target.isdigit():
            uid = int(target)
            allowed_ids.discard(uid)
            await message.answer(f"🗑 Пользователь <code>{uid}</code> удален.")
        else:
            uname = target.lstrip("@").lower()
            allowed_usernames.discard(uname)
            await message.answer(f"🗑 Пользователь @{uname} удален.")
    else:
        await message.answer("⚠️ Неизвестная подкоманда. Используйте add, del или list.")



# --- ОТМЕНА ДЕЙСТВИЯ ---


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    await state.clear()
    await cleanup_session(user_id)
    if is_authorized(message):
        await message.answer(
            "❌ Операция отменена, временные данные очищены.\n"
            "Чтобы начать заново, отправьте /start"
        )
# --- СТАРТ И ПРОВЕРКА ДОСТУПА ---


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    await state.clear()
    await cleanup_session(user_id)

    if not is_authorized(message):
        await message.answer(
            "⛔️ <b>У вас нет доступа к этому боту.</b>\n\n"
            "Чтобы получить разрешение на создание <code>tdata</code>, обратитесь к администратору "
            f"({ADMIN_CONTACT}) и отправьте ему ваш ID:\n\n"
            f"Ваш ID: <code>{user_id}</code>"
        )
        return

    await state.set_state(AuthStates.waiting_for_phone)
    await message.answer(
        "👋 <b>Добро пожаловать в генератор tdata!</b>\n\n"
        "Этот бот поможет вам создать архив с папкой <code>tdata</code> для вашего аккаунта Telegram.\n\n"
        "<b>Шаг 1 из 3:</b> Отправьте номер телефона в международном формате.\n"
        "<i>Пример: +380991234567 или +79991234567</i>\n\n"
        "Для отмены в любой момент введите /cancel"
    )


# --- ШАГ 1: ПОЛУЧЕНИЕ НОМЕРА ТЕЛЕФОНА ---


@router.message(AuthStates.waiting_for_phone)
async def process_phone(message: Message, state: FSMContext):
    if not is_authorized(message) or not message.from_user:
        return

    user_id = message.from_user.id
    raw_phone = message.text.strip() if message.text else ""
    clean_phone = "+" + re.sub(r"\D", "", raw_phone)

    if len(clean_phone) < 8:
        await message.answer(
            "⚠️ Некорректный формат номера. Введите номер с кодом страны (например, <code>+79991234567</code>):"
        )
        return

    wait_msg = await message.answer("⏳ Подключаюсь к серверам Telegram и запрашиваю код...")

    temp_dir = f"/tmp/td_{user_id}_{int(time.time())}"
    os.makedirs(temp_dir, exist_ok=True)
    session_path = os.path.join(temp_dir, "account")

    # Используем стандартный API Telegram Desktop из opentele
    client = TelegramClient(session_path, api=API.TelegramDesktop)

    try:
        await client.connect()
        await client.send_code_request(clean_phone)

        active_sessions[user_id] = {
            "client": client,
            "temp_dir": temp_dir,
            "phone": clean_phone,
        }

        await state.set_state(AuthStates.waiting_for_code)
        await wait_msg.edit_text(
            "📩 <b>Шаг 2 из 3: Код подтверждения отправлен!</b>\n\n"
            "Проверьте сообщения в Telegram или SMS и отправьте код сюда.\n\n"
            "⚠️ <b>ВАЖНО:</b> Вводите код <b>через пробел или дефис</b> (например: <code>1 2 3 4 5</code>), "
            "иначе сам Telegram заблокирует отправку кода в чат!"
        )

    except PhoneNumberInvalidError:
        await cleanup_session(user_id)
        shutil.rmtree(temp_dir, ignore_errors=True)
        await wait_msg.edit_text(
            "❌ Указан неверный номер телефона. Проверьте правильность и введите его снова:"
        )
    except FloodWaitError as e:
        await cleanup_session(user_id)
        shutil.rmtree(temp_dir, ignore_errors=True)
        await wait_msg.edit_text(
            f"⏳ Слишком много попыток входа. Telegram просит подождать {e.seconds} сек."
        )
        await state.clear()
    except Exception as e:
        logger.error(f"Ошибка при запросе кода для {user_id}: {e}")
        await cleanup_session(user_id)
        shutil.rmtree(temp_dir, ignore_errors=True)
        await wait_msg.edit_text(
            f"❌ Произошла ошибка при подключении: <code>{e}</code>\nНажмите /start для повтора."
        )
        await state.clear()


# --- ШАГ 2: ПОЛУЧЕНИЕ КОДА ПОДТВЕРЖДЕНИЯ ---


@router.message(AuthStates.waiting_for_code)
async def process_code(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    session_data = active_sessions.get(user_id)

    if not session_data:
        await state.clear()
        await message.answer("⚠️ Время сессии истекло. Нажмите /start, чтобы начать заново.")
        return

    code = re.sub(r"\D", "", message.text or "")
    if not code:
        await message.answer("⚠️ Пожалуйста, введите цифровой код (например: <code>1 2 3 4 5</code>):")
        return

    client: TelegramClient = session_data["client"]
    phone: str = session_data["phone"]

    wait_msg = await message.answer("⏳ Проверяю код...")

    try:
        await client.sign_in(phone=phone, code=code)
        # Если 2FA не включена, сразу переходим к генерации tdata
        await generate_and_send_tdata(message, state, wait_msg)

    except SessionPasswordNeededError:
        await state.set_state(AuthStates.waiting_for_password)
        await wait_msg.edit_text(
            "🔐 <b>Шаг 3 из 3: Двухфакторная аутентификация (2FA)</b>\n\n"
            "На этом аккаунте установлен облачный пароль. Пожалуйста, введите его:"
        )
    except PhoneCodeInvalidError:
        await wait_msg.edit_text(
            "❌ Неверный код подтверждения. Попробуйте ввести его еще раз (через пробел):"
        )
    except PhoneCodeExpiredError:
        await cleanup_session(user_id)
        await state.clear()
        await wait_msg.edit_text(
            "❌ Срок действия кода истек. Нажмите /start и запросите новый код."
        )
    except Exception as e:
        logger.error(f"Ошибка при вводе кода для {user_id}: {e}")
        await cleanup_session(user_id)
        await state.clear()
        await wait_msg.edit_text(
            f"❌ Ошибка авторизации: <code>{e}</code>\nНажмите /start для повтора."
        )


# --- ШАГ 3: ПОЛУЧЕНИЕ ОБЛАЧНОГО ПАРОЛЯ 2FA ---


@router.message(AuthStates.waiting_for_password)
async def process_password(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    session_data = active_sessions.get(user_id)

    if not session_data:
        await state.clear()
        await message.answer("⚠️ Время сессии истекло. Нажмите /start, чтобы начать заново.")
        return

    password = message.text.strip() if message.text else ""
    client: TelegramClient = session_data["client"]

    wait_msg = await message.answer("⏳ Проверяю пароль...")

    try:
        await client.sign_in(password=password)
        await generate_and_send_tdata(message, state, wait_msg)

    except PasswordHashInvalidError:
        await wait_msg.edit_text("❌ Неверный облачный пароль. Попробуйте ввести его еще раз:")
    except Exception as e:
        logger.error(f"Ошибка 2FA для {user_id}: {e}")
        await cleanup_session(user_id)
        await state.clear()
        await wait_msg.edit_text(
            f"❌ Ошибка при вводе пароля: <code>{e}</code>\nНажмите /start для повтора."
        )


# --- ФИНАЛ: КОНВЕРТАЦИЯ В TDATA И ОТПРАВКА ---


async def generate_and_send_tdata(message: Message, state: FSMContext, status_msg: Message):
    if not message.from_user:
        return
    user_id = message.from_user.id
    session_data = active_sessions.get(user_id)
    if not session_data:
        return

    client: TelegramClient = session_data["client"]
    temp_dir: str = session_data["temp_dir"]
    clean_phone = session_data["phone"].replace("+", "")

    await status_msg.edit_text(
        "✅ Авторизация успешна!\n⚙️ Генерирую папку <code>tdata</code> и упаковываю в архив..."
    )

    try:
        tdata_path = os.path.join(temp_dir, "tdata")
        # Конвертируем текущую активную сессию в TDesktop
        tdesk: TDesktop = await client.ToTDesktop(flag=UseCurrentSession)
        tdesk.SaveTData(tdata_path)

        # Упаковываем папку tdata в zip-архив
        archive_base = os.path.join(temp_dir, f"{clean_phone}_tdata")
        zip_path = shutil.make_archive(
            archive_base, "zip", root_dir=temp_dir, base_dir="tdata"
        )

        await status_msg.edit_text("📤 Отправляю архив...")

        document = FSInputFile(zip_path, filename=f"{clean_phone}_tdata.zip")
        await message.answer_document(
            document=document,
            caption=(
                f"🎉 <b>Готово!</b> Ваша <code>tdata</code> для номера <code>+{clean_phone}</code> успешно создана.\n\n"
                "<b>Как использовать:</b>\n"
                "1. Распакуйте архив.\n"
                "2. Поместите папку <code>tdata</code> рядом с файлом <code>Telegram.exe</code>.\n"
                "3. Запустите Telegram Desktop.\n\n"
                "Чтобы создать еще одну tdata, нажмите /start"
            ),
        )
        await status_msg.delete()

    except Exception as e:
        logger.error(f"Ошибка конвертации tdata для {user_id}: {e}")
        await status_msg.edit_text(f"❌ Ошибка при создании tdata: <code>{e}</code>")
    finally:
        await state.clear()
        await cleanup_session(user_id)


# --- ОБРАБОТКА ВСЕХ ОСТАЛЬНЫХ СООБЩЕНИЙ ---


@router.message()
async def fallback_handler(message: Message):
    if not message.from_user:
        return
    if not is_authorized(message):
        await message.answer(
            "⛔️ <b>Доступ запрещен.</b>\n\n"
            f"Обратитесь к {ADMIN_CONTACT} для активации доступа.\n"
            f"Ваш ID: <code>{message.from_user.id}</code>"
        )
    else:
        await message.answer(
            "ℹ️ Чтобы начать создание <code>tdata</code>, отправьте команду /start"
        )


async def main():
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.include_router(router)

    logger.info("Бот запущен и готов к работе...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())

