import asyncio
import calendar
import html
import io
import json
import logging
import os
import re
import shutil
import sys
import time
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    Message,
)

from opentele.api import API, UseCurrentSession
from opentele.td import TDesktop
from opentele.tl import TelegramClient
from telethon import errors as telethon_errors
from telethon.errors import (
    FloodWaitError,
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    SessionPasswordNeededError,
)
from telethon.tl.functions.auth import ResendCodeRequest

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
DATA_DIR = os.getenv("DATA_DIR", "data")
DB_FILE = os.path.join(DATA_DIR, "licenses.json")
TICKETS_FILE = os.path.join(DATA_DIR, "tickets.json")
PROXY_URL = os.getenv("PROXY_URL", "").strip()

if not BOT_TOKEN or not OWNER_ID:
    logger.critical("Не заданы переменные окружения BOT_TOKEN или OWNER_ID!")
    sys.exit(1)

# Хранилище лицензий: список словарей вида:
# {
#   "user_id": Optional[int],
#   "username": Optional[str],          # в нижнем регистре, без @
#   "granted_at": float,                # Unix timestamp выдачи/последнего продления
#   "expires_at": Optional[float],      # Unix timestamp окончания безлимитной подписки (None если только лимитные конвертации)
#   "duration_label": str,              # Например, "1m", "9m"
#   "notified_expired": bool,           # Отправлялось ли уведомление об истечении подписки
#   "quota_remaining": int,             # Остаток лимитных конвертаций
#   "quota_expires_at": Optional[float],# Срок сгорания лимитных конвертаций (None = бессрочно)
#   "quota_duration_label": str,        # Например, "2h", "3d"
#   "notified_quota_expired": bool,     # Отправлялось ли уведомление о сгорании конвертаций по времени
#   "notified_quota_exhausted": bool,   # Отправлялось ли уведомление о полном исчерпании конвертаций
#   "ever_had_quota": bool,             # Были ли когда-либо выданы лимитные конвертации
#   "converted_count": int,             # Сколько всего файлов/аккаунтов сконвертировано пользователем
# }
licenses_db: List[Dict[str, Any]] = []

# Хранилище тикетов поддержки:
tickets_db: Dict[str, Any] = {"next_id": 1, "tickets": []}

# Временное хранилище активных клиентов Telethon:
# {user_id: {"client": client, "temp_dir": path, "phone": phone, "format": str, "2fa": Optional[str], "api": ...}}
active_sessions: Dict[int, Dict[str, Any]] = {}

# Временное хранилище конвертера файлов:
# {user_id: {"temp_dir": str, "session_path": Optional[str], "json_path": Optional[str], ...}}
convert_sessions: Dict[int, Dict[str, Any]] = {}

router = Router()


class AuthStates(StatesGroup):
    choosing_format = State()
    waiting_for_phone = State()
    waiting_for_code = State()
    waiting_for_qr = State()
    waiting_for_password = State()


class ConvertStates(StatesGroup):
    choosing_direction = State()
    waiting_for_session_files = State()
    waiting_for_tdata_zip = State()
    choosing_tdata_account = State()


class AdminStates(StatesGroup):
    waiting_for_db_zip = State()
    waiting_lic_add_target = State()
    waiting_lic_add_duration = State()
    waiting_lic_amount_target = State()
    waiting_lic_amount_count = State()
    waiting_lic_amount_duration = State()
    waiting_lic_del_target = State()


class SupportStates(StatesGroup):
    in_ticket = State()
    owner_replying = State()


# --- РАБОТА С ВРЕМЕНЕМ И БАЗОЙ ДАННЫХ ЛИЦЕНЗИЙ ---


def add_months_to_timestamp(base_ts: float, months: int) -> float:
    """Прибавляет точное количество календарных месяцев к UTC-timestamp."""
    dt = datetime.fromtimestamp(base_ts, tz=timezone.utc)
    total_months = (dt.year * 12 + (dt.month - 1)) + months
    target_year = total_months // 12
    target_month = (total_months % 12) + 1
    max_day = calendar.monthrange(target_year, target_month)[1]
    target_day = min(dt.day, max_day)
    new_dt = dt.replace(year=target_year, month=target_month, day=target_day)
    return new_dt.timestamp()


def parse_duration(duration_str: str, base_ts: Optional[float] = None) -> Tuple[Optional[float], Optional[str]]:
    """
    Парсит длительность (1m, 9m, 14d, 2w, 12h, 30min, 1y и т.д.).
    Возвращает (new_expires_at, normalized_label) или (None, None) при ошибке.
    """
    raw = duration_str.strip().lower()
    match = re.fullmatch(r"(\d+)\s*([a-zа-яё]+)", raw)
    if not match:
        return None, None

    amount = int(match.group(1))
    unit = match.group(2)
    if amount <= 0:
        return None, None

    now = base_ts if base_ts is not None else time.time()

    if unit in ("m", "mo", "mon", "month", "months", "м", "мес", "месяц", "месяца", "месяцев"):
        return add_months_to_timestamp(now, amount), f"{amount}m"
    if unit in ("d", "day", "days", "д", "дн", "день", "дня", "дней"):
        return now + amount * 86400, f"{amount}d"
    if unit in ("w", "week", "weeks", "н", "нед", "неделя", "недели", "недель"):
        return now + amount * 7 * 86400, f"{amount}w"
    if unit in ("h", "hr", "hour", "hours", "ч", "час", "часа", "часов"):
        return now + amount * 3600, f"{amount}h"
    if unit in ("min", "mins", "minute", "minutes", "мин", "минута", "минуты", "минут"):
        return now + amount * 60, f"{amount}min"
    if unit in ("y", "yr", "year", "years", "г", "год", "года", "лет"):
        return add_months_to_timestamp(now, amount * 12), f"{amount}y"

    return None, None


def format_timestamp(ts: float) -> str:
    """Форматирует Unix timestamp в читаемую дату UTC."""
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%d.%m.%Y %H:%M UTC")


def format_remaining(seconds: float) -> str:
    """Форматирует оставшееся время до окончания лицензии."""
    if seconds <= 0:
        return "истекла"

    total_seconds = int(seconds)
    days, rem = divmod(total_seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)

    parts = []
    if days > 0:
        parts.append(f"{days} дн.")
    if hours > 0:
        parts.append(f"{hours} ч.")
    if minutes > 0 and days == 0:
        parts.append(f"{minutes} мин.")
    if not parts:
        parts.append(f"{secs} сек.")
    return " ".join(parts)


def has_active_subscription(rec: Dict[str, Any], now: Optional[float] = None) -> bool:
    ts = now if now is not None else time.time()
    exp = rec.get("expires_at")
    return exp is not None and exp > ts


def has_active_quota(rec: Dict[str, Any], now: Optional[float] = None) -> bool:
    ts = now if now is not None else time.time()
    rem = int(rec.get("quota_remaining") or 0)
    if rem <= 0:
        return False
    q_exp = rec.get("quota_expires_at")
    return q_exp is None or q_exp > ts


def is_record_active(rec: Dict[str, Any], now: Optional[float] = None) -> bool:
    return has_active_subscription(rec, now) or has_active_quota(rec, now)


def build_export_payload() -> Dict[str, Any]:
    """Формирует структуру базы данных с актуальным остатком времени, лимитами и статистикой конвертаций."""
    now = time.time()
    exported_records = []
    for rec in licenses_db:
        exp = rec.get("expires_at")
        q_exp = rec.get("quota_expires_at")
        sub_active = has_active_subscription(rec, now)
        quota_active = has_active_quota(rec, now)
        is_active = sub_active or quota_active

        remaining = max(0, int(exp - now)) if exp is not None else 0
        q_remaining_sec = max(0, int(q_exp - now)) if q_exp is not None else None

        exported_records.append(
            {
                "user_id": rec.get("user_id"),
                "username": rec.get("username"),
                "granted_at": rec.get("granted_at"),
                "granted_at_utc": format_timestamp(rec["granted_at"]) if rec.get("granted_at") else None,
                "expires_at": exp,
                "expires_at_utc": format_timestamp(exp) if exp is not None else None,
                "remaining_seconds": remaining if exp is not None else None,
                "remaining_human": format_remaining(exp - now) if exp is not None else "нет подписки",
                "status": "active" if is_active else "expired",
                "duration_label": rec.get("duration_label", ""),
                "notified_expired": bool(rec.get("notified_expired", False)),
                "quota_remaining": int(rec.get("quota_remaining") or 0),
                "quota_expires_at": q_exp,
                "quota_expires_at_utc": format_timestamp(q_exp) if q_exp is not None else None,
                "quota_remaining_seconds": q_remaining_sec,
                "quota_duration_label": rec.get("quota_duration_label", ""),
                "notified_quota_expired": bool(rec.get("notified_quota_expired", False)),
                "notified_quota_exhausted": bool(rec.get("notified_quota_exhausted", False)),
                "quota_burned": bool(rec.get("quota_burned", False)),
                "ever_had_quota": bool(rec.get("ever_had_quota", False)),
                "converted_count": int(rec.get("converted_count") or 0),
            }
        )

    return {
        "version": 2,
        "exported_at": now,
        "exported_at_utc": format_timestamp(now),
        "licenses": exported_records,
    }


def save_licenses_db() -> None:
    """Атомарно сохраняет локальную базу лицензий на диск."""
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = f"{DB_FILE}.tmp"
    payload = build_export_payload()
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, DB_FILE)


def parse_and_validate_db_data(raw_data: Any) -> List[Dict[str, Any]]:
    """Проверяет и нормализует загруженные записи лицензий (совместимо с v1 и v2)."""
    if isinstance(raw_data, dict):
        items = raw_data.get("licenses")
    elif isinstance(raw_data, list):
        items = raw_data
    else:
        raise ValueError("Некорректная структура JSON: ожидается объект с полем 'licenses'.")

    if not isinstance(items, list):
        raise ValueError("Поле 'licenses' должно быть списком.")

    now = time.time()
    exported_at = raw_data.get("exported_at") if isinstance(raw_data, dict) else None
    normalized: List[Dict[str, Any]] = []

    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"Запись #{idx + 1} не является объектом.")

        raw_uid = item.get("user_id")
        uid: Optional[int] = None
        if raw_uid is not None:
            if isinstance(raw_uid, bool) or not str(raw_uid).isdigit():
                raise ValueError(f"Некорректный user_id в записи #{idx + 1}.")
            uid = int(raw_uid)

        raw_uname = item.get("username")
        uname: Optional[str] = None
        if raw_uname is not None and str(raw_uname).strip():
            uname = str(raw_uname).strip().lstrip("@").lower()

        if uid is None and uname is None:
            raise ValueError(f"В записи #{idx + 1} отсутствуют и user_id, и username.")

        expires_at = item.get("expires_at")
        if expires_at is None and item.get("remaining_seconds") is not None:
            rem = float(item["remaining_seconds"])
            base = float(exported_at) if exported_at is not None else now
            expires_at = base + rem

        quota_remaining = int(item.get("quota_remaining") or 0)
        quota_expires_at_raw = item.get("quota_expires_at")
        if quota_expires_at_raw is None and item.get("quota_remaining_seconds") is not None:
            q_rem_s = float(item["quota_remaining_seconds"])
            base = float(exported_at) if exported_at is not None else now
            quota_expires_at_raw = base + q_rem_s

        quota_expires_ts = float(quota_expires_at_raw) if quota_expires_at_raw is not None else None
        ever_had_quota = bool(
            item.get("ever_had_quota", quota_remaining > 0 or quota_expires_ts is not None)
        )

        if expires_at is None and not ever_had_quota:
            raise ValueError(f"В записи #{idx + 1} отсутствуют expires_at и параметры лимита.")

        expires_ts = float(expires_at) if expires_at is not None else None
        granted_ts = float(item.get("granted_at") or now)

        normalized.append(
            {
                "user_id": uid,
                "username": uname,
                "granted_at": granted_ts,
                "expires_at": expires_ts,
                "duration_label": str(item.get("duration_label") or ""),
                "notified_expired": bool(item.get("notified_expired", False)),
                "quota_remaining": max(0, quota_remaining),
                "quota_expires_at": quota_expires_ts,
                "quota_duration_label": str(item.get("quota_duration_label") or ""),
                "notified_quota_expired": bool(item.get("notified_quota_expired", False)),
                "notified_quota_exhausted": bool(item.get("notified_quota_exhausted", False)),
                "quota_burned": bool(item.get("quota_burned", False)),
                "ever_had_quota": ever_had_quota,
                "converted_count": max(0, int(item.get("converted_count") or 0)),
            }
        )

    return normalized


def load_licenses_db() -> None:
    """Загружает локальную базу лицензий с диска при старте."""
    global licenses_db
    if not os.path.exists(DB_FILE):
        licenses_db = []
        return

    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        licenses_db = parse_and_validate_db_data(data)
        logger.info(f"Загружено лицензий из локальной БД: {len(licenses_db)}")
    except Exception as e:
        logger.error(f"Ошибка загрузки базы лицензий {DB_FILE}: {e}")
        licenses_db = []


def find_license_record(
    user_id: Optional[int] = None, username: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """Ищет запись лицензии по user_id или username."""
    clean_uname = username.lstrip("@").lower() if username else None

    if user_id is not None:
        for rec in licenses_db:
            if rec.get("user_id") == user_id:
                return rec

    if clean_uname:
        for rec in licenses_db:
            if rec.get("username") == clean_uname:
                return rec

    return None


def bind_user_identity(
    record: Dict[str, Any], user_id: int, username: Optional[str]
) -> None:
    """
    Привязывает user_id и актуальный username к записи лицензии,
    объединяя дубликаты, если пользователь ранее был добавлен и по ID, и по @username.
    """
    changed = False
    clean_uname = username.lstrip("@").lower() if username else None

    # Если у пользователя была отдельная запись по user_id, объединяем с найденной по username
    if record.get("user_id") is None:
        existing_by_id = find_license_record(user_id=user_id, username=None)
        if existing_by_id and existing_by_id is not record:
            exp_cur = record.get("expires_at")
            exp_other = existing_by_id.get("expires_at")
            if exp_other is not None and (exp_cur is None or exp_other > exp_cur):
                record["expires_at"] = exp_other
                record["granted_at"] = existing_by_id.get("granted_at", record.get("granted_at"))
                record["duration_label"] = existing_by_id.get("duration_label", "")
                record["notified_expired"] = existing_by_id.get("notified_expired", False)

            record["converted_count"] = int(record.get("converted_count") or 0) + int(
                existing_by_id.get("converted_count") or 0
            )

            other_q = int(existing_by_id.get("quota_remaining") or 0)
            if other_q > 0 and has_active_quota(existing_by_id):
                record["quota_remaining"] = int(record.get("quota_remaining") or 0) + other_q
                record["ever_had_quota"] = True
                other_q_exp = existing_by_id.get("quota_expires_at")
                cur_q_exp = record.get("quota_expires_at")
                if other_q_exp is not None and (cur_q_exp is None or other_q_exp > cur_q_exp):
                    record["quota_expires_at"] = other_q_exp
                    record["quota_duration_label"] = existing_by_id.get("quota_duration_label", "")
                record["notified_quota_expired"] = False
                record["notified_quota_exhausted"] = False
                record["quota_burned"] = False

            licenses_db.remove(existing_by_id)
        record["user_id"] = user_id
        changed = True

    if clean_uname and record.get("username") != clean_uname:
        record["username"] = clean_uname
        changed = True

    if changed:
        save_licenses_db()


def get_user_access_status(
    user_id: int, username: Optional[str]
) -> Tuple[str, Optional[Dict[str, Any]]]:
    """
    Проверяет статус доступа пользователя:
    - "owner"           — владелец бота
    - "active"          — есть активная подписка или активные лимитные конвертации
    - "quota_expired"   — неиспользованные лимитные конвертации сгорели по времени
    - "quota_exhausted" — все выданные лимитные конвертации использованы (0 осталось)
    - "expired"         — временная подписка истекла
    - "none"            — лицензии никогда не было
    """
    if user_id == OWNER_ID:
        return "owner", None

    record = find_license_record(user_id=user_id, username=username)
    if not record:
        return "none", None

    bind_user_identity(record, user_id, username)
    now = time.time()

    if has_active_subscription(record, now) or has_active_quota(record, now):
        return "active", record

    q_exp = record.get("quota_expires_at")
    q_rem = int(record.get("quota_remaining") or 0)
    ever_q = bool(record.get("ever_had_quota", False))

    if ever_q and q_exp is not None and q_exp <= now and (
        q_rem > 0 or record.get("quota_burned") or record.get("notified_quota_expired")
    ):
        if q_rem > 0 or not record.get("quota_burned"):
            record["quota_remaining"] = 0
            record["quota_burned"] = True
            save_licenses_db()
        return "quota_expired", record

    if ever_q and q_rem <= 0:
        return "quota_exhausted", record

    if record.get("expires_at") is not None and record["expires_at"] <= now:
        return "expired", record

    return "none", None


def is_user_allowed(user_id: int, username: Optional[str]) -> bool:
    """Проверяет, есть ли у пользователя активный доступ к боту."""
    status, _ = get_user_access_status(user_id, username)
    return status in ("owner", "active")


def format_target_label(rec: Dict[str, Any]) -> str:
    """Форматирует отображение пользователя в списке лицензий."""
    uid = rec.get("user_id")
    uname = rec.get("username")
    if uid is not None and uname:
        return f"<code>{uid}</code> (@{html.escape(uname)})"
    if uid is not None:
        return f"<code>{uid}</code>"
    return f"@{html.escape(uname or 'unknown')}"


def build_expired_text(user_id: int, record: Dict[str, Any]) -> str:
    return (
        "⌛️ <b>Ваша лицензия закончилась!</b>\n\n"
        f"Срок действия доступа истёк: <code>{format_timestamp(record['expires_at'])}</code>.\n"
        f"Чтобы обновить лицензию и продолжить пользоваться ботом, обратитесь к администратору "
        f"({html.escape(ADMIN_CONTACT)}) и отправьте ему ваш ID:\n\n"
        f"Ваш ID: <code>{user_id}</code>"
    )


def build_quota_expired_text(user_id: int, record: Dict[str, Any], burned: Optional[int] = None) -> str:
    q_exp = record.get("quota_expires_at")
    exp_str = f"<code>{format_timestamp(q_exp)}</code>" if q_exp is not None else "по истечении времени"
    burned_line = f" (сгорело неиспользованных: <b>{burned}</b>)" if burned else ""
    return (
        "⌛️ <b>Ваши конвертации закончились (истёк срок)!</b>\n\n"
        f"Время действия лимитных конвертаций истекло {exp_str}{burned_line}.\n"
        f"Чтобы получить новые конвертации или подписку, обратитесь к администратору "
        f"({html.escape(ADMIN_CONTACT)}) и отправьте ему ваш ID:\n\n"
        f"Ваш ID: <code>{user_id}</code>"
    )


def build_quota_exhausted_text(user_id: int) -> str:
    return (
        "📭 <b>Все ваши конвертации использованы!</b>\n\n"
        "Доступный лимит конвертаций полностью исчерпан (осталось: <b>0</b>).\n"
        f"Чтобы пополнить лимит конвертаций или оформить безлимитную подписку, обратитесь к администратору "
        f"({html.escape(ADMIN_CONTACT)}) и отправьте ему ваш ID:\n\n"
        f"Ваш ID: <code>{user_id}</code>"
    )


def build_no_access_text(user_id: int) -> str:
    return (
        "⛔️ <b>У вас нет доступа к этому боту.</b>\n\n"
        "Чтобы получить разрешение на работу с ботом, обратитесь к администратору "
        f"({html.escape(ADMIN_CONTACT)}) и отправьте ему ваш ID:\n\n"
        f"Ваш ID: <code>{user_id}</code>"
    )


def build_denial_text(user_id: int, status: str, record: Optional[Dict[str, Any]]) -> str:
    if status == "quota_expired" and record is not None:
        return build_quota_expired_text(user_id, record)
    if status == "quota_exhausted":
        return build_quota_exhausted_text(user_id)
    if status == "expired" and record is not None:
        return build_expired_text(user_id, record)
    return build_no_access_text(user_id)


def mark_denial_notified(status: str, record: Optional[Dict[str, Any]]) -> None:
    if record is None:
        return
    changed = False
    if status == "expired" and not record.get("notified_expired"):
        record["notified_expired"] = True
        changed = True
    elif status == "quota_expired" and not record.get("notified_quota_expired"):
        record["notified_quota_expired"] = True
        changed = True
    elif status == "quota_exhausted" and not record.get("notified_quota_exhausted"):
        record["notified_quota_exhausted"] = True
        changed = True
    if changed:
        save_licenses_db()


async def deny_access_message(
    message: Message, status: str, record: Optional[Dict[str, Any]]
) -> None:
    """Отправляет пользователю сообщение об отсутствии, исчерпании или истечении лицензии."""
    if not message.from_user:
        return
    user_id = message.from_user.id
    mark_denial_notified(status, record)
    await message.answer(
        build_denial_text(user_id, status, record),
        reply_markup=get_support_only_keyboard(),
    )


async def deny_access_callback(
    callback: CallbackQuery, status: str, record: Optional[Dict[str, Any]]
) -> None:
    """Отправляет пользователю уведомление при нажатии inline-кнопки без активного доступа."""
    user_id = callback.from_user.id
    mark_denial_notified(status, record)

    if status == "quota_expired":
        alert = f"⌛️ Срок конвертаций истёк! Обратитесь к {ADMIN_CONTACT}."
    elif status == "quota_exhausted":
        alert = f"📭 Все конвертации использованы! Обратитесь к {ADMIN_CONTACT}."
    elif status == "expired":
        alert = f"⌛️ Лицензия закончилась! Обратитесь к {ADMIN_CONTACT} для продления."
    else:
        alert = "⛔️ У вас нет доступа."

    await callback.answer(alert, show_alert=True)
    if callback.message:
        await callback.message.answer(
            build_denial_text(user_id, status, record),
            reply_markup=get_support_only_keyboard(),
        )


def record_user_conversion(
    user_id: int, username: Optional[str], count: int = 1
) -> Tuple[bool, Optional[str]]:
    """
    Увеличивает счётчик сконвертированных файлов и списывает лимитные конвертации (если нет безлимита).
    Возвращает (still_has_access, exhausted_notice_text_or_None).
    """
    if count <= 0:
        return True, None
    if user_id == OWNER_ID:
        return True, None

    rec = find_license_record(user_id=user_id, username=username)
    if not rec:
        return False, build_no_access_text(user_id)

    rec["converted_count"] = int(rec.get("converted_count") or 0) + count
    now = time.time()

    if has_active_subscription(rec, now):
        save_licenses_db()
        return True, None

    cur_q = int(rec.get("quota_remaining") or 0)
    new_q = max(0, cur_q - count)
    rec["quota_remaining"] = new_q

    if new_q == 0 and rec.get("ever_had_quota"):
        rec["notified_quota_exhausted"] = True
        save_licenses_db()
        return False, build_quota_exhausted_text(user_id)

    save_licenses_db()
    return new_q > 0, None


def create_database_zip() -> Tuple[str, int, int, int]:
    """
    Создаёт .zip архив с локальной базой данных (licenses.json) и текстовым отчётом
    (licenses_report.txt) с остатком времени, лимитом и числом конвертаций каждого пользователя.
    Возвращает (zip_path, total, active_count, expired_count).
    """
    now = time.time()
    payload = build_export_payload()
    records = payload["licenses"]

    active_count = sum(1 for r in records if r["status"] == "active")
    expired_count = len(records) - active_count

    report_lines = [
        f"Экспорт базы лицензий: {payload['exported_at_utc']}",
        f"Всего записей: {len(records)} | Активных: {active_count} | Неактивных: {expired_count}",
        "=" * 80,
        "",
    ]

    if not records:
        report_lines.append("База данных пуста.")
    else:
        for i, rec in enumerate(records, start=1):
            uid_str = str(rec["user_id"]) if rec["user_id"] is not None else "-"
            uname_str = f"@{rec['username']}" if rec["username"] else "-"
            status_str = "АКТИВНА" if rec["status"] == "active" else "НЕАКТИВНА"
            q_rem = rec.get("quota_remaining", 0)
            q_exp = rec.get("quota_expires_at_utc") or "бессрочно"
            conv_cnt = rec.get("converted_count", 0)
            sub_info = f"Подписка: {rec['remaining_human']} (до {rec['expires_at_utc']})" if rec.get("expires_at") else "Подписка: нет"
            report_lines.append(
                f"{i}. ID: {uid_str} | Username: {uname_str} | Статус: {status_str} | "
                f"{sub_info} | Лимит: {q_rem} шт. ({q_exp}) | Сконвертировано: {conv_cnt} шт."
            )

    stamp = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y%m%d_%H%M%S")
    zip_path = os.path.join("/tmp", f"licenses_db_{stamp}.zip")

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("licenses.json", json.dumps(payload, ensure_ascii=False, indent=2))
        zf.writestr("licenses_report.txt", "\n".join(report_lines))
        if tickets_db.get("tickets"):
            zf.writestr("tickets.json", json.dumps(tickets_db, ensure_ascii=False, indent=2))

    return zip_path, len(records), active_count, expired_count


def restore_database_from_zip(zip_path: str) -> Tuple[int, int, int]:
    """
    Извлекает licenses.json (и при наличии tickets.json) из загруженного .zip архива,
    проверяет данные и заменяет текущую локальную базу данных.
    Возвращает (total, active_count, expired_count).
    """
    global licenses_db, tickets_db

    with zipfile.ZipFile(zip_path, "r") as zf:
        json_member: Optional[str] = None
        tickets_member: Optional[str] = None
        for info in zf.infolist():
            if info.is_dir():
                continue
            normalized_name = info.filename.replace("\\", "/")
            if normalized_name.startswith("__MACOSX/") or ".." in normalized_name.split("/"):
                continue
            base_name = os.path.basename(normalized_name)
            if base_name == "licenses.json" and json_member is None:
                json_member = info.filename
            elif base_name == "tickets.json" and tickets_member is None:
                tickets_member = info.filename

        if not json_member:
            raise ValueError("Внутри .zip архива не найден файл licenses.json.")

        if zf.getinfo(json_member).file_size > 20 * 1024 * 1024:
            raise ValueError("Файл licenses.json слишком большой.")

        raw_bytes = zf.read(json_member)
        tickets_raw: Optional[bytes] = None
        if tickets_member and zf.getinfo(tickets_member).file_size <= 20 * 1024 * 1024:
            tickets_raw = zf.read(tickets_member)

    parsed_json = json.loads(raw_bytes.decode("utf-8"))
    restored = parse_and_validate_db_data(parsed_json)

    licenses_db = restored
    save_licenses_db()

    if tickets_raw is not None:
        try:
            parsed_tickets = json.loads(tickets_raw.decode("utf-8"))
            if isinstance(parsed_tickets, dict) and isinstance(parsed_tickets.get("tickets"), list):
                tickets_db = {
                    "next_id": int(parsed_tickets.get("next_id") or 1),
                    "tickets": parsed_tickets["tickets"],
                }
                save_tickets_db()
        except Exception as e:
            logger.warning(f"Не удалось восстановить tickets.json из архива: {e}")

    now = time.time()
    active_count = sum(1 for rec in licenses_db if is_record_active(rec, now))
    expired_count = len(licenses_db) - active_count
    return len(licenses_db), active_count, expired_count


# --- ХРАНЕНИЕ И ЛОГИКА ТИКЕТОВ ПОДДЕРЖКИ ---


def save_tickets_db() -> None:
    """Атомарно сохраняет тикеты поддержки на диск."""
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = f"{TICKETS_FILE}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(tickets_db, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, TICKETS_FILE)


def load_tickets_db() -> None:
    """Загружает тикеты поддержки с диска при старте."""
    global tickets_db
    if not os.path.exists(TICKETS_FILE):
        tickets_db = {"next_id": 1, "tickets": []}
        return
    try:
        with open(TICKETS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("tickets"), list):
            tickets_db = {
                "next_id": max(1, int(data.get("next_id") or 1)),
                "tickets": data["tickets"],
            }
        else:
            tickets_db = {"next_id": 1, "tickets": []}
    except Exception as e:
        logger.error(f"Ошибка загрузки базы тикетов {TICKETS_FILE}: {e}")
        tickets_db = {"next_id": 1, "tickets": []}


def find_ticket_by_id(ticket_id: int) -> Optional[Dict[str, Any]]:
    for t in tickets_db.get("tickets", []):
        if int(t.get("ticket_id", 0)) == ticket_id:
            return t
    return None


def find_open_ticket_by_user(user_id: int) -> Optional[Dict[str, Any]]:
    for t in reversed(tickets_db.get("tickets", [])):
        if int(t.get("user_id", 0)) == user_id and t.get("status") == "open":
            return t
    return None


def create_support_ticket(user_id: int, username: Optional[str], full_name: str) -> Dict[str, Any]:
    ticket_id = int(tickets_db.get("next_id") or 1)
    tickets_db["next_id"] = ticket_id + 1
    now = time.time()
    ticket = {
        "ticket_id": ticket_id,
        "user_id": user_id,
        "username": username.lstrip("@").lower() if username else None,
        "full_name": full_name,
        "status": "open",
        "created_at": now,
        "updated_at": now,
        "owner_msg_ids": [],
        "messages": [],
    }
    tickets_db.setdefault("tickets", []).append(ticket)
    save_tickets_db()
    return ticket


def append_ticket_message(ticket: Dict[str, Any], sender: str, text: str) -> None:
    msgs = ticket.setdefault("messages", [])
    msgs.append({"sender": sender, "text": text[:600], "ts": time.time()})
    if len(msgs) > 20:
        ticket["messages"] = msgs[-20:]


def find_ticket_by_owner_message(replied_msg: Message) -> Optional[Dict[str, Any]]:
    msg_id = replied_msg.message_id
    for t in reversed(tickets_db.get("tickets", [])):
        if msg_id in (t.get("owner_msg_ids") or []):
            return t

    text_or_caption = replied_msg.text or replied_msg.caption or ""
    match = re.search(r"Тикет\s*#(\d+)", text_or_caption)
    if match:
        return find_ticket_by_id(int(match.group(1)))
    return None


def is_owner_ticket_reply(message: Message) -> bool:
    return (
        bool(message.from_user)
        and message.from_user.id == OWNER_ID
        and message.reply_to_message is not None
        and find_ticket_by_owner_message(message.reply_to_message) is not None
    )


# --- КЛАВИАТУРЫ ---


def get_format_keyboard(user_id: Optional[int] = None) -> InlineKeyboardMarkup:
    rows = [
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
        [
            InlineKeyboardButton(
                text="🔄 Конвертер файлов", callback_data="open_converter"
            )
        ],
        [
            InlineKeyboardButton(
                text="💬 Поддержка", callback_data="open_support"
            )
        ],
    ]
    if user_id == OWNER_ID:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🛠 Админ-панель", callback_data="admin_panel"
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_admin_panel_keyboard() -> InlineKeyboardMarkup:
    open_cnt = sum(1 for t in tickets_db.get("tickets", []) if t.get("status") == "open")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"🎫 Тикеты поддержки ({open_cnt})", callback_data="admin_tickets_open"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🗄 База данных (скачать / загрузить)", callback_data="admin_database"
                )
            ],
            [
                InlineKeyboardButton(
                    text="📋 Список лицензий", callback_data="admin_licenses_list"
                ),
                InlineKeyboardButton(
                    text="🧹 Очистить неакт.", callback_data="admin_licenses_clean"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="➕ Выдать подписку", callback_data="admin_lic_add_start"
                ),
                InlineKeyboardButton(
                    text="🎟 Выдать лимит", callback_data="admin_lic_amount_start"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🗑 Забрать доступ", callback_data="admin_lic_del_start"
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ В главное меню", callback_data="cancel_action"
                )
            ],
        ]
    )


def get_database_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⬇️ Скачать базу (.zip)", callback_data="admin_db_download"
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬆️ Загрузить базу (.zip)", callback_data="admin_db_upload"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🛠 Админ-панель", callback_data="admin_panel"
                ),
                InlineKeyboardButton(
                    text="⬅️ В меню", callback_data="cancel_action"
                ),
            ],
        ]
    )


def get_support_admin_keyboard(open_count: int, closed_count: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"🟢 Открытые тикеты ({open_count})", callback_data="admin_tickets_open"
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"📁 Закрытые тикеты ({closed_count})", callback_data="admin_tickets_closed"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🛠 Админ-панель", callback_data="admin_panel"
                ),
                InlineKeyboardButton(
                    text="⬅️ В меню", callback_data="cancel_action"
                ),
            ],
        ]
    )


def get_admin_back_keyboard(back_cb: str = "admin_panel", back_text: str = "🛠 В админ-панель") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=back_text, callback_data=back_cb)
            ]
        ]
    )


def get_support_only_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💬 Поддержка", callback_data="open_support"
                )
            ]
        ]
    )


def get_user_ticket_keyboard(ticket_id: Optional[int], allow_menu: bool = True) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    if ticket_id is not None:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"🔒 Закрыть тикет #{ticket_id}",
                    callback_data=f"user_close_ticket_{ticket_id}",
                )
            ]
        )
    if allow_menu:
        rows.append(
            [
                InlineKeyboardButton(
                    text="⬅️ Выйти в меню", callback_data="support_exit_menu"
                )
            ]
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    text="❌ Отменить", callback_data="support_exit_menu"
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_user_ticket_reply_keyboard(ticket_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"💬 Ответить в тикет #{ticket_id}",
                    callback_data=f"user_open_ticket_{ticket_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"🔒 Закрыть тикет #{ticket_id}",
                    callback_data=f"user_close_ticket_{ticket_id}",
                )
            ],
        ]
    )


def get_owner_ticket_keyboard(ticket_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💬 Ответить", callback_data=f"ticket_reply_{ticket_id}"
                ),
                InlineKeyboardButton(
                    text="🔒 Закрыть тикет", callback_data=f"owner_close_ticket_{ticket_id}"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="📄 Открыть карточку", callback_data=f"admin_ticket_view_{ticket_id}"
                ),
                InlineKeyboardButton(
                    text="🛠 Админ-панель", callback_data="admin_panel"
                ),
            ],
        ]
    )


def get_owner_cancel_reply_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="❌ Отменить ответ", callback_data="owner_cancel_reply"
                )
            ]
        ]
    )


def get_converter_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=".session + .json ➤ TData", callback_data="conv_session_to_tdata"
                )
            ],
            [
                InlineKeyboardButton(
                    text="TData ➤ .session + .json", callback_data="conv_tdata_to_session"
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ Назад в главное меню", callback_data="cancel_action"
                )
            ],
        ]
    )


def get_session_only_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="▶️ Конвертировать без .json", callback_data="conv_run_session_only"
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Отменить и начать заново", callback_data="cancel_action"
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


def get_phone_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📷 Войти по QR-коду", callback_data="login_via_qr"
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Отменить и начать заново", callback_data="cancel_action"
                )
            ],
        ]
    )


def get_qr_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔄 Обновить QR-код", callback_data="refresh_qr"
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Отменить и начать заново", callback_data="cancel_action"
                )
            ],
        ]
    )


def get_code_keyboard(has_next_type: bool, is_sms_already: bool = False) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = []
    if has_next_type:
        rows.append(
            [
                InlineKeyboardButton(
                    text="📲 Отправить код по SMS", callback_data="resend_sms"
                )
            ]
        )
    if not is_sms_already:
        rows.append(
            [
                InlineKeyboardButton(
                    text="📱 Не приходит SMS? Другой клиент", callback_data="switch_api_send_code"
                )
            ]
        )
    else:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🔄 Повторить через другой клиент", callback_data="switch_api_send_code"
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text="📷 Войти по QR-коду", callback_data="login_via_qr"
            )
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(
                text="❌ Отменить и начать заново", callback_data="cancel_action"
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


# --- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ---


async def cleanup_convert_session(user_id: int):
    """Удаляет временные файлы конвертера для пользователя."""
    conv_data = convert_sessions.pop(user_id, None)
    if conv_data:
        temp_dir = conv_data.get("temp_dir")
        if temp_dir and os.path.exists(temp_dir):
            try:
                shutil.rmtree(temp_dir, ignore_errors=True)
            except Exception as e:
                logger.warning(f"Ошибка при удалении временной папки конвертера {temp_dir}: {e}")


async def cleanup_session(user_id: int):
    """Закрывает соединение клиента, останавливает фоновую задачу QR и удаляет временные файлы."""
    session_data = active_sessions.pop(user_id, None)
    if session_data:
        qr_task = session_data.get("qr_task")
        if qr_task and not qr_task.done() and qr_task is not asyncio.current_task():
            qr_task.cancel()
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
    await cleanup_convert_session(user_id)


async def enter_menu_mode(state: FSMContext):
    """Возвращает пользователя в режим выбора формата (активирует кнопки fmt_)."""
    await state.set_state(AuthStates.choosing_format)


# --- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ АДМИН-ПАНЕЛИ, ЛИЦЕНЗИЙ И БД ---


def parse_target_str(target: str) -> Tuple[Optional[int], Optional[str]]:
    clean = target.strip()
    if clean.isdigit():
        return int(clean), None
    uname = clean.lstrip("@").lower()
    return None, (uname if uname else None)


def build_licenses_list_text() -> str:
    if not licenses_db:
        return "📋 <b>Список лицензий пуст.</b>"

    now = time.time()
    lines = []
    active_cnt = 0
    total_converted = 0

    def _sort_key(r: Dict[str, Any]) -> Tuple[int, float]:
        act = 1 if is_record_active(r, now) else 0
        exp_val = r.get("expires_at") or r.get("quota_expires_at") or 0.0
        return (act, float(exp_val))

    for rec in sorted(licenses_db, key=_sort_key, reverse=True):
        label = format_target_label(rec)
        converted = int(rec.get("converted_count") or 0)
        total_converted += converted

        if has_active_subscription(rec, now):
            active_cnt += 1
            rem_sec = rec["expires_at"] - now
            lines.append(
                f"✅ {label} — Безлимит, осталось <b>{format_remaining(rem_sec)}</b> "
                f"(до <code>{format_timestamp(rec['expires_at'])}</code>) | "
                f"Сконвертировано: <b>{converted}</b>"
            )
        elif has_active_quota(rec, now):
            active_cnt += 1
            q_rem = int(rec.get("quota_remaining") or 0)
            q_exp = rec.get("quota_expires_at")
            if q_exp is not None:
                q_info = f"сгорят через <b>{format_remaining(q_exp - now)}</b>"
            else:
                q_info = "бессрочно"
            lines.append(
                f"🎟 {label} — Лимит: <b>{q_rem}</b> конв. ({q_info}) | "
                f"Сконвертировано: <b>{converted}</b>"
            )
        else:
            q_exp = rec.get("quota_expires_at")
            exp = rec.get("expires_at")
            q_rem_val = int(rec.get("quota_remaining") or 0)
            if rec.get("ever_had_quota") and q_exp is not None and q_exp <= now and (
                q_rem_val > 0 or rec.get("quota_burned") or rec.get("notified_quota_expired")
            ):
                reason = f"конвертации сгорели <code>{format_timestamp(q_exp)}</code>"
            elif rec.get("ever_had_quota") and q_rem_val <= 0:
                reason = "конвертации исчерпаны (0)"
            elif exp is not None:
                reason = f"подписка истекла <code>{format_timestamp(exp)}</code>"
            else:
                reason = "неактивна"
            lines.append(
                f"⌛️ {label} — {reason} | Сконвертировано: <b>{converted}</b>"
            )

    header = (
        f"📋 <b>Список лицензий ({len(licenses_db)}):</b>\n"
        f"Активных: <b>{active_cnt}</b> | Неактивных: <b>{len(licenses_db) - active_cnt}</b> | "
        f"Всего конвертаций: <b>{total_converted}</b>\n\n"
    )
    text = header + "\n".join(lines)
    if len(text) > 3900:
        text = header + "\n".join(lines[:35]) + f"\n\n...и еще {len(lines) - 35} (полный список в /database down)"
    return text


def grant_subscription_to_target(
    uid: Optional[int], uname: Optional[str], duration_arg: str
) -> Tuple[bool, str]:
    now = time.time()
    existing = find_license_record(user_id=uid, username=uname)
    base_ts = existing["expires_at"] if existing and has_active_subscription(existing, now) else now
    new_expires_at, norm_label = parse_duration(duration_arg, base_ts=base_ts)

    if new_expires_at is None or norm_label is None:
        return False, (
            "⚠️ Неверный формат времени.\n"
            "Используйте число и единицу: <code>1m</code> (месяц), <code>9m</code> (9 месяцев), "
            "<code>14d</code> (дни), <code>2w</code> (недели), <code>12h</code> (часы), <code>1y</code> (год)."
        )

    if existing:
        was_active = has_active_subscription(existing, now)
        existing["granted_at"] = now
        existing["expires_at"] = new_expires_at
        existing["duration_label"] = norm_label
        existing["notified_expired"] = False
        if uid is not None and existing.get("user_id") is None:
            existing["user_id"] = uid
        if uname is not None and not existing.get("username"):
            existing["username"] = uname
        target_label = format_target_label(existing)
        verb = "продлена" if was_active else "обновлена"
    else:
        new_rec = {
            "user_id": uid,
            "username": uname,
            "granted_at": now,
            "expires_at": new_expires_at,
            "duration_label": norm_label,
            "notified_expired": False,
            "quota_remaining": 0,
            "quota_expires_at": None,
            "quota_duration_label": "",
            "notified_quota_expired": False,
            "notified_quota_exhausted": False,
            "quota_burned": False,
            "ever_had_quota": False,
            "converted_count": 0,
        }
        licenses_db.append(new_rec)
        target_label = format_target_label(new_rec)
        verb = "выдана"

    save_licenses_db()
    remaining_str = format_remaining(new_expires_at - now)
    return True, (
        f"✅ Безлимитная лицензия для {target_label} {verb} (+<code>{norm_label}</code>).\n"
        f"⏳ Осталось: <b>{remaining_str}</b>\n"
        f"📅 Действует до: <code>{format_timestamp(new_expires_at)}</code>"
    )


def grant_quota_to_target(
    uid: Optional[int], uname: Optional[str], amount_val: int, duration_arg: Optional[str]
) -> Tuple[bool, str]:
    now = time.time()
    existing = find_license_record(user_id=uid, username=uname)

    new_q_exp: Optional[float] = None
    norm_q_label = ""
    if duration_arg is not None:
        q_base = (
            existing["quota_expires_at"]
            if existing and has_active_quota(existing, now) and existing.get("quota_expires_at")
            else now
        )
        new_q_exp, norm_q_label = parse_duration(duration_arg, base_ts=q_base)
        if new_q_exp is None or norm_q_label is None:
            return False, (
                "⚠️ Неверный формат времени для лимита.\n"
                "Примеры: <code>2h</code> (2 часа), <code>3d</code> (3 дня), <code>1w</code> (неделя), <code>1m</code> (месяц)."
            )

    if existing:
        prev_active_q = int(existing.get("quota_remaining") or 0) if has_active_quota(existing, now) else 0
        existing["quota_remaining"] = prev_active_q + amount_val
        if duration_arg is not None:
            existing["quota_expires_at"] = new_q_exp
            existing["quota_duration_label"] = norm_q_label
        elif prev_active_q == 0:
            existing["quota_expires_at"] = None
            existing["quota_duration_label"] = ""

        existing["notified_quota_expired"] = False
        existing["notified_quota_exhausted"] = False
        existing["quota_burned"] = False
        existing["ever_had_quota"] = True
        if uid is not None and existing.get("user_id") is None:
            existing["user_id"] = uid
        if uname is not None and not existing.get("username"):
            existing["username"] = uname
        target_label = format_target_label(existing)
        total_q = existing["quota_remaining"]
        final_q_exp = existing.get("quota_expires_at")
    else:
        new_rec = {
            "user_id": uid,
            "username": uname,
            "granted_at": now,
            "expires_at": None,
            "duration_label": "",
            "notified_expired": False,
            "quota_remaining": amount_val,
            "quota_expires_at": new_q_exp,
            "quota_duration_label": norm_q_label,
            "notified_quota_expired": False,
            "notified_quota_exhausted": False,
            "quota_burned": False,
            "ever_had_quota": True,
            "converted_count": 0,
        }
        licenses_db.append(new_rec)
        target_label = format_target_label(new_rec)
        total_q = amount_val
        final_q_exp = new_q_exp

    save_licenses_db()
    if final_q_exp is not None:
        exp_note = (
            f"⏳ Срок действия: <b>{format_remaining(final_q_exp - now)}</b> "
            f"(до <code>{format_timestamp(final_q_exp)}</code>)"
        )
    else:
        exp_note = "⏳ Срок действия: <b>бессрочно</b>"

    return True, (
        f"🎟 Пользователю {target_label} выдано конвертаций: +<b>{amount_val}</b>.\n"
        f"📦 Доступно сейчас: <b>{total_q}</b> шт.\n"
        f"{exp_note}"
    )


def build_admin_panel_text() -> str:
    now = time.time()
    total_lic = len(licenses_db)
    active_lic = sum(1 for r in licenses_db if is_record_active(r, now))
    total_conv = sum(int(r.get("converted_count") or 0) for r in licenses_db)
    all_tickets = tickets_db.get("tickets", [])
    open_t = sum(1 for t in all_tickets if t.get("status") == "open")
    closed_t = len(all_tickets) - open_t
    return (
        "🛠 <b>Панель администратора</b>\n\n"
        f"👥 Лицензий: <b>{total_lic}</b> (активных: <b>{active_lic}</b>)\n"
        f"📊 Всего конвертаций: <b>{total_conv}</b>\n"
        f"🎫 Тикеты: <b>{open_t}</b> открытых / <b>{closed_t}</b> закрытых\n\n"
        "Выберите раздел или действие:"
    )


def build_database_menu_text() -> str:
    now = time.time()
    total_lic = len(licenses_db)
    active_lic = sum(1 for r in licenses_db if is_record_active(r, now))
    total_t = len(tickets_db.get("tickets", []))
    return (
        "🗄 <b>Управление базой данных</b>\n\n"
        f"📦 Лицензий в БД: <b>{total_lic}</b> (активных: <b>{active_lic}</b>)\n"
        f"🎫 Тикетов в БД: <b>{total_t}</b>\n\n"
        "Вы можете скачать резервную копию (<code>.zip</code>) или загрузить ранее сохранённый архив:"
    )


# --- КОМАНДЫ АДМИНИСТРАТОРА (/admin, /license, /database) ---


@router.message(Command("admin"), StateFilter("*"))
async def cmd_admin(message: Message, state: FSMContext):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return
    await state.clear()
    await enter_menu_mode(state)
    await message.answer(build_admin_panel_text(), reply_markup=get_admin_panel_keyboard())


@router.callback_query(F.data == "admin_panel", StateFilter("*"))
async def process_admin_panel(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await state.clear()
    await enter_menu_mode(state)
    text = build_admin_panel_text()
    kb = get_admin_panel_keyboard()
    if callback.message.document or callback.message.photo:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        await callback.message.answer(text, reply_markup=kb)
    else:
        try:
            await callback.message.edit_text(text, reply_markup=kb)
        except Exception:
            await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.message(Command("license"), StateFilter("*"))
async def cmd_license(message: Message):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return

    args = (message.text or "").split()
    if len(args) < 2:
        await message.answer(
            "⚙️ <b>Управление доступом и лицензиями:</b>\n\n"
            "<code>/license add ID_или_@username &lt;время&gt;</code> — безлимитная подписка\n"
            "<i>Примеры:</i>\n"
            "• <code>/license add 123456789 1m</code> (1 месяц)\n"
            "• <code>/license add @username 9m</code> (9 месяцев)\n\n"
            "<code>/license amount ID_или_@username &lt;кол-во&gt;</code> — лимитные конвертации (бессрочно)\n"
            "<code>/license amount ID_или_@username &lt;кол-во&gt; &lt;время&gt;</code> — лимитные конвертации на время\n"
            "<i>Примеры:</i>\n"
            "• <code>/license amount @username 5</code> (5 конвертаций без срока)\n"
            "• <code>/license amount @username 5 2h</code> (5 конвертаций на 2 часа)\n"
            "• <code>/license amount 123456789 10 3d</code> (10 конвертаций на 3 дня)\n\n"
            "<code>/license del ID_или_@username</code> — забрать доступ\n"
            "<code>/license list</code> — список лицензий, остаток и статистика конвертаций\n"
            "<code>/license clean</code> — удалить неактивные лицензии",
            reply_markup=get_admin_back_keyboard(),
        )
        return

    action = args[1].lower()
    now = time.time()

    if action == "list":
        await message.answer(
            build_licenses_list_text(),
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text="🧹 Очистить неактивные", callback_data="admin_licenses_clean"
                        ),
                        InlineKeyboardButton(
                            text="🛠 Админ-панель", callback_data="admin_panel"
                        ),
                    ]
                ]
            ),
        )
        return

    if action == "clean":
        before = len(licenses_db)
        licenses_db[:] = [rec for rec in licenses_db if is_record_active(rec, now)]
        removed = before - len(licenses_db)
        save_licenses_db()
        await message.answer(
            f"🧹 Удалено неактивных лицензий: <b>{removed}</b>.",
            reply_markup=get_admin_back_keyboard(),
        )
        return

    if len(args) < 3:
        await message.answer("⚠️ Укажите ID или @username после команды.")
        return

    uid, uname = parse_target_str(args[2])
    if uid is None and not uname:
        await message.answer("⚠️ Некорректный ID или @username.")
        return

    if action == "add":
        if len(args) < 4:
            await message.answer(
                "⚠️ Укажите время действия лицензии.\n"
                "Пример: <code>/license add ID_или_@username 1m</code> (1 месяц) или <code>9m</code> (9 месяцев)."
            )
            return

        _, resp_text = grant_subscription_to_target(uid, uname, args[3].strip())
        await message.answer(resp_text)

    elif action == "amount":
        if len(args) < 4 or not args[3].isdigit() or int(args[3]) <= 0:
            await message.answer(
                "⚠️ Укажите положительное количество конвертаций.\n"
                "Примеры:\n"
                "• <code>/license amount ID_или_@username 5</code> (бессрочно)\n"
                "• <code>/license amount ID_или_@username 5 2h</code> (на 2 часа)\n"
                "• <code>/license amount ID_или_@username 10 3d</code> (на 3 дня)"
            )
            return

        amount_val = int(args[3])
        duration_arg = args[4].strip() if len(args) >= 5 else None
        _, resp_text = grant_quota_to_target(uid, uname, amount_val, duration_arg)
        await message.answer(resp_text)

    elif action == "del":
        existing = find_license_record(user_id=uid, username=uname)
        if existing:
            label = format_target_label(existing)
            licenses_db.remove(existing)
            save_licenses_db()
            await message.answer(f"🗑 Лицензия пользователя {label} удалена.")
        else:
            await message.answer("ℹ️ Пользователь не найден в базе лицензий.")
    else:
        await message.answer("⚠️ Неизвестная подкоманда. Используйте add, amount, del, list или clean.")


async def send_database_backup_to_owner(target_message: Message) -> None:
    zip_path: Optional[str] = None
    try:
        zip_path, total, active_cnt, expired_cnt = create_database_zip()
        zip_filename = os.path.basename(zip_path)
        await target_message.answer_document(
            document=FSInputFile(zip_path, filename=zip_filename),
            caption=(
                "🗄 <b>Резервная копия базы данных</b>\n\n"
                f"📦 Всего записей: <b>{total}</b>\n"
                f"✅ Активных: <b>{active_cnt}</b>\n"
                f"⌛️ Истекших: <b>{expired_cnt}</b>\n"
                f"🎫 Тикетов: <b>{len(tickets_db.get('tickets', []))}</b>\n\n"
                "Для восстановления после перезагрузки нажмите «⬆️ Загрузить базу (.zip)» или используйте <code>/database upload</code>."
            ),
            reply_markup=get_database_keyboard(),
        )
    except Exception as e:
        logger.error(f"Ошибка выгрузки базы данных: {e}")
        await target_message.answer(
            f"❌ Ошибка при создании архива БД: <code>{html.escape(str(e))}</code>",
            reply_markup=get_database_keyboard(),
        )
    finally:
        if zip_path and os.path.exists(zip_path):
            os.remove(zip_path)


async def handle_uploaded_db_document(message: Message, state: FSMContext, document_msg: Message) -> None:
    """Скачивает и применяет .zip архив базы данных лицензий."""
    if not document_msg.document:
        return

    doc = document_msg.document
    filename = doc.file_name or ""
    if not filename.lower().endswith(".zip"):
        await message.answer(
            "⚠️ Пожалуйста, отправьте файл в формате <code>.zip</code>, полученный командой <code>/database down</code>.",
            reply_markup=get_admin_back_keyboard("admin_database", "⬅️ Назад к БД"),
        )
        return

    wait_msg = await message.answer("⏳ Загружаю и проверяю базу данных...")
    tmp_zip = os.path.join("/tmp", f"upload_db_{int(time.time())}.zip")

    try:
        await message.bot.download(doc, destination=tmp_zip)
        total, active_cnt, expired_cnt = restore_database_from_zip(tmp_zip)
        await state.clear()
        await enter_menu_mode(state)
        await wait_msg.edit_text(
            "✅ <b>База данных успешно загружена!</b>\n\n"
            f"📦 Всего записей: <b>{total}</b>\n"
            f"✅ Активных лицензий: <b>{active_cnt}</b>\n"
            f"⌛️ Истекших лицензий: <b>{expired_cnt}</b>\n"
            f"🎫 Тикетов в базе: <b>{len(tickets_db.get('tickets', []))}</b>",
            reply_markup=get_database_keyboard(),
        )
    except zipfile.BadZipFile:
        await wait_msg.edit_text(
            "❌ Файл поврежден или не является корректным <code>.zip</code> архивом.",
            reply_markup=get_admin_back_keyboard("admin_database", "⬅️ Назад к БД"),
        )
    except Exception as e:
        logger.error(f"Ошибка загрузки базы данных: {e}")
        await wait_msg.edit_text(
            f"❌ Не удалось загрузить базу данных: <code>{html.escape(str(e))}</code>",
            reply_markup=get_admin_back_keyboard("admin_database", "⬅️ Назад к БД"),
        )
    finally:
        if os.path.exists(tmp_zip):
            os.remove(tmp_zip)


@router.message(Command("database"), StateFilter("*"))
async def cmd_database(message: Message, state: FSMContext):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return

    raw_text = message.text or message.caption or ""
    args = raw_text.split()
    if len(args) < 2:
        await message.answer(
            build_database_menu_text(),
            reply_markup=get_database_keyboard(),
        )
        return

    action = args[1].lower()

    if action == "down":
        await send_database_backup_to_owner(message)
        return

    if action == "upload":
        if message.document:
            await handle_uploaded_db_document(message, state, message)
            return
        if message.reply_to_message and message.reply_to_message.document:
            await handle_uploaded_db_document(message, state, message.reply_to_message)
            return

        await cleanup_session(message.from_user.id)
        await state.set_state(AdminStates.waiting_for_db_zip)
        await message.answer(
            "📤 <b>Загрузка базы данных</b>\n\n"
            "Отправьте <code>.zip</code> файл базы данных, который ранее был выгружен кнопкой скачивания или командой <code>/database down</code>:",
            reply_markup=get_admin_back_keyboard("admin_database", "❌ Отмена"),
        )
        return

    await message.answer(
        "⚠️ Неизвестная подкоманда. Выберите действие кнопками ниже:",
        reply_markup=get_database_keyboard(),
    )


@router.callback_query(F.data == "admin_database", StateFilter("*"))
async def process_admin_database_menu(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await state.clear()
    await enter_menu_mode(state)
    text = build_database_menu_text()
    kb = get_database_keyboard()
    if callback.message.document or callback.message.photo:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        await callback.message.answer(text, reply_markup=kb)
    else:
        try:
            await callback.message.edit_text(text, reply_markup=kb)
        except Exception:
            await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "admin_db_download", StateFilter("*"))
async def process_admin_db_download(callback: CallbackQuery):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await callback.answer("📦 Формирую архив базы данных...")
    await send_database_backup_to_owner(callback.message)


@router.callback_query(F.data == "admin_db_upload", StateFilter("*"))
async def process_admin_db_upload_btn(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await cleanup_session(callback.from_user.id)
    await state.set_state(AdminStates.waiting_for_db_zip)
    text = (
        "📤 <b>Загрузка базы данных</b>\n\n"
        "Отправьте <code>.zip</code> файл базы данных (ранее выгруженный кнопкой скачивания или командой <code>/database down</code>):"
    )
    kb = get_admin_back_keyboard("admin_database", "❌ Отмена")
    if callback.message.document or callback.message.photo:
        await callback.message.answer(text, reply_markup=kb)
    else:
        try:
            await callback.message.edit_text(text, reply_markup=kb)
        except Exception:
            await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.message(AdminStates.waiting_for_db_zip)
async def process_db_zip_upload(message: Message, state: FSMContext):
    if not message.from_user or message.from_user.id != OWNER_ID:
        await state.clear()
        return

    if not message.document:
        await message.answer(
            "⚠️ Ожидается файл <code>.zip</code> с базой данных.\n"
            "Отправьте документ или нажмите кнопку отмены ниже:",
            reply_markup=get_admin_back_keyboard("admin_database", "❌ Отмена"),
        )
        return

    await handle_uploaded_db_document(message, state, message)


# --- КЛИКАБЕЛЬНОЕ УПРАВЛЕНИЕ ЛИЦЕНЗИЯМИ В АДМИН-ПАНЕЛИ ---


@router.callback_query(F.data == "admin_licenses_list", StateFilter("*"))
async def process_admin_licenses_list(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await enter_menu_mode(state)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🧹 Очистить неактивные", callback_data="admin_licenses_clean"
                ),
                InlineKeyboardButton(
                    text="🔄 Обновить", callback_data="admin_licenses_list"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="➕ Выдать подписку", callback_data="admin_lic_add_start"
                ),
                InlineKeyboardButton(
                    text="🎟 Выдать лимит", callback_data="admin_lic_amount_start"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🛠 Назад в админ-панель", callback_data="admin_panel"
                )
            ],
        ]
    )
    text = build_licenses_list_text()
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception as e:
        if "message is not modified" in str(e).lower():
            await callback.answer("Актуально")
            return
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "admin_licenses_clean", StateFilter("*"))
async def process_admin_licenses_clean(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    now = time.time()
    before = len(licenses_db)
    licenses_db[:] = [rec for rec in licenses_db if is_record_active(rec, now)]
    removed = before - len(licenses_db)
    save_licenses_db()
    await callback.answer(f"🧹 Удалено неактивных: {removed}", show_alert=True)
    await process_admin_panel(callback, state)


@router.callback_query(F.data == "admin_lic_add_start", StateFilter("*"))
async def process_admin_lic_add_start(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await state.set_state(AdminStates.waiting_lic_add_target)
    text = (
        "➕ <b>Выдача безлимитной подписки</b>\n\n"
        "Отправьте <code>ID</code> или <code>@username</code> пользователя:"
    )
    kb = get_admin_back_keyboard("admin_panel", "❌ Отмена")
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.message(AdminStates.waiting_lic_add_target)
async def process_admin_lic_add_target(message: Message, state: FSMContext):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return
    uid, uname = parse_target_str(message.text or "")
    if uid is None and not uname:
        await message.answer(
            "⚠️ Некорректный ID или @username. Попробуйте ещё раз:",
            reply_markup=get_admin_back_keyboard("admin_panel", "❌ Отмена"),
        )
        return
    await state.update_data(lic_uid=uid, lic_uname=uname)
    await state.set_state(AdminStates.waiting_lic_add_duration)
    target_disp = str(uid) if uid is not None else f"@{uname}"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="1 день", callback_data="admin_lic_add_dur_1d"),
                InlineKeyboardButton(text="7 дней", callback_data="admin_lic_add_dur_7d"),
                InlineKeyboardButton(text="14 дней", callback_data="admin_lic_add_dur_14d"),
            ],
            [
                InlineKeyboardButton(text="1 мес.", callback_data="admin_lic_add_dur_1m"),
                InlineKeyboardButton(text="3 мес.", callback_data="admin_lic_add_dur_3m"),
                InlineKeyboardButton(text="9 мес.", callback_data="admin_lic_add_dur_9m"),
                InlineKeyboardButton(text="1 год", callback_data="admin_lic_add_dur_1y"),
            ],
            [
                InlineKeyboardButton(text="❌ Отмена", callback_data="admin_panel")
            ],
        ]
    )
    await message.answer(
        f"👤 Получатель: <code>{html.escape(target_disp)}</code>\n\n"
        "Выберите срок подписки кнопкой или введите вручную (например: <code>2w</code>, <code>12h</code>, <code>6m</code>):",
        reply_markup=kb,
    )


@router.callback_query(AdminStates.waiting_lic_add_duration, F.data.startswith("admin_lic_add_dur_"))
async def process_admin_lic_add_dur_btn(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    dur = callback.data.replace("admin_lic_add_dur_", "")
    data = await state.get_data()
    ok, resp_text = grant_subscription_to_target(data.get("lic_uid"), data.get("lic_uname"), dur)
    await state.clear()
    await enter_menu_mode(state)
    await callback.message.edit_text(resp_text, reply_markup=get_admin_panel_keyboard())
    await callback.answer("Готово" if ok else "Ошибка")


@router.message(AdminStates.waiting_lic_add_duration)
async def process_admin_lic_add_dur_text(message: Message, state: FSMContext):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return
    data = await state.get_data()
    ok, resp_text = grant_subscription_to_target(
        data.get("lic_uid"), data.get("lic_uname"), (message.text or "").strip()
    )
    if not ok:
        await message.answer(resp_text, reply_markup=get_admin_back_keyboard("admin_panel", "❌ Отмена"))
        return
    await state.clear()
    await enter_menu_mode(state)
    await message.answer(resp_text, reply_markup=get_admin_panel_keyboard())


@router.callback_query(F.data == "admin_lic_amount_start", StateFilter("*"))
async def process_admin_lic_amount_start(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await state.set_state(AdminStates.waiting_lic_amount_target)
    text = (
        "🎟 <b>Выдача лимитных конвертаций</b>\n\n"
        "Отправьте <code>ID</code> или <code>@username</code> пользователя:"
    )
    kb = get_admin_back_keyboard("admin_panel", "❌ Отмена")
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.message(AdminStates.waiting_lic_amount_target)
async def process_admin_lic_amount_target(message: Message, state: FSMContext):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return
    uid, uname = parse_target_str(message.text or "")
    if uid is None and not uname:
        await message.answer(
            "⚠️ Некорректный ID или @username. Попробуйте ещё раз:",
            reply_markup=get_admin_back_keyboard("admin_panel", "❌ Отмена"),
        )
        return
    await state.update_data(lic_uid=uid, lic_uname=uname)
    await state.set_state(AdminStates.waiting_lic_amount_count)
    target_disp = str(uid) if uid is not None else f"@{uname}"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="1", callback_data="admin_lic_amt_cnt_1"),
                InlineKeyboardButton(text="3", callback_data="admin_lic_amt_cnt_3"),
                InlineKeyboardButton(text="5", callback_data="admin_lic_amt_cnt_5"),
                InlineKeyboardButton(text="10", callback_data="admin_lic_amt_cnt_10"),
                InlineKeyboardButton(text="25", callback_data="admin_lic_amt_cnt_25"),
            ],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="admin_panel")],
        ]
    )
    await message.answer(
        f"👤 Получатель: <code>{html.escape(target_disp)}</code>\n\n"
        "Выберите количество конвертаций кнопкой или введите число вручную:",
        reply_markup=kb,
    )


def get_amount_duration_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="♾ Бессрочно (без сгорания)", callback_data="admin_lic_amt_dur_none"
                )
            ],
            [
                InlineKeyboardButton(text="2 часа", callback_data="admin_lic_amt_dur_2h"),
                InlineKeyboardButton(text="12 часов", callback_data="admin_lic_amt_dur_12h"),
                InlineKeyboardButton(text="1 день", callback_data="admin_lic_amt_dur_1d"),
            ],
            [
                InlineKeyboardButton(text="3 дня", callback_data="admin_lic_amt_dur_3d"),
                InlineKeyboardButton(text="7 дней", callback_data="admin_lic_amt_dur_7d"),
                InlineKeyboardButton(text="1 мес.", callback_data="admin_lic_amt_dur_1m"),
            ],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="admin_panel")],
        ]
    )


@router.callback_query(AdminStates.waiting_lic_amount_count, F.data.startswith("admin_lic_amt_cnt_"))
async def process_admin_lic_amt_cnt_btn(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    cnt_str = callback.data.replace("admin_lic_amt_cnt_", "")
    if not cnt_str.isdigit() or int(cnt_str) <= 0:
        await callback.answer("⚠️ Некорректное число.", show_alert=True)
        return
    await state.update_data(lic_amount=int(cnt_str))
    await state.set_state(AdminStates.waiting_lic_amount_duration)
    await callback.message.edit_text(
        f"🎟 Количество конвертаций: <b>{cnt_str}</b>\n\n"
        "Выберите срок действия (после которого неиспользованные конвертации сгорят) или введите вручную (например <code>6h</code>):",
        reply_markup=get_amount_duration_keyboard(),
    )
    await callback.answer()


@router.message(AdminStates.waiting_lic_amount_count)
async def process_admin_lic_amt_cnt_text(message: Message, state: FSMContext):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return
    raw = (message.text or "").strip()
    if not raw.isdigit() or int(raw) <= 0:
        await message.answer(
            "⚠️ Введите положительное целое число (например, <code>5</code>):",
            reply_markup=get_admin_back_keyboard("admin_panel", "❌ Отмена"),
        )
        return
    await state.update_data(lic_amount=int(raw))
    await state.set_state(AdminStates.waiting_lic_amount_duration)
    await message.answer(
        f"🎟 Количество конвертаций: <b>{raw}</b>\n\n"
        "Выберите срок действия (после которого неиспользованные конвертации сгорят) или введите вручную (например <code>6h</code>):",
        reply_markup=get_amount_duration_keyboard(),
    )


@router.callback_query(AdminStates.waiting_lic_amount_duration, F.data.startswith("admin_lic_amt_dur_"))
async def process_admin_lic_amt_dur_btn(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    dur_raw = callback.data.replace("admin_lic_amt_dur_", "")
    duration_arg = None if dur_raw == "none" else dur_raw
    data = await state.get_data()
    ok, resp_text = grant_quota_to_target(
        data.get("lic_uid"), data.get("lic_uname"), int(data.get("lic_amount") or 1), duration_arg
    )
    await state.clear()
    await enter_menu_mode(state)
    await callback.message.edit_text(resp_text, reply_markup=get_admin_panel_keyboard())
    await callback.answer("Готово" if ok else "Ошибка")


@router.message(AdminStates.waiting_lic_amount_duration)
async def process_admin_lic_amt_dur_text(message: Message, state: FSMContext):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return
    raw = (message.text or "").strip()
    duration_arg = None if raw.lower() in ("none", "бессрочно", "-") else raw
    data = await state.get_data()
    ok, resp_text = grant_quota_to_target(
        data.get("lic_uid"), data.get("lic_uname"), int(data.get("lic_amount") or 1), duration_arg
    )
    if not ok:
        await message.answer(resp_text, reply_markup=get_amount_duration_keyboard())
        return
    await state.clear()
    await enter_menu_mode(state)
    await message.answer(resp_text, reply_markup=get_admin_panel_keyboard())


@router.callback_query(F.data == "admin_lic_del_start", StateFilter("*"))
async def process_admin_lic_del_start(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await state.set_state(AdminStates.waiting_lic_del_target)
    rows: List[List[InlineKeyboardButton]] = []
    for rec in licenses_db[:8]:
        r_uid = rec.get("user_id")
        r_uname = rec.get("username")
        if r_uid is not None:
            cb_val = f"admin_lic_del_pick_id:{r_uid}"
            disp = f"@{r_uname} ({r_uid})" if r_uname else str(r_uid)
        elif r_uname:
            cb_val = f"admin_lic_del_pick_un:{r_uname[:35]}"
            disp = f"@{r_uname}"
        else:
            continue
        rows.append([InlineKeyboardButton(text=f"🗑 {disp}", callback_data=cb_val)])
    rows.append([InlineKeyboardButton(text="❌ Отмена", callback_data="admin_panel")])
    text = (
        "🗑 <b>Удаление доступа</b>\n\n"
        "Выберите пользователя кнопкой ниже или отправьте его <code>ID</code> / <code>@username</code>:"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(AdminStates.waiting_lic_del_target, F.data.startswith("admin_lic_del_pick_"))
async def process_admin_lic_del_pick(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    payload = callback.data.replace("admin_lic_del_pick_", "")
    uid, uname = None, None
    if payload.startswith("id:") and payload[3:].isdigit():
        uid = int(payload[3:])
    elif payload.startswith("un:"):
        uname = payload[3:]
    existing = find_license_record(user_id=uid, username=uname)
    await state.clear()
    await enter_menu_mode(state)
    if existing:
        label = format_target_label(existing)
        licenses_db.remove(existing)
        save_licenses_db()
        msg_text = f"🗑 Лицензия пользователя {label} удалена."
    else:
        msg_text = "ℹ️ Пользователь не найден в базе лицензий."
    await callback.message.edit_text(msg_text, reply_markup=get_admin_panel_keyboard())
    await callback.answer()


@router.message(AdminStates.waiting_lic_del_target)
async def process_admin_lic_del_text(message: Message, state: FSMContext):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return
    uid, uname = parse_target_str(message.text or "")
    if uid is None and not uname:
        await message.answer(
            "⚠️ Некорректный ID или @username. Попробуйте ещё раз:",
            reply_markup=get_admin_back_keyboard("admin_panel", "❌ Отмена"),
        )
        return
    existing = find_license_record(user_id=uid, username=uname)
    await state.clear()
    await enter_menu_mode(state)
    if existing:
        label = format_target_label(existing)
        licenses_db.remove(existing)
        save_licenses_db()
        msg_text = f"🗑 Лицензия пользователя {label} удалена."
    else:
        msg_text = "ℹ️ Пользователь не найден в базе лицензий."
    await message.answer(msg_text, reply_markup=get_admin_panel_keyboard())


# --- ОТМЕНА ДЕЙСТВИЯ (КНОПКА И КОМАНДА) ---


@router.callback_query(F.data == "cancel_action", StateFilter("*"))
async def process_cancel_callback(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    await state.clear()
    await cleanup_session(user_id)

    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await deny_access_callback(callback, status, record)
        return

    await enter_menu_mode(state)

    cancel_text = (
        "❌ Операция отменена, временные данные очищены.\n\n"
        "👋 <b>Добро пожаловать в конвертер аккаунтов Telegram!</b>\n\n"
        "Выберите, в каком формате вы хотите получить ваш аккаунт после входа:"
    )

    try:
        if callback.message:
            if callback.message.photo or callback.message.document:
                try:
                    await callback.message.edit_reply_markup(reply_markup=None)
                except Exception:
                    pass
                await callback.message.answer(cancel_text, reply_markup=get_format_keyboard(user_id))
            else:
                await callback.message.edit_text(cancel_text, reply_markup=get_format_keyboard(user_id))
    except Exception:
        pass  # Игнорируем ошибку, если сообщение было удалено пользователем вручную

    await callback.answer("Операция отменена")


@router.message(Command("cancel"), StateFilter("*"))
async def cmd_cancel(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    await state.clear()
    await cleanup_session(user_id)

    status, record = get_user_access_status(user_id, message.from_user.username)
    if status in ("owner", "active"):
        await enter_menu_mode(state)
        await message.answer(
            "❌ Операция отменена, временные данные очищены.\n\n"
            "👋 <b>Добро пожаловать в конвертер аккаунтов Telegram!</b>\n\n"
            "Выберите, в каком формате вы хотите получить ваш аккаунт после входа:",
            reply_markup=get_format_keyboard(user_id),
        )
    elif status in ("expired", "quota_expired", "quota_exhausted"):
        await deny_access_message(message, status, record)
    else:
        await message.answer("❌ Операция отменена.")


# --- СТАРТ И ВЫБОР ФОРМАТА ---


@router.message(CommandStart(), StateFilter("*"))
async def cmd_start(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    await state.clear()
    await cleanup_session(user_id)

    status, record = get_user_access_status(user_id, message.from_user.username)
    if status not in ("owner", "active"):
        await deny_access_message(message, status, record)
        return

    await enter_menu_mode(state)
    license_info = ""
    if status == "active" and record is not None:
        now = time.time()
        converted = int(record.get("converted_count") or 0)
        if has_active_subscription(record, now):
            rem = format_remaining(record["expires_at"] - now)
            license_info = (
                f"\n\n⏳ Ваша подписка активна ещё: <b>{rem}</b> (безлимит)\n"
                f"📅 До: <code>{format_timestamp(record['expires_at'])}</code>\n"
                f"📊 Сконвертировано файлов: <b>{converted}</b>"
            )
        else:
            q_rem = int(record.get("quota_remaining") or 0)
            q_exp = record.get("quota_expires_at")
            if q_exp is not None:
                q_line = (
                    f"🎟 Доступно конвертаций: <b>{q_rem}</b> "
                    f"(сгорят через <b>{format_remaining(q_exp - now)}</b>, до <code>{format_timestamp(q_exp)}</code>)"
                )
            else:
                q_line = f"🎟 Доступно конвертаций: <b>{q_rem}</b> (бессрочно)"
            license_info = f"\n\n{q_line}\n📊 Сконвертировано файлов: <b>{converted}</b>"

    await message.answer(
        "👋 <b>Добро пожаловать в конвертер аккаунтов Telegram!</b>\n\n"
        "Выберите, в каком формате вы хотите получить ваш аккаунт после входа:"
        f"{license_info}",
        reply_markup=get_format_keyboard(user_id),
    )


@router.callback_query(AuthStates.choosing_format, F.data.startswith("fmt_"))
async def process_format_choice(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return

    user_id = callback.from_user.id
    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await deny_access_callback(callback, status, record)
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
        "<b>Шаг 1 из 3:</b> Отправьте номер телефона в международном формате "
        "или войдите без SMS через QR-код.\n"
        "<i>Пример номера: +77011234567, +380991234567 или +79991234567</i>"
    )

    # Если кнопка была нажата под сообщением с файлом (документом)
    if callback.message.document:
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.answer(text, reply_markup=get_phone_keyboard())
    else:
        await callback.message.edit_text(text, reply_markup=get_phone_keyboard())

    await callback.answer()


# --- КОНВЕРТЕР ФАЙЛОВ (.session + .json <-> TData) ---


def safe_extract_zip(zip_path: str, dest_dir: str, max_total_size: int = 200 * 1024 * 1024) -> None:
    """Безопасно распаковывает .zip архив, защищая от Zip Slip и слишком больших файлов."""
    os.makedirs(dest_dir, exist_ok=True)
    dest_abs = os.path.abspath(dest_dir)
    total_size = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            normalized_name = info.filename.replace("\\", "/").lstrip("/")
            if not normalized_name or normalized_name.startswith("__MACOSX/"):
                continue

            parts = [p for p in normalized_name.split("/") if p]
            if not parts or ".." in parts:
                continue

            target_path = os.path.abspath(os.path.join(dest_abs, *parts))
            if os.path.commonpath([dest_abs, target_path]) != dest_abs:
                continue

            if info.is_dir():
                os.makedirs(target_path, exist_ok=True)
                continue

            total_size += info.file_size
            if total_size > max_total_size:
                raise ValueError("Размер распакованного архива превышает допустимый лимит.")

            os.makedirs(os.path.dirname(target_path), exist_ok=True)
            with zf.open(info, "r") as src, open(target_path, "wb") as dst:
                shutil.copyfileobj(src, dst)


def find_tdata_directory(root_dir: str) -> Optional[str]:
    """Находит папку tdata (или каталог с key_datas) внутри распакованного архива."""
    tdata_candidates: List[Tuple[int, str]] = []
    key_candidates: List[Tuple[int, str]] = []

    for current_root, dirs, files in os.walk(root_dir):
        depth = os.path.relpath(current_root, root_dir).count(os.sep)
        folder_name = os.path.basename(current_root).lower()
        lower_files = {f.lower() for f in files}

        if folder_name == "tdata":
            tdata_candidates.append((depth, current_root))
        if "key_datas" in lower_files or "key_data" in lower_files:
            key_candidates.append((depth, current_root))

    if tdata_candidates:
        tdata_candidates.sort(key=lambda x: x[0])
        return tdata_candidates[0][1]
    if key_candidates:
        key_candidates.sort(key=lambda x: x[0])
        return key_candidates[0][1]
    return None


def build_api_from_json(json_data: Optional[Dict[str, Any]]):
    """Создаёт параметры API TelegramDesktop на основе .json (если он предоставлен)."""
    api_params = API.TelegramDesktop.Generate()
    if not json_data:
        return api_params

    app_id = json_data.get("app_id") or json_data.get("api_id")
    app_hash = json_data.get("app_hash") or json_data.get("api_hash")
    if app_id and app_hash:
        try:
            api_params.api_id = int(app_id)
            api_params.api_hash = str(app_hash)
        except (TypeError, ValueError):
            pass

    if json_data.get("device"):
        api_params.device_model = str(json_data["device"])
    if json_data.get("sdk"):
        api_params.system_version = str(json_data["sdk"])
    if json_data.get("app_version"):
        api_params.app_version = str(json_data["app_version"])
    if json_data.get("lang_code"):
        api_params.lang_code = str(json_data["lang_code"])
    if json_data.get("system_lang_pack"):
        api_params.system_lang_code = str(json_data["system_lang_pack"])

    return api_params


async def convert_session_pair_to_tdata(
    session_path: str, json_path: Optional[str], work_dir: str
) -> Tuple[str, str]:
    """
    Конвертирует .session (+ опциональный .json) в архив tdata.zip.
    Возвращает (zip_path, base_label).
    """
    json_data: Optional[Dict[str, Any]] = None
    if json_path and os.path.exists(json_path):
        with open(json_path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
            if isinstance(loaded, dict):
                json_data = loaded

    api_params = build_api_from_json(json_data)
    session_base = os.path.splitext(session_path)[0]
    base_name = os.path.basename(session_base)

    client = TelegramClient(session_base, api=api_params)
    try:
        await client.connect()
        if not await client.is_user_authorized():
            raise ValueError("Сессия не авторизована или аннулирована Telegram.")

        try:
            me = await client.get_me()
            if me and getattr(me, "phone", None):
                base_name = str(me.phone).lstrip("+")
        except Exception:
            pass

        out_dir = os.path.join(work_dir, f"out_{base_name}_{int(time.time())}")
        os.makedirs(out_dir, exist_ok=True)
        tdata_dir = os.path.join(out_dir, "tdata")

        tdesk: TDesktop = await client.ToTDesktop(flag=UseCurrentSession)
        tdesk.SaveTData(tdata_dir)
    finally:
        try:
            await client.disconnect()
        except Exception:
            pass

    archive_base = os.path.join(work_dir, f"{base_name}_tdata")
    zip_path = shutil.make_archive(archive_base, "zip", root_dir=out_dir, base_dir="tdata")
    return zip_path, base_name


async def convert_single_tdata_account(
    acc: Any, acc_index: int, work_dir: str
) -> Tuple[str, str, str]:
    """
    Конвертирует один аккаунт из TDesktop в пару .session + .json.
    Возвращает (session_file_path, json_file_path, display_label).
    """
    tmp_base = os.path.join(work_dir, f"acc_{acc_index}_{int(time.time())}")
    client: Optional[TelegramClient] = None

    phone_str: Optional[str] = None
    user_id = getattr(acc, "UserId", None)
    first_name = None
    last_name = None
    username = None
    register_time = None

    api_obj = getattr(acc, "api", None) or API.TelegramDesktop

    try:
        client = await TelegramClient.FromTDesktop(
            acc, session=tmp_base, flag=UseCurrentSession
        )
        await client.connect()
        if await client.is_user_authorized():
            me = await client.get_me()
            if me:
                user_id = me.id
                first_name = me.first_name
                last_name = me.last_name
                username = me.username
                phone_str = str(me.phone).lstrip("+") if getattr(me, "phone", None) else None
                register_time = (
                    int(me.date.timestamp()) if getattr(me, "date", None) else None
                )
    finally:
        if client is not None:
            try:
                await client.disconnect()
            except Exception:
                pass

    file_label = phone_str or (str(user_id) if user_id else f"account_{acc_index + 1}")
    raw_session_file = f"{tmp_base}.session"
    if not os.path.exists(raw_session_file):
        raise ValueError("Не удалось сформировать файл .session из выбранного аккаунта TData.")

    final_session_file = os.path.join(work_dir, f"{file_label}.session")
    if os.path.abspath(raw_session_file) != os.path.abspath(final_session_file):
        if os.path.exists(final_session_file):
            final_session_file = os.path.join(work_dir, f"{file_label}_{acc_index + 1}.session")
        shutil.move(raw_session_file, final_session_file)

    final_base = os.path.splitext(os.path.basename(final_session_file))[0]
    json_data = {
        "session_file": final_base,
        "phone": phone_str,
        "register_time": register_time,
        "app_id": getattr(api_obj, "api_id", API.TelegramDesktop.api_id),
        "app_hash": getattr(api_obj, "api_hash", API.TelegramDesktop.api_hash),
        "sdk": getattr(api_obj, "system_version", API.TelegramDesktop.system_version),
        "app_version": getattr(api_obj, "app_version", API.TelegramDesktop.app_version),
        "device": getattr(api_obj, "device_model", API.TelegramDesktop.device_model),
        "lang_pack": getattr(api_obj, "lang_pack", "tdesktop"),
        "system_lang_pack": getattr(
            api_obj, "system_lang_code", API.TelegramDesktop.system_lang_code
        ),
        "lang_code": getattr(api_obj, "lang_code", API.TelegramDesktop.lang_code),
        "twoFA": None,
        "user_id": user_id,
        "first_name": first_name,
        "last_name": last_name,
        "username": username,
        "proxy": None,
    }

    final_json_file = os.path.join(work_dir, f"{final_base}.json")
    with open(final_json_file, "w", encoding="utf-8") as f:
        json.dump(json_data, f, ensure_ascii=False, indent=4)

    display_label = f"+{phone_str}" if phone_str else (f"ID {user_id}" if user_id else final_base)
    return final_session_file, final_json_file, display_label


@router.callback_query(StateFilter(AuthStates.choosing_format, ConvertStates.choosing_direction), F.data == "open_converter")
async def process_open_converter(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return

    user_id = callback.from_user.id
    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await deny_access_callback(callback, status, record)
        return

    await cleanup_session(user_id)
    await state.set_state(ConvertStates.choosing_direction)

    text = (
        "🔄 <b>Конвертер файлов</b>\n\n"
        "Выберите направление конвертации:"
    )

    if callback.message.document:
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.answer(text, reply_markup=get_converter_keyboard())
    else:
        await callback.message.edit_text(text, reply_markup=get_converter_keyboard())

    await callback.answer()


@router.callback_query(
    ConvertStates.choosing_direction,
    F.data.in_(("conv_session_to_tdata", "conv_tdata_to_session")),
)
async def process_converter_direction(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return

    user_id = callback.from_user.id
    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await deny_access_callback(callback, status, record)
        return

    await cleanup_convert_session(user_id)
    temp_dir = f"/tmp/conv_{user_id}_{int(time.time())}"
    os.makedirs(temp_dir, exist_ok=True)

    direction = callback.data
    if direction == "conv_session_to_tdata":
        convert_sessions[user_id] = {
            "temp_dir": temp_dir,
            "session_path": None,
            "json_path": None,
            "converting": False,
            "lock": asyncio.Lock(),
        }
        await state.set_state(ConvertStates.waiting_for_session_files)
        text = (
            "🔄 <b>Конвертация: .session + .json ➤ TData</b>\n\n"
            "Отправьте файлы <code>.session</code> и <code>.json</code> (можно двумя сообщениями, альбомом или одним <code>.zip</code> архивом):"
        )
    else:
        convert_sessions[user_id] = {
            "temp_dir": temp_dir,
            "tdata_dir": None,
            "accounts": [],
            "lock": asyncio.Lock(),
        }
        await state.set_state(ConvertStates.waiting_for_tdata_zip)
        text = (
            "🔄 <b>Конвертация: TData ➤ .session + .json</b>\n\n"
            "Отправьте <code>.zip</code> архив с папкой <code>tdata</code>:"
        )

    await callback.message.edit_text(text, reply_markup=get_cancel_keyboard())
    await callback.answer()


async def run_session_to_tdata_conversion(
    message: Message,
    state: FSMContext,
    user_id: int,
    session_path: str,
    json_path: Optional[str],
    work_dir: str,
    username: Optional[str] = None,
) -> None:
    wait_msg = await message.answer("⏳ Конвертирую <code>.session + .json</code> в <code>TData</code>...")
    try:
        zip_path, base_label = await convert_session_pair_to_tdata(
            session_path=session_path, json_path=json_path, work_dir=work_dir
        )
        still_active, notice_text = record_user_conversion(user_id, username, count=1)
        await message.answer_document(
            document=FSInputFile(zip_path, filename=f"{base_label}_tdata.zip"),
            caption=(
                f"🎉 <b>Готово!</b> Файл <code>.session</code> конвертирован в <code>TData</code> "
                f"(<code>{html.escape(base_label)}</code>)."
                + ("\n\nВыберите следующее действие:" if still_active else "")
            ),
            reply_markup=get_format_keyboard(user_id) if still_active else None,
        )
        await wait_msg.delete()
        await cleanup_convert_session(user_id)
        if still_active:
            await enter_menu_mode(state)
        else:
            await state.clear()
            if notice_text:
                await message.answer(notice_text)
    except Exception as e:
        logger.error(f"Ошибка конвертации .session -> TData для {user_id}: {e}")
        await cleanup_convert_session(user_id)
        await enter_menu_mode(state)
        await wait_msg.edit_text(
            f"❌ Ошибка при конвертации в <code>TData</code>: <code>{html.escape(str(e))}</code>\n\n"
            "Выберите действие:",
            reply_markup=get_format_keyboard(user_id),
        )
        return


@router.message(ConvertStates.waiting_for_session_files)
async def process_session_to_tdata_files(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id

    status, record = get_user_access_status(user_id, message.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(user_id)
        await deny_access_message(message, status, record)
        return

    conv_data = convert_sessions.get(user_id)
    if not conv_data:
        await enter_menu_mode(state)
        await message.answer(
            "⚠️ Сессия конвертера истекла. Выберите действие заново:",
            reply_markup=get_format_keyboard(user_id),
        )
        return

    if not message.document:
        await message.answer(
            "⚠️ Пожалуйста, отправьте файл <code>.session</code> и <code>.json</code> (или <code>.zip</code> архив).",
            reply_markup=get_cancel_keyboard(),
        )
        return

    doc = message.document
    filename = os.path.basename(doc.file_name or "file")
    lower_name = filename.lower()

    if not (lower_name.endswith(".session") or lower_name.endswith(".json") or lower_name.endswith(".zip")):
        await message.answer(
            "⚠️ Неподдерживаемый файл. Нужны файлы формата <code>.session</code>, <code>.json</code> или <code>.zip</code>.",
            reply_markup=get_cancel_keyboard(),
        )
        return

    async with conv_data["lock"]:
        if conv_data.get("converting"):
            return

        temp_dir = conv_data["temp_dir"]
        dest_path = os.path.join(temp_dir, filename)
        await message.bot.download(doc, destination=dest_path)

        if lower_name.endswith(".zip"):
            conv_data["converting"] = True
            extract_dir = os.path.join(temp_dir, "extracted_session")
            shutil.rmtree(extract_dir, ignore_errors=True)
            try:
                safe_extract_zip(dest_path, extract_dir)
                found_sessions: List[str] = []
                all_jsons: Dict[str, str] = {}
                for r_dir, _, files in os.walk(extract_dir):
                    for f in files:
                        full = os.path.join(r_dir, f)
                        if f.lower().endswith(".session"):
                            found_sessions.append(full)
                        elif f.lower().endswith(".json"):
                            all_jsons[os.path.splitext(f)[0].lower()] = full

                if not found_sessions:
                    conv_data["converting"] = False
                    await message.answer(
                        "❌ Внутри <code>.zip</code> архива не найден файл <code>.session</code>.",
                        reply_markup=get_cancel_keyboard(),
                    )
                    return

                chosen_session = found_sessions[0]
                stem = os.path.splitext(os.path.basename(chosen_session))[0].lower()
                chosen_json = all_jsons.get(stem) or (next(iter(all_jsons.values())) if len(all_jsons) == 1 else None)
            except Exception as e:
                conv_data["converting"] = False
                await message.answer(
                    f"❌ Ошибка чтения <code>.zip</code> архива: <code>{html.escape(str(e))}</code>",
                    reply_markup=get_cancel_keyboard(),
                )
                return

            await run_session_to_tdata_conversion(
                message, state, user_id, chosen_session, chosen_json, temp_dir,
                username=message.from_user.username,
            )
            return

        if lower_name.endswith(".session"):
            conv_data["session_path"] = dest_path
        elif lower_name.endswith(".json"):
            conv_data["json_path"] = dest_path

        session_path = conv_data.get("session_path")
        json_path = conv_data.get("json_path")

        if session_path and json_path:
            conv_data["converting"] = True
            await run_session_to_tdata_conversion(
                message, state, user_id, session_path, json_path, temp_dir,
                username=message.from_user.username,
            )
            return

        if session_path and not json_path:
            await message.answer(
                f"📄 Получен файл <code>{html.escape(filename)}</code>.\n"
                "Теперь отправьте соответствующий <code>.json</code> файл (или нажмите кнопку ниже, чтобы конвертировать без <code>.json</code>):",
                reply_markup=get_session_only_keyboard(),
            )
        elif json_path and not session_path:
            await message.answer(
                f"📄 Получен файл <code>{html.escape(filename)}</code>.\n"
                "Теперь отправьте соответствующий файл <code>.session</code>:",
                reply_markup=get_cancel_keyboard(),
            )


@router.callback_query(ConvertStates.waiting_for_session_files, F.data == "conv_run_session_only")
async def process_session_only_callback(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id

    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(user_id)
        await deny_access_callback(callback, status, record)
        return

    conv_data = convert_sessions.get(user_id)
    if not conv_data or not conv_data.get("session_path"):
        await callback.answer("⚠️ Сначала отправьте .session файл.", show_alert=True)
        return

    async with conv_data["lock"]:
        if conv_data.get("converting"):
            await callback.answer("⏳ Конвертация уже выполняется...")
            return
        conv_data["converting"] = True

    await callback.answer()
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        pass

    await run_session_to_tdata_conversion(
        callback.message,
        state,
        user_id,
        conv_data["session_path"],
        conv_data.get("json_path"),
        conv_data["temp_dir"],
        username=callback.from_user.username,
    )


async def send_converted_tdata_accounts(
    target_message: Message,
    state: FSMContext,
    user_id: int,
    selected_indices: List[int],
    accounts: List[Any],
    work_dir: str,
    username: Optional[str] = None,
) -> None:
    wait_msg = await target_message.answer(
        f"⏳ Конвертирую выбранные аккаунты ({len(selected_indices)}) в <code>.session + .json</code>..."
    )
    converted_results: List[Tuple[str, str, str]] = []

    try:
        for idx in selected_indices:
            res = await convert_single_tdata_account(accounts[idx], idx, work_dir)
            converted_results.append(res)

        still_active, notice_text = record_user_conversion(
            user_id, username, count=len(converted_results)
        )

        if len(converted_results) <= 4:
            for i, (sess_file, json_file, label) in enumerate(converted_results):
                is_last = i == len(converted_results) - 1
                await target_message.answer_document(
                    document=FSInputFile(sess_file, filename=os.path.basename(sess_file))
                )
                caption = (
                    f"📄 Файлы <code>.session</code> и <code>.json</code> для аккаунта <code>{html.escape(label)}</code>."
                )
                if is_last:
                    caption = (
                        f"🎉 <b>Готово!</b> Конвертация <code>TData ➤ .session + .json</code> завершена.\n"
                        f"Последний аккаунт: <code>{html.escape(label)}</code>."
                        + ("\n\nВыберите следующее действие:" if still_active else "")
                    )
                await target_message.answer_document(
                    document=FSInputFile(json_file, filename=os.path.basename(json_file)),
                    caption=caption,
                    reply_markup=(get_format_keyboard(user_id) if (is_last and still_active) else None),
                )
        else:
            pack_dir = os.path.join(work_dir, "sessions_pack")
            os.makedirs(pack_dir, exist_ok=True)
            for sess_file, json_file, _ in converted_results:
                shutil.copy2(sess_file, os.path.join(pack_dir, os.path.basename(sess_file)))
                shutil.copy2(json_file, os.path.join(pack_dir, os.path.basename(json_file)))
            zip_path = shutil.make_archive(
                os.path.join(work_dir, "converted_sessions"), "zip", root_dir=pack_dir
            )
            await target_message.answer_document(
                document=FSInputFile(zip_path, filename="converted_sessions.zip"),
                caption=(
                    f"🎉 <b>Готово!</b> Конвертировано аккаунтов: <b>{len(converted_results)}</b>."
                    + ("\n\nВыберите следующее действие:" if still_active else "")
                ),
                reply_markup=get_format_keyboard(user_id) if still_active else None,
            )

        await wait_msg.delete()
        await cleanup_convert_session(user_id)
        if still_active:
            await enter_menu_mode(state)
        else:
            await state.clear()
            if notice_text:
                await target_message.answer(notice_text)
    except Exception as e:
        logger.error(f"Ошибка конвертации TData -> .session + .json для {user_id}: {e}")
        await cleanup_convert_session(user_id)
        await enter_menu_mode(state)
        await wait_msg.edit_text(
            f"❌ Ошибка при конвертации <code>TData</code>: <code>{html.escape(str(e))}</code>\n\n"
            "Выберите действие:",
            reply_markup=get_format_keyboard(user_id),
        )


@router.message(ConvertStates.waiting_for_tdata_zip)
async def process_tdata_to_session_zip(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id

    status, record = get_user_access_status(user_id, message.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(user_id)
        await deny_access_message(message, status, record)
        return

    conv_data = convert_sessions.get(user_id)
    if not conv_data:
        await enter_menu_mode(state)
        await message.answer(
            "⚠️ Сессия конвертера истекла. Выберите действие заново:",
            reply_markup=get_format_keyboard(user_id),
        )
        return

    if not message.document or not (message.document.file_name or "").lower().endswith(".zip"):
        await message.answer(
            "⚠️ Пожалуйста, отправьте <code>.zip</code> архив с папкой <code>tdata</code>.",
            reply_markup=get_cancel_keyboard(),
        )
        return

    wait_msg = await message.answer("⏳ Распаковываю и проверяю <code>TData</code>...")
    temp_dir = conv_data["temp_dir"]
    zip_path = os.path.join(temp_dir, "input_tdata.zip")
    extract_dir = os.path.join(temp_dir, "extracted_tdata")

    try:
        shutil.rmtree(extract_dir, ignore_errors=True)
        await message.bot.download(message.document, destination=zip_path)
        safe_extract_zip(zip_path, extract_dir)

        tdata_dir = find_tdata_directory(extract_dir)
        if not tdata_dir:
            await wait_msg.edit_text(
                "❌ Внутри архива не найдена папка <code>tdata</code> (или файл <code>key_datas</code>).\n"
                "Проверьте архив и отправьте его снова:",
                reply_markup=get_cancel_keyboard(),
            )
            return

        tdesk = TDesktop(tdata_dir)
        if not tdesk.isLoaded() or not getattr(tdesk, "accounts", None):
            await wait_msg.edit_text(
                "❌ Не удалось загрузить аккаунты из <code>TData</code> (возможно, архив поврежден или защищен локальным паролем).",
                reply_markup=get_cancel_keyboard(),
            )
            return

        accounts = list(tdesk.accounts)
        conv_data["tdata_dir"] = tdata_dir
        conv_data["accounts"] = accounts

        if len(accounts) == 1:
            await wait_msg.delete()
            await send_converted_tdata_accounts(
                message, state, user_id, [0], accounts, temp_dir,
                username=message.from_user.username,
            )
            return

        # 2 или больше аккаунтов: уточняем детали (если возможно) и предлагаем выбор кнопками + "Оба"
        buttons: List[List[InlineKeyboardButton]] = []
        account_lines: List[str] = []

        for idx, acc in enumerate(accounts):
            acc_uid = getattr(acc, "UserId", None)
            label = f"Аккаунт {idx + 1} (ID: {acc_uid})" if acc_uid else f"Аккаунт {idx + 1}"

            # Пробуем быстро получить номер телефона / username для понятных кнопок
            probe_client: Optional[TelegramClient] = None
            probe_session = os.path.join(temp_dir, f"probe_{idx}")
            try:
                probe_client = await TelegramClient.FromTDesktop(
                    acc, session=probe_session, flag=UseCurrentSession
                )
                await probe_client.connect()
                if await probe_client.is_user_authorized():
                    me = await probe_client.get_me()
                    if me:
                        phone = f"+{str(me.phone).lstrip('+')}" if getattr(me, "phone", None) else None
                        uname = f"@{me.username}" if getattr(me, "username", None) else None
                        parts = [p for p in (phone, uname) if p]
                        if parts:
                            label = " | ".join(parts)
                        elif getattr(me, "id", None):
                            label = f"Аккаунт {idx + 1} (ID: {me.id})"
            except Exception:
                pass
            finally:
                if probe_client is not None:
                    try:
                        await probe_client.disconnect()
                    except Exception:
                        pass
                for ext in (".session", ".session-journal"):
                    if os.path.exists(probe_session + ext):
                        try:
                            os.remove(probe_session + ext)
                        except Exception:
                            pass

            account_lines.append(f"• <b>{idx + 1}.</b> {html.escape(label)}")
            buttons.append(
                [
                    InlineKeyboardButton(
                        text=f"👤 {label}",
                        callback_data=f"conv_acc_{idx}",
                    )
                ]
            )

        all_btn_text = "📦 Оба" if len(accounts) == 2 else f"📦 Все ({len(accounts)})"
        buttons.append([InlineKeyboardButton(text=all_btn_text, callback_data="conv_acc_all")])
        buttons.append([InlineKeyboardButton(text="❌ Отменить и начать заново", callback_data="cancel_action")])

        await state.set_state(ConvertStates.choosing_tdata_account)
        await wait_msg.edit_text(
            f"👥 <b>В загруженном TData найдено аккаунтов: {len(accounts)}</b>\n\n"
            + "\n".join(account_lines)
            + "\n\nВыберите, какой аккаунт конвертировать в <code>.session + .json</code>:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
        )

    except zipfile.BadZipFile:
        await wait_msg.edit_text(
            "❌ Файл поврежден или не является <code>.zip</code> архивом. Попробуйте снова:",
            reply_markup=get_cancel_keyboard(),
        )
    except Exception as e:
        logger.error(f"Ошибка разбора TData для {user_id}: {e}")
        await wait_msg.edit_text(
            f"❌ Ошибка при чтении <code>TData</code>: <code>{html.escape(str(e))}</code>",
            reply_markup=get_cancel_keyboard(),
        )


@router.callback_query(ConvertStates.choosing_tdata_account, F.data.startswith("conv_acc_"))
async def process_tdata_account_choice(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id

    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(user_id)
        await deny_access_callback(callback, status, record)
        return

    conv_data = convert_sessions.get(user_id)
    if not conv_data or not conv_data.get("accounts"):
        await cleanup_convert_session(user_id)
        await enter_menu_mode(state)
        await callback.answer("⚠️ Данные TData устарели.", show_alert=True)
        await callback.message.edit_text(
            "⚠️ Данные TData устарели. Выберите действие:",
            reply_markup=get_format_keyboard(user_id),
        )
        return

    accounts: List[Any] = conv_data["accounts"]
    choice = callback.data.replace("conv_acc_", "")

    if choice == "all":
        selected_indices = list(range(len(accounts)))
    elif choice.isdigit() and 0 <= int(choice) < len(accounts):
        selected_indices = [int(choice)]
    else:
        await callback.answer("⚠️ Некорректный выбор.", show_alert=True)
        return

    # Если у пользователя лимитный тариф (без активной подписки), проверяем достаточность остатка
    if status == "active" and record is not None and not has_active_subscription(record):
        q_rem = int(record.get("quota_remaining") or 0)
        if len(selected_indices) > q_rem:
            await callback.answer(
                f"⚠️ Недостаточно конвертаций! Осталось: {q_rem}, выбрано: {len(selected_indices)}.",
                show_alert=True,
            )
            return

    await callback.answer()
    try:
        await callback.message.delete()
    except Exception:
        pass

    await send_converted_tdata_accounts(
        callback.message, state, user_id, selected_indices, accounts, conv_data["temp_dir"],
        username=callback.from_user.username,
    )


# --- ВСПОМОГАТЕЛЬНАЯ ЛОГИКА ДЛЯ КОДА ---


WORDS_TO_DIGITS = {
    "ноль": "0", "один": "1", "два": "2", "три": "3", "четыре": "4",
    "пять": "5", "шесть": "6", "семь": "7", "восемь": "8", "девять": "9",
}


def extract_code(text: str) -> str:
    text = text.lower()
    for word, digit in WORDS_TO_DIGITS.items():
        text = text.replace(word, digit)
    return re.sub(r"\D", "", text)


# --- ШАГ 1: ПОЛУЧЕНИЕ НОМЕРА ТЕЛЕФОНА И ЗАПРОС КОДА ---


API_PROFILES = ["desktop", "ios", "macos", "android"]
API_PROFILE_LABELS = {
    "desktop": "Telegram Desktop",
    "ios": "Telegram iOS",
    "macos": "Telegram macOS",
    "android": "Telegram Android",
}


def normalize_phone_input(raw_phone: str) -> str:
    """Нормализует номер телефона любого региона (включая локальный формат 87... -> +77...)."""
    stripped = raw_phone.strip()
    digits = re.sub(r"\D", "", stripped)
    if not stripped.startswith("+") and len(digits) == 11 and digits.startswith(("87", "89")):
        digits = "7" + digits[1:]
    return "+" + digits if digits else ""


def get_telethon_proxy() -> Optional[Any]:
    """Парсит PROXY_URL (socks5://user:pass@host:port или http://...) для Telethon."""
    if not PROXY_URL:
        return None
    try:
        parsed = urlparse(PROXY_URL)
        scheme = (parsed.scheme or "").lower()
        host = parsed.hostname
        port = parsed.port
        if not host or not port:
            logger.warning("Некорректный PROXY_URL: отсутствует хост или порт.")
            return None

        proxy_type = None
        try:
            import python_socks

            type_map = {
                "socks5": python_socks.ProxyType.SOCKS5,
                "socks5h": python_socks.ProxyType.SOCKS5,
                "socks4": python_socks.ProxyType.SOCKS4,
                "http": python_socks.ProxyType.HTTP,
                "https": python_socks.ProxyType.HTTP,
            }
            proxy_type = type_map.get(scheme)
        except ImportError:
            try:
                import socks

                type_map = {
                    "socks5": socks.SOCKS5,
                    "socks5h": socks.SOCKS5,
                    "socks4": socks.SOCKS4,
                    "http": socks.HTTP,
                    "https": socks.HTTP,
                }
                proxy_type = type_map.get(scheme)
            except ImportError:
                logger.warning("Для использования PROXY_URL установите python-socks или PySocks.")
                return None

        if proxy_type is None:
            logger.warning(f"Неподдерживаемая схема прокси в PROXY_URL: {scheme}")
            return None

        cfg: Dict[str, Any] = {
            "proxy_type": proxy_type,
            "addr": host,
            "port": port,
            "rdns": True,
        }
        if parsed.username:
            cfg["username"] = parsed.username
        if parsed.password:
            cfg["password"] = parsed.password
        return cfg
    except Exception as e:
        logger.warning(f"Ошибка разбора PROXY_URL: {e}")
        return None


def create_api_profile(profile_key: str) -> Tuple[str, Any]:
    """Создаёт параметры клиента (Desktop, iOS, macOS или Android)."""
    if profile_key == "ios" and hasattr(API, "TelegramIOS"):
        return "ios", API.TelegramIOS.Generate()
    if profile_key == "macos" and hasattr(API, "TelegramMacOS"):
        return "macos", API.TelegramMacOS.Generate()
    if profile_key == "android" and hasattr(API, "TelegramAndroid"):
        return "android", API.TelegramAndroid.Generate()

    api_params = API.TelegramDesktop.Generate()
    api_params.app_version = "5.8.3 x64"
    api_params.system_version = "Windows 11"
    return "desktop", api_params


def describe_sent_code(sent_code: Any) -> Tuple[str, bool]:
    """Возвращает описание способа доставки кода и флаг, отправлен ли он уже по SMS/звонку."""
    code_type = type(getattr(sent_code, "type", None)).__name__
    next_type = type(getattr(sent_code, "next_type", None)).__name__ if getattr(sent_code, "next_type", None) else None
    timeout = getattr(sent_code, "timeout", None)

    is_sms = code_type in ("SentCodeTypeSms", "SentCodeTypeFragmentSms", "SentCodeTypeCall", "SentCodeTypeFlashCall", "SentCodeTypeMissedCall")

    if code_type == "SentCodeTypeApp":
        msg = "💬 Код отправлен в <b>приложение Telegram</b> (в чат от Telegram на активном устройстве, <b>не в SMS</b>)."
    elif code_type == "SentCodeTypeSms":
        msg = "📲 Код отправлен по <b>SMS</b> на ваш номер."
    elif code_type == "SentCodeTypeCall":
        msg = "📞 Telegram совершает <b>голосовой звонок</b> с кодом."
    elif code_type in ("SentCodeTypeFlashCall", "SentCodeTypeMissedCall"):
        msg = "📞 Ожидайте <b>входящий звонок</b> (код — последние цифры входящего номера)."
    elif code_type == "SentCodeTypeFragmentSms":
        msg = "💎 Код отправлен через платформу <b>Fragment</b>."
    elif code_type == "SentCodeTypeEmailCode":
        msg = "📧 Код отправлен на <b>привязанный Email</b>."
    elif code_type == "SentCodeTypeSetUpEmailRequired":
        msg = "📧 Для этого номера Telegram требует подтверждение <b>Email</b>."
    elif code_type == "SentCodeTypeFirebaseSms":
        msg = "🔥 Telegram запросил Firebase-проверку для Android. Нажмите кнопку <b>«Другой клиент»</b> ниже."
    else:
        msg = f"📩 Код отправлен (способ: <code>{html.escape(code_type)}</code>)."

    if next_type and not is_sms:
        if timeout:
            msg += f"\n⏳ Запрос SMS через кнопку ниже станет доступен через <b>{timeout} сек.</b>"
        else:
            msg += "\n📲 Если нужен код именно по <b>SMS</b> — нажмите кнопку ниже."
    elif not next_type and not is_sms:
        msg += "\nℹ️ Если нет доступа к приложению или нужна SMS — попробуйте нажать <b>«Не приходит SMS? Другой клиент»</b>."

    return msg, is_sms


def build_code_prompt_text(phone: str, sent_code: Any, profile_key: str) -> str:
    delivery_desc, _ = describe_sent_code(sent_code)
    profile_label = API_PROFILE_LABELS.get(profile_key, profile_key)
    return (
        f"📩 <b>Шаг 2 из 3: Код для <code>{html.escape(phone)}</code></b>\n"
        f"Клиент: <code>{html.escape(profile_label)}</code>\n\n"
        f"{delivery_desc}\n\n"
        "⚠️ <b>ВАЖНО:</b> Чтобы Telegram не заблокировал код, вводите его <b>через пробел</b> "
        "(<code>1 2 3 4 5</code>) или <b>словами</b> (<code>один два три четыре пять</code>):"
    )


async def open_client_and_send_code(
    temp_dir: str,
    digits_phone: str,
    clean_phone: str,
    profile_key: str,
) -> Tuple[TelegramClient, Any, str, Any, str]:
    """Подключает клиент выбранного профиля API и запрашивает код."""
    actual_key, api_params = create_api_profile(profile_key)
    session_path = os.path.join(temp_dir, f"{digits_phone}_{actual_key}_{int(time.time())}")
    proxy_cfg = get_telethon_proxy()
    client = TelegramClient(session_path, api=api_params, proxy=proxy_cfg)
    try:
        await client.connect()
        sent_code = await client.send_code_request(clean_phone)
        logger.info(
            f"send_code_request {clean_phone} [{actual_key}]: "
            f"type={type(getattr(sent_code, 'type', None)).__name__}, "
            f"next_type={type(getattr(sent_code, 'next_type', None)).__name__ if getattr(sent_code, 'next_type', None) else None}, "
            f"timeout={getattr(sent_code, 'timeout', None)}"
        )
        return client, sent_code, actual_key, api_params, session_path
    except Exception:
        try:
            await client.disconnect()
        except Exception:
            pass
        raise


@router.message(AuthStates.waiting_for_phone)
async def process_phone(message: Message, state: FSMContext):
    if not message.from_user:
        return

    user_id = message.from_user.id
    status, record = get_user_access_status(user_id, message.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(user_id)
        await deny_access_message(message, status, record)
        return

    raw_phone = message.text.strip() if message.text else ""
    clean_phone = normalize_phone_input(raw_phone)
    digits_phone = clean_phone.replace("+", "")

    if len(digits_phone) < 7 or len(digits_phone) > 15:
        await message.answer(
            "⚠️ Некорректный формат номера. Введите номер с кодом страны (например, <code>+77011234567</code> или <code>+79991234567</code>):",
            reply_markup=get_cancel_keyboard(),
        )
        return

    await cleanup_session(user_id)
    state_data = await state.get_data()
    chosen_format = state_data.get("chosen_format", "tdata")

    wait_msg = await message.answer("⏳ Подключаюсь к серверам Telegram и запрашиваю код...")

    temp_dir = f"/tmp/td_{user_id}_{int(time.time())}"
    os.makedirs(temp_dir, exist_ok=True)

    send_unavailable_err = getattr(telethon_errors, "SendCodeUnavailableError", None)
    phone_banned_err = getattr(telethon_errors, "PhoneNumberBannedError", None)
    phone_flood_err = getattr(telethon_errors, "PhoneNumberFloodError", None)

    profiles_to_try = ["desktop", "ios", "macos"]
    last_exc: Optional[Exception] = None

    try:
        client = None
        sent_code = None
        actual_profile = "desktop"
        api_params = None
        session_path = ""

        for idx, prof in enumerate(profiles_to_try):
            try:
                client, sent_code, actual_profile, api_params, session_path = (
                    await open_client_and_send_code(temp_dir, digits_phone, clean_phone, prof)
                )
                break
            except Exception as exc:
                last_exc = exc
                is_unavailable = send_unavailable_err is not None and isinstance(exc, send_unavailable_err)
                if is_unavailable and idx < len(profiles_to_try) - 1:
                    logger.warning(
                        f"SendCodeUnavailableError для {clean_phone} на {prof}, пробую {profiles_to_try[idx + 1]}..."
                    )
                    continue
                raise

        if client is None or sent_code is None:
            raise last_exc or RuntimeError("Не удалось отправить код.")

        has_next = getattr(sent_code, "next_type", None) is not None
        _, is_sms = describe_sent_code(sent_code)

        active_sessions[user_id] = {
            "client": client,
            "temp_dir": temp_dir,
            "phone": clean_phone,
            "phone_code_hash": sent_code.phone_code_hash,
            "format": chosen_format,
            "2fa": None,
            "api": api_params,
            "api_profile": actual_profile,
            "session_path": session_path,
            "next_type": getattr(sent_code, "next_type", None),
            "timeout": getattr(sent_code, "timeout", None) or 0,
            "sent_at": time.time(),
        }

        await state.set_state(AuthStates.waiting_for_code)
        await wait_msg.edit_text(
            build_code_prompt_text(clean_phone, sent_code, actual_profile),
            reply_markup=get_code_keyboard(has_next_type=has_next, is_sms_already=is_sms),
        )

    except PhoneNumberInvalidError:
        shutil.rmtree(temp_dir, ignore_errors=True)
        await cleanup_session(user_id)
        await wait_msg.edit_text(
            "❌ Указан неверный номер телефона. Проверьте правильность и введите его снова, или нажмите кнопку ниже:",
            reply_markup=get_cancel_keyboard(),
        )
    except FloodWaitError as e:
        shutil.rmtree(temp_dir, ignore_errors=True)
        await cleanup_session(user_id)
        await state.clear()
        await wait_msg.edit_text(
            f"⏳ Слишком много попыток входа. Telegram просит подождать {e.seconds} сек.\n\n"
            "Вы можете начать заново позже, нажав кнопку ниже:",
            reply_markup=get_cancel_keyboard(),
        )
    except Exception as e:
        shutil.rmtree(temp_dir, ignore_errors=True)
        await cleanup_session(user_id)
        await state.clear()
        if phone_banned_err is not None and isinstance(e, phone_banned_err):
            err_text = "❌ Этот номер телефона заблокирован в Telegram."
        elif phone_flood_err is not None and isinstance(e, phone_flood_err):
            err_text = "⏳ Слишком много запросов кода на этот номер. Попробуйте позже."
        elif send_unavailable_err is not None and isinstance(e, send_unavailable_err):
            err_text = (
                "❌ Telegram отклонил отправку кода на этот номер (способ доставки недоступен для текущего IP/клиента).\n"
                "Попробуйте позже или используйте мобильный/резидентный прокси (<code>PROXY_URL</code>)."
            )
        else:
            logger.error(f"Ошибка при запросе кода для {user_id}: {e}")
            err_text = f"❌ Ошибка при запросе кода: <code>{html.escape(str(e))}</code>"

        await wait_msg.edit_text(err_text, reply_markup=get_cancel_keyboard())


@router.callback_query(AuthStates.waiting_for_code, F.data == "resend_sms")
async def process_resend_sms(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id

    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(user_id)
        await deny_access_callback(callback, status, record)
        return

    session_data = active_sessions.get(user_id)
    if not session_data:
        await state.clear()
        await enter_menu_mode(state)
        await callback.answer("⚠️ Сессия истекла.", show_alert=True)
        return

    timeout = session_data.get("timeout") or 0
    sent_at = session_data.get("sent_at") or 0
    remaining = int(timeout - (time.time() - sent_at))
    if remaining > 0:
        await callback.answer(
            f"⏳ Подождите еще {remaining} сек. перед запросом SMS.",
            show_alert=True,
        )
        return

    client: TelegramClient = session_data["client"]
    phone: str = session_data["phone"]
    phone_code_hash: str = session_data["phone_code_hash"]

    await callback.answer("📲 Запрашиваю SMS...")

    try:
        new_sent_code = await client(
            ResendCodeRequest(phone_number=phone, phone_code_hash=phone_code_hash)
        )
        logger.info(
            f"ResendCodeRequest {phone} [{session_data.get('api_profile')}]: "
            f"type={type(getattr(new_sent_code, 'type', None)).__name__}, "
            f"next_type={type(getattr(new_sent_code, 'next_type', None)).__name__ if getattr(new_sent_code, 'next_type', None) else None}, "
            f"timeout={getattr(new_sent_code, 'timeout', None)}"
        )

        session_data["phone_code_hash"] = new_sent_code.phone_code_hash
        session_data["next_type"] = getattr(new_sent_code, "next_type", None)
        session_data["timeout"] = getattr(new_sent_code, "timeout", None) or 0
        session_data["sent_at"] = time.time()

        has_next = session_data["next_type"] is not None
        _, is_sms = describe_sent_code(new_sent_code)

        await callback.message.edit_text(
            build_code_prompt_text(phone, new_sent_code, session_data.get("api_profile", "desktop")),
            reply_markup=get_code_keyboard(has_next_type=has_next, is_sms_already=is_sms),
        )
    except FloodWaitError as e:
        await callback.message.answer(
            f"⏳ Telegram просит подождать {e.seconds} сек. перед следующим запросом.",
            reply_markup=get_cancel_keyboard(),
        )
    except Exception as e:
        send_unavailable_err = getattr(telethon_errors, "SendCodeUnavailableError", None)
        if send_unavailable_err is not None and isinstance(e, send_unavailable_err):
            session_data["next_type"] = None
            await callback.message.edit_text(
                "⚠️ <b>Для этого клиента SMS недоступна.</b>\n\n"
                "Нажмите кнопку <b>«📱 Не приходит SMS? Другой клиент»</b> ниже, чтобы запросить код через другой клиент Telegram (iOS / macOS / Android):",
                reply_markup=get_code_keyboard(has_next_type=False, is_sms_already=False),
            )
        else:
            logger.error(f"Ошибка ResendCodeRequest для {user_id}: {e}")
            await callback.message.answer(
                f"❌ Не удалось повторно запросить SMS: <code>{html.escape(str(e))}</code>",
                reply_markup=get_code_keyboard(
                    has_next_type=session_data.get("next_type") is not None,
                    is_sms_already=False,
                ),
            )


@router.callback_query(AuthStates.waiting_for_code, F.data == "switch_api_send_code")
async def process_switch_api(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id

    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(user_id)
        await deny_access_callback(callback, status, record)
        return

    session_data = active_sessions.get(user_id)
    if not session_data:
        await state.clear()
        await enter_menu_mode(state)
        await callback.answer("⚠️ Сессия истекла.", show_alert=True)
        return

    old_client: TelegramClient = session_data["client"]
    temp_dir: str = session_data["temp_dir"]
    clean_phone: str = session_data["phone"]
    digits_phone = clean_phone.replace("+", "")
    current_profile = session_data.get("api_profile", "desktop")

    try:
        idx = API_PROFILES.index(current_profile)
    except ValueError:
        idx = 0
    next_profile = API_PROFILES[(idx + 1) % len(API_PROFILES)]

    await callback.answer(f"🔄 Пробую {API_PROFILE_LABELS.get(next_profile, next_profile)}...")
    try:
        await callback.message.edit_text(
            f"⏳ Переключаюсь на <code>{API_PROFILE_LABELS.get(next_profile, next_profile)}</code> и запрашиваю код для <code>{html.escape(clean_phone)}</code>..."
        )
    except Exception:
        pass

    try:
        await old_client.disconnect()
    except Exception:
        pass

    try:
        client, sent_code, actual_profile, api_params, session_path = (
            await open_client_and_send_code(temp_dir, digits_phone, clean_phone, next_profile)
        )
        has_next = getattr(sent_code, "next_type", None) is not None
        _, is_sms = describe_sent_code(sent_code)

        session_data.update(
            {
                "client": client,
                "phone_code_hash": sent_code.phone_code_hash,
                "api": api_params,
                "api_profile": actual_profile,
                "session_path": session_path,
                "next_type": getattr(sent_code, "next_type", None),
                "timeout": getattr(sent_code, "timeout", None) or 0,
                "sent_at": time.time(),
            }
        )

        await callback.message.edit_text(
            build_code_prompt_text(clean_phone, sent_code, actual_profile),
            reply_markup=get_code_keyboard(has_next_type=has_next, is_sms_already=is_sms),
        )
    except FloodWaitError as e:
        await cleanup_session(user_id)
        await state.clear()
        await callback.message.edit_text(
            f"⏳ Слишком много попыток входа. Telegram просит подождать {e.seconds} сек.",
            reply_markup=get_cancel_keyboard(),
        )
    except Exception as e:
        logger.error(f"Ошибка переключения API ({next_profile}) для {user_id}: {e}")
        await cleanup_session(user_id)
        await state.clear()
        await callback.message.edit_text(
            f"❌ Ошибка при запросе кода через {API_PROFILE_LABELS.get(next_profile, next_profile)}: <code>{html.escape(str(e))}</code>",
            reply_markup=get_cancel_keyboard(),
        )


# --- ВХОД ПО QR-КОДУ ---


def generate_qr_png_bytes(url: str) -> bytes:
    """Генерирует PNG-изображение QR-кода в памяти."""
    try:
        import qrcode
    except ImportError as exc:
        raise RuntimeError(
            "Библиотека qrcode не установлена. Добавьте 'qrcode[pil]' в requirements.txt."
        ) from exc

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(url)
    qr.make(fit=True)

    buf = io.BytesIO()
    try:
        img = qr.make_image(fill_color="black", back_color="white")
        img.save(buf, format="PNG")
    except Exception:
        from qrcode.image.pure import PyPNGImage

        img = qr.make_image(image_factory=PyPNGImage)
        img.save(buf)
    return buf.getvalue()


def build_qr_caption(attempt: int = 1, max_attempts: int = 5) -> str:
    return (
        "📷 <b>Вход по QR-коду</b>\n\n"
        "1. Откройте <b>Telegram</b> на телефоне\n"
        "2. Перейдите: <b>Настройки → Устройства → Подключить устройство</b>\n"
        "3. Наведите камеру на этот QR-код\n\n"
        f"⏳ <i>Код обновляется автоматически (~30 сек., попытка {attempt}/{max_attempts}).</i>"
    )


async def qr_login_waiter(user_id: int, state: FSMContext, max_attempts: int = 5) -> None:
    """Фоново ожидает сканирования QR-кода, обновляет его при истечении и обрабатывает 2FA."""
    session_data = active_sessions.get(user_id)
    if not session_data:
        return

    client: TelegramClient = session_data["client"]
    qr_login = session_data["qr_login"]
    qr_msg: Message = session_data["qr_msg"]

    try:
        for attempt in range(1, max_attempts + 1):
            try:
                me = await qr_login.wait(timeout=30)
                current = active_sessions.get(user_id)
                if not current or current.get("client") is not client:
                    return

                clean_phone = (
                    str(me.phone).lstrip("+")
                    if getattr(me, "phone", None)
                    else str(getattr(me, "id", user_id))
                )
                current["phone"] = clean_phone

                try:
                    await qr_msg.edit_reply_markup(reply_markup=None)
                except Exception:
                    pass

                status_msg = await qr_msg.answer("✅ QR-код отсканирован!\n⚙️ Подготавливаю файлы...")
                await generate_and_send_files(qr_msg, state, status_msg, user_id=user_id)
                return

            except asyncio.TimeoutError:
                current = active_sessions.get(user_id)
                if not current or current.get("client") is not client:
                    return

                if attempt >= max_attempts:
                    await cleanup_session(user_id)
                    await enter_menu_mode(state)
                    try:
                        await qr_msg.edit_reply_markup(reply_markup=None)
                    except Exception:
                        pass
                    await qr_msg.answer(
                        "⌛️ Время действия QR-кода истекло.\n\n"
                        "Выберите формат и попробуйте снова:",
                        reply_markup=get_format_keyboard(user_id),
                    )
                    return

                await qr_login.recreate()
                new_png = generate_qr_png_bytes(qr_login.url)
                caption = build_qr_caption(attempt + 1, max_attempts)
                try:
                    await qr_msg.edit_media(
                        media=InputMediaPhoto(
                            media=BufferedInputFile(new_png, filename="qr_login.png"),
                            caption=caption,
                        ),
                        reply_markup=get_qr_keyboard(),
                    )
                except Exception:
                    new_msg = await qr_msg.answer_photo(
                        photo=BufferedInputFile(new_png, filename="qr_login.png"),
                        caption=caption,
                        reply_markup=get_qr_keyboard(),
                    )
                    current["qr_msg"] = new_msg
                    qr_msg = new_msg

            except SessionPasswordNeededError:
                current = active_sessions.get(user_id)
                if not current or current.get("client") is not client:
                    return

                await state.set_state(AuthStates.waiting_for_password)
                try:
                    await qr_msg.edit_reply_markup(reply_markup=None)
                except Exception:
                    pass
                await qr_msg.answer(
                    "🔐 <b>QR-код отсканирован!</b>\n\n"
                    "<b>Шаг 3 из 3:</b> Введите облачный пароль (2FA):",
                    reply_markup=get_cancel_keyboard(),
                )
                return

    except asyncio.CancelledError:
        return
    except FloodWaitError as e:
        await cleanup_session(user_id)
        await enter_menu_mode(state)
        await qr_msg.answer(
            f"⏳ Слишком много попыток входа. Telegram просит подождать {e.seconds} сек.",
            reply_markup=get_format_keyboard(user_id),
        )
    except Exception as e:
        logger.error(f"Ошибка QR-входа для {user_id}: {e}")
        await cleanup_session(user_id)
        await enter_menu_mode(state)
        await qr_msg.answer(
            f"❌ Ошибка при входе по QR-коду: <code>{html.escape(str(e))}</code>",
            reply_markup=get_format_keyboard(user_id),
        )


@router.callback_query(
    StateFilter(AuthStates.waiting_for_phone, AuthStates.waiting_for_code, AuthStates.waiting_for_qr),
    F.data == "login_via_qr",
)
async def process_login_via_qr(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id

    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(user_id)
        await deny_access_callback(callback, status, record)
        return

    state_data = await state.get_data()
    chosen_format = state_data.get("chosen_format", "tdata")

    await cleanup_session(user_id)
    await callback.answer("📷 Генерирую QR-код...")

    wait_msg: Optional[Message] = None
    try:
        wait_msg = await callback.message.edit_text("⏳ Подключаюсь к Telegram и создаю QR-код...")
    except Exception:
        wait_msg = await callback.message.answer("⏳ Подключаюсь к Telegram и создаю QR-код...")

    temp_dir = f"/tmp/td_{user_id}_{int(time.time())}"
    os.makedirs(temp_dir, exist_ok=True)
    session_path = os.path.join(temp_dir, "qr_temp")
    _, api_params = create_api_profile("desktop")
    client = TelegramClient(session_path, api=api_params, proxy=get_telethon_proxy())

    try:
        await client.connect()
        qr_login = await client.qr_login()
        png_bytes = generate_qr_png_bytes(qr_login.url)

        qr_msg = await callback.message.answer_photo(
            photo=BufferedInputFile(png_bytes, filename="qr_login.png"),
            caption=build_qr_caption(1, 5),
            reply_markup=get_qr_keyboard(),
        )

        if wait_msg:
            try:
                await wait_msg.delete()
            except Exception:
                pass

        active_sessions[user_id] = {
            "client": client,
            "temp_dir": temp_dir,
            "phone": None,
            "format": chosen_format,
            "2fa": None,
            "api": api_params,
            "api_profile": "desktop",
            "session_path": session_path,
            "qr_login": qr_login,
            "qr_msg": qr_msg,
            "qr_task": None,
        }

        await state.set_state(AuthStates.waiting_for_qr)
        qr_task = asyncio.create_task(qr_login_waiter(user_id, state, max_attempts=5))
        active_sessions[user_id]["qr_task"] = qr_task

    except Exception as e:
        logger.error(f"Ошибка запуска QR-входа для {user_id}: {e}")
        try:
            await client.disconnect()
        except Exception:
            pass
        shutil.rmtree(temp_dir, ignore_errors=True)
        await enter_menu_mode(state)
        err_text = f"❌ Не удалось создать QR-код: <code>{html.escape(str(e))}</code>"
        if wait_msg:
            try:
                await wait_msg.edit_text(err_text, reply_markup=get_format_keyboard(user_id))
                return
            except Exception:
                pass
        await callback.message.answer(err_text, reply_markup=get_format_keyboard(user_id))


@router.callback_query(AuthStates.waiting_for_qr, F.data == "refresh_qr")
async def process_refresh_qr(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id

    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(user_id)
        await deny_access_callback(callback, status, record)
        return

    session_data = active_sessions.get(user_id)
    if not session_data or not session_data.get("qr_login"):
        await callback.answer("⚠️ QR-сессия устарела.", show_alert=True)
        await enter_menu_mode(state)
        return

    old_task = session_data.get("qr_task")
    if old_task and not old_task.done():
        old_task.cancel()
        try:
            await old_task
        except asyncio.CancelledError:
            pass

    qr_login = session_data["qr_login"]
    await callback.answer("🔄 Обновляю QR-код...")

    try:
        await qr_login.recreate()
        new_png = generate_qr_png_bytes(qr_login.url)
        caption = build_qr_caption(1, 5)
        try:
            await callback.message.edit_media(
                media=InputMediaPhoto(
                    media=BufferedInputFile(new_png, filename="qr_login.png"),
                    caption=caption,
                ),
                reply_markup=get_qr_keyboard(),
            )
            session_data["qr_msg"] = callback.message
        except Exception:
            new_msg = await callback.message.answer_photo(
                photo=BufferedInputFile(new_png, filename="qr_login.png"),
                caption=caption,
                reply_markup=get_qr_keyboard(),
            )
            session_data["qr_msg"] = new_msg

        new_task = asyncio.create_task(qr_login_waiter(user_id, state, max_attempts=5))
        session_data["qr_task"] = new_task
    except Exception as e:
        logger.error(f"Ошибка обновления QR-кода для {user_id}: {e}")
        await cleanup_session(user_id)
        await enter_menu_mode(state)
        await callback.message.answer(
            f"❌ Не удалось обновить QR-код: <code>{html.escape(str(e))}</code>",
            reply_markup=get_format_keyboard(user_id),
        )


@router.message(AuthStates.waiting_for_qr)
async def process_waiting_for_qr_message(message: Message, state: FSMContext):
    if not message.from_user:
        return
    status, record = get_user_access_status(message.from_user.id, message.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(message.from_user.id)
        await deny_access_message(message, status, record)
        return

    await message.answer(
        "📷 Отсканируйте QR-код выше в приложении Telegram "
        "(<b>Настройки → Устройства → Подключить устройство</b>) или нажмите кнопку ниже:",
        reply_markup=get_qr_keyboard(),
    )


# --- ШАГ 2: ПОЛУЧЕНИЕ КОДА ПОДТВЕРЖДЕНИЯ ---


@router.message(AuthStates.waiting_for_code)
async def process_code(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id

    status, record = get_user_access_status(user_id, message.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(user_id)
        await deny_access_message(message, status, record)
        return

    session_data = active_sessions.get(user_id)
    if not session_data:
        await state.clear()
        await message.answer("⚠️ Сессия истекла. Нажмите /start")
        return

    code = extract_code(message.text or "")
    if not code:
        await message.answer(
            "⚠️ Не удалось распознать цифры. Введите код через пробел или словами:",
            reply_markup=get_cancel_keyboard(),
        )
        return

    client: TelegramClient = session_data["client"]
    phone: str = session_data["phone"]
    phone_code_hash = session_data.get("phone_code_hash")

    wait_msg = await message.answer("⏳ Проверяю код...")

    try:
        await client.sign_in(phone=phone, code=code, phone_code_hash=phone_code_hash)
        await generate_and_send_files(message, state, wait_msg)

    except SessionPasswordNeededError:
        await state.set_state(AuthStates.waiting_for_password)
        await wait_msg.edit_text(
            "🔐 <b>Шаг 3 из 3:</b> Введите облачный пароль (2FA):",
            reply_markup=get_cancel_keyboard(),
        )
    except PhoneCodeInvalidError:
        await wait_msg.edit_text(
            "❌ Неверный код. Попробуйте ввести его еще раз:",
            reply_markup=get_cancel_keyboard(),
        )
    except PhoneCodeExpiredError:
        await cleanup_session(user_id)
        await state.clear()
        await wait_msg.edit_text(
            "❌ <b>Telegram аннулировал код!</b>\n\n"
            "Это происходит, если вы ввели код обычными цифрами с того же аккаунта, куда он пришел.\n"
            "Нажмите /start и в следующий раз введите код <b>словами</b> (например: <code>пять два ноль один четыре</code>).",
            reply_markup=get_cancel_keyboard(),
        )
    except Exception as e:
        logger.error(f"Ошибка при вводе кода для {user_id}: {e}")
        await cleanup_session(user_id)
        await state.clear()
        await wait_msg.edit_text(
            f"❌ Ошибка авторизации: <code>{html.escape(str(e))}</code>",
            reply_markup=get_cancel_keyboard(),
        )


# --- ШАГ 3: ПОЛУЧЕНИЕ ОБЛАЧНОГО ПАРОЛЯ 2FA ---


@router.message(AuthStates.waiting_for_password)
async def process_password(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id

    status, record = get_user_access_status(user_id, message.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(user_id)
        await deny_access_message(message, status, record)
        return

    session_data = active_sessions.get(user_id)
    if not session_data:
        await state.clear()
        await enter_menu_mode(state)
        await message.answer(
            "⚠️ Время сессии истекло или операция была отменена. Начните заново:",
            reply_markup=get_format_keyboard(user_id),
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
            reply_markup=get_cancel_keyboard(),
        )
    except Exception as e:
        logger.error(f"Ошибка 2FA для {user_id}: {e}")
        await cleanup_session(user_id)
        await state.clear()
        await wait_msg.edit_text(
            f"❌ Ошибка при вводе пароля: <code>{html.escape(str(e))}</code>\n\n"
            "Попробуйте начать заново, нажав кнопку ниже:",
            reply_markup=get_cancel_keyboard(),
        )


# --- ФИНАЛ: ГЕНЕРАЦИЯ ВЫБРАННОГО ФОРМАТА И ОТПРАВКА ---


async def generate_and_send_files(
    message: Message,
    state: FSMContext,
    status_msg: Message,
    user_id: Optional[int] = None,
):
    target_uid = user_id if user_id is not None else (message.from_user.id if message.from_user else None)
    if target_uid is None:
        return
    user_id = target_uid

    session_data = active_sessions.get(user_id)
    if not session_data:
        return

    client: TelegramClient = session_data["client"]
    temp_dir: str = session_data["temp_dir"]
    chosen_format: str = session_data.get("format", "tdata")
    two_fa_password: Optional[str] = session_data.get("2fa")
    api_params = session_data.get("api") or API.TelegramDesktop

    await status_msg.edit_text("✅ Авторизация успешна!\n⚙️ Подготавливаю файлы...")

    try:
        me = await client.get_me()
        raw_phone = session_data.get("phone") or (getattr(me, "phone", None) if me else None)
        clean_phone = (
            str(raw_phone).replace("+", "")
            if raw_phone
            else str(getattr(me, "id", user_id))
        )

        # 1. Если нужен .session + .json (или оба формата)
        if chosen_format in ("session", "both"):
            json_data = {
                "session_file": clean_phone,
                "phone": clean_phone,
                "register_time": int(me.date.timestamp()) if getattr(me, "date", None) else None,
                "app_id": api_params.api_id,
                "app_hash": api_params.api_hash,
                "sdk": api_params.system_version,
                "app_version": api_params.app_version,
                "device": api_params.device_model,
                "lang_pack": "tdesktop",
                "system_lang_pack": api_params.system_lang_code,
                "lang_code": api_params.lang_code,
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

        # Приводим имя файла .session к <clean_phone>.session (если использовался другой профиль/имя)
        session_base = session_data.get("session_path") or os.path.join(temp_dir, clean_phone)
        actual_session_file = f"{session_base}.session"
        target_session_file = os.path.join(temp_dir, f"{clean_phone}.session")
        if os.path.exists(actual_session_file) and os.path.abspath(actual_session_file) != os.path.abspath(target_session_file):
            shutil.move(actual_session_file, target_session_file)

        # Удаляем старые временные .session файлы от предыдущих попыток переключения API
        for fname in os.listdir(temp_dir):
            if fname.endswith((".session", ".session-journal")) and fname != f"{clean_phone}.session":
                try:
                    os.remove(os.path.join(temp_dir, fname))
                except Exception:
                    pass

        await status_msg.edit_text("📤 Отправляю файлы...")

        uname_for_record = (
            message.from_user.username
            if message.from_user and message.from_user.id == user_id
            else None
        )
        still_active, notice_text = record_user_conversion(
            user_id, uname_for_record, count=1
        )
        done_markup = get_format_keyboard(user_id) if still_active else None
        next_hint = "\n\nЧтобы создать еще один, нажмите кнопку ниже:" if still_active else ""

        # Отправка в зависимости от выбранного формата
        if chosen_format == "tdata":
            archive_base = os.path.join(temp_dir, f"{clean_phone}_tdata")
            zip_path = shutil.make_archive(
                archive_base, "zip", root_dir=temp_dir, base_dir="tdata"
            )
            await message.answer_document(
                document=FSInputFile(zip_path, filename=f"{clean_phone}_tdata.zip"),
                caption=(
                    f"🎉 <b>Готово!</b> Архив <code>tdata</code> для номера <code>+{clean_phone}</code>.{next_hint}"
                ),
                reply_markup=done_markup,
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
                    f"🎉 <b>Готово!</b> Файлы <code>.session</code> и <code>.json</code> для номера <code>+{clean_phone}</code>.{next_hint}"
                ),
                reply_markup=done_markup,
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
                        f"<code>{clean_phone}.session</code> и <code>{clean_phone}.json</code>.{next_hint}"
                    ),
                    reply_markup=done_markup,
                )
            finally:
                if os.path.exists(zip_path):
                    os.remove(zip_path)

        await status_msg.delete()
        await cleanup_session(user_id)
        if still_active:
            await enter_menu_mode(state)
        else:
            await state.clear()
            if notice_text:
                await message.answer(notice_text)

    except Exception as e:
        logger.error(f"Ошибка генерации файлов для {user_id}: {e}")
        await cleanup_session(user_id)
        await enter_menu_mode(state)
        await status_msg.edit_text(
            f"❌ Ошибка при создании файлов: <code>{html.escape(str(e))}</code>\n\n"
            "Попробуйте начать заново:",
            reply_markup=get_format_keyboard(user_id),
        )


# --- СИСТЕМА ТИКЕТОВ ПОДДЕРЖКИ ---


def format_user_access_summary(user_id: int, username: Optional[str]) -> str:
    status, rec = get_user_access_status(user_id, username)
    now = time.time()
    if status == "owner":
        return "владелец"
    if status == "active" and rec is not None:
        if has_active_subscription(rec, now):
            return f"подписка ({format_remaining(rec['expires_at'] - now)})"
        q_rem = int(rec.get("quota_remaining") or 0)
        return f"лимит ({q_rem} конв.)"
    if status == "expired":
        return "подписка истекла"
    if status == "quota_expired":
        return "конвертации сгорели"
    if status == "quota_exhausted":
        return "конвертации исчерпаны"
    return "нет доступа"


async def show_support_prompt(
    target_message: Message,
    state: FSMContext,
    user_id: int,
    username: Optional[str],
    edit: bool = False,
) -> None:
    if user_id == OWNER_ID:
        all_t = tickets_db.get("tickets", [])
        open_tickets = [t for t in all_t if t.get("status") == "open"]
        closed_tickets = [t for t in all_t if t.get("status") != "open"]
        text = (
            "🎫 <b>Режим администратора поддержки</b>\n\n"
            f"🟢 Открытых тикетов: <b>{len(open_tickets)}</b>\n"
            f"📁 Закрытых тикетов: <b>{len(closed_tickets)}</b>\n\n"
            "Выберите список тикетов или перейдите в админ-панель:"
        )
        kb = get_support_admin_keyboard(len(open_tickets), len(closed_tickets))
        if edit:
            try:
                await target_message.edit_text(text, reply_markup=kb)
                return
            except Exception:
                pass
        await target_message.answer(text, reply_markup=kb)
        return

    open_ticket = find_open_ticket_by_user(user_id)
    ticket_id = int(open_ticket["ticket_id"]) if open_ticket else None
    allow_menu = is_user_allowed(user_id, username)

    await state.set_state(SupportStates.in_ticket)
    await state.update_data(ticket_id=ticket_id)

    if ticket_id is not None:
        text = (
            f"💬 <b>Поддержка — Тикет #{ticket_id}</b>\n\n"
            "Ваш тикет уже открыт. Отправьте сюда сообщение, фото или файл — "
            "бот сразу передаст их администратору, а ответ придёт в этот чат."
        )
    else:
        text = (
            "💬 <b>Поддержка</b>\n\n"
            "Опишите ваш вопрос или проблему одним или несколькими сообщениями "
            "(можно прикрепить скриншот или файл).\n\n"
            "После отправки сообщения будет открыт тикет, и оно сразу поступит администратору."
        )

    kb = get_user_ticket_keyboard(ticket_id, allow_menu=allow_menu)
    if edit:
        try:
            await target_message.edit_text(text, reply_markup=kb)
            return
        except Exception:
            pass
    await target_message.answer(text, reply_markup=kb)


@router.message(Command("support"), StateFilter("*"))
async def cmd_support(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    await cleanup_session(user_id)
    await show_support_prompt(
        message, state, user_id, message.from_user.username, edit=False
    )


@router.callback_query(F.data == "open_support", StateFilter("*"))
async def process_open_support(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    await cleanup_session(user_id)

    is_media = bool(callback.message.photo or callback.message.document)
    if is_media:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass

    await show_support_prompt(
        callback.message,
        state,
        user_id,
        callback.from_user.username,
        edit=not is_media,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("user_open_ticket_"), StateFilter("*"))
async def process_user_open_specific_ticket(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    raw_id = callback.data.replace("user_open_ticket_", "")
    if not raw_id.isdigit():
        await callback.answer("⚠️ Некорректный тикет.", show_alert=True)
        return

    ticket = find_ticket_by_id(int(raw_id))
    if not ticket or int(ticket.get("user_id", 0)) != user_id:
        await callback.answer("⚠️ Тикет не найден.", show_alert=True)
        return

    if ticket.get("status") != "open":
        await callback.answer("🔒 Этот тикет уже закрыт.", show_alert=True)
        await show_support_prompt(
            callback.message, state, user_id, callback.from_user.username, edit=False
        )
        return

    await cleanup_session(user_id)
    await state.set_state(SupportStates.in_ticket)
    await state.update_data(ticket_id=ticket["ticket_id"])
    allow_menu = is_user_allowed(user_id, callback.from_user.username)
    await callback.message.answer(
        f"💬 <b>Тикет #{ticket['ticket_id']}</b>\n\n"
        "Напишите ваше сообщение или отправьте файл для поддержки:",
        reply_markup=get_user_ticket_keyboard(ticket["ticket_id"], allow_menu=allow_menu),
    )
    await callback.answer()


@router.callback_query(F.data == "support_exit_menu", StateFilter("*"))
async def process_support_exit_menu(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    await state.clear()
    await cleanup_session(user_id)

    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status in ("owner", "active"):
        await enter_menu_mode(state)
        text = (
            "👋 <b>Главное меню</b>\n\n"
            "Выберите, в каком формате вы хотите получить ваш аккаунт после входа:"
        )
        try:
            await callback.message.edit_text(text, reply_markup=get_format_keyboard(user_id))
        except Exception:
            await callback.message.answer(text, reply_markup=get_format_keyboard(user_id))
    else:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        await callback.message.answer(
            build_denial_text(user_id, status, record),
            reply_markup=get_support_only_keyboard(),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("user_close_ticket_"), StateFilter("*"))
async def process_user_close_ticket(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    raw_id = callback.data.replace("user_close_ticket_", "")
    if not raw_id.isdigit():
        await callback.answer("⚠️ Некорректный тикет.", show_alert=True)
        return

    ticket = find_ticket_by_id(int(raw_id))
    if not ticket or int(ticket.get("user_id", 0)) != user_id:
        await callback.answer("⚠️ Тикет не найден.", show_alert=True)
        return

    if ticket.get("status") == "open":
        ticket["status"] = "closed"
        ticket["updated_at"] = time.time()
        save_tickets_db()

        uname = f"@{ticket['username']}" if ticket.get("username") else f"ID {user_id}"
        try:
            await callback.bot.send_message(
                chat_id=OWNER_ID,
                text=f"🔒 Пользователь ({html.escape(uname)}) закрыл <b>Тикет #{ticket['ticket_id']}</b>.",
                reply_markup=get_admin_back_keyboard("admin_tickets_open", "🎫 Открытые тикеты"),
            )
        except Exception:
            pass

    await state.clear()
    status, record = get_user_access_status(user_id, callback.from_user.username)
    closed_msg = f"🔒 <b>Тикет #{ticket['ticket_id']} закрыт.</b>\n\nЕсли появятся новые вопросы, вы всегда можете открыть новый тикет в поддержке."
    if status in ("owner", "active"):
        await enter_menu_mode(state)
        try:
            await callback.message.edit_text(
                closed_msg + "\n\nВыберите следующее действие:",
                reply_markup=get_format_keyboard(user_id),
            )
        except Exception:
            await callback.message.answer(
                closed_msg + "\n\nВыберите следующее действие:",
                reply_markup=get_format_keyboard(user_id),
            )
    else:
        try:
            await callback.message.edit_text(
                closed_msg, reply_markup=get_support_only_keyboard()
            )
        except Exception:
            await callback.message.answer(
                closed_msg, reply_markup=get_support_only_keyboard()
            )
    await callback.answer(f"Тикет #{ticket['ticket_id']} закрыт")


@router.message(SupportStates.in_ticket)
async def process_user_ticket_message(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    if user_id == OWNER_ID:
        await state.clear()
        await enter_menu_mode(state)
        return

    username = message.from_user.username
    full_name = message.from_user.full_name or "Пользователь"
    data = await state.get_data()
    ticket_id = data.get("ticket_id")
    ticket = find_ticket_by_id(int(ticket_id)) if ticket_id else None
    if not ticket or ticket.get("status") != "open" or int(ticket.get("user_id", 0)) != user_id:
        ticket = find_open_ticket_by_user(user_id)

    is_new = False
    if ticket is None:
        ticket = create_support_ticket(user_id, username, full_name)
        is_new = True
    else:
        if username:
            ticket["username"] = username.lstrip("@").lower()
        ticket["full_name"] = full_name
        ticket["updated_at"] = time.time()

    await state.update_data(ticket_id=ticket["ticket_id"])
    t_id = int(ticket["ticket_id"])

    uname_part = f"@{html.escape(username)}" if username else "без username"
    access_summary = format_user_access_summary(user_id, username)
    title = f"🆕 <b>Новый тикет #{t_id}</b>" if is_new else f"📩 <b>Сообщение в Тикет #{t_id}</b>"
    header = (
        f"{title}\n"
        f"👤 От: <b>{html.escape(full_name)}</b> ({uname_part} | ID: <code>{user_id}</code>)\n"
        f"🔑 Доступ: <i>{html.escape(access_summary)}</i>"
    )

    is_plain_text = bool(
        message.text and not message.photo and not message.document and not message.video
        and not message.voice and not message.audio and not message.sticker
    )
    hist_text = message.text if is_plain_text else f"[Вложение] {message.caption or ''}".strip()
    append_ticket_message(ticket, "user", hist_text)

    try:
        if is_plain_text:
            sent_hdr = await message.bot.send_message(
                chat_id=OWNER_ID,
                text=f"{header}\n\n💬 <b>Сообщение:</b>\n{html.escape(message.text)}",
                reply_markup=get_owner_ticket_keyboard(t_id),
            )
            ticket.setdefault("owner_msg_ids", []).append(sent_hdr.message_id)
        else:
            sent_hdr = await message.bot.send_message(
                chat_id=OWNER_ID,
                text=f"{header}\n\n📎 <i>Вложение от пользователя ниже:</i>",
                reply_markup=get_owner_ticket_keyboard(t_id),
            )
            ticket.setdefault("owner_msg_ids", []).append(sent_hdr.message_id)
            copied = await message.copy_to(
                chat_id=OWNER_ID,
                reply_to_message_id=sent_hdr.message_id,
            )
            ticket["owner_msg_ids"].append(copied.message_id)

        ticket["owner_msg_ids"] = ticket["owner_msg_ids"][-30:]
        save_tickets_db()

        allow_menu = is_user_allowed(user_id, username)
        confirm_text = (
            f"✅ <b>Тикет #{t_id} создан!</b> Ваше сообщение отправлено в поддержку. "
            "Можете дополнить его или дождаться ответа прямо в этом чате."
            if is_new
            else f"✅ Сообщение добавлено в <b>Тикет #{t_id}</b> и отправлено в поддержку."
        )
        await message.answer(
            confirm_text,
            reply_markup=get_user_ticket_keyboard(t_id, allow_menu=allow_menu),
        )
    except Exception as e:
        logger.error(f"Ошибка пересылки тикета #{t_id} владельцу {OWNER_ID}: {e}")
        await message.answer(
            "❌ Не удалось доставить сообщение администратору. Попробуйте позже.",
            reply_markup=get_user_ticket_keyboard(t_id, allow_menu=is_user_allowed(user_id, username)),
        )


def build_tickets_list_view(filter_status: str = "open") -> Tuple[str, InlineKeyboardMarkup]:
    all_t = tickets_db.get("tickets", [])
    open_cnt = sum(1 for t in all_t if t.get("status") == "open")
    closed_cnt = len(all_t) - open_cnt

    if filter_status == "open":
        filtered = [t for t in all_t if t.get("status") == "open"]
        title = f"🟢 <b>Открытые тикеты ({len(filtered)}):</b>"
        empty_msg = "🟢 <b>Открытых тикетов поддержки нет.</b>"
        refresh_cb = "admin_tickets_open"
        switch_btn = InlineKeyboardButton(
            text=f"📁 Закрытые ({closed_cnt})", callback_data="admin_tickets_closed"
        )
    else:
        filtered = [t for t in all_t if t.get("status") != "open"]
        title = f"📁 <b>Закрытые тикеты ({len(filtered)}):</b>"
        empty_msg = "📁 <b>Закрытых тикетов пока нет.</b>"
        refresh_cb = "admin_tickets_closed"
        switch_btn = InlineKeyboardButton(
            text=f"🟢 Открытые ({open_cnt})", callback_data="admin_tickets_open"
        )

    buttons: List[List[InlineKeyboardButton]] = []
    if not filtered:
        buttons.append([switch_btn, InlineKeyboardButton(text="🔄 Обновить", callback_data=refresh_cb)])
        buttons.append([InlineKeyboardButton(text="🛠 Админ-панель", callback_data="admin_panel")])
        return empty_msg, InlineKeyboardMarkup(inline_keyboard=buttons)

    lines = []
    for t in reversed(filtered[-10:]):
        t_id = int(t["ticket_id"])
        u_id = int(t["user_id"])
        uname_raw = t.get("username")
        uname = f"@{html.escape(uname_raw)}" if uname_raw else "без username"
        short_who = f"@{uname_raw}" if uname_raw else str(u_id)
        fname = html.escape(t.get("full_name") or "Пользователь")
        updated = format_timestamp(float(t.get("updated_at") or t.get("created_at") or time.time()))
        lines.append(
            f"• <b>Тикет #{t_id}</b> — {fname} ({uname}, <code>{u_id}</code>) | {updated}"
        )
        if filter_status == "open":
            buttons.append(
                [
                    InlineKeyboardButton(
                        text=f"🎫 #{t_id} • {short_who}", callback_data=f"admin_ticket_view_{t_id}"
                    ),
                    InlineKeyboardButton(
                        text="💬 Ответить", callback_data=f"ticket_reply_{t_id}"
                    ),
                    InlineKeyboardButton(
                        text="🔒", callback_data=f"owner_close_ticket_{t_id}"
                    ),
                ]
            )
        else:
            buttons.append(
                [
                    InlineKeyboardButton(
                        text=f"📁 #{t_id} • {short_who}", callback_data=f"admin_ticket_view_{t_id}"
                    ),
                    InlineKeyboardButton(
                        text="🔓 Открыть", callback_data=f"owner_reopen_ticket_{t_id}"
                    ),
                ]
            )

    buttons.append([switch_btn, InlineKeyboardButton(text="🔄 Обновить", callback_data=refresh_cb)])
    buttons.append([InlineKeyboardButton(text="🛠 Админ-панель", callback_data="admin_panel")])
    return title + "\n\n" + "\n".join(lines), InlineKeyboardMarkup(inline_keyboard=buttons)


def build_ticket_card_view(ticket: Dict[str, Any]) -> Tuple[str, InlineKeyboardMarkup]:
    t_id = int(ticket["ticket_id"])
    u_id = int(ticket["user_id"])
    is_open = ticket.get("status") == "open"
    status_lbl = "🟢 Открыт" if is_open else "🔒 Закрыт"
    uname = f"@{html.escape(ticket['username'])}" if ticket.get("username") else "без username"
    fname = html.escape(ticket.get("full_name") or "Пользователь")
    access_summary = format_user_access_summary(u_id, ticket.get("username"))
    updated = format_timestamp(float(ticket.get("updated_at") or ticket.get("created_at") or time.time()))

    msgs = ticket.get("messages") or []
    if msgs:
        hist_lines = []
        for m in msgs[-8:]:
            who = "👤 Юзер" if m.get("sender") == "user" else "👨‍💻 Поддержка"
            hist_lines.append(f"<b>{who}:</b> {html.escape(str(m.get('text') or ''))}")
        history_block = "\n\n📜 <b>История переписки:</b>\n" + "\n".join(hist_lines)
    else:
        history_block = "\n\n📜 <i>История сообщений пуста.</i>"

    text = (
        f"🎫 <b>Карточка Тикета #{t_id}</b> [{status_lbl}]\n"
        f"👤 Пользователь: <b>{fname}</b> ({uname} | ID: <code>{u_id}</code>)\n"
        f"🔑 Доступ: <i>{html.escape(access_summary)}</i>\n"
        f"🕒 Обновлён: <code>{updated}</code>"
        f"{history_block}"
    )

    rows: List[List[InlineKeyboardButton]] = []
    if is_open:
        rows.append(
            [
                InlineKeyboardButton(text="💬 Ответить", callback_data=f"ticket_reply_{t_id}"),
                InlineKeyboardButton(text="🔒 Закрыть тикет", callback_data=f"owner_close_ticket_{t_id}"),
            ]
        )
        back_cb = "admin_tickets_open"
    else:
        rows.append(
            [
                InlineKeyboardButton(text="🔓 Переоткрыть тикет", callback_data=f"owner_reopen_ticket_{t_id}")
            ]
        )
        back_cb = "admin_tickets_closed"

    rows.append(
        [
            InlineKeyboardButton(text="⬅️ К тикетам", callback_data=back_cb),
            InlineKeyboardButton(text="🛠 Админ-панель", callback_data="admin_panel"),
        ]
    )
    return text, InlineKeyboardMarkup(inline_keyboard=rows)


@router.message(Command("tickets"), StateFilter("*"))
async def cmd_tickets(message: Message):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return

    text, kb = build_tickets_list_view("open")
    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data.in_(("admin_tickets_open", "admin_tickets_closed")), StateFilter("*"))
async def process_admin_tickets_list_cb(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await enter_menu_mode(state)
    flt = "open" if callback.data == "admin_tickets_open" else "closed"
    text, kb = build_tickets_list_view(flt)
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception as e:
        if "message is not modified" in str(e).lower():
            await callback.answer("Актуально")
            return
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("admin_ticket_view_"), StateFilter("*"))
async def process_admin_ticket_view(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    raw_id = callback.data.replace("admin_ticket_view_", "")
    if not raw_id.isdigit():
        await callback.answer("⚠️ Некорректный тикет.", show_alert=True)
        return
    ticket = find_ticket_by_id(int(raw_id))
    if not ticket:
        await callback.answer("⚠️ Тикет не найден.", show_alert=True)
        return
    text, kb = build_ticket_card_view(ticket)
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("ticket_reply_"), StateFilter("*"))
async def process_owner_ticket_reply_btn(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    raw_id = callback.data.replace("ticket_reply_", "")
    if not raw_id.isdigit():
        await callback.answer("⚠️ Некорректный тикет.", show_alert=True)
        return

    ticket = find_ticket_by_id(int(raw_id))
    if not ticket:
        await callback.answer("⚠️ Тикет не найден.", show_alert=True)
        return
    if ticket.get("status") != "open":
        await callback.answer(f"🔒 Тикет #{ticket['ticket_id']} уже закрыт.", show_alert=True)
        return

    await state.set_state(SupportStates.owner_replying)
    await state.update_data(reply_ticket_id=ticket["ticket_id"])
    await callback.message.answer(
        f"✍️ <b>Ответ в Тикет #{ticket['ticket_id']}</b> (пользователь <code>{ticket['user_id']}</code>).\n\n"
        "Отправьте текст, фото или файл — бот передаст это пользователю:",
        reply_markup=get_owner_cancel_reply_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "owner_cancel_reply", StateFilter("*"))
async def process_owner_cancel_reply(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID:
        return
    await state.clear()
    await enter_menu_mode(state)
    if callback.message:
        try:
            await callback.message.edit_text(
                "❌ Режим ответа на тикет отменён.",
                reply_markup=get_admin_back_keyboard("admin_tickets_open", "🎫 К тикетам"),
            )
        except Exception:
            pass
    await callback.answer("Отменено")


@router.callback_query(F.data.startswith("owner_reopen_ticket_"), StateFilter("*"))
async def process_owner_reopen_ticket(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    raw_id = callback.data.replace("owner_reopen_ticket_", "")
    if not raw_id.isdigit():
        await callback.answer("⚠️ Некорректный тикет.", show_alert=True)
        return

    ticket = find_ticket_by_id(int(raw_id))
    if not ticket:
        await callback.answer("⚠️ Тикет не найден.", show_alert=True)
        return

    ticket["status"] = "open"
    ticket["updated_at"] = time.time()
    save_tickets_db()

    text, kb = build_ticket_card_view(ticket)
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer(f"Тикет #{ticket['ticket_id']} переоткрыт")


@router.callback_query(F.data.startswith("owner_close_ticket_"), StateFilter("*"))
async def process_owner_close_ticket(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    raw_id = callback.data.replace("owner_close_ticket_", "")
    if not raw_id.isdigit():
        await callback.answer("⚠️ Некорректный тикет.", show_alert=True)
        return

    ticket = find_ticket_by_id(int(raw_id))
    if not ticket:
        await callback.answer("⚠️ Тикет не найден.", show_alert=True)
        return

    t_id = int(ticket["ticket_id"])
    t_uid = int(ticket["user_id"])
    if ticket.get("status") == "open":
        ticket["status"] = "closed"
        ticket["updated_at"] = time.time()
        save_tickets_db()
        try:
            await callback.bot.send_message(
                chat_id=t_uid,
                text=f"🔒 <b>Тикет #{t_id} закрыт поддержкой.</b>\n\nЕсли у вас появится новый вопрос, нажмите кнопку «💬 Поддержка».",
                reply_markup=get_format_keyboard(t_uid)
                if is_user_allowed(t_uid, ticket.get("username"))
                else get_support_only_keyboard(),
            )
        except Exception:
            pass

    data = await state.get_data()
    if data.get("reply_ticket_id") == t_id:
        await enter_menu_mode(state)

    msg_text = callback.message.text or ""
    if msg_text.startswith("🟢 Открытые тикеты") or msg_text.startswith("🎫 Карточка Тикета"):
        text, kb = build_tickets_list_view("open")
        try:
            await callback.message.edit_text(text, reply_markup=kb)
        except Exception:
            pass
    else:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        await callback.message.answer(
            f"🔒 <b>Тикет #{t_id}</b> закрыт.",
            reply_markup=get_admin_back_keyboard("admin_tickets_open", "🎫 Открытые тикеты"),
        )
    await callback.answer(f"Тикет #{t_id} закрыт")


async def deliver_owner_reply_to_ticket(
    message: Message, ticket: Dict[str, Any]
) -> bool:
    t_id = int(ticket["ticket_id"])
    target_uid = int(ticket["user_id"])
    if ticket.get("status") != "open":
        ticket["status"] = "open"
    ticket["updated_at"] = time.time()

    is_plain_text = bool(
        message.text and not message.photo and not message.document and not message.video
        and not message.voice and not message.audio and not message.sticker
    )
    hist_text = message.text if is_plain_text else f"[Вложение от поддержки] {message.caption or ''}".strip()
    append_ticket_message(ticket, "admin", hist_text)
    save_tickets_db()

    try:
        if is_plain_text:
            await message.bot.send_message(
                chat_id=target_uid,
                text=(
                    f"👨‍💻 <b>Ответ поддержки (Тикет #{t_id}):</b>\n\n"
                    f"{html.escape(message.text)}"
                ),
                reply_markup=get_user_ticket_reply_keyboard(t_id),
            )
        else:
            hdr = await message.bot.send_message(
                chat_id=target_uid,
                text=f"👨‍💻 <b>Ответ поддержки (Тикет #{t_id}):</b>",
            )
            await message.copy_to(
                chat_id=target_uid,
                reply_to_message_id=hdr.message_id,
                reply_markup=get_user_ticket_reply_keyboard(t_id),
            )
        return True
    except (TelegramForbiddenError, TelegramBadRequest) as e:
        await message.answer(
            f"❌ Не удалось доставить ответ по Тикету #{t_id} (пользователь заблокировал бота или чат недоступен): <code>{html.escape(str(e))}</code>"
        )
        return False
    except Exception as e:
        logger.error(f"Ошибка доставки ответа по тикету #{t_id}: {e}")
        await message.answer(f"❌ Ошибка отправки ответа: <code>{html.escape(str(e))}</code>")
        return False


@router.message(SupportStates.owner_replying)
async def process_owner_replying_state(message: Message, state: FSMContext):
    if not message.from_user or message.from_user.id != OWNER_ID:
        await state.clear()
        return

    data = await state.get_data()
    t_id = data.get("reply_ticket_id")
    ticket = find_ticket_by_id(int(t_id)) if t_id else None
    if not ticket:
        await enter_menu_mode(state)
        await message.answer("⚠️ Тикет не найден.", reply_markup=get_admin_back_keyboard())
        return

    ok = await deliver_owner_reply_to_ticket(message, ticket)
    await enter_menu_mode(state)
    await state.update_data(reply_ticket_id=None)
    if ok:
        await message.answer(
            f"✅ Ответ по <b>Тикету #{ticket['ticket_id']}</b> отправлен пользователю.",
            reply_markup=get_owner_ticket_keyboard(int(ticket["ticket_id"])),
        )


@router.message(
    is_owner_ticket_reply,
    StateFilter(None, AuthStates.choosing_format, SupportStates.owner_replying),
)
async def process_owner_swipe_reply(message: Message, state: FSMContext):
    if not message.reply_to_message:
        return
    ticket = find_ticket_by_owner_message(message.reply_to_message)
    if not ticket:
        return

    ok = await deliver_owner_reply_to_ticket(message, ticket)
    if ok:
        await message.answer(
            f"✅ Ответ по <b>Тикету #{ticket['ticket_id']}</b> отправлен пользователю.",
            reply_markup=get_owner_ticket_keyboard(int(ticket["ticket_id"])),
        )


# --- ОБРАБОТКА ВСЕХ ОСТАЛЬНЫХ СООБЩЕНИЙ ---


@router.message(StateFilter(None, AuthStates.choosing_format))
async def fallback_handler(message: Message, state: FSMContext):
    if not message.from_user:
        return
    uid = message.from_user.id
    status, record = get_user_access_status(
        uid, message.from_user.username
    )
    if status not in ("owner", "active"):
        await state.clear()
        await deny_access_message(message, status, record)
    else:
        await enter_menu_mode(state)
        await message.answer(
            "ℹ️ Чтобы выбрать формат и начать работу, нажмите кнопку ниже:",
            reply_markup=get_format_keyboard(uid),
        )


# --- ФОНОВАЯ ПРОВЕРКА ИСТЕЧЕНИЯ ЛИЦЕНЗИЙ И ЛИМИТОВ ---


async def license_expiration_watcher(bot: Bot) -> None:
    """Периодически проверяет истекшие подписки и сгоревшие по времени конвертации."""
    while True:
        try:
            now = time.time()
            changed = False

            for rec in list(licenses_db):
                uid = rec.get("user_id")
                if uid is None:
                    continue

                # 1. Проверяем сгорание лимитных конвертаций по времени (если нет активной подписки)
                q_exp = rec.get("quota_expires_at")
                q_rem = int(rec.get("quota_remaining") or 0)
                if (
                    not has_active_subscription(rec, now)
                    and q_exp is not None
                    and q_exp <= now
                    and q_rem > 0
                    and not rec.get("notified_quota_expired", False)
                ):
                    burned = q_rem
                    rec["quota_remaining"] = 0
                    rec["quota_burned"] = True
                    rec["notified_quota_expired"] = True
                    changed = True
                    try:
                        await bot.send_message(
                            chat_id=uid,
                            text=build_quota_expired_text(uid, rec, burned=burned),
                        )
                    except (TelegramForbiddenError, TelegramBadRequest) as e:
                        logger.info(f"Не удалось отправить уведомление о сгорании конвертаций {uid}: {e}")
                    except Exception as e:
                        logger.warning(f"Ошибка уведомления {uid} о сгорании конвертаций: {e}")

                # 2. Проверяем истечение безлимитной подписки (если нет активного лимита конвертаций)
                exp = rec.get("expires_at")
                if (
                    exp is not None
                    and exp <= now
                    and not has_active_quota(rec, now)
                    and not rec.get("notified_expired", False)
                ):
                    rec["notified_expired"] = True
                    changed = True
                    try:
                        await bot.send_message(
                            chat_id=uid,
                            text=build_expired_text(uid, rec),
                        )
                    except (TelegramForbiddenError, TelegramBadRequest) as e:
                        logger.info(f"Не удалось отправить уведомление об истечении лицензии {uid}: {e}")
                    except Exception as e:
                        logger.warning(f"Ошибка уведомления {uid} об истечении лицензии: {e}")

            if changed:
                save_licenses_db()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.error(f"Ошибка в фоновой проверке лицензий: {e}")

        await asyncio.sleep(30)


async def main():
    load_licenses_db()
    load_tickets_db()

    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.include_router(router)

    watcher_task = asyncio.create_task(license_expiration_watcher(bot))

    logger.info("Бот запущен и готов к работе...")
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        watcher_task.cancel()
        try:
            await watcher_task
        except asyncio.CancelledError:
            pass


if __name__ == "__main__":
    asyncio.run(main())
