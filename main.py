import asyncio
import json
import logging
import os
import re
import shutil
import sys
import time
from typing import Any, Dict, Optional

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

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
# {user_id: {"client": client, "temp_dir": path, "phone": phone, "format": str, "2fa": Optional[str]}}
active_sessions: Dict[int, Dict[str, Any]] = {}

router = Router()


class AuthStates(StatesGroup):
    choosing_format = State()
    waiting_for_phone = State()
    waiting_for_code = State()
    waiting_for_password = State()


# --- КЛАВИАТУРЫ ---


def get_format_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📁 TDATA (Telegram Desktop)", callback_data="fmt_tdata"
                )
            ],
            [
                InlineKeyboardButton(
                    text="📄 .session + .json", callback_data="fmt_session"
                )
            ],
            [
                InlineKeyboardButton(
                    text="📦 Оба формата сразу", callback_data="fmt_both"
                )
            ],
        ]
    )


def get_cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="❌ Отменить и начать заново", callback_data="cancel_action"
                )
            ]
        ]
    )


# --- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ---


def is_user_allowed(user_id: int, username: Optional[str]) -> bool:
    """Проверяет, есть ли у пользователя доступ к боту."""
    if user_id == OWNER_ID:
        return True
    if user_id in allowed_ids:
        return True
    if username and username.lower() in allowed_usernames:
        allowed_ids.add(user_id)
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


async def enter_menu_mode(state: FSMContext):
    """Возвращает пользователя в режим выбора формата (активирует кнопки fmt_)."""
    await state.set_state(AuthStates.choosing_format)


# --- КОМАНДЫ АДМИНИСТРАТОРА (/license) ---


@router.message(Command("license"))
async def cmd_license(message: Message):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return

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


# --- ОТМЕНА ДЕЙСТВИЯ (КНОПКА И КОМАНДА) ---


@router.callback_query(F.data == "cancel_action")
async def process_cancel_callback(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    await state.clear()
    await cleanup_session(user_id)
    await enter_menu_mode(state)

    try:
        if callback.message:
            await callback.message.edit_text(
                "❌ Операция отменена, временные данные очищены.\n\n"
                "👋 <b>Добро пожаловать в конвертер аккаунтов Telegram!</b>\n\n"
                "Выберите, в каком формате вы хотите получить ваш аккаунт после входа:",
                reply_markup=get_format_keyboard()
            )
    except Exception:
        pass  # Игнорируем ошибку, если сообщение было удалено пользователем вручную

    await callback.answer("Операция отменена")


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    await state.clear()
    await cleanup_session(user_id)

    if is_user_allowed(user_id, message.from_user.username):
        await enter_menu_mode(state)
        await message.answer(
            "❌ Операция отменена, временные данные очищены.\n\n"
            "👋 <b>Добро пожаловать в конвертер аккаунтов Telegram!</b>\n\n"
            "Выберите, в каком формате вы хотите получить ваш аккаунт после входа:",
            reply_markup=get_format_keyboard()
        )
    else:
        await message.answer("❌ Операция отменена.")


# --- СТАРТ И ВЫБОР ФОРМАТА ---


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    await state.clear()
    await cleanup_session(user_id)

    if not is_user_allowed(user_id, message.from_user.username):
        await message.answer(
            "⛔️ <b>У вас нет доступа к этому боту.</b>\n\n"
            "Чтобы получить разрешение на работу с ботом, обратитесь к администратору "
            f"({ADMIN_CONTACT}) и отправьте ему ваш ID:\n\n"
            f"Ваш ID: <code>{user_id}</code>"
        )
        return

    await enter_menu_mode(state)
    await message.answer(
        "👋 <b>Добро пожаловать в конвертер аккаунтов Telegram!</b>\n\n"
        "Выберите, в каком формате вы хотите получить ваш аккаунт после входа:",
        reply_markup=get_format_keyboard(),
    )


@router.callback_query(AuthStates.choosing_format, F.data.startswith("fmt_"))
async def process_format_choice(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return

    user_id = callback.from_user.id
    if not is_user_allowed(user_id, callback.from_user.username):
        await callback.answer("⛔️ У вас нет доступа.", show_alert=True)
        return

    chosen_format = callback.data.replace("fmt_", "")  # tdata, session или both
    format_names = {
        "tdata": "📁 TDATA (Telegram Desktop)",
        "session": "📄 .session + .json",
        "both": "📦 Оба формата (TDATA + .session/.json)",
    }

    await state.update_data(chosen_format=chosen_format)
    await state.set_state(AuthStates.waiting_for_phone)

    text = (
        f"✅ Выбран формат: <b>{format_names[chosen_format]}</b>\n\n"
        "<b>Шаг 1 из 3:</b> Отправьте номер телефона в международном формате.\n"
        "<i>Пример: +380991234567 или +79991234567</i>\n\n"
        "Если вы ошиблись или хотите выбрать другой формат, нажмите кнопку ниже:"
    )

    # Если кнопка была нажата под сообщением с файлом (документом)
    if callback.message.document:
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.answer(text, reply_markup=get_cancel_keyboard())
    else:
        await callback.message.edit_text(text, reply_markup=get_cancel_keyboard())

    await callback.answer()

# --- ШАГ 1: ПОЛУЧЕНИЕ НОМЕРА ТЕЛЕФОНА ---


@router.message(AuthStates.waiting_for_phone)
async def process_phone(message: Message, state: FSMContext):
    if not message.from_user or not is_user_allowed(
        message.from_user.id, message.from_user.username
    ):
        return

    user_id = message.from_user.id
    raw_phone = message.text.strip() if message.text else ""
    clean_phone = "+" + re.sub(r"\D", "", raw_phone)
    digits_phone = clean_phone.replace("+", "")

    if len(clean_phone) < 8:
        await message.answer(
            "⚠️ Некорректный формат номера. Введите номер с кодом страны (например, <code>+79991234567</code>):",
            reply_markup=get_cancel_keyboard()
        )
        return

    state_data = await state.get_data()
    chosen_format = state_data.get("chosen_format", "tdata")

    wait_msg = await message.answer("⏳ Подключаюсь к серверам Telegram и запрашиваю код...")

    temp_dir = f"/tmp/td_{user_id}_{int(time.time())}"
    os.makedirs(temp_dir, exist_ok=True)
    # Имя файла сессии совпадает с номером телефона (удобно для .session + .json)
    session_path = os.path.join(temp_dir, digits_phone)

    # Используем стандартный API Telegram Desktop из opentele
    client = TelegramClient(session_path, api=API.TelegramDesktop)

    try:
        await client.connect()
        sent_code = await client.send_code_request(clean_phone)

        active_sessions[user_id] = {
            "client": client,
            "temp_dir": temp_dir,
            "phone": clean_phone,
            "phone_code_hash": sent_code.phone_code_hash,
            "format": chosen_format,
            "2fa": None,
        }

        await state.set_state(AuthStates.waiting_for_code)
        await wait_msg.edit_text(
            "📩 <b>Шаг 2 из 3: Код подтверждения отправлен!</b>\n\n"
            "Проверьте сообщения в Telegram или SMS и отправьте код сюда.\n\n"
            "⚠️ <b>ВАЖНО:</b> Вводите код <b>через пробел или дефис</b> (например: <code>1 2 3 4 5</code>), "
            "иначе сам Telegram заблокирует отправку кода в чат!\n\n"
            "Если код не пришел или вы ввели номер неправильно, нажмите кнопку ниже:",
            reply_markup=get_cancel_keyboard()
        )

    except PhoneNumberInvalidError:
        await cleanup_session(user_id)
        await wait_msg.edit_text(
            "❌ Указан неверный номер телефона. Проверьте правильность и введите его снова, или нажмите кнопку ниже:",
            reply_markup=get_cancel_keyboard()
        )
    except FloodWaitError as e:
        await cleanup_session(user_id)
        await state.clear()
        await wait_msg.edit_text(
            f"⏳ Слишком много попыток входа. Telegram просит подождать {e.seconds} сек.\n\n"
            "Вы можете начать заново позже, нажав кнопку ниже:",
            reply_markup=get_cancel_keyboard()
        )
    except Exception as e:
        logger.error(f"Ошибка при запросе кода для {user_id}: {e}")
        await cleanup_session(user_id)
        await state.clear()
        await wait_msg.edit_text(
            f"❌ Произошла ошибка при подключении: <code>{e}</code>\n\n"
            "Попробуйте начать заново, нажав кнопку ниже:",
            reply_markup=get_cancel_keyboard()
        )

WORDS_TO_DIGITS = {
    "ноль": "0", "один": "1", "два": "2", "три": "3", "четыре": "4",
    "пять": "5", "шесть": "6", "семь": "7", "восемь": "8", "девять": "9"
}

def extract_code(text: str) -> str:
    text = text.lower()
    for word, digit in WORDS_TO_DIGITS.items():
        text = text.replace(word, digit)
    return re.sub(r"\D", "", text)
    
# --- ШАГ 2: ПОЛУЧЕНИЕ КОДА ПОДТВЕРЖДЕНИЯ ---


@router.message(AuthStates.waiting_for_phone)
async def process_phone(message: Message, state: FSMContext):
    if not message.from_user or not is_user_allowed(
        message.from_user.id, message.from_user.username
    ):
        return

    user_id = message.from_user.id
    raw_phone = message.text.strip() if message.text else ""
    clean_phone = "+" + re.sub(r"\D", "", raw_phone)
    digits_phone = clean_phone.replace("+", "")

    if len(clean_phone) < 8:
        await message.answer(
            "⚠️ Некорректный формат номера. Введите номер с кодом страны (например, <code>+79991234567</code>):",
            reply_markup=get_cancel_keyboard()
        )
        return

    state_data = await state.get_data()
    chosen_format = state_data.get("chosen_format", "tdata")

    wait_msg = await message.answer("⏳ Подключаюсь к серверам Telegram и запрашиваю код...")

    temp_dir = f"/tmp/td_{user_id}_{int(time.time())}"
    os.makedirs(temp_dir, exist_ok=True)
    session_path = os.path.join(temp_dir, digits_phone)

    # Используем свежие параметры устройства поверх API.TelegramDesktop
    api_params = API.TelegramDesktop.Generate()
    api_params.app_version = "5.8.3 x64"
    api_params.system_version = "Windows 11"

    client = TelegramClient(session_path, api=api_params)

    try:
        await client.connect()
        sent_code = await client.send_code_request(clean_phone)

        active_sessions[user_id] = {
            "client": client,
            "temp_dir": temp_dir,
            "phone": clean_phone,
            "phone_code_hash": sent_code.phone_code_hash,  # Сохраняем хеш!
            "format": chosen_format,
            "2fa": None,
        }

        await state.set_state(AuthStates.waiting_for_code)
        await wait_msg.edit_text(
            "📩 <b>Шаг 2 из 3: Код подтверждения отправлен!</b>\n\n"
            "Проверьте сообщения в Telegram или SMS и отправьте код сюда.\n\n"
            "⚠️ <b>ВАЖНО:</b> Чтобы Telegram не заблокировал код, вводите его <b>через пробел</b> "
            "(<code>1 2 3 4 5</code>) или <b>словами</b> (<code>один два три четыре пять</code>):",
            reply_markup=get_cancel_keyboard()
        )

    except Exception as e:
        logger.error(f"Ошибка при запросе кода для {user_id}: {e}")
        await cleanup_session(user_id)
        await state.clear()
        await wait_msg.edit_text(
            f"❌ Ошибка при запросе кода: <code>{e}</code>",
            reply_markup=get_cancel_keyboard()
        )


@router.message(AuthStates.waiting_for_code)
async def process_code(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    session_data = active_sessions.get(user_id)

    if not session_data:
        await state.clear()
        await message.answer("⚠️ Сессия истекла. Нажмите /start")
        return

    code = extract_code(message.text or "")
    if not code:
        await message.answer(
            "⚠️ Не удалось распознать цифры. Введите код через пробел или словами:",
            reply_markup=get_cancel_keyboard()
        )
        return

    client: TelegramClient = session_data["client"]
    phone: str = session_data["phone"]
    phone_code_hash = session_data.get("phone_code_hash")


    wait_msg = await message.answer("⏳ Проверяю код...")

    try:
        # Обязательно передаем phone_code_hash!
        await client.sign_in(phone=phone, code=code, phone_code_hash=phone_code_hash)
        await generate_and_send_files(message, state, wait_msg)

    except SessionPasswordNeededError:
        await state.set_state(AuthStates.waiting_for_password)
        await wait_msg.edit_text(
            "🔐 <b>Шаг 3 из 3:</b> Введите облачный пароль (2FA):",
            reply_markup=get_cancel_keyboard()
        )
    except PhoneCodeInvalidError:
        await wait_msg.edit_text(
            "❌ Неверный код. Попробуйте ввести его еще раз:",
            reply_markup=get_cancel_keyboard()
        )
    except PhoneCodeExpiredError:
        await cleanup_session(user_id)
        await state.clear()
        await wait_msg.edit_text(
            "❌ <b>Telegram аннулировал код!</b>\n\n"
            "Это происходит, если вы ввели код обычными цифрами с того же аккаунта, куда он пришел.\n"
            "Нажмите /start и в следующий раз введите код <b>словами</b> (например: <code>пять два ноль один четыре</code>).",
            reply_markup=get_cancel_keyboard()
        )
    except Exception as e:
        logger.error(f"Ошибка при вводе кода для {user_id}: {e}")
        await cleanup_session(user_id)
        await state.clear()
        await wait_msg.edit_text(
            f"❌ Ошибка авторизации: <code>{e}</code>",
            reply_markup=get_cancel_keyboard()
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
        await enter_menu_mode(state)
        await message.answer(
            "⚠️ Время сессии истекло или операция была отменена. Начните заново:",
            reply_markup=get_format_keyboard()
        )
        return

    password = message.text.strip() if message.text else ""
    client: TelegramClient = session_data["client"]

    wait_msg = await message.answer("⏳ Проверяю пароль...")

    try:
        await client.sign_in(password=password)
        session_data["2fa"] = password
        await generate_and_send_files(message, state, wait_msg)

    except PasswordHashInvalidError:
        await wait_msg.edit_text(
            "❌ Неверный облачный пароль. Попробуйте ввести его еще раз или отмените операцию:",
            reply_markup=get_cancel_keyboard()
        )
    except Exception as e:
        logger.error(f"Ошибка 2FA для {user_id}: {e}")
        await cleanup_session(user_id)
        await state.clear()
        await wait_msg.edit_text(
            f"❌ Ошибка при вводе пароля: <code>{e}</code>\n\n"
            "Попробуйте начать заново, нажав кнопку ниже:",
            reply_markup=get_cancel_keyboard()
        )


# --- ФИНАЛ: ГЕНЕРАЦИЯ ВЫБРАННОГО ФОРМАТА И ОТПРАВКА ---


async def generate_and_send_files(message: Message, state: FSMContext, status_msg: Message):
    if not message.from_user:
        return
    user_id = message.from_user.id
    session_data = active_sessions.get(user_id)
    if not session_data:
        return

    client: TelegramClient = session_data["client"]
    temp_dir: str = session_data["temp_dir"]
    clean_phone = session_data["phone"].replace("+", "")
    chosen_format: str = session_data.get("format", "tdata")
    two_fa_password: Optional[str] = session_data.get("2fa")

    await status_msg.edit_text("✅ Авторизация успешна!\n⚙️ Подготавливаю файлы...")

    try:
        # 1. Если нужен .session + .json (или оба формата)
        if chosen_format in ("session", "both"):
            me = await client.get_me()

            json_data = {
                "session_file": clean_phone,
                "phone": clean_phone,
                "register_time": int(me.date.timestamp()) if getattr(me, "date", None) else None,
                "app_id": API.TelegramDesktop.api_id,
                "app_hash": API.TelegramDesktop.api_hash,
                "sdk": API.TelegramDesktop.system_version,
                "app_version": API.TelegramDesktop.app_version,
                "device": API.TelegramDesktop.device_model,
                "lang_pack": "tdesktop",
                "system_lang_pack": API.TelegramDesktop.system_lang_code,
                "lang_code": API.TelegramDesktop.lang_code,
                "twoFA": two_fa_password,
                "user_id": me.id,
                "first_name": me.first_name,
                "last_name": me.last_name,
                "username": me.username,
                "proxy": None,
            }

            json_path = os.path.join(temp_dir, f"{clean_phone}.json")
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(json_data, f, ensure_ascii=False, indent=4)

        # 2. Если нужен TDATA (или оба формата)
        if chosen_format in ("tdata", "both"):
            tdata_path = os.path.join(temp_dir, "tdata")
            tdesk: TDesktop = await client.ToTDesktop(flag=UseCurrentSession)
            tdesk.SaveTData(tdata_path)

        # Отключаем клиента, чтобы файл .session корректно сохранился и освободился
        await client.disconnect()

        await status_msg.edit_text("📤 Отправляю файлы...")

        # Отправка в зависимости от выбранного формата
        if chosen_format == "tdata":
            archive_base = os.path.join(temp_dir, f"{clean_phone}_tdata")
            zip_path = shutil.make_archive(
                archive_base, "zip", root_dir=temp_dir, base_dir="tdata"
            )
            await message.answer_document(
                document=FSInputFile(zip_path, filename=f"{clean_phone}_tdata.zip"),
                caption=(
                    f"🎉 <b>Готово!</b> Архив <code>tdata</code> для номера <code>+{clean_phone}</code>.\n\n"
                    "Чтобы создать еще один, нажмите кнопку ниже:"
                ),
                reply_markup=get_format_keyboard()
            )

        elif chosen_format == "session":
            session_file = os.path.join(temp_dir, f"{clean_phone}.session")
            json_file = os.path.join(temp_dir, f"{clean_phone}.json")

            await message.answer_document(
                document=FSInputFile(session_file, filename=f"{clean_phone}.session")
            )
            await message.answer_document(
                document=FSInputFile(json_file, filename=f"{clean_phone}.json"),
                caption=(
                    f"🎉 <b>Готово!</b> Файлы <code>.session</code> и <code>.json</code> для номера <code>+{clean_phone}</code>.\n\n"
                    "Чтобы создать еще один, нажмите кнопку ниже:"
                ),
                reply_markup=get_format_keyboard()
            )

        elif chosen_format == "both":
            # Упаковываем всё содержимое temp_dir (и папку tdata, и .session + .json) в один общий архив
            archive_base = os.path.join("/tmp", f"{clean_phone}_full_{int(time.time())}")
            zip_path = shutil.make_archive(archive_base, "zip", root_dir=temp_dir)
            try:
                await message.answer_document(
                    document=FSInputFile(zip_path, filename=f"{clean_phone}_tdata_and_session.zip"),
                    caption=(
                        f"🎉 <b>Готово!</b> Внутри архива находятся папка <code>tdata</code>, а также файлы "
                        f"<code>{clean_phone}.session</code> и <code>{clean_phone}.json</code>.\n\n"
                        "Чтобы создать еще один, нажмите кнопку ниже:"
                    ),
                    reply_markup=get_format_keyboard()
                )
            finally:
                if os.path.exists(zip_path):
                    os.remove(zip_path)

        await status_msg.delete()

    except Exception as e:
        logger.error(f"Ошибка генерации файлов для {user_id}: {e}")
        await status_msg.edit_text(
            f"❌ Ошибка при создании файлов: <code>{e}</code>\n\n"
            "Попробуйте начать заново:",
            reply_markup=get_format_keyboard()
        )
    finally:
        await cleanup_session(user_id)
        await enter_menu_mode(state)


# --- ОБРАБОТКА ВСЕХ ОСТАЛЬНЫХ СООБЩЕНИЙ ---


@router.message()
async def fallback_handler(message: Message):
    if not message.from_user:
        return
    if not is_user_allowed(message.from_user.id, message.from_user.username):
        await message.answer(
            "⛔️ <b>Доступ запрещен.</b>\n\n"
            f"Обратитесь к {ADMIN_CONTACT} для активации доступа.\n"
            f"Ваш ID: <code>{message.from_user.id}</code>"
        )
    else:
        await message.answer(
            "ℹ️ Чтобы выбрать формат и начать работу, нажмите кнопку ниже:",
            reply_markup=get_format_keyboard()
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
