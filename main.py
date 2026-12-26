import asyncio
import base64
import calendar
import contextvars
import hashlib
import hmac
import html
import io
import json
import logging
import os
import re
import secrets
import shutil
import socket
import string
import struct
import sys
import time
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qsl, quote, unquote, urlparse

import aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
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
    LabeledPrice,
    MenuButtonWebApp,
    Message,
    PreCheckoutQuery,
    WebAppInfo,
)

from opentele.api import API, UseCurrentSession
try:
    from opentele.api import CreateNewSession
except ImportError:
    CreateNewSession = None  # type: ignore[assignment]
from opentele.td import TDesktop
try:
    from opentele.td import Account as TDesktopAccount, AuthKey as TDesktopAuthKey, AuthKeyType as TDesktopAuthKeyType
    from opentele.td.configs import DcId as TDesktopDcId
except ImportError:
    TDesktopAccount = None  # type: ignore[assignment]
    TDesktopAuthKey = None  # type: ignore[assignment]
    TDesktopAuthKeyType = None  # type: ignore[assignment]
    TDesktopDcId = None  # type: ignore[assignment]
from opentele.tl import TelegramClient
from telethon import errors as telethon_errors
from telethon.errors import (
    FloodWaitError,
    NetworkMigrateError,
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneMigrateError,
    PhoneNumberInvalidError,
    SessionPasswordNeededError,
)
from telethon.sessions import SQLiteSession, StringSession
from telethon.tl.functions.auth import ResendCodeRequest
try:
    from telethon.tl.functions.auth import CancelCodeRequest
except ImportError:
    CancelCodeRequest = None  # type: ignore[assignment]
try:
    from telethon.errors import SendCodeUnavailableError
except ImportError:
    SendCodeUnavailableError = None  # type: ignore[assignment]
from telethon.tl import types as tl_types
from telethon.tl.tlobject import TLObject, TLRequest
from telethon.tl.functions.account import GetPasswordRequest, SetPrivacyRequest
from telethon.tl.functions.contacts import (
    DeleteContactsRequest,
    GetBlockedRequest,
    GetContactsRequest,
    UnblockRequest,
)
from telethon.utils import get_input_peer

try:
    from telethon.tl.functions.auth import SendCodeRequest
except ImportError:
    SendCodeRequest = None  # type: ignore[assignment]
try:
    from telethon.tl.functions.help import GetConfigRequest, GetNearestDcRequest
except ImportError:
    GetConfigRequest = None  # type: ignore[assignment]
    GetNearestDcRequest = None  # type: ignore[assignment]
try:
    from telethon.tl.functions.help import GetAppConfigRequest
except ImportError:
    GetAppConfigRequest = None  # type: ignore[assignment]

try:
    from telethon.tl.functions.contacts import ResetSavedRequest
except ImportError:
    ResetSavedRequest = None  # type: ignore[assignment]
try:
    from telethon.errors import UserMigrateError
except ImportError:
    UserMigrateError = None  # type: ignore[assignment]
try:
    from telethon.tl.functions.updates import GetStateRequest
except ImportError:
    GetStateRequest = None  # type: ignore[assignment]
try:
    from telethon.tl.functions.account import UpdateStatusRequest
except ImportError:
    UpdateStatusRequest = None  # type: ignore[assignment]
try:
    from telethon.tl.functions.channels import LeaveChannelRequest
except ImportError:
    LeaveChannelRequest = None  # type: ignore[assignment]
try:
    from telethon.tl.functions.messages import DeleteChatUserRequest
except ImportError:
    DeleteChatUserRequest = None  # type: ignore[assignment]
try:
    from telethon.tl.types import InputUserSelf
except ImportError:
    InputUserSelf = None  # type: ignore[assignment]

# Настройка логирования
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
PROXIES_FILE = os.path.join(DATA_DIR, "proxies.json")
PUBLIC_PROXIES_FILE = os.path.join(DATA_DIR, "public_proxies.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
ANNOUNCEMENTS_FILE = os.path.join(DATA_DIR, "announcements.json")
KNOWN_USERS_FILE = os.path.join(DATA_DIR, "known_users.json")
ERROR_REPORTS_FILE = os.path.join(DATA_DIR, "error_reports.json")
USER_AUTOSETTINGS_FILE = os.path.join(DATA_DIR, "user_autosettings.json")
STARS_SETTINGS_FILE = os.path.join(DATA_DIR, "stars_settings.json")
STARS_PAYMENTS_FILE = os.path.join(DATA_DIR, "stars_payments.json")
ACTIVATION_KEYS_FILE = os.path.join(DATA_DIR, "activation_keys.json")
LEADERBOARD_PREFS_FILE = os.path.join(DATA_DIR, "leaderboard_prefs.json")
PASSKEYS_DIR = os.path.join(DATA_DIR, "passkeys")
PASSKEY_RP_ID = "telegram.org"
ADMIN_PUB_PROXIES_PER_PAGE = 10
USER_PUB_PROXIES_PER_PAGE = 8
ADMIN_ANNOUNCEMENTS_PER_PAGE = 6
PROXY_URL = os.getenv("PROXY_URL", "").strip()
PORT = int(os.getenv("PORT", "8080"))
WEBAPP_DIST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist")
DEFAULT_WEBAPP_DOMAIN = "chatass-production.up.railway.app"

if not BOT_TOKEN or not OWNER_ID:
    logger.critical("Не заданы переменные окружения BOT_TOKEN или OWNER_ID!")
    sys.exit(1)


_WEBAPP_BOOT_TS = str(int(time.time()))


def get_webapp_build_version() -> str:
    index_path = os.path.join(WEBAPP_DIST_DIR, "index.html")
    assets_dir = os.path.join(WEBAPP_DIST_DIR, "assets")
    try:
        if os.path.exists(index_path):
            digest = hashlib.sha1()
            digest.update(b"theme:blood-crimson:clean-brand-v2\n")
            with open(index_path, "rb") as f:
                digest.update(f.read())
            if os.path.isdir(assets_dir):
                for fname in sorted(os.listdir(assets_dir)):
                    fpath = os.path.join(assets_dir, fname)
                    if os.path.isfile(fpath):
                        st = os.stat(fpath)
                        digest.update(f"|{fname}:{st.st_size}:{int(st.st_mtime)}".encode("utf-8"))
            return digest.hexdigest()[:10]
    except Exception:
        pass
    return _WEBAPP_BOOT_TS


def get_webapp_url(versioned: bool = True) -> str:
    explicit = os.getenv("WEBAPP_URL", "").strip()
    if explicit:
        base = explicit if explicit.startswith(("http://", "https://")) else f"https://{explicit}"
    else:
        public_domain = os.getenv("PUBLIC_DOMAIN", "").strip()
        if public_domain:
            base = (
                public_domain
                if public_domain.startswith(("http://", "https://"))
                else f"https://{public_domain}"
            )
        else:
            base = f"https://{DEFAULT_WEBAPP_DOMAIN}"
    if not versioned:
        return base
    ver = get_webapp_build_version()
    sep = "&" if "?" in base else "?"
    return f"{base}{sep}v={ver}"


# Хранилище лицензий
licenses_db: List[Dict[str, Any]] = []

# Хранилище тикетов поддержки
tickets_db: Dict[str, Any] = {"next_id": 1, "tickets": []}

# Хранилище персональных прокси пользователей, публичных прокси и настроек интерфейса
user_proxies_db: Dict[str, Dict[str, Any]] = {}
public_proxies_db: List[Dict[str, Any]] = []
announcements_db: List[Dict[str, Any]] = []
known_users_db: Dict[str, Dict[str, Any]] = {}
error_reports_db: Dict[str, Any] = {"next_id": 1, "reports": []}
user_autosettings_db: Dict[str, Dict[str, Any]] = {}
CRIMSON_THEME_ID = "blood-crimson"
DEFAULT_CLEAR_RGB: List[int] = [239, 35, 60]
DEFAULT_CLEAR_RGB_SECONDARY: List[int] = [153, 27, 27]
LEGACY_DEFAULT_RGB_PAIRS = (
    ([56, 189, 248], [168, 85, 247]),
    ([56, 189, 248], [56, 189, 248]),
    ([14, 165, 233], [168, 85, 247]),
)
DEFAULT_UI_SETTINGS: Dict[str, Any] = {
    "theme": CRIMSON_THEME_ID,
    "clear_rgb": list(DEFAULT_CLEAR_RGB),
    "clear_rgb_secondary": list(DEFAULT_CLEAR_RGB_SECONDARY),
    "clear_rgb_mode": "gradient",
    "updated_at": 0.0,
}
ui_settings_db: Dict[str, Any] = {
    "theme": CRIMSON_THEME_ID,
    "clear_rgb": list(DEFAULT_CLEAR_RGB),
    "clear_rgb_secondary": list(DEFAULT_CLEAR_RGB_SECONDARY),
    "clear_rgb_mode": "gradient",
    "updated_at": 0.0,
}
DEFAULT_STARS_PACKAGES: List[Dict[str, Any]] = [
    {"id": "pkg_5", "conversions_count": 5, "stars_price": 7, "label": "Старт", "enabled": True},
    {"id": "pkg_10", "conversions_count": 10, "stars_price": 12, "label": "Популярный", "enabled": True},
    {"id": "pkg_15", "conversions_count": 15, "stars_price": 15, "label": "Выгодный", "enabled": True},
]
ADDON_FEATURE_KEYS: Tuple[str, ...] = ("clear", "passkey", "autosetup")
ADDON_FEATURE_META: Dict[str, Dict[str, str]] = {
    "clear": {"title": "Очистка аккаунта", "short": "Очистка"},
    "passkey": {"title": "Создание Passkey", "short": "Passkey"},
    "autosetup": {"title": "Автонастройка", "short": "Автонастройка"},
}
DEFAULT_ADDON_PRICING: Dict[str, Dict[str, Any]] = {
    "clear": {
        "enabled": True,
        "unlimited_enabled": True,
        "unlimited_price": 150,
        "unit_enabled": True,
        "unit_price": 8,
        "packages": [
            {"id": "clear_5", "uses_count": 5, "stars_price": 30, "label": "Старт", "enabled": True},
            {"id": "clear_20", "uses_count": 20, "stars_price": 100, "label": "Выгодно", "enabled": True},
        ],
    },
    "passkey": {
        "enabled": True,
        "unlimited_enabled": True,
        "unlimited_price": 200,
        "unit_enabled": True,
        "unit_price": 15,
        "packages": [
            {"id": "pk_3", "uses_count": 3, "stars_price": 35, "label": "Старт", "enabled": True},
            {"id": "pk_10", "uses_count": 10, "stars_price": 90, "label": "Про", "enabled": True},
        ],
    },
    "autosetup": {
        "enabled": True,
        "unlimited_enabled": True,
        "unlimited_price": 150,
        "unit_enabled": True,
        "unit_price": 8,
        "packages": [
            {"id": "auto_5", "uses_count": 5, "stars_price": 30, "label": "Старт", "enabled": True},
            {"id": "auto_20", "uses_count": 20, "stars_price": 100, "label": "Выгодно", "enabled": True},
        ],
    },
}


def _clone_default_addons() -> Dict[str, Dict[str, Any]]:
    return {
        k: {
            "enabled": bool(v["enabled"]),
            "unlimited_enabled": bool(v["unlimited_enabled"]),
            "unlimited_price": int(v["unlimited_price"]),
            "unit_enabled": bool(v["unit_enabled"]),
            "unit_price": int(v["unit_price"]),
            "packages": [dict(p) for p in v["packages"]],
        }
        for k, v in DEFAULT_ADDON_PRICING.items()
    }


DEFAULT_STARS_SETTINGS: Dict[str, Any] = {
    "enabled": True,
    "stars_price": 7,
    "conversions_count": 5,
    "packages": [dict(p) for p in DEFAULT_STARS_PACKAGES],
    "addons": _clone_default_addons(),
    "updated_at": 0.0,
}
stars_settings_db: Dict[str, Any] = {
    **DEFAULT_STARS_SETTINGS,
    "packages": [dict(p) for p in DEFAULT_STARS_PACKAGES],
    "addons": _clone_default_addons(),
}
stars_payments_db: List[Dict[str, Any]] = []

# Временное хранилище активных клиентов Telethon:
active_sessions: Dict[int, Dict[str, Any]] = {}

# Временное хранилище конвертера файлов:
convert_sessions: Dict[int, Dict[str, Any]] = {}

# Хранилища Mini App:
webapp_auth_sessions: Dict[int, Dict[str, Any]] = {}
webapp_qr_results: Dict[int, Dict[str, Any]] = {}
WEBAPP_QR_RESULT_TTL_SEC = 900
webapp_auth_locks: Dict[int, asyncio.Lock] = {}
webapp_convert_jobs: Dict[str, Dict[str, Any]] = {}
webapp_clear_jobs: Dict[int, Dict[str, Any]] = {}
webapp_downloads: Dict[str, Dict[str, Any]] = {}
webapp_auth_logs: Dict[int, Dict[str, Any]] = {}
auth_send_cooldowns: Dict[str, float] = {}
AUTH_SEND_COOLDOWN_SEC = 10
ONLINE_TTL_SEC = 120.0
CREATING_TDATA_TTL_SEC = 45.0
online_users_state: Dict[int, Dict[str, Any]] = {}

# Дневной топ-5 конвертаций строго в памяти (обновляется каждый день, не трогает БД и остальной топ)
daily_conversions_state: Dict[str, Any] = {
    "day_key": "",
    "users": {},
}
# Топ-5 за всё время и скрытые пользователи (хранятся в локальной БД leaderboard_prefs.json)
leaderboard_prefs_db: Dict[str, Any] = {
    "hidden_users": [],
    "all_time": {},
}
leaderboard_hidden_users: set[int] = set()
# Ключи активации конвертаций (хранятся в локальной БД activation_keys.json)
activation_keys_db: List[Dict[str, Any]] = []

_CURRENT_AUTH_LOG_BUFFER: contextvars.ContextVar[Optional[List[str]]] = contextvars.ContextVar(
    "auth_log_buffer", default=None
)


def _redact_sensitive_log_text(text: str) -> str:
    return re.sub(
        r"((?:socks[45]|https?)://[^:\s/@]+:)([^@\s]+)(@)",
        r"\1***\3",
        text,
        flags=re.IGNORECASE,
    )


def append_auth_log_line(buf: Optional[List[str]], line: str) -> None:
    if buf is None:
        return
    clean = _redact_sensitive_log_text(str(line or "").strip())
    if not clean:
        return
    if len(clean) > 800:
        clean = clean[:800] + "..."
    if not buf or buf[-1] != clean:
        buf.append(clean)
        if len(buf) > 150:
            del buf[:-150]


class AuthLogCaptureHandler(logging.Handler):
    """Перехватывает консольные логи конкретного входа/номера для отчётов об ошибках."""

    def __init__(self) -> None:
        super().__init__(level=logging.INFO)
        self._fmt = logging.Formatter("%(asctime)s - [%(levelname)s] - %(name)s - %(message)s")

    def emit(self, record: logging.LogRecord) -> None:
        try:
            formatted = self._fmt.format(record)
        except Exception:
            formatted = str(record.getMessage())

        buf = _CURRENT_AUTH_LOG_BUFFER.get()
        if buf is not None:
            append_auth_log_line(buf, formatted)
            return

        msg_text = str(record.getMessage() or "")
        for _uid, meta in list(webapp_auth_logs.items()):
            ph = str(meta.get("phone") or "").strip()
            if ph and ph in msg_text:
                append_auth_log_line(meta.get("logs"), formatted)


_auth_log_capture_handler = AuthLogCaptureHandler()
if not any(isinstance(h, AuthLogCaptureHandler) for h in logging.getLogger().handlers):
    logging.getLogger().addHandler(_auth_log_capture_handler)


def get_webapp_auth_lock(user_id: int) -> asyncio.Lock:
    lock = webapp_auth_locks.get(user_id)
    if lock is None:
        lock = asyncio.Lock()
        webapp_auth_locks[user_id] = lock
    return lock

router = Router()


class AuthStates(StatesGroup):
    choosing_format = State()
    waiting_for_phone = State()
    confirming_country_vpn = State()
    waiting_for_code = State()
    waiting_for_qr = State()
    waiting_for_password = State()


class ConvertStates(StatesGroup):
    choosing_direction = State()
    waiting_for_session_files = State()
    waiting_for_tdata_zip = State()
    waiting_for_tdata_passcode = State()
    choosing_tdata_account = State()


class AdminStates(StatesGroup):
    waiting_for_db_zip = State()
    waiting_lic_add_target = State()
    waiting_lic_add_duration = State()
    waiting_lic_amount_target = State()
    waiting_lic_amount_count = State()
    waiting_lic_amount_duration = State()
    waiting_lic_del_target = State()
    waiting_for_public_proxy = State()
    waiting_for_announcement = State()
    waiting_stars_price = State()
    waiting_stars_conversions = State()


class SupportStates(StatesGroup):
    in_ticket = State()
    owner_replying = State()


class ProxyStates(StatesGroup):
    waiting_for_proxy = State()


class PasskeyStates(StatesGroup):
    waiting_for_files = State()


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


def _parse_rgb_triplet(raw_val: Any, fallback: List[int]) -> List[int]:
    if isinstance(raw_val, (list, tuple)) and len(raw_val) == 3:
        parsed_rgb: List[int] = []
        valid = True
        for ch in raw_val:
            try:
                val = int(ch)
                parsed_rgb.append(max(0, min(255, val)))
            except (TypeError, ValueError):
                valid = False
                break
        if valid and len(parsed_rgb) == 3:
            return parsed_rgb
    return list(fallback)


def _should_migrate_legacy_ui_settings(raw: Any, norm: Dict[str, Any]) -> bool:
    if not isinstance(raw, dict):
        return False
    if str(raw.get("theme") or "").strip().lower() == CRIMSON_THEME_ID:
        return False
    pair = (norm["clear_rgb"], norm["clear_rgb_secondary"])
    if pair in LEGACY_DEFAULT_RGB_PAIRS:
        return True
    if float(norm.get("updated_at") or 0.0) <= 0.0:
        return True
    return False


def normalize_ui_settings(raw: Any, *, migrate_legacy: bool = False) -> Dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    rgb = _parse_rgb_triplet(data.get("clear_rgb"), DEFAULT_CLEAR_RGB)
    rgb_secondary = _parse_rgb_triplet(data.get("clear_rgb_secondary"), DEFAULT_CLEAR_RGB_SECONDARY)
    mode = str(data.get("clear_rgb_mode") or "gradient").strip().lower()
    if mode not in ("custom", "gradient", "rainbow"):
        mode = "gradient"
    try:
        updated_at = float(data.get("updated_at") or 0.0)
    except (TypeError, ValueError):
        updated_at = 0.0
    norm = {
        "theme": CRIMSON_THEME_ID,
        "clear_rgb": rgb,
        "clear_rgb_secondary": rgb_secondary,
        "clear_rgb_mode": mode,
        "updated_at": updated_at,
    }
    if migrate_legacy and _should_migrate_legacy_ui_settings(data, norm):
        return {
            "theme": CRIMSON_THEME_ID,
            "clear_rgb": list(DEFAULT_CLEAR_RGB),
            "clear_rgb_secondary": list(DEFAULT_CLEAR_RGB_SECONDARY),
            "clear_rgb_mode": "gradient",
            "updated_at": 0.0,
        }
    return norm


def save_ui_settings_db() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = f"{SETTINGS_FILE}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(ui_settings_db, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, SETTINGS_FILE)


def load_ui_settings_db() -> None:
    global ui_settings_db
    if not os.path.exists(SETTINGS_FILE):
        ui_settings_db = normalize_ui_settings(DEFAULT_UI_SETTINGS)
        return
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        base_norm = normalize_ui_settings(raw, migrate_legacy=False)
        migrated = _should_migrate_legacy_ui_settings(raw, base_norm)
        ui_settings_db = normalize_ui_settings(raw, migrate_legacy=True)
        if migrated or not isinstance(raw, dict) or raw.get("theme") != CRIMSON_THEME_ID:
            save_ui_settings_db()
            if migrated:
                logger.info(
                    "Настройки интерфейса мигрированы на тему blood-crimson: "
                    f"RGB={ui_settings_db['clear_rgb']} -> {ui_settings_db['clear_rgb_secondary']}"
                )
        logger.info(
            f"Загружены настройки интерфейса (theme={ui_settings_db['theme']}, "
            f"mode={ui_settings_db['clear_rgb_mode']}, RGB={ui_settings_db['clear_rgb']})"
        )
    except Exception as e:
        logger.error(f"Ошибка загрузки {SETTINGS_FILE}: {e}")
        ui_settings_db = normalize_ui_settings(DEFAULT_UI_SETTINGS)


def format_conversions_word(count: int) -> str:
    n = abs(int(count)) % 100
    n1 = n % 10
    if 11 <= n <= 19:
        return "конвертаций"
    if n1 == 1:
        return "конвертацию"
    if 2 <= n1 <= 4:
        return "конвертации"
    return "конвертаций"


def _normalize_stars_package_item(item: Any, fallback_idx: int = 1) -> Optional[Dict[str, Any]]:
    if not isinstance(item, dict):
        return None
    try:
        price = int(item.get("stars_price") or 0)
    except (TypeError, ValueError):
        return None
    try:
        count = int(item.get("conversions_count") or 0)
    except (TypeError, ValueError):
        return None
    if price < 1 or count < 1:
        return None
    price = max(1, min(100000, price))
    count = max(1, min(100000, count))
    raw_id = str(item.get("id") or "").strip()
    pkg_id = re.sub(r"[^a-zA-Z0-9_-]", "", raw_id)[:32] or f"pkg_{count}_{price}_{fallback_idx}"
    label = str(item.get("label") or "").strip()[:32]
    enabled = bool(item.get("enabled", True))
    return {
        "id": pkg_id,
        "conversions_count": count,
        "stars_price": price,
        "label": label,
        "enabled": enabled,
    }


def normalize_stars_settings(raw: Any) -> Dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    enabled = bool(data.get("enabled", True))

    raw_packages = data.get("packages")
    packages: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    if isinstance(raw_packages, list):
        for idx, item in enumerate(raw_packages[:20], start=1):
            norm = _normalize_stars_package_item(item, idx)
            if norm is None:
                continue
            base_id = norm["id"]
            unique_id = base_id
            suffix = 2
            while unique_id in seen_ids:
                unique_id = f"{base_id[:28]}_{suffix}"
                suffix += 1
            norm["id"] = unique_id
            seen_ids.add(unique_id)
            packages.append(norm)
    else:
        # Автоматическая миграция со старого одиночного формата stars_settings.json
        legacy_price = data.get("stars_price")
        legacy_count = data.get("conversions_count")
        if legacy_price is not None and legacy_count is not None:
            try:
                lp = max(1, min(100000, int(legacy_price)))
                lc = max(1, min(100000, int(legacy_count)))
                packages.append(
                    {
                        "id": f"pkg_{lc}",
                        "conversions_count": lc,
                        "stars_price": lp,
                        "label": "Базовый",
                        "enabled": True,
                    }
                )
            except (TypeError, ValueError):
                packages = [dict(p) for p in DEFAULT_STARS_PACKAGES]
        else:
            packages = [dict(p) for p in DEFAULT_STARS_PACKAGES]

    primary = next((p for p in packages if p.get("enabled")), packages[0] if packages else None)
    if primary is not None:
        stars_price = int(primary["stars_price"])
        conversions_count = int(primary["conversions_count"])
    else:
        try:
            stars_price = max(1, min(100000, int(data.get("stars_price") or DEFAULT_STARS_SETTINGS["stars_price"])))
        except (TypeError, ValueError):
            stars_price = int(DEFAULT_STARS_SETTINGS["stars_price"])
        try:
            conversions_count = max(1, min(100000, int(data.get("conversions_count") or DEFAULT_STARS_SETTINGS["conversions_count"])))
        except (TypeError, ValueError):
            conversions_count = int(DEFAULT_STARS_SETTINGS["conversions_count"])

    addons_cfg = normalize_addons_settings(data.get("addons"))

    try:
        updated_at = float(data.get("updated_at") or 0.0)
    except (TypeError, ValueError):
        updated_at = 0.0

    return {
        "enabled": enabled,
        "stars_price": stars_price,
        "conversions_count": conversions_count,
        "packages": packages,
        "addons": addons_cfg,
        "updated_at": updated_at,
    }


def _normalize_addon_package_item(
    item: Any, feature_key: str, fallback_idx: int = 1
) -> Optional[Dict[str, Any]]:
    if not isinstance(item, dict):
        return None
    try:
        price = int(item.get("stars_price") or 0)
    except (TypeError, ValueError):
        return None
    try:
        uses = int(item.get("uses_count") or item.get("conversions_count") or 0)
    except (TypeError, ValueError):
        return None
    if price < 1 or uses < 1:
        return None
    price = max(1, min(100000, price))
    uses = max(1, min(100000, uses))
    raw_id = str(item.get("id") or "").strip()
    pkg_id = re.sub(r"[^a-zA-Z0-9_-]", "", raw_id)[:32] or f"{feature_key}_{uses}_{price}_{fallback_idx}"
    label = str(item.get("label") or "").strip()[:32]
    enabled = bool(item.get("enabled", True))
    return {
        "id": pkg_id,
        "uses_count": uses,
        "stars_price": price,
        "label": label,
        "enabled": enabled,
    }


def normalize_addon_feature_config(feature_key: str, raw: Any) -> Dict[str, Any]:
    defaults = DEFAULT_ADDON_PRICING[feature_key]
    data = raw if isinstance(raw, dict) else {}
    enabled = bool(data.get("enabled", defaults["enabled"]))
    unlimited_enabled = bool(data.get("unlimited_enabled", defaults["unlimited_enabled"]))
    try:
        unlimited_price = int(data.get("unlimited_price") or defaults["unlimited_price"])
    except (TypeError, ValueError):
        unlimited_price = int(defaults["unlimited_price"])
    unlimited_price = max(1, min(100000, unlimited_price))

    unit_enabled = bool(data.get("unit_enabled", defaults["unit_enabled"]))
    try:
        unit_price = int(data.get("unit_price") or defaults["unit_price"])
    except (TypeError, ValueError):
        unit_price = int(defaults["unit_price"])
    unit_price = max(1, min(100000, unit_price))

    raw_pkgs = data.get("packages")
    packages: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()
    if isinstance(raw_pkgs, list):
        for idx, item in enumerate(raw_pkgs[:20], start=1):
            norm = _normalize_addon_package_item(item, feature_key, idx)
            if norm is None:
                continue
            base_id = norm["id"]
            unique_id = base_id
            suffix = 2
            while unique_id in seen_ids:
                unique_id = f"{base_id[:28]}_{suffix}"
                suffix += 1
            norm["id"] = unique_id
            seen_ids.add(unique_id)
            packages.append(norm)
    else:
        packages = [dict(p) for p in defaults["packages"]]

    return {
        "enabled": enabled,
        "unlimited_enabled": unlimited_enabled,
        "unlimited_price": unlimited_price,
        "unit_enabled": unit_enabled,
        "unit_price": unit_price,
        "packages": packages,
    }


def normalize_addons_settings(raw: Any) -> Dict[str, Dict[str, Any]]:
    data = raw if isinstance(raw, dict) else {}
    return {
        key: normalize_addon_feature_config(key, data.get(key))
        for key in ADDON_FEATURE_KEYS
    }


def save_stars_settings_db() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = f"{STARS_SETTINGS_FILE}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(stars_settings_db, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, STARS_SETTINGS_FILE)


def load_stars_settings_db() -> None:
    global stars_settings_db
    if not os.path.exists(STARS_SETTINGS_FILE):
        stars_settings_db = normalize_stars_settings(DEFAULT_STARS_SETTINGS)
        return
    try:
        with open(STARS_SETTINGS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        stars_settings_db = normalize_stars_settings(raw)
        logger.info(
            "Загружены настройки Stars-оплаты: "
            f"enabled={stars_settings_db['enabled']}, "
            f"price={stars_settings_db['stars_price']} XTR, "
            f"conversions={stars_settings_db['conversions_count']}"
        )
    except Exception as e:
        logger.error(f"Ошибка загрузки {STARS_SETTINGS_FILE}: {e}")
        stars_settings_db = normalize_stars_settings(DEFAULT_STARS_SETTINGS)


def save_stars_payments_db() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = f"{STARS_PAYMENTS_FILE}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(stars_payments_db, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, STARS_PAYMENTS_FILE)


def load_stars_payments_db() -> None:
    global stars_payments_db
    if not os.path.exists(STARS_PAYMENTS_FILE):
        stars_payments_db = []
        return
    try:
        with open(STARS_PAYMENTS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, list):
            cleaned: List[Dict[str, Any]] = []
            for item in raw:
                if not isinstance(item, dict):
                    continue
                charge_id = str(item.get("charge_id") or "").strip()
                if not charge_id:
                    continue
                try:
                    uid = int(item.get("user_id") or 0)
                except (TypeError, ValueError):
                    uid = 0
                if uid <= 0:
                    continue
                cleaned.append(
                    {
                        "charge_id": charge_id,
                        "user_id": uid,
                        "username": str(item.get("username") or "").lstrip("@") or None,
                        "stars_paid": max(1, int(item.get("stars_paid") or 1)),
                        "conversions_granted": max(0, int(item.get("conversions_granted") or 0)),
                        "kind": str(item.get("kind") or "conversions"),
                        "feature_key": str(item.get("feature_key") or "") or None,
                        "mode": str(item.get("mode") or "") or None,
                        "amount_granted": int(item.get("amount_granted")) if item.get("amount_granted") is not None else None,
                        "payload": str(item.get("payload") or ""),
                        "created_at": float(item.get("created_at") or time.time()),
                    }
                )
            stars_payments_db = cleaned[-2000:]
        else:
            stars_payments_db = []
    except Exception as e:
        logger.error(f"Ошибка загрузки {STARS_PAYMENTS_FILE}: {e}")
        stars_payments_db = []


def has_stars_payment_charge(charge_id: str) -> bool:
    cid = str(charge_id or "").strip()
    if not cid:
        return False
    return any(str(p.get("charge_id") or "") == cid for p in stars_payments_db)


def record_stars_payment(
    charge_id: str,
    user_id: int,
    username: Optional[str],
    stars_paid: int,
    conversions_granted: int,
    payload: str,
    *,
    kind: str = "conversions",
    feature_key: Optional[str] = None,
    mode: Optional[str] = None,
    amount_granted: Optional[int] = None,
) -> Dict[str, Any]:
    entry = {
        "charge_id": str(charge_id).strip(),
        "user_id": int(user_id),
        "username": str(username).lstrip("@") if username else None,
        "stars_paid": max(1, int(stars_paid)),
        "conversions_granted": max(0, int(conversions_granted)),
        "kind": str(kind or "conversions"),
        "feature_key": feature_key,
        "mode": mode,
        "amount_granted": amount_granted,
        "payload": str(payload or ""),
        "created_at": time.time(),
    }
    stars_payments_db.append(entry)
    if len(stars_payments_db) > 2000:
        stars_payments_db[:] = stars_payments_db[-2000:]
    save_stars_payments_db()
    return entry


def serialize_stars_offer() -> Dict[str, Any]:
    cfg = normalize_stars_settings(stars_settings_db)
    addons_raw = cfg.get("addons") or normalize_addons_settings({})
    addons_out = {
        key: {
            **{kk: vv for kk, vv in addons_raw[key].items() if kk != "packages"},
            "packages": [dict(p) for p in addons_raw[key].get("packages", [])],
        }
        for key in ADDON_FEATURE_KEYS
    }
    return {
        "enabled": cfg["enabled"],
        "stars_price": cfg["stars_price"],
        "conversions_count": cfg["conversions_count"],
        "packages": [dict(p) for p in cfg.get("packages", [])],
        "addons": addons_out,
        "updated_at": cfg["updated_at"],
    }


def get_addon_config(feature_key: str) -> Optional[Dict[str, Any]]:
    if feature_key not in ADDON_FEATURE_KEYS:
        return None
    offer = serialize_stars_offer()
    return offer["addons"].get(feature_key)


def find_addon_package(feature_key: str, package_id: Optional[str]) -> Optional[Dict[str, Any]]:
    cfg = get_addon_config(feature_key)
    if not cfg or not cfg.get("enabled"):
        return None
    enabled_pkgs = [p for p in cfg.get("packages", []) if p.get("enabled")]
    if not enabled_pkgs:
        return None
    if package_id:
        pid = str(package_id).strip()
        for p in enabled_pkgs:
            if str(p.get("id")) == pid:
                return p
    return enabled_pkgs[0]


def get_enabled_stars_packages() -> List[Dict[str, Any]]:
    offer = serialize_stars_offer()
    if not offer["enabled"]:
        return []
    return [p for p in offer.get("packages", []) if p.get("enabled")]


def find_stars_package(package_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    enabled_pkgs = get_enabled_stars_packages()
    if not enabled_pkgs:
        return None
    if package_id:
        pid = str(package_id).strip()
        for p in enabled_pkgs:
            if str(p.get("id")) == pid:
                return p
    return enabled_pkgs[0]


def get_stars_stats() -> Dict[str, Any]:
    return {
        "payments_count": len(stars_payments_db),
        "addon_payments_count": sum(1 for p in stars_payments_db if p.get("kind") == "addon"),
        "total_stars": sum(int(p.get("stars_paid") or 0) for p in stars_payments_db),
        "total_conversions": sum(
            int(p.get("conversions_granted") or 0)
            for p in stars_payments_db
            if p.get("kind") != "addon"
        ),
    }


def clamp_telegram_html_lines(lines: List[str], max_len: int = 3800) -> str:
    """Собирает HTML-строки так, чтобы итоговый текст гарантированно укладывался в лимит Telegram (4096)."""
    out: List[str] = []
    total = 0
    for line in lines:
        add_len = len(line) + (1 if out else 0)
        if total + add_len > max_len:
            out.append("<i>... список сокращён из-за ограничения длины сообщения</i>")
            break
        out.append(line)
        total += add_len
    return "\n".join(out)


def save_known_users_db() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = f"{KNOWN_USERS_FILE}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(known_users_db, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, KNOWN_USERS_FILE)


def load_known_users_db() -> None:
    global known_users_db
    if not os.path.exists(KNOWN_USERS_FILE):
        known_users_db = {}
        return
    try:
        with open(KNOWN_USERS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        cleaned: Dict[str, Dict[str, Any]] = {}
        if isinstance(raw, dict):
            for k, v in raw.items():
                if str(k).isdigit() and int(k) > 0 and isinstance(v, dict):
                    cleaned[str(k)] = {
                        "user_id": int(k),
                        "username": str(v.get("username") or "").lstrip("@") or None,
                        "full_name": str(v.get("full_name") or "").strip()[:80],
                        "last_seen": float(v.get("last_seen") or time.time()),
                    }
        known_users_db = cleaned
        logger.info(f"Загружено известных пользователей бота: {len(known_users_db)}")
    except Exception as e:
        logger.error(f"Ошибка загрузки {KNOWN_USERS_FILE}: {e}")
        known_users_db = {}


def track_known_user(
    user_id: Optional[int],
    username: Optional[str] = None,
    full_name: Optional[str] = None,
) -> None:
    if not user_id or int(user_id) <= 0:
        return
    key = str(int(user_id))
    now = time.time()
    clean_uname = str(username).strip().lstrip("@") if username else None
    clean_name = str(full_name or "").strip()[:80]
    prev = known_users_db.get(key)
    changed = prev is None
    if prev is not None:
        if (clean_uname and prev.get("username") != clean_uname) or (
            clean_name and prev.get("full_name") != clean_name
        ):
            changed = True
        elif now - float(prev.get("last_seen") or 0.0) >= 3600:
            changed = True
    known_users_db[key] = {
        "user_id": int(user_id),
        "username": clean_uname or (prev.get("username") if prev else None),
        "full_name": clean_name or (prev.get("full_name") if prev else ""),
        "last_seen": now,
    }
    if changed:
        try:
            save_known_users_db()
        except Exception as e:
            logger.warning(f"Не удалось сохранить known_users_db: {e}")


def touch_online_user(
    user_id: Optional[int],
    username: Optional[str] = None,
    full_name: Optional[str] = None,
    *,
    surface: str = "bot",
    action: Optional[str] = None,
    is_creating_tdata: bool = False,
) -> None:
    if not user_id or int(user_id) <= 0:
        return
    uid = int(user_id)
    now = time.time()
    clean_uname = str(username).strip().lstrip("@") if username else None
    clean_name = str(full_name or "").strip()[:80]
    prev = online_users_state.get(uid) or {}
    known = known_users_db.get(str(uid)) or {}
    entry: Dict[str, Any] = {
        "user_id": uid,
        "username": clean_uname or prev.get("username") or known.get("username"),
        "full_name": clean_name or prev.get("full_name") or known.get("full_name") or "",
        "bot_seen_at": float(prev.get("bot_seen_at") or 0.0),
        "miniapp_seen_at": float(prev.get("miniapp_seen_at") or 0.0),
        "tdata_seen_at": float(prev.get("tdata_seen_at") or 0.0),
        "last_seen": now,
        "action": action or prev.get("action") or ("в Mini App" if surface == "miniapp" else "использует бота"),
    }
    if surface == "miniapp":
        entry["miniapp_seen_at"] = now
    elif surface == "bot":
        entry["bot_seen_at"] = now
    if is_creating_tdata:
        entry["tdata_seen_at"] = now
        if action:
            entry["action"] = action
    online_users_state[uid] = entry


def get_online_stats_snapshot() -> Dict[str, Any]:
    now = time.time()
    active_creating_uids: set[int] = set()
    active_bot_uids: set[int] = set()
    active_miniapp_uids: set[int] = set()

    for uid in list(active_sessions.keys()):
        if isinstance(uid, int) and uid > 0:
            active_bot_uids.add(uid)
            active_creating_uids.add(uid)
    for uid in list(convert_sessions.keys()):
        if isinstance(uid, int) and uid > 0:
            active_bot_uids.add(uid)
            active_creating_uids.add(uid)
    for uid in list(webapp_auth_sessions.keys()):
        if isinstance(uid, int) and uid > 0:
            active_miniapp_uids.add(uid)
            active_creating_uids.add(uid)
    for uid, job in list(webapp_clear_jobs.items()):
        if isinstance(uid, int) and uid > 0 and job.get("status") == "running":
            active_miniapp_uids.add(uid)
            active_creating_uids.add(uid)
    for job in list(webapp_convert_jobs.values()):
        uid = job.get("user_id")
        if isinstance(uid, int) and uid > 0 and now - float(job.get("created_at") or 0.0) <= ONLINE_TTL_SEC:
            active_miniapp_uids.add(uid)
            active_creating_uids.add(uid)

    all_candidate_uids = (
        set(online_users_state.keys())
        | active_bot_uids
        | active_miniapp_uids
        | active_creating_uids
    )
    online_users_out: List[Dict[str, Any]] = []
    stale_uids: List[int] = []

    for uid in all_candidate_uids:
        st = online_users_state.get(uid) or {}
        bot_seen = float(st.get("bot_seen_at") or 0.0)
        miniapp_seen = float(st.get("miniapp_seen_at") or 0.0)
        tdata_seen = float(st.get("tdata_seen_at") or 0.0)
        in_bot = (now - bot_seen <= ONLINE_TTL_SEC) or (uid in active_bot_uids)
        in_miniapp = (now - miniapp_seen <= ONLINE_TTL_SEC) or (uid in active_miniapp_uids)
        creating_tdata = (now - tdata_seen <= CREATING_TDATA_TTL_SEC) or (uid in active_creating_uids)

        if not (in_bot or in_miniapp or creating_tdata):
            stale_uids.append(uid)
            continue

        known = known_users_db.get(str(uid)) or {}
        last_seen = max(float(st.get("last_seen") or 0.0), bot_seen, miniapp_seen, tdata_seen) or now
        online_users_out.append(
            {
                "user_id": uid,
                "username": st.get("username") or known.get("username"),
                "full_name": st.get("full_name") or known.get("full_name") or "",
                "in_bot": in_bot,
                "in_miniapp": in_miniapp,
                "creating_tdata": creating_tdata,
                "action": (
                    "создаёт TData / сессию"
                    if creating_tdata
                    else (st.get("action") or ("в Mini App" if in_miniapp else "в боте"))
                ),
                "last_seen": last_seen,
            }
        )

    for uid in stale_uids:
        online_users_state.pop(uid, None)

    online_users_out.sort(key=lambda x: x["last_seen"], reverse=True)
    return {
        "online_total": len(online_users_out),
        "online_bot": sum(1 for u in online_users_out if u["in_bot"]),
        "online_miniapp": sum(1 for u in online_users_out if u["in_miniapp"]),
        "online_creating_tdata": sum(1 for u in online_users_out if u["creating_tdata"]),
        "online_users": online_users_out[:30],
    }


def _get_current_day_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _ensure_daily_leaderboard_fresh() -> str:
    day_key = _get_current_day_key()
    if daily_conversions_state.get("day_key") != day_key:
        daily_conversions_state["day_key"] = day_key
        daily_conversions_state["users"] = {}
    return day_key


def _resolve_display_name(
    user_id: int,
    username: Optional[str] = None,
    full_name: Optional[str] = None,
) -> str:
    clean_name = str(full_name or "").strip()[:48]
    if clean_name:
        return clean_name
    st = online_users_state.get(user_id) or {}
    if st.get("full_name"):
        return str(st["full_name"]).strip()[:48]
    known = known_users_db.get(str(user_id)) or {}
    if known.get("full_name"):
        return str(known["full_name"]).strip()[:48]
    clean_uname = str(username or st.get("username") or known.get("username") or "").strip().lstrip("@")
    if clean_uname:
        return f"@{clean_uname}"[:48]
    return f"User #{user_id}"


def save_leaderboard_prefs_db() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    leaderboard_prefs_db["hidden_users"] = sorted(int(uid) for uid in leaderboard_hidden_users if int(uid) > 0)
    tmp_path = f"{LEADERBOARD_PREFS_FILE}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(leaderboard_prefs_db, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, LEADERBOARD_PREFS_FILE)


def sync_all_time_leaderboard_from_licenses(save_if_changed: bool = False) -> None:
    all_time_map: Dict[str, Dict[str, Any]] = leaderboard_prefs_db.setdefault("all_time", {})
    changed = False
    for rec in licenses_db:
        uid = rec.get("user_id")
        if uid is None or not str(uid).isdigit() or int(uid) <= 0:
            continue
        cnt = max(0, int(rec.get("converted_count") or 0))
        if cnt <= 0:
            continue
        k = str(int(uid))
        prev = all_time_map.get(k) or {}
        prev_cnt = max(0, int(prev.get("count") or 0))
        if cnt > prev_cnt or not prev:
            all_time_map[k] = {
                "count": max(cnt, prev_cnt),
                "name": str(prev.get("name") or "").strip() or _resolve_display_name(int(uid), rec.get("username")),
                "username": rec.get("username") or prev.get("username"),
                "updated_at": float(prev.get("updated_at") or rec.get("granted_at") or time.time()),
            }
            changed = True
    if changed and save_if_changed:
        save_leaderboard_prefs_db()


def load_leaderboard_prefs_db() -> None:
    global leaderboard_prefs_db, leaderboard_hidden_users
    if not os.path.exists(LEADERBOARD_PREFS_FILE):
        leaderboard_prefs_db = {"hidden_users": [], "all_time": {}}
        leaderboard_hidden_users = set()
        sync_all_time_leaderboard_from_licenses(save_if_changed=False)
        return
    try:
        with open(LEADERBOARD_PREFS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        hidden_set: set[int] = set()
        all_time_clean: Dict[str, Dict[str, Any]] = {}
        if isinstance(raw, dict):
            raw_hidden = raw.get("hidden_users") or []
            if isinstance(raw_hidden, list):
                for item in raw_hidden:
                    if str(item).isdigit() and int(item) > 0:
                        hidden_set.add(int(item))
            raw_all = raw.get("all_time") or {}
            if isinstance(raw_all, dict):
                for k, v in raw_all.items():
                    if not str(k).isdigit() or int(k) <= 0 or not isinstance(v, dict):
                        continue
                    try:
                        cnt = max(0, int(v.get("count") or 0))
                    except (TypeError, ValueError):
                        cnt = 0
                    if cnt <= 0:
                        continue
                    all_time_clean[str(int(k))] = {
                        "count": cnt,
                        "name": str(v.get("name") or "").strip()[:48],
                        "username": str(v.get("username") or "").strip().lstrip("@") or None,
                        "updated_at": float(v.get("updated_at") or time.time()),
                    }
        leaderboard_hidden_users = hidden_set
        leaderboard_prefs_db = {
            "hidden_users": sorted(hidden_set),
            "all_time": all_time_clean,
        }
        sync_all_time_leaderboard_from_licenses(save_if_changed=False)
        logger.info(
            f"Загружены настройки топа: all_time={len(all_time_clean)}, hidden={len(hidden_set)}"
        )
    except Exception as e:
        logger.error(f"Ошибка загрузки {LEADERBOARD_PREFS_FILE}: {e}")
        leaderboard_prefs_db = {"hidden_users": [], "all_time": {}}
        leaderboard_hidden_users = set()
        sync_all_time_leaderboard_from_licenses(save_if_changed=False)


def record_all_time_conversion(
    user_id: int,
    username: Optional[str] = None,
    full_name: Optional[str] = None,
    count: int = 1,
) -> None:
    if user_id <= 0 or count <= 0:
        return
    all_time_map: Dict[str, Dict[str, Any]] = leaderboard_prefs_db.setdefault("all_time", {})
    k = str(int(user_id))
    prev = all_time_map.get(k) or {}
    rec = find_license_record(user_id=int(user_id), username=username)
    rec_cnt = max(0, int((rec or {}).get("converted_count") or 0))
    base_cnt = max(max(0, int(prev.get("count") or 0)), rec_cnt)
    display_name = _resolve_display_name(int(user_id), username=username, full_name=full_name)
    all_time_map[k] = {
        "count": base_cnt + int(count),
        "name": display_name or prev.get("name") or f"User #{user_id}",
        "username": (str(username).strip().lstrip("@") if username else prev.get("username")),
        "updated_at": time.time(),
    }
    save_leaderboard_prefs_db()


def _build_top_entries(
    source_map: Dict[Any, Dict[str, Any]],
    viewer_uid: Optional[int] = None,
) -> List[Dict[str, Any]]:
    sorted_items = sorted(
        source_map.items(),
        key=lambda kv: (-int(kv[1].get("count") or 0), float(kv[1].get("updated_at") or 0.0)),
    )
    out: List[Dict[str, Any]] = []
    for rank, (raw_uid, info) in enumerate(sorted_items[:5], start=1):
        try:
            uid_int = int(raw_uid)
        except (TypeError, ValueError):
            continue
        is_hidden = uid_int in leaderboard_hidden_users
        is_me = viewer_uid is not None and uid_int == int(viewer_uid)
        display_name = "Скрытый пользователь" if is_hidden else (
            str(info.get("name") or "").strip()
            or _resolve_display_name(uid_int, info.get("username"))
        )
        out.append(
            {
                "rank": rank,
                "name": display_name,
                "is_hidden": is_hidden,
                "is_me": is_me,
                "conversions": int(info.get("count") or 0),
            }
        )
    return out


def record_daily_conversion(
    user_id: int,
    username: Optional[str] = None,
    full_name: Optional[str] = None,
    count: int = 1,
) -> None:
    if user_id <= 0 or count <= 0:
        return
    _ensure_daily_leaderboard_fresh()
    users_map: Dict[int, Dict[str, Any]] = daily_conversions_state["users"]
    prev = users_map.get(int(user_id)) or {}
    display_name = _resolve_display_name(int(user_id), username=username, full_name=full_name)
    users_map[int(user_id)] = {
        "count": int(prev.get("count") or 0) + int(count),
        "name": display_name or prev.get("name") or f"User #{user_id}",
        "username": (str(username).strip().lstrip("@") if username else prev.get("username")),
        "updated_at": time.time(),
    }


def serialize_daily_leaderboard(viewer_uid: Optional[int] = None) -> Dict[str, Any]:
    # Дневной топ сбрасывается сам при смене UTC-даты — остальное (БД и топ за всё время) не трогаем
    day_key = _ensure_daily_leaderboard_fresh()
    sync_all_time_leaderboard_from_licenses(save_if_changed=False)
    daily_map: Dict[int, Dict[str, Any]] = daily_conversions_state["users"]
    all_time_map: Dict[str, Dict[str, Any]] = leaderboard_prefs_db.setdefault("all_time", {})
    top_all_time = _build_top_entries(all_time_map, viewer_uid)
    top_daily = _build_top_entries(daily_map, viewer_uid)
    my_daily_entry = daily_map.get(int(viewer_uid)) if viewer_uid is not None else None
    my_all_entry = all_time_map.get(str(int(viewer_uid))) if viewer_uid is not None else None
    return {
        "total_users": len(get_broadcast_recipient_ids()),
        "day_key": day_key,
        "my_hidden": (int(viewer_uid) in leaderboard_hidden_users) if viewer_uid is not None else False,
        "my_conversions_today": int((my_daily_entry or {}).get("count") or 0),
        "my_conversions_all_time": int((my_all_entry or {}).get("count") or 0),
        "top": top_all_time,
        "top_all_time": top_all_time,
        "top_daily": top_daily,
    }


# --- КЛЮЧИ АКТИВАЦИИ КОНВЕРТАЦИЙ (ЛОКАЛЬНАЯ БД activation_keys.json) ---


def normalize_activation_key_code(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]", "", str(raw or "").upper())
    if len(cleaned) == 15:
        return f"{cleaned[0:5]}-{cleaned[5:10]}-{cleaned[10:15]}"
    return str(raw or "").strip().upper()


def _generate_single_key_code(existing_codes: set[str]) -> str:
    alphabet = string.ascii_uppercase
    for _ in range(200):
        code = "-".join(
            "".join(secrets.choice(alphabet) for _ in range(5))
            for _ in range(3)
        )
        if code not in existing_codes:
            return code
    raise RuntimeError("Не удалось сгенерировать уникальный ключ активации.")


def save_activation_keys_db() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = f"{ACTIVATION_KEYS_FILE}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(activation_keys_db, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, ACTIVATION_KEYS_FILE)


def normalize_activation_keys_list(raw: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    seen: set[str] = set()
    cleaned: List[Dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        code = normalize_activation_key_code(str(item.get("code") or ""))
        if not code or code in seen:
            continue
        seen.add(code)
        try:
            convs = max(1, min(100000, int(item.get("conversions") or 1)))
        except (TypeError, ValueError):
            convs = 1
        used_by_raw = item.get("used_by_id")
        used_by_id: Optional[int] = None
        if used_by_raw is not None and not isinstance(used_by_raw, bool) and str(used_by_raw).isdigit():
            used_by_id = int(used_by_raw)
        used_at_raw = item.get("used_at")
        try:
            used_at = float(used_at_raw) if used_at_raw is not None else None
        except (TypeError, ValueError):
            used_at = None
        created_by_raw = item.get("created_by")
        created_by = int(created_by_raw) if created_by_raw is not None and str(created_by_raw).isdigit() else OWNER_ID
        cleaned.append(
            {
                "code": code,
                "conversions": convs,
                "created_at": float(item.get("created_at") or time.time()),
                "created_by": created_by,
                "used": bool(item.get("used", False)),
                "used_by_id": used_by_id,
                "used_by_username": str(item.get("used_by_username") or "").strip().lstrip("@") or None,
                "used_at": used_at,
            }
        )
    return cleaned


def load_activation_keys_db() -> None:
    global activation_keys_db
    if not os.path.exists(ACTIVATION_KEYS_FILE):
        activation_keys_db = []
        return
    try:
        with open(ACTIVATION_KEYS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        activation_keys_db = normalize_activation_keys_list(raw)
        logger.info(f"Загружено ключей активации: {len(activation_keys_db)}")
    except Exception as e:
        logger.error(f"Ошибка загрузки {ACTIVATION_KEYS_FILE}: {e}")
        activation_keys_db = []


def get_activation_keys_stats() -> Dict[str, int]:
    total = len(activation_keys_db)
    invalid = sum(1 for k in activation_keys_db if bool(k.get("used", False)))
    return {
        "total": total,
        "valid": total - invalid,
        "invalid": invalid,
    }


def serialize_activation_keys_for_admin() -> List[Dict[str, Any]]:
    return [dict(k) for k in reversed(activation_keys_db)]


def generate_activation_keys_batch(conversions: int, count: int, created_by: int) -> List[Dict[str, Any]]:
    conv_val = max(1, min(100000, int(conversions)))
    cnt_val = max(1, min(500, int(count)))
    existing_codes = {str(k.get("code") or "") for k in activation_keys_db}
    now = time.time()
    created: List[Dict[str, Any]] = []
    for _ in range(cnt_val):
        code = _generate_single_key_code(existing_codes)
        existing_codes.add(code)
        entry: Dict[str, Any] = {
            "code": code,
            "conversions": conv_val,
            "created_at": now,
            "created_by": int(created_by),
            "used": False,
            "used_by_id": None,
            "used_by_username": None,
            "used_at": None,
        }
        activation_keys_db.append(entry)
        created.append(dict(entry))
    save_activation_keys_db()
    return created


def redeem_activation_key(
    raw_code: str,
    user_id: int,
    username: Optional[str] = None,
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    code = normalize_activation_key_code(raw_code)
    if not re.fullmatch(r"[A-Z0-9]{5}-[A-Z0-9]{5}-[A-Z0-9]{5}", code):
        return False, "Неверный формат ключа. Пример: UFDOF-SADTD-DFUSG", None
    found: Optional[Dict[str, Any]] = None
    for item in activation_keys_db:
        if str(item.get("code") or "") == code:
            found = item
            break
    if not found:
        return False, "Ключ не найден. Проверьте правильность ввода.", None
    if bool(found.get("used", False)):
        return False, "Ключ невалиден — он уже был использован ранее.", None

    clean_uname = str(username or "").strip().lstrip("@").lower() or None
    now = time.time()
    # Атомарно помечаем ключ использованным (Невалиден) до сохранения лицензии
    found["used"] = True
    found["used_by_id"] = int(user_id)
    found["used_by_username"] = clean_uname
    found["used_at"] = now
    save_activation_keys_db()

    convs = max(1, int(found.get("conversions") or 1))
    rec = ensure_license_record_for_target(int(user_id), clean_uname)
    # Если прежняя квота уже истекла по сроку, сбрасываем просроченную дату,
    # чтобы фоновый наблюдатель не сжёг только что активированный ключ.
    if has_active_quota(rec, now):
        rec["quota_remaining"] = max(0, int(rec.get("quota_remaining") or 0)) + convs
    else:
        rec["quota_remaining"] = convs
        rec["quota_expires_at"] = None
        rec["quota_duration_label"] = ""
    rec["ever_had_quota"] = True
    rec["quota_burned"] = False
    rec["notified_quota_exhausted"] = False
    rec["notified_quota_expired"] = False
    save_licenses_db()
    return True, f"Ключ активирован! Начислено +{convs} конв.", dict(found)


def clear_invalid_activation_keys() -> int:
    global activation_keys_db
    before = len(activation_keys_db)
    activation_keys_db = [k for k in activation_keys_db if not bool(k.get("used", False))]
    removed = before - len(activation_keys_db)
    if removed > 0:
        save_activation_keys_db()
    return removed


def clear_all_activation_keys() -> int:
    global activation_keys_db
    removed = len(activation_keys_db)
    activation_keys_db = []
    save_activation_keys_db()
    return removed


def delete_single_activation_key(raw_code: str) -> bool:
    global activation_keys_db
    code = normalize_activation_key_code(raw_code)
    before = len(activation_keys_db)
    activation_keys_db = [k for k in activation_keys_db if str(k.get("code") or "") != code]
    if len(activation_keys_db) != before:
        save_activation_keys_db()
        return True
    return False


def get_broadcast_recipient_ids() -> List[int]:
    """Собирает все уникальные числовые user_id из всех локальных баз для рассылки."""
    ids: set[int] = set()
    for k in known_users_db.keys():
        if str(k).isdigit() and int(k) > 0:
            ids.add(int(k))
    for rec in licenses_db:
        uid = rec.get("user_id")
        if isinstance(uid, int) and uid > 0:
            ids.add(uid)
        elif isinstance(uid, str) and uid.isdigit() and int(uid) > 0:
            ids.add(int(uid))
    for t in tickets_db.get("tickets", []):
        uid = t.get("user_id")
        if isinstance(uid, int) and uid > 0:
            ids.add(uid)
    for k in user_proxies_db.keys():
        if str(k).isdigit() and int(k) > 0:
            ids.add(int(k))
    if OWNER_ID > 0:
        ids.add(OWNER_ID)
    return sorted(ids)


VALID_ANNOUNCEMENT_TONES = ("info", "warning", "success")


def normalize_announcement_entry(raw: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    title = str(raw.get("title") or "").strip()[:120]
    body = str(raw.get("body") or "").strip()[:2000]
    if not title and not body:
        return None
    if not title:
        title = "Объявление"
    tone = str(raw.get("tone") or "info").strip().lower()
    if tone not in VALID_ANNOUNCEMENT_TONES:
        tone = "info"
    now = time.time()
    try:
        created_at = float(raw.get("created_at") or now)
    except (TypeError, ValueError):
        created_at = now
    try:
        updated_at = float(raw.get("updated_at") or created_at)
    except (TypeError, ValueError):
        updated_at = created_at
    last_sent_raw = raw.get("last_sent_at")
    try:
        last_sent_at = float(last_sent_raw) if last_sent_raw is not None else None
    except (TypeError, ValueError):
        last_sent_at = None
    return {
        "id": str(raw.get("id") or secrets.token_hex(4)),
        "title": title,
        "body": body,
        "tone": tone,
        "active": bool(raw.get("active", True)),
        "created_at": created_at,
        "updated_at": updated_at,
        "last_sent_at": last_sent_at,
        "last_sent_ok": int(raw.get("last_sent_ok") or 0),
        "last_sent_fail": int(raw.get("last_sent_fail") or 0),
    }


def save_announcements_db() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = f"{ANNOUNCEMENTS_FILE}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(announcements_db, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, ANNOUNCEMENTS_FILE)


def load_announcements_db() -> None:
    global announcements_db
    if not os.path.exists(ANNOUNCEMENTS_FILE):
        announcements_db = []
        return
    try:
        with open(ANNOUNCEMENTS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        cleaned: List[Dict[str, Any]] = []
        if isinstance(raw, list):
            for item in raw:
                norm = normalize_announcement_entry(item)
                if norm:
                    cleaned.append(norm)
        announcements_db = cleaned
        logger.info(f"Загружено объявлений: {len(announcements_db)}")
    except Exception as e:
        logger.error(f"Ошибка загрузки {ANNOUNCEMENTS_FILE}: {e}")
        announcements_db = []


def find_announcement(ann_id: Optional[str]) -> Optional[Dict[str, Any]]:
    if not ann_id:
        return None
    for item in announcements_db:
        if str(item.get("id")) == str(ann_id):
            return item
    return None


def create_announcement_record(
    title: str,
    body: str,
    tone: str = "info",
    active: bool = True,
) -> Dict[str, Any]:
    now = time.time()
    clean_tone = (tone or "info").strip().lower()
    if clean_tone not in VALID_ANNOUNCEMENT_TONES:
        clean_tone = "info"
    clean_title = (title or "").strip()[:120] or "Объявление"
    clean_body = (body or "").strip()[:2000]
    item = {
        "id": secrets.token_hex(4),
        "title": clean_title,
        "body": clean_body,
        "tone": clean_tone,
        "active": bool(active),
        "created_at": now,
        "updated_at": now,
        "last_sent_at": None,
        "last_sent_ok": 0,
        "last_sent_fail": 0,
    }
    announcements_db.insert(0, item)
    save_announcements_db()
    return item


def serialize_active_announcements() -> List[Dict[str, Any]]:
    return [
        {
            "id": a["id"],
            "title": a["title"],
            "body": a["body"],
            "tone": a["tone"],
            "active": True,
            "created_at": a["created_at"],
            "updated_at": a["updated_at"],
        }
        for a in announcements_db
        if a.get("active", True)
    ]


def serialize_all_announcements() -> List[Dict[str, Any]]:
    return [dict(a) for a in announcements_db]


async def broadcast_announcement_to_users(bot: Bot, ann: Dict[str, Any]) -> Tuple[int, int, int]:
    """Отправляет объявление в личные сообщения всем пользователям бота."""
    recipients = get_broadcast_recipient_ids()
    tone = str(ann.get("tone") or "info")
    prefix = "⚠️" if tone == "warning" else ("✅" if tone == "success" else "📢")
    title_html = html.escape(str(ann.get("title") or "Объявление"))
    body_str = str(ann.get("body") or "").strip()
    msg_text = f"{prefix} <b>{title_html}</b>"
    if body_str:
        msg_text += f"\n\n{html.escape(body_str)}"
    if len(msg_text) > 3950:
        msg_text = msg_text[:3940] + "..."

    sent_ok = 0
    sent_fail = 0
    for uid in recipients:
        for attempt in range(2):
            try:
                await bot.send_message(chat_id=uid, text=msg_text)
                sent_ok += 1
                break
            except TelegramRetryAfter as ra:
                if attempt == 0:
                    await asyncio.sleep(min(float(ra.retry_after) + 0.3, 15.0))
                    continue
                sent_fail += 1
                break
            except (TelegramForbiddenError, TelegramBadRequest):
                sent_fail += 1
                break
            except Exception:
                sent_fail += 1
                break
        await asyncio.sleep(0.05)

    ann["last_sent_at"] = time.time()
    ann["last_sent_ok"] = sent_ok
    ann["last_sent_fail"] = sent_fail
    save_announcements_db()
    return len(recipients), sent_ok, sent_fail


def serialize_ui_settings() -> Dict[str, Any]:
    norm = normalize_ui_settings(ui_settings_db)
    r, g, b = norm["clear_rgb"]
    r2, g2, b2 = norm["clear_rgb_secondary"]
    return {
        "theme": CRIMSON_THEME_ID,
        "clear_rgb": [r, g, b],
        "clear_hex": f"#{r:02x}{g:02x}{b:02x}",
        "clear_rgb_secondary": [r2, g2, b2],
        "clear_hex_secondary": f"#{r2:02x}{g2:02x}{b2:02x}",
        "clear_rgb_mode": norm["clear_rgb_mode"],
        "updated_at": norm["updated_at"],
    }


def save_user_autosettings_db() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = f"{USER_AUTOSETTINGS_FILE}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(user_autosettings_db, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, USER_AUTOSETTINGS_FILE)


def _normalize_saved_passwords_list(raw: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    out: List[Dict[str, Any]] = []
    seen_pwds = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        pwd = str(item.get("password") or "")[:128]
        if not pwd.strip() or pwd in seen_pwds:
            continue
        seen_pwds.add(pwd)
        pid = str(item.get("id") or secrets.token_hex(4))[:24]
        label = str(item.get("label") or "").strip()[:40]
        try:
            created_at = float(item.get("created_at") or time.time())
        except (TypeError, ValueError):
            created_at = time.time()
        try:
            last_used_at = float(item.get("last_used_at") or created_at)
        except (TypeError, ValueError):
            last_used_at = created_at
        out.append(
            {
                "id": pid,
                "password": pwd,
                "label": label,
                "created_at": created_at,
                "last_used_at": last_used_at,
            }
        )
    return out[-25:]


def load_user_autosettings_db() -> None:
    global user_autosettings_db
    if not os.path.exists(USER_AUTOSETTINGS_FILE):
        user_autosettings_db = {}
        return
    try:
        with open(USER_AUTOSETTINGS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if not isinstance(raw, dict):
            user_autosettings_db = {}
            return
        cleaned: Dict[str, Dict[str, Any]] = {}
        for k, v in raw.items():
            if not str(k).isdigit() or not isinstance(v, dict):
                continue
            mode = str(v.get("two_fa_mode") or "none").strip().lower()
            if mode not in ("none", "set", "disable"):
                mode = "none"
            cleaned[str(k)] = {
                "two_fa_mode": mode,
                "two_fa_hint": str(v.get("two_fa_hint") or "").strip()[:64],
                "privacy_nobody": bool(v.get("privacy_nobody", False)),
                "selected_set_password_id": str(v.get("selected_set_password_id") or "")[:24] or None,
                "selected_disable_password_id": str(v.get("selected_disable_password_id") or "")[:24] or None,
                "saved_2fa_passwords": _normalize_saved_passwords_list(v.get("saved_2fa_passwords")),
                "updated_at": float(v.get("updated_at") or time.time()),
            }
        user_autosettings_db = cleaned
        logger.info(f"Загружены настройки автонастройки входа для {len(user_autosettings_db)} пользователей.")
    except Exception as e:
        logger.error(f"Ошибка загрузки {USER_AUTOSETTINGS_FILE}: {e}")
        user_autosettings_db = {}


def get_user_autosettings_record(uid: int) -> Dict[str, Any]:
    key = str(uid)
    rec = user_autosettings_db.get(key)
    if not isinstance(rec, dict):
        rec = {
            "two_fa_mode": "none",
            "two_fa_hint": "",
            "privacy_nobody": False,
            "selected_set_password_id": None,
            "selected_disable_password_id": None,
            "saved_2fa_passwords": [],
            "updated_at": time.time(),
        }
        user_autosettings_db[key] = rec
    else:
        rec["saved_2fa_passwords"] = _normalize_saved_passwords_list(rec.get("saved_2fa_passwords"))
    return rec


def upsert_user_saved_2fa_password(
    uid: int, password: str, label: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    pwd = str(password or "")[:128]
    if not pwd.strip():
        return None
    rec = get_user_autosettings_record(uid)
    pwds: List[Dict[str, Any]] = rec.setdefault("saved_2fa_passwords", [])
    now = time.time()
    clean_label = str(label or "").strip()[:40]
    for item in pwds:
        if item.get("password") == pwd:
            item["last_used_at"] = now
            if clean_label:
                item["label"] = clean_label
            rec["updated_at"] = now
            save_user_autosettings_db()
            return item
    entry = {
        "id": secrets.token_hex(4),
        "password": pwd,
        "label": clean_label,
        "created_at": now,
        "last_used_at": now,
    }
    pwds.append(entry)
    if len(pwds) > 25:
        del pwds[:-25]
    rec["updated_at"] = now
    save_user_autosettings_db()
    return entry


def delete_user_saved_2fa_password(uid: int, pwd_id: str) -> bool:
    rec = get_user_autosettings_record(uid)
    pwds = rec.get("saved_2fa_passwords") or []
    before = len(pwds)
    rec["saved_2fa_passwords"] = [p for p in pwds if str(p.get("id")) != pwd_id]
    if len(rec["saved_2fa_passwords"]) == before:
        return False
    if rec.get("selected_set_password_id") == pwd_id:
        rec["selected_set_password_id"] = None
    if rec.get("selected_disable_password_id") == pwd_id:
        rec["selected_disable_password_id"] = None
    rec["updated_at"] = time.time()
    save_user_autosettings_db()
    return True


def serialize_user_autosettings(uid: int) -> Dict[str, Any]:
    rec = get_user_autosettings_record(uid)
    return {
        "two_fa_mode": rec.get("two_fa_mode") or "none",
        "two_fa_hint": rec.get("two_fa_hint") or "",
        "privacy_nobody": bool(rec.get("privacy_nobody", False)),
        "selected_set_password_id": rec.get("selected_set_password_id"),
        "selected_disable_password_id": rec.get("selected_disable_password_id"),
        "saved_2fa_passwords": list(reversed(rec.get("saved_2fa_passwords") or [])),
        "updated_at": rec.get("updated_at"),
    }


def empty_user_autosettings() -> Dict[str, Any]:
    return {
        "two_fa_mode": "none",
        "two_fa_hint": "",
        "privacy_nobody": False,
        "selected_set_password_id": None,
        "selected_disable_password_id": None,
        "saved_2fa_passwords": [],
        "updated_at": None,
    }


def normalize_autosetup_config(raw: Any) -> Dict[str, Any]:
    data = raw if isinstance(raw, dict) else {}
    mode = str(data.get("two_fa_mode") or "none").strip().lower()
    if mode not in ("none", "set", "disable"):
        mode = "none"
    pwd = str(data.get("two_fa_password") or "")[:128]
    hint = str(data.get("two_fa_hint") or "").strip()[:64]
    privacy_nobody = bool(data.get("privacy_nobody", False))
    return {
        "two_fa_mode": mode,
        "two_fa_password": pwd,
        "two_fa_hint": hint,
        "privacy_nobody": privacy_nobody,
    }


def has_autosetup_actions(cfg: Optional[Dict[str, Any]]) -> bool:
    if not isinstance(cfg, dict):
        return False
    return cfg.get("two_fa_mode") in ("set", "disable") or bool(cfg.get("privacy_nobody"))


def _get_user_passkeys_dir(creator_uid: int) -> str:
    uid_int = int(creator_uid)
    if uid_int <= 0:
        raise ValueError("Некорректный ID пользователя для хранилища Passkey.")
    return os.path.join(PASSKEYS_DIR, str(uid_int))


def _sanitize_passkey_id(raw_id: str) -> str:
    cleaned = str(raw_id or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{4,64}", cleaned):
        raise ValueError("Некорректный идентификатор ключа доступа.")
    return cleaned


def _passkey_file_path(creator_uid: int, passkey_id: str) -> str:
    user_dir = _get_user_passkeys_dir(creator_uid)
    safe_id = _sanitize_passkey_id(passkey_id)
    abs_dir = os.path.abspath(user_dir)
    abs_path = os.path.abspath(os.path.join(abs_dir, f"{safe_id}.json"))
    if os.path.commonpath([abs_dir, abs_path]) != abs_dir:
        raise ValueError("Недопустимый путь к файлу ключа доступа.")
    return abs_path


def list_user_passkeys(creator_uid: int) -> List[Dict[str, Any]]:
    try:
        user_dir = _get_user_passkeys_dir(creator_uid)
    except Exception:
        return []
    if not os.path.isdir(user_dir):
        return []
    items: List[Dict[str, Any]] = []
    for fname in os.listdir(user_dir):
        if not fname.endswith(".json"):
            continue
        fpath = os.path.join(user_dir, fname)
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and data.get("id") and data.get("private_key_pem"):
                items.append(data)
        except Exception as e:
            logger.warning(f"Не удалось прочитать Passkey {fpath}: {e}")
    items.sort(key=lambda x: float(x.get("created_at") or 0.0), reverse=True)
    return items


def load_user_passkey(creator_uid: int, passkey_id: str) -> Optional[Dict[str, Any]]:
    try:
        fpath = _passkey_file_path(creator_uid, passkey_id)
    except Exception:
        return None
    if not os.path.exists(fpath):
        return None
    try:
        with open(fpath, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and int(data.get("creator_user_id") or 0) == int(creator_uid):
            return data
    except Exception as e:
        logger.warning(f"Ошибка загрузки Passkey {fpath}: {e}")
    return None


def save_user_passkey(creator_uid: int, record: Dict[str, Any]) -> Dict[str, Any]:
    pk_id = _sanitize_passkey_id(str(record.get("id") or f"pk_{int(time.time())}_{secrets.token_hex(4)}"))
    user_dir = _get_user_passkeys_dir(creator_uid)
    os.makedirs(user_dir, exist_ok=True)
    fpath = _passkey_file_path(creator_uid, pk_id)
    tmp_path = f"{fpath}.tmp"
    payload = dict(record)
    payload["id"] = pk_id
    payload["creator_user_id"] = int(creator_uid)
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, fpath)
    return payload


def delete_user_passkey(creator_uid: int, passkey_id: str) -> bool:
    try:
        fpath = _passkey_file_path(creator_uid, passkey_id)
    except Exception:
        return False
    if not os.path.exists(fpath):
        return False
    os.remove(fpath)
    return True


def serialize_passkey_item(rec: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": str(rec.get("id") or ""),
        "creator_user_id": int(rec.get("creator_user_id") or 0),
        "creator_username": rec.get("creator_username"),
        "name": str(rec.get("name") or "Obsidian Studio"),
        "tg_user_id": rec.get("tg_user_id"),
        "phone": rec.get("phone"),
        "username": rec.get("username"),
        "first_name": rec.get("first_name"),
        "last_name": rec.get("last_name"),
        "source": str(rec.get("source") or "session"),
        "created_at": float(rec.get("created_at") or 0.0),
        "last_used_at": rec.get("last_used_at"),
    }


def has_passkey_unlimited_record(rec: Optional[Dict[str, Any]], now: Optional[float] = None) -> bool:
    if not rec or not bool(rec.get("passkey_access", False)):
        return False
    ts = now if now is not None else time.time()
    p_exp = rec.get("passkey_expires_at")
    if p_exp is not None and float(p_exp) <= ts:
        return False
    return True


def get_passkey_quota_for_record(rec: Optional[Dict[str, Any]]) -> int:
    if not rec:
        return 0
    try:
        return max(0, int(rec.get("passkey_quota") or 0))
    except (TypeError, ValueError):
        return 0


def has_passkey_license_record(rec: Optional[Dict[str, Any]], now: Optional[float] = None) -> bool:
    return has_passkey_unlimited_record(rec, now) or get_passkey_quota_for_record(rec) > 0


def get_passkey_slots_for_record(rec: Optional[Dict[str, Any]]) -> int:
    if not rec:
        return 1
    try:
        val = int(rec.get("passkey_slots") or 1)
        return max(1, min(1000, val))
    except (TypeError, ValueError):
        return 1


def get_user_passkey_status(user_id: int, username: Optional[str]) -> Dict[str, Any]:
    now = time.time()
    used = len(list_user_passkeys(user_id))
    if user_id == OWNER_ID:
        slots_limit = 999
        return {
            "eligible": True,
            "has_subscription": True,
            "passkey_access": True,
            "passkey_unlimited": True,
            "passkey_quota": 0,
            "slots_limit": slots_limit,
            "slots_used": used,
            "slots_remaining": max(0, slots_limit - used),
            "can_create": used < slots_limit,
            "denial_reason": "",
        }

    rec = find_license_record(user_id=user_id, username=username)
    if rec:
        bind_user_identity(rec, user_id, username)
    has_sub = bool(rec and has_active_subscription(rec, now))
    has_quota = bool(rec and has_active_quota(rec, now))
    has_main = has_sub or has_quota
    pk_unlimited = has_passkey_unlimited_record(rec, now)
    pk_quota = get_passkey_quota_for_record(rec)
    pk_access = bool(pk_unlimited or pk_quota > 0)

    if pk_unlimited:
        slots_limit = get_passkey_slots_for_record(rec)
        eligible = bool(has_main)
        slots_remaining = max(0, slots_limit - used) if eligible else 0
        can_create = eligible and slots_remaining > 0
    elif pk_quota > 0:
        slots_limit = used + pk_quota
        eligible = bool(has_main)
        slots_remaining = pk_quota if eligible else 0
        can_create = eligible and pk_quota > 0
    else:
        slots_limit = 0
        eligible = False
        slots_remaining = 0
        can_create = False

    denial_reason = ""
    if not has_main:
        denial_reason = (
            "Для работы с Ключами доступа (Passkey) необходима активная лицензия."
        )
    elif not pk_access:
        denial_reason = (
            "Доступ к Ключам доступа (Passkey) не активирован. "
            "Вы можете купить его за Telegram Stars или обратиться к администратору."
        )

    return {
        "eligible": eligible,
        "has_subscription": has_sub,
        "passkey_access": pk_access,
        "passkey_unlimited": pk_unlimited,
        "passkey_quota": pk_quota,
        "slots_limit": slots_limit,
        "slots_used": used,
        "slots_remaining": slots_remaining,
        "can_create": can_create,
        "denial_reason": denial_reason,
    }


def has_clear_unlimited_record(rec: Optional[Dict[str, Any]], now: Optional[float] = None) -> bool:
    if not rec or not bool(rec.get("clear_access", False)):
        return False
    ts = now if now is not None else time.time()
    c_exp = rec.get("clear_expires_at")
    if c_exp is not None and float(c_exp) <= ts:
        return False
    return True


def get_clear_quota_for_record(rec: Optional[Dict[str, Any]]) -> int:
    if not rec:
        return 0
    try:
        return max(0, int(rec.get("clear_quota") or 0))
    except (TypeError, ValueError):
        return 0


def has_clear_access_record(rec: Optional[Dict[str, Any]], now: Optional[float] = None) -> bool:
    return has_clear_unlimited_record(rec, now) or get_clear_quota_for_record(rec) > 0


def has_user_clear_access(user_id: int, username: Optional[str]) -> bool:
    if user_id == OWNER_ID:
        return True
    rec = find_license_record(user_id=user_id, username=username)
    if not rec:
        return False
    bind_user_identity(rec, user_id, username)
    return has_clear_access_record(rec)


def has_autosetup_unlimited_record(rec: Optional[Dict[str, Any]], now: Optional[float] = None) -> bool:
    if not rec or not bool(rec.get("autosetup_access", False)):
        return False
    ts = now if now is not None else time.time()
    a_exp = rec.get("autosetup_expires_at")
    if a_exp is not None and float(a_exp) <= ts:
        return False
    return True


def get_autosetup_quota_for_record(rec: Optional[Dict[str, Any]]) -> int:
    if not rec:
        return 0
    try:
        return max(0, int(rec.get("autosetup_quota") or 0))
    except (TypeError, ValueError):
        return 0


def has_autosetup_access_record(rec: Optional[Dict[str, Any]], now: Optional[float] = None) -> bool:
    return has_autosetup_unlimited_record(rec, now) or get_autosetup_quota_for_record(rec) > 0


def has_user_autosetup_access(user_id: int, username: Optional[str]) -> bool:
    if user_id == OWNER_ID:
        return True
    rec = find_license_record(user_id=user_id, username=username)
    if not rec:
        return False
    bind_user_identity(rec, user_id, username)
    return has_autosetup_access_record(rec)


def ensure_license_record_for_target(
    uid: Optional[int], uname: Optional[str]
) -> Dict[str, Any]:
    now = time.time()
    rec = find_license_record(user_id=uid, username=uname)
    if rec:
        if uid is not None and rec.get("user_id") is None:
            rec["user_id"] = uid
        if uname is not None and not rec.get("username"):
            rec["username"] = uname
        return rec
    rec = {
        "user_id": uid,
        "username": uname,
        "granted_at": now,
        "expires_at": None,
        "duration_label": "",
        "notified_expired": False,
        "quota_remaining": 0,
        "quota_expires_at": None,
        "quota_duration_label": "",
        "notified_quota_expired": False,
        "notified_quota_exhausted": False,
        "quota_burned": False,
        "ever_had_quota": False,
        "converted_count": 0,
        "clear_access": False,
        "clear_granted_at": None,
        "clear_expires_at": None,
        "clear_quota": 0,
        "autosetup_access": False,
        "autosetup_granted_at": None,
        "autosetup_expires_at": None,
        "autosetup_quota": 0,
        "passkey_access": False,
        "passkey_slots": 1,
        "passkey_granted_at": None,
        "passkey_expires_at": None,
        "passkey_quota": 0,
    }
    licenses_db.append(rec)
    return rec


def grant_addon_unlimited_to_target(
    uid: Optional[int], uname: Optional[str], feature_key: str
) -> Tuple[bool, str]:
    if feature_key not in ADDON_FEATURE_KEYS:
        return False, "Неизвестная функция."
    now = time.time()
    rec = ensure_license_record_for_target(uid, uname)
    # Безлимит привязывается к сроку активной подписки (если есть) или выдаётся бессрочно
    exp_ts = rec.get("expires_at") if has_active_subscription(rec, now) else None
    rec[f"{feature_key}_access"] = True
    rec[f"{feature_key}_granted_at"] = now
    rec[f"{feature_key}_expires_at"] = exp_ts
    if feature_key == "passkey":
        rec["passkey_slots"] = max(999, get_passkey_slots_for_record(rec))
    save_licenses_db()
    meta = ADDON_FEATURE_META[feature_key]
    return True, f"Безлимитный доступ к «{meta['title']}» активирован."


def grant_addon_quota_to_target(
    uid: Optional[int], uname: Optional[str], feature_key: str, amount: int
) -> Tuple[bool, str]:
    if feature_key not in ADDON_FEATURE_KEYS:
        return False, "Неизвестная функция."
    add_val = max(1, int(amount))
    rec = ensure_license_record_for_target(uid, uname)
    q_field = f"{feature_key}_quota"
    rec[q_field] = min(100000, max(0, int(rec.get(q_field) or 0)) + add_val)
    save_licenses_db()
    meta = ADDON_FEATURE_META[feature_key]
    return True, f"Начислено +{add_val} шт. для «{meta['title']}» (баланс: {rec[q_field]})."


def consume_addon_quota(
    user_id: int, username: Optional[str], feature_key: str, amount: int = 1
) -> bool:
    if user_id == OWNER_ID:
        return True
    if feature_key not in ADDON_FEATURE_KEYS:
        return False
    rec = find_license_record(user_id=user_id, username=username)
    if not rec:
        return False
    now = time.time()
    if feature_key == "clear" and has_clear_unlimited_record(rec, now):
        return True
    if feature_key == "autosetup" and has_autosetup_unlimited_record(rec, now):
        return True
    if feature_key == "passkey" and has_passkey_unlimited_record(rec, now):
        return True
    q_field = f"{feature_key}_quota"
    cur = max(0, int(rec.get(q_field) or 0))
    need = max(1, int(amount))
    if cur < need:
        return False
    rec[q_field] = cur - need
    save_licenses_db()
    return True


def is_record_active(rec: Dict[str, Any], now: Optional[float] = None) -> bool:
    return (
        has_active_subscription(rec, now)
        or has_active_quota(rec, now)
        or has_clear_access_record(rec, now)
        or has_autosetup_access_record(rec, now)
        or has_passkey_license_record(rec, now)
    )


def build_export_payload() -> Dict[str, Any]:
    """Формирует структуру базы данных с актуальным остатком времени, лимитами и статистикой конвертаций."""
    now = time.time()
    exported_records = []
    for rec in licenses_db:
        exp = rec.get("expires_at")
        q_exp = rec.get("quota_expires_at")
        c_exp = rec.get("clear_expires_at")
        a_exp = rec.get("autosetup_expires_at")
        p_exp = rec.get("passkey_expires_at")
        sub_active = has_active_subscription(rec, now)
        quota_active = has_active_quota(rec, now)
        clear_active = has_clear_access_record(rec, now)
        auto_active = has_autosetup_access_record(rec, now)
        pk_active = has_passkey_license_record(rec, now)
        is_active = sub_active or quota_active or clear_active or auto_active or pk_active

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
                "clear_access": bool(rec.get("clear_access", False)),
                "clear_granted_at": rec.get("clear_granted_at"),
                "clear_expires_at": c_exp,
                "clear_expires_at_utc": format_timestamp(c_exp) if c_exp is not None else None,
                "clear_quota": get_clear_quota_for_record(rec),
                "autosetup_access": bool(rec.get("autosetup_access", False)),
                "autosetup_granted_at": rec.get("autosetup_granted_at"),
                "autosetup_expires_at": a_exp,
                "autosetup_expires_at_utc": format_timestamp(a_exp) if a_exp is not None else None,
                "autosetup_quota": get_autosetup_quota_for_record(rec),
                "passkey_access": bool(rec.get("passkey_access", False)),
                "passkey_slots": get_passkey_slots_for_record(rec),
                "passkey_granted_at": rec.get("passkey_granted_at"),
                "passkey_expires_at": p_exp,
                "passkey_expires_at_utc": format_timestamp(p_exp) if p_exp is not None else None,
                "passkey_quota": get_passkey_quota_for_record(rec),
            }
        )

    return {
        "version": 3,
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

        clear_access = bool(item.get("clear_access", False))
        clear_granted_raw = item.get("clear_granted_at")
        clear_expires_raw = item.get("clear_expires_at")
        clear_expires_ts = float(clear_expires_raw) if clear_expires_raw is not None else None
        clear_quota = max(0, int(item.get("clear_quota") or 0))

        # Обратная совместимость: переносим старый clear_access в autosetup_access при отсутствии поля
        if "autosetup_access" in item:
            autosetup_access = bool(item.get("autosetup_access", False))
            autosetup_granted_raw = item.get("autosetup_granted_at")
            autosetup_expires_raw = item.get("autosetup_expires_at")
        else:
            autosetup_access = clear_access
            autosetup_granted_raw = clear_granted_raw if clear_access else None
            autosetup_expires_raw = clear_expires_raw if clear_access else None
        autosetup_expires_ts = float(autosetup_expires_raw) if autosetup_expires_raw is not None else None
        autosetup_quota = max(0, int(item.get("autosetup_quota") or 0))

        passkey_access = bool(item.get("passkey_access", False))
        passkey_slots = get_passkey_slots_for_record(item)
        passkey_granted_raw = item.get("passkey_granted_at")
        passkey_expires_raw = item.get("passkey_expires_at")
        passkey_expires_ts = float(passkey_expires_raw) if passkey_expires_raw is not None else None
        passkey_quota = max(0, int(item.get("passkey_quota") or 0))

        converted_count_val = max(0, int(item.get("converted_count") or 0))
        if (
            expires_at is None
            and not ever_had_quota
            and not clear_access
            and clear_quota <= 0
            and not autosetup_access
            and autosetup_quota <= 0
            and not passkey_access
            and passkey_quota <= 0
            and converted_count_val <= 0
        ):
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
                "clear_access": clear_access,
                "clear_granted_at": float(clear_granted_raw) if clear_granted_raw is not None else None,
                "clear_expires_at": clear_expires_ts,
                "clear_quota": clear_quota,
                "autosetup_access": autosetup_access,
                "autosetup_granted_at": float(autosetup_granted_raw) if autosetup_granted_raw is not None else None,
                "autosetup_expires_at": autosetup_expires_ts,
                "autosetup_quota": autosetup_quota,
                "passkey_access": passkey_access,
                "passkey_slots": passkey_slots,
                "passkey_granted_at": float(passkey_granted_raw) if passkey_granted_raw is not None else None,
                "passkey_expires_at": passkey_expires_ts,
                "passkey_quota": passkey_quota,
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

            if existing_by_id.get("clear_access"):
                record["clear_access"] = True
                if existing_by_id.get("clear_granted_at"):
                    record["clear_granted_at"] = record.get("clear_granted_at") or existing_by_id.get("clear_granted_at")
                other_c_exp = existing_by_id.get("clear_expires_at")
                cur_c_exp = record.get("clear_expires_at")
                if other_c_exp is None or (cur_c_exp is not None and other_c_exp > cur_c_exp):
                    record["clear_expires_at"] = other_c_exp
            record["clear_quota"] = get_clear_quota_for_record(record) + get_clear_quota_for_record(existing_by_id)

            if existing_by_id.get("autosetup_access"):
                record["autosetup_access"] = True
                if existing_by_id.get("autosetup_granted_at"):
                    record["autosetup_granted_at"] = record.get("autosetup_granted_at") or existing_by_id.get("autosetup_granted_at")
                other_a_exp = existing_by_id.get("autosetup_expires_at")
                cur_a_exp = record.get("autosetup_expires_at")
                if other_a_exp is None or (cur_a_exp is not None and other_a_exp > cur_a_exp):
                    record["autosetup_expires_at"] = other_a_exp
            record["autosetup_quota"] = get_autosetup_quota_for_record(record) + get_autosetup_quota_for_record(existing_by_id)

            if existing_by_id.get("passkey_access"):
                record["passkey_access"] = True
                record["passkey_slots"] = max(
                    get_passkey_slots_for_record(record),
                    get_passkey_slots_for_record(existing_by_id),
                )
                if existing_by_id.get("passkey_granted_at"):
                    record["passkey_granted_at"] = record.get("passkey_granted_at") or existing_by_id.get("passkey_granted_at")
                other_p_exp = existing_by_id.get("passkey_expires_at")
                cur_p_exp = record.get("passkey_expires_at")
                if other_p_exp is None or (cur_p_exp is not None and other_p_exp > cur_p_exp):
                    record["passkey_expires_at"] = other_p_exp
            record["passkey_quota"] = get_passkey_quota_for_record(record) + get_passkey_quota_for_record(existing_by_id)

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
    """Проверяет статус доступа пользователя."""
    track_known_user(user_id, username)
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


def append_stars_offer_hint(text: str) -> str:
    pkgs = get_enabled_stars_packages()
    if not pkgs:
        return text
    if len(pkgs) == 1:
        cnt = int(pkgs[0]["conversions_count"])
        price = int(pkgs[0]["stars_price"])
        word = format_conversions_word(cnt)
        return (
            f"{text}\n\n"
            f"⭐ <b>Быстрая покупка за Telegram Stars:</b>\n"
            f"Вы можете прямо сейчас купить <b>{cnt}</b> {word} за <b>{price} ⭐</b> — нажмите кнопку ниже."
        )
    lines = [
        f"{text}\n\n⭐ <b>Быстрая покупка за Telegram Stars:</b>",
    ]
    for p in pkgs:
        cnt = int(p["conversions_count"])
        price = int(p["stars_price"])
        word = format_conversions_word(cnt)
        lbl = f" ({html.escape(str(p['label']))})" if p.get("label") else ""
        lines.append(f"• <b>{cnt}</b> {word} — <b>{price} ⭐</b>{lbl}")
    lines.append("Выберите подходящий пакет кнопкой ниже:")
    return "\n".join(lines)


def build_denial_text(user_id: int, status: str, record: Optional[Dict[str, Any]]) -> str:
    if status == "quota_expired" and record is not None:
        base = build_quota_expired_text(user_id, record)
    elif status == "quota_exhausted":
        base = build_quota_exhausted_text(user_id)
    elif status == "expired" and record is not None:
        base = build_expired_text(user_id, record)
    else:
        base = build_no_access_text(user_id)
    return append_stars_offer_hint(base)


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
    record_all_time_conversion(int(user_id), username=username, count=int(count))
    record_daily_conversion(int(user_id), username=username, count=int(count))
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
    Создаёт .zip архив с локальной базой данных (licenses.json) и текстовым отчётом (licenses_report.txt).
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
            sub_info = (
                f"Подписка: {rec['remaining_human']} (до {rec['expires_at_utc']})"
                if rec.get("expires_at")
                else "Подписка: нет"
            )
            clear_info = "Очистка: ДА" if rec.get("clear_access") else "Очистка: нет"
            report_lines.append(
                f"{i}. ID: {uid_str} | Username: {uname_str} | Статус: {status_str} | "
                f"{sub_info} | Лимит: {q_rem} шт. ({q_exp}) | {clear_info} | Сконвертировано: {conv_cnt} шт."
            )

    stamp = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y%m%d_%H%M%S")
    zip_path = os.path.join("/tmp", f"licenses_db_{stamp}.zip")

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("licenses.json", json.dumps(payload, ensure_ascii=False, indent=2))
        zf.writestr("licenses_report.txt", "\n".join(report_lines))
        if tickets_db.get("tickets"):
            zf.writestr("tickets.json", json.dumps(tickets_db, ensure_ascii=False, indent=2))
        if user_proxies_db:
            zf.writestr("proxies.json", json.dumps(user_proxies_db, ensure_ascii=False, indent=2))
        if public_proxies_db:
            zf.writestr("public_proxies.json", json.dumps(public_proxies_db, ensure_ascii=False, indent=2))
        if announcements_db:
            zf.writestr("announcements.json", json.dumps(announcements_db, ensure_ascii=False, indent=2))
        if known_users_db:
            zf.writestr("known_users.json", json.dumps(known_users_db, ensure_ascii=False, indent=2))
        if error_reports_db.get("reports"):
            zf.writestr("error_reports.json", json.dumps(error_reports_db, ensure_ascii=False, indent=2))
        if user_autosettings_db:
            zf.writestr("user_autosettings.json", json.dumps(user_autosettings_db, ensure_ascii=False, indent=2))
        zf.writestr("settings.json", json.dumps(ui_settings_db, ensure_ascii=False, indent=2))
        zf.writestr("stars_settings.json", json.dumps(stars_settings_db, ensure_ascii=False, indent=2))
        if stars_payments_db:
            zf.writestr("stars_payments.json", json.dumps(stars_payments_db, ensure_ascii=False, indent=2))
        if activation_keys_db:
            zf.writestr("activation_keys.json", json.dumps(activation_keys_db, ensure_ascii=False, indent=2))
        if leaderboard_prefs_db.get("all_time") or leaderboard_hidden_users:
            sync_all_time_leaderboard_from_licenses(save_if_changed=False)
            lb_export = {
                "hidden_users": sorted(int(uid) for uid in leaderboard_hidden_users if int(uid) > 0),
                "all_time": leaderboard_prefs_db.get("all_time") or {},
            }
            zf.writestr("leaderboard_prefs.json", json.dumps(lb_export, ensure_ascii=False, indent=2))
        if os.path.isdir(PASSKEYS_DIR):
            for uid_dir in os.listdir(PASSKEYS_DIR):
                if not uid_dir.isdigit():
                    continue
                full_uid_dir = os.path.join(PASSKEYS_DIR, uid_dir)
                if not os.path.isdir(full_uid_dir):
                    continue
                for fname in os.listdir(full_uid_dir):
                    if not fname.endswith(".json"):
                        continue
                    fpath = os.path.join(full_uid_dir, fname)
                    if os.path.isfile(fpath):
                        zf.write(fpath, f"passkeys/{uid_dir}/{fname}")

    return zip_path, len(records), active_count, expired_count


def restore_database_from_zip(zip_path: str) -> Tuple[int, int, int]:
    """
    Извлекает licenses.json (и при наличии tickets.json, proxies.json, public_proxies.json,
    announcements.json, known_users.json, error_reports.json, user_autosettings.json, settings.json,
    stars_settings.json, stars_payments.json) из загруженного .zip архива и заменяет локальную базу данных.
    """
    global licenses_db, tickets_db, user_proxies_db, public_proxies_db, ui_settings_db, announcements_db, known_users_db, error_reports_db, user_autosettings_db, stars_settings_db, stars_payments_db, activation_keys_db, leaderboard_prefs_db, leaderboard_hidden_users

    with zipfile.ZipFile(zip_path, "r") as zf:
        json_member: Optional[str] = None
        tickets_member: Optional[str] = None
        proxies_member: Optional[str] = None
        public_proxies_member: Optional[str] = None
        announcements_member: Optional[str] = None
        known_users_member: Optional[str] = None
        error_reports_member: Optional[str] = None
        user_autosettings_member: Optional[str] = None
        settings_member: Optional[str] = None
        stars_settings_member: Optional[str] = None
        stars_payments_member: Optional[str] = None
        activation_keys_member: Optional[str] = None
        leaderboard_prefs_member: Optional[str] = None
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
            elif base_name == "proxies.json" and proxies_member is None:
                proxies_member = info.filename
            elif base_name == "public_proxies.json" and public_proxies_member is None:
                public_proxies_member = info.filename
            elif base_name == "announcements.json" and announcements_member is None:
                announcements_member = info.filename
            elif base_name == "known_users.json" and known_users_member is None:
                known_users_member = info.filename
            elif base_name == "error_reports.json" and error_reports_member is None:
                error_reports_member = info.filename
            elif base_name == "user_autosettings.json" and user_autosettings_member is None:
                user_autosettings_member = info.filename
            elif base_name == "settings.json" and settings_member is None:
                settings_member = info.filename
            elif base_name == "stars_settings.json" and stars_settings_member is None:
                stars_settings_member = info.filename
            elif base_name == "stars_payments.json" and stars_payments_member is None:
                stars_payments_member = info.filename
            elif base_name == "activation_keys.json" and activation_keys_member is None:
                activation_keys_member = info.filename
            elif base_name == "leaderboard_prefs.json" and leaderboard_prefs_member is None:
                leaderboard_prefs_member = info.filename

        if not json_member:
            raise ValueError("Внутри .zip архива не найден файл licenses.json.")

        if zf.getinfo(json_member).file_size > 20 * 1024 * 1024:
            raise ValueError("Файл licenses.json слишком большой.")

        raw_bytes = zf.read(json_member)
        tickets_raw: Optional[bytes] = None
        if tickets_member and zf.getinfo(tickets_member).file_size <= 20 * 1024 * 1024:
            tickets_raw = zf.read(tickets_member)
        proxies_raw: Optional[bytes] = None
        if proxies_member and zf.getinfo(proxies_member).file_size <= 10 * 1024 * 1024:
            proxies_raw = zf.read(proxies_member)
        public_proxies_raw: Optional[bytes] = None
        if public_proxies_member and zf.getinfo(public_proxies_member).file_size <= 10 * 1024 * 1024:
            public_proxies_raw = zf.read(public_proxies_member)
        announcements_raw: Optional[bytes] = None
        if announcements_member and zf.getinfo(announcements_member).file_size <= 10 * 1024 * 1024:
            announcements_raw = zf.read(announcements_member)
        known_users_raw: Optional[bytes] = None
        if known_users_member and zf.getinfo(known_users_member).file_size <= 10 * 1024 * 1024:
            known_users_raw = zf.read(known_users_member)
        error_reports_raw: Optional[bytes] = None
        if error_reports_member and zf.getinfo(error_reports_member).file_size <= 20 * 1024 * 1024:
            error_reports_raw = zf.read(error_reports_member)
        user_autosettings_raw: Optional[bytes] = None
        if user_autosettings_member and zf.getinfo(user_autosettings_member).file_size <= 10 * 1024 * 1024:
            user_autosettings_raw = zf.read(user_autosettings_member)
        settings_raw: Optional[bytes] = None
        if settings_member and zf.getinfo(settings_member).file_size <= 1 * 1024 * 1024:
            settings_raw = zf.read(settings_member)
        stars_settings_raw: Optional[bytes] = None
        if stars_settings_member and zf.getinfo(stars_settings_member).file_size <= 1 * 1024 * 1024:
            stars_settings_raw = zf.read(stars_settings_member)
        stars_payments_raw: Optional[bytes] = None
        if stars_payments_member and zf.getinfo(stars_payments_member).file_size <= 10 * 1024 * 1024:
            stars_payments_raw = zf.read(stars_payments_member)
        activation_keys_raw: Optional[bytes] = None
        if activation_keys_member and zf.getinfo(activation_keys_member).file_size <= 10 * 1024 * 1024:
            activation_keys_raw = zf.read(activation_keys_member)
        leaderboard_prefs_raw: Optional[bytes] = None
        if leaderboard_prefs_member and zf.getinfo(leaderboard_prefs_member).file_size <= 10 * 1024 * 1024:
            leaderboard_prefs_raw = zf.read(leaderboard_prefs_member)

        passkey_entries_raw: List[Tuple[int, str, bytes]] = []
        for info in zf.infolist():
            if info.is_dir() or info.file_size > 512 * 1024:
                continue
            norm_p = info.filename.replace("\\", "/")
            parts_p = [p for p in norm_p.split("/") if p]
            if (
                len(parts_p) == 3
                and parts_p[0] == "passkeys"
                and parts_p[1].isdigit()
                and parts_p[2].endswith(".json")
                and ".." not in parts_p
            ):
                passkey_entries_raw.append((int(parts_p[1]), parts_p[2][:-5], zf.read(info.filename)))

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

    if proxies_raw is not None:
        try:
            parsed_proxies = json.loads(proxies_raw.decode("utf-8"))
            if isinstance(parsed_proxies, dict):
                cleaned_proxies: Dict[str, Dict[str, Any]] = {}
                for k, v in parsed_proxies.items():
                    if str(k).isdigit() and isinstance(v, dict):
                        entry: Dict[str, Any] = {
                            "mode": str(v.get("mode") or ("public" if v.get("public_id") else "personal")),
                            "enabled": bool(v.get("enabled", True)),
                            "updated_at": float(v.get("updated_at") or time.time()),
                        }
                        if isinstance(v.get("url"), str):
                            entry["url"] = v["url"]
                        if isinstance(v.get("public_id"), str):
                            entry["public_id"] = v["public_id"]
                        if isinstance(v.get("country_code"), str) and len(v["country_code"].strip()) == 2:
                            entry["country_code"] = v["country_code"].strip().upper()
                        if isinstance(v.get("external_ip"), str) and v["external_ip"].strip():
                            entry["external_ip"] = v["external_ip"].strip()
                        if entry.get("url") or entry.get("public_id"):
                            cleaned_proxies[str(k)] = entry
                user_proxies_db = cleaned_proxies
                save_proxies_db()
        except Exception as e:
            logger.warning(f"Не удалось восстановить proxies.json из архива: {e}")

    if public_proxies_raw is not None:
        try:
            parsed_pub = json.loads(public_proxies_raw.decode("utf-8"))
            cleaned_pub, _ = _normalize_public_proxies_list(parsed_pub)
            if isinstance(parsed_pub, (list, dict)):
                public_proxies_db = cleaned_pub
                save_public_proxies_db()
        except Exception as e:
            logger.warning(f"Не удалось восстановить public_proxies.json из архива: {e}")

    if announcements_raw is not None:
        try:
            parsed_ann = json.loads(announcements_raw.decode("utf-8"))
            if isinstance(parsed_ann, list):
                cleaned_ann: List[Dict[str, Any]] = []
                for item in parsed_ann:
                    norm = normalize_announcement_entry(item)
                    if norm:
                        cleaned_ann.append(norm)
                announcements_db = cleaned_ann
                save_announcements_db()
        except Exception as e:
            logger.warning(f"Не удалось восстановить announcements.json из архива: {e}")

    if known_users_raw is not None:
        try:
            parsed_ku = json.loads(known_users_raw.decode("utf-8"))
            if isinstance(parsed_ku, dict):
                cleaned_ku: Dict[str, Dict[str, Any]] = {}
                for k, v in parsed_ku.items():
                    if str(k).isdigit() and int(k) > 0 and isinstance(v, dict):
                        cleaned_ku[str(k)] = {
                            "user_id": int(k),
                            "username": str(v.get("username") or "").lstrip("@") or None,
                            "full_name": str(v.get("full_name") or "").strip()[:80],
                            "last_seen": float(v.get("last_seen") or time.time()),
                        }
                known_users_db = cleaned_ku
                save_known_users_db()
        except Exception as e:
            logger.warning(f"Не удалось восстановить known_users.json из архива: {e}")

    if error_reports_raw is not None:
        try:
            parsed_er = json.loads(error_reports_raw.decode("utf-8"))
            if isinstance(parsed_er, dict) and isinstance(parsed_er.get("reports"), list):
                error_reports_db = {
                    "next_id": max(1, int(parsed_er.get("next_id") or 1)),
                    "reports": parsed_er["reports"][-500:],
                }
                save_error_reports_db()
        except Exception as e:
            logger.warning(f"Не удалось восстановить error_reports.json из архива: {e}")

    if user_autosettings_raw is not None:
        try:
            parsed_ua = json.loads(user_autosettings_raw.decode("utf-8"))
            if isinstance(parsed_ua, dict):
                with open(USER_AUTOSETTINGS_FILE, "w", encoding="utf-8") as f:
                    json.dump(parsed_ua, f, ensure_ascii=False, indent=2)
                load_user_autosettings_db()
        except Exception as e:
            logger.warning(f"Не удалось восстановить user_autosettings.json из архива: {e}")

    if settings_raw is not None:
        try:
            parsed_settings = json.loads(settings_raw.decode("utf-8"))
            ui_settings_db = normalize_ui_settings(parsed_settings, migrate_legacy=True)
            save_ui_settings_db()
        except Exception as e:
            logger.warning(f"Не удалось восстановить settings.json из архива: {e}")

    if stars_settings_raw is not None:
        try:
            parsed_stars_settings = json.loads(stars_settings_raw.decode("utf-8"))
            stars_settings_db = normalize_stars_settings(parsed_stars_settings)
            save_stars_settings_db()
        except Exception as e:
            logger.warning(f"Не удалось восстановить stars_settings.json из архива: {e}")

    if stars_payments_raw is not None:
        try:
            parsed_stars_payments = json.loads(stars_payments_raw.decode("utf-8"))
            if isinstance(parsed_stars_payments, list):
                with open(STARS_PAYMENTS_FILE, "w", encoding="utf-8") as f:
                    json.dump(parsed_stars_payments, f, ensure_ascii=False, indent=2)
                load_stars_payments_db()
        except Exception as e:
            logger.warning(f"Не удалось восстановить stars_payments.json из архива: {e}")

    if activation_keys_raw is not None:
        try:
            parsed_keys = json.loads(activation_keys_raw.decode("utf-8"))
            activation_keys_db = normalize_activation_keys_list(parsed_keys)
            save_activation_keys_db()
        except Exception as e:
            logger.warning(f"Не удалось восстановить activation_keys.json из архива: {e}")

    if leaderboard_prefs_raw is not None:
        try:
            parsed_lb = json.loads(leaderboard_prefs_raw.decode("utf-8"))
            if isinstance(parsed_lb, dict):
                with open(LEADERBOARD_PREFS_FILE, "w", encoding="utf-8") as f:
                    json.dump(parsed_lb, f, ensure_ascii=False, indent=2)
                load_leaderboard_prefs_db()
        except Exception as e:
            logger.warning(f"Не удалось восстановить leaderboard_prefs.json из архива: {e}")

    # При импорте старой БД без leaderboard_prefs.json автоматически наполняем Топ-5 за всё время из converted_count
    sync_all_time_leaderboard_from_licenses(save_if_changed=True)

    if passkey_entries_raw:
        for pk_uid, pk_id, pk_bytes in passkey_entries_raw:
            try:
                parsed_pk = json.loads(pk_bytes.decode("utf-8"))
                if isinstance(parsed_pk, dict) and parsed_pk.get("private_key_pem"):
                    parsed_pk["id"] = pk_id
                    parsed_pk["creator_user_id"] = pk_uid
                    save_user_passkey(pk_uid, parsed_pk)
            except Exception as e:
                logger.warning(f"Не удалось восстановить Passkey {pk_uid}/{pk_id}: {e}")

    now = time.time()
    active_count = sum(1 for rec in licenses_db if is_record_active(rec, now))
    expired_count = len(licenses_db) - active_count
    return len(licenses_db), active_count, expired_count


# --- ХРАНЕНИЕ ОТЧЁТОВ ОБ ОШИБКАХ И ПРОБЛЕМАХ ВХОДА ---


def save_error_reports_db() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = f"{ERROR_REPORTS_FILE}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(error_reports_db, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, ERROR_REPORTS_FILE)


def load_error_reports_db() -> None:
    global error_reports_db
    if not os.path.exists(ERROR_REPORTS_FILE):
        error_reports_db = {"next_id": 1, "reports": []}
        return
    try:
        with open(ERROR_REPORTS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("reports"), list):
            error_reports_db = {
                "next_id": max(1, int(data.get("next_id") or 1)),
                "reports": data["reports"][-500:],
            }
        else:
            error_reports_db = {"next_id": 1, "reports": []}
    except Exception as e:
        logger.error(f"Ошибка загрузки {ERROR_REPORTS_FILE}: {e}")
        error_reports_db = {"next_id": 1, "reports": []}


def find_error_report_by_id(report_id: int) -> Optional[Dict[str, Any]]:
    for r in error_reports_db.get("reports", []):
        if int(r.get("id", 0)) == report_id:
            return r
    return None


def create_error_report(
    user_id: int,
    username: Optional[str],
    full_name: str,
    phone: str,
    user_comment: str = "",
    issue_type: str = "code_not_received",
    code_type: Optional[str] = None,
    proxy_summary: Optional[str] = None,
    device_info: Optional[str] = None,
    console_logs: Optional[List[str]] = None,
) -> Dict[str, Any]:
    rid = int(error_reports_db.get("next_id") or 1)
    error_reports_db["next_id"] = rid + 1
    now = time.time()
    cleaned_logs = [
        _redact_sensitive_log_text(str(line))[:800]
        for line in (console_logs or [])
        if str(line).strip()
    ][-150:]
    report = {
        "id": rid,
        "status": "open",
        "user_id": int(user_id),
        "username": username.lstrip("@").lower() if username else None,
        "full_name": (full_name or "Пользователь").strip()[:80],
        "phone": (phone or "").strip()[:32] or "Не указан",
        "issue_type": (issue_type or "code_not_received").strip()[:40],
        "code_type": (code_type or "").strip()[:80] or None,
        "proxy_summary": (proxy_summary or "").strip()[:160] or "Прямое подключение",
        "device_info": (device_info or "").strip()[:160] or None,
        "user_comment": (user_comment or "").strip()[:1500],
        "console_logs": cleaned_logs,
        "created_at": now,
        "updated_at": now,
    }
    reports = error_reports_db.setdefault("reports", [])
    reports.append(report)
    if len(reports) > 500:
        del reports[:-500]
    save_error_reports_db()
    return report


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
    rows: List[List[InlineKeyboardButton]] = []
    webapp_url = get_webapp_url()
    if webapp_url:
        rows.append(
            [
                InlineKeyboardButton(
                    text="✨ Открыть Mini App",
                    web_app=WebAppInfo(url=webapp_url),
                )
            ]
        )
    rows.extend(
        [
            [
                InlineKeyboardButton(
                    text="🔐 Получить сессию", callback_data="open_create_session"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🔑 Ключи доступа", callback_data="open_passkeys"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🔄 Конвертер файлов", callback_data="open_converter"
                )
            ],
            [
                InlineKeyboardButton(
                    text="⚙️ Прокси и поддержка", callback_data="open_settings_hub"
                )
            ],
        ]
    )
    if user_id == OWNER_ID:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🛠 Админ-панель", callback_data="admin_panel"
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_session_formats_keyboard(
    user_id: Optional[int] = None,
    username: Optional[str] = None,
    auto_passkey: bool = False,
) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = [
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
                text="🔑 StringSession (Telethon / Pyrogram)", callback_data="fmt_string"
            )
        ],
        [
            InlineKeyboardButton(
                text="📦 Все форматы сразу", callback_data="fmt_both"
            )
        ],
    ]
    if user_id is not None:
        pk_status = get_user_passkey_status(user_id, username)
        if pk_status.get("eligible"):
            toggle_label = (
                "🗝 Авто-Passkey при входе: ✅ Вкл"
                if auto_passkey
                else "🗝 Авто-Passkey при входе: ⚪ Выкл"
            )
            rows.append(
                [
                    InlineKeyboardButton(
                        text=toggle_label,
                        callback_data="toggle_bot_auto_passkey",
                    )
                ]
            )
    rows.append(
        [
            InlineKeyboardButton(
                text="⬅️ В главное меню", callback_data="cancel_action"
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_settings_hub_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🌐 Прокси (публ. и свой)", callback_data="open_proxy_settings"
                )
            ],
            [
                InlineKeyboardButton(
                    text="💬 Поддержка", callback_data="open_support"
                )
            ],
            [
                InlineKeyboardButton(
                    text="⬅️ В главное меню", callback_data="cancel_action"
                )
            ],
        ]
    )


def get_proxy_keyboard(
    has_proxy: bool,
    enabled: bool,
    is_public: bool = False,
    public_proxies: Optional[List[Dict[str, Any]]] = None,
    active_public_id: Optional[str] = None,
    page: int = 0,
) -> InlineKeyboardMarkup:
    rows: List[List[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                text="✏️ Задать / изменить свой прокси" if (has_proxy and not is_public) else "➕ Добавить свой прокси",
                callback_data="proxy_set",
            )
        ]
    ]
    if has_proxy:
        toggle_text = "⏸ Отключить прокси" if enabled else "▶️ Включить прокси"
        rows.append(
            [
                InlineKeyboardButton(text=toggle_text, callback_data="proxy_toggle"),
                InlineKeyboardButton(text="🧪 Проверить", callback_data="proxy_test"),
            ]
        )
        rows.append(
            [
                InlineKeyboardButton(
                    text="🗑 Сбросить выбор" if is_public else "🗑 Удалить свой прокси",
                    callback_data="proxy_delete",
                )
            ]
        )
    all_pubs = public_proxies or []
    total_pages = max(1, (len(all_pubs) + USER_PUB_PROXIES_PER_PAGE - 1) // USER_PUB_PROXIES_PER_PAGE)
    safe_page = max(0, min(page, total_pages - 1))
    start = safe_page * USER_PUB_PROXIES_PER_PAGE
    for pub in all_pubs[start : start + USER_PUB_PROXIES_PER_PAGE]:
        pub_id = str(pub.get("id") or "")
        geo = format_proxy_geo_display(str(pub.get("url") or ""), pub)
        short_disp = geo["display_label"]
        is_selected = is_public and enabled and active_public_id == pub_id
        btn_text = f"✅ {short_disp}" if is_selected else short_disp
        rows.append(
            [
                InlineKeyboardButton(
                    text=btn_text[:60],
                    callback_data=f"proxy_use_public:{pub_id}:{safe_page}",
                )
            ]
        )
    if total_pages > 1:
        nav_row: List[InlineKeyboardButton] = []
        if safe_page > 0:
            nav_row.append(InlineKeyboardButton(text="◀️ Назад", callback_data=f"proxy_pub_page:{safe_page - 1}"))
        else:
            nav_row.append(InlineKeyboardButton(text="·", callback_data="admin_noop"))
        nav_row.append(
            InlineKeyboardButton(text=f"Стр. {safe_page + 1}/{total_pages}", callback_data="admin_noop")
        )
        if safe_page + 1 < total_pages:
            nav_row.append(InlineKeyboardButton(text="Вперёд ▶️", callback_data=f"proxy_pub_page:{safe_page + 1}"))
        else:
            nav_row.append(InlineKeyboardButton(text="·", callback_data="admin_noop"))
        rows.append(nav_row)
    rows.append(
        [
            InlineKeyboardButton(text="⬅️ Назад", callback_data="open_settings_hub"),
            InlineKeyboardButton(text="🏠 В меню", callback_data="cancel_action"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_admin_panel_keyboard() -> InlineKeyboardMarkup:
    open_cnt = sum(1 for t in tickets_db.get("tickets", []) if t.get("status") == "open")
    pub_cnt = len(public_proxies_db)
    ann_cnt = sum(1 for a in announcements_db if a.get("active", True))
    offer = serialize_stars_offer()
    stars_state = "⭐" if offer["enabled"] else "⏸"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"🎫 Тикеты поддержки ({open_cnt})", callback_data="admin_tickets_open"
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"{stars_state} Оплата Stars ({offer['stars_price']}⭐ → {offer['conversions_count']} шт.)",
                    callback_data="admin_stars",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"🌐 Публичные прокси ({pub_cnt})", callback_data="admin_public_proxies"
                ),
                InlineKeyboardButton(
                    text=f"📢 Объявления ({ann_cnt})", callback_data="admin_announcements"
                ),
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
    rows: List[List[InlineKeyboardButton]] = []
    pkgs = get_enabled_stars_packages()
    for p in pkgs:
        lbl = f" · {p['label']}" if p.get("label") else ""
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"⭐ {p['conversions_count']} конв. за {p['stars_price']} ⭐{lbl}",
                    callback_data=f"buy_stars_pkg:{p['id']}",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text="💬 Поддержка", callback_data="open_support"
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_admin_stars_text() -> str:
    offer = serialize_stars_offer()
    stats = get_stars_stats()
    status_str = "🟢 Включена" if offer["enabled"] else "🔴 Выключена"
    pkgs = offer.get("packages", [])
    pkg_lines = []
    for p in pkgs:
        mark = "🟢" if p.get("enabled") else "⚪️"
        word = format_conversions_word(int(p["conversions_count"]))
        lbl = f" ({html.escape(str(p['label']))})" if p.get("label") else ""
        pkg_lines.append(f"  {mark} <b>{p['conversions_count']}</b> {word} — <b>{p['stars_price']} ⭐</b>{lbl}")
    pkg_block = "\n".join(pkg_lines) if pkg_lines else "  <i>Пакеты не настроены</i>"
    return (
        "⭐ <b>Настройка оплаты за Telegram Stars</b>\n\n"
        f"• Статус покупки: <b>{status_str}</b>\n"
        f"• Пакеты ({len(pkgs)}):\n{pkg_block}\n\n"
        f"📊 <b>Статистика оплат:</b>\n"
        f"• Успешных покупок: <b>{stats['payments_count']}</b>\n"
        f"• Получено Stars: <b>{stats['total_stars']} ⭐</b>\n"
        f"• Выдано конвертаций: <b>{stats['total_conversions']} шт.</b>\n\n"
        "ℹ️ <i>Добавлять, редактировать и удалять пакеты можно в Mini App (Админ-панель → Stars ⭐).</i>"
    )


def get_admin_stars_keyboard() -> InlineKeyboardMarkup:
    offer = serialize_stars_offer()
    toggle_text = "⏸ Выключить оплату Stars" if offer["enabled"] else "▶️ Включить оплату Stars"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"💰 Изменить цену ({offer['stars_price']} ⭐)",
                    callback_data="admin_stars_set_price",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"🎟 Изменить кол-во ({offer['conversions_count']} шт.)",
                    callback_data="admin_stars_set_count",
                )
            ],
            [
                InlineKeyboardButton(
                    text=toggle_text,
                    callback_data="admin_stars_toggle",
                )
            ],
            [
                InlineKeyboardButton(
                    text=f"📜 История оплат ({len(stars_payments_db)})",
                    callback_data="admin_stars_history",
                )
            ],
            [
                InlineKeyboardButton(text="🛠 В админ-панель", callback_data="admin_panel"),
                InlineKeyboardButton(text="🏠 В меню", callback_data="cancel_action"),
            ],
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
                    text=".session + .json ➤ StringSession", callback_data="conv_session_to_string"
                )
            ],
            [
                InlineKeyboardButton(
                    text="TData ➤ StringSession", callback_data="conv_tdata_to_string"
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
                    text="📲 Отправить код повторно / по SMS", callback_data="resend_sms"
                )
            ]
        )
    qr_label = (
        "📷 Войти по QR-коду"
        if (has_next_type or is_sms_already)
        else "📷 Войти по QR-коду (если код не пришёл)"
    )
    rows.append(
        [
            InlineKeyboardButton(
                text=qr_label, callback_data="login_via_qr"
            )
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(
                text="⚠️ Сообщить о проблеме (не пришёл код)", callback_data="report_code_issue"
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


def get_country_vpn_keyboard(country_name: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"🟢 Есть ВПН / Подключить ({country_name})",
                    callback_data="vpn_auto_connect",
                )
            ],
            [
                InlineKeyboardButton(
                    text="⚠️ Нет ВПН этой страны",
                    callback_data="vpn_missing_warn",
                )
            ],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_action")],
        ]
    )


def get_vpn_risk_confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⚠️ Понимаю риск — отправить код без ВПН",
                    callback_data="vpn_force_proceed",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🌐 Добавить / выбрать прокси",
                    callback_data="open_proxy_settings",
                )
            ],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_action")],
        ]
    )


# --- ПРОКСИ, ПРОФИЛИ API, ТЕЛЕФОНЫ И QR-КОД ---


def save_proxies_db() -> None:
    """Атомарно сохраняет персональные прокси пользователей на диск."""
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = f"{PROXIES_FILE}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(user_proxies_db, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, PROXIES_FILE)


def load_proxies_db() -> None:
    """Загружает персональные прокси пользователей с диска."""
    global user_proxies_db
    if not os.path.exists(PROXIES_FILE):
        user_proxies_db = {}
        return
    try:
        with open(PROXIES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            cleaned: Dict[str, Dict[str, Any]] = {}
            for k, v in data.items():
                if str(k).isdigit() and isinstance(v, dict):
                    entry: Dict[str, Any] = {
                        "mode": str(v.get("mode") or ("public" if v.get("public_id") else "personal")),
                        "enabled": bool(v.get("enabled", True)),
                        "updated_at": float(v.get("updated_at") or time.time()),
                    }
                    if isinstance(v.get("url"), str):
                        entry["url"] = v["url"]
                    if isinstance(v.get("public_id"), str):
                        entry["public_id"] = v["public_id"]
                    if isinstance(v.get("country_code"), str) and len(v["country_code"].strip()) == 2:
                        entry["country_code"] = v["country_code"].strip().upper()
                    if isinstance(v.get("external_ip"), str) and v["external_ip"].strip():
                        entry["external_ip"] = v["external_ip"].strip()
                    if entry.get("url") or entry.get("public_id"):
                        cleaned[str(k)] = entry
            user_proxies_db = cleaned
        else:
            user_proxies_db = {}
    except Exception as e:
        logger.error(f"Ошибка загрузки базы прокси {PROXIES_FILE}: {e}")
        user_proxies_db = {}


def save_public_proxies_db() -> None:
    """Атомарно сохраняет пул публичных прокси от администратора на диск."""
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_path = f"{PUBLIC_PROXIES_FILE}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(public_proxies_db, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, PUBLIC_PROXIES_FILE)


def _coerce_proxy_enabled(val: Any, default: bool = True) -> bool:
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    if isinstance(val, str):
        low = val.strip().lower()
        if low in ("false", "0", "no", "off", "disabled"):
            return False
        if low in ("true", "1", "yes", "on", "enabled"):
            return True
    return default


def _normalize_public_proxies_list(raw_data: Any) -> Tuple[List[Dict[str, Any]], bool]:
    items = raw_data
    if isinstance(raw_data, dict):
        for key in ("proxies", "public_proxies", "items"):
            if isinstance(raw_data.get(key), list):
                items = raw_data[key]
                break
    if not isinstance(items, list):
        return [], False
    cleaned: List[Dict[str, Any]] = []
    repaired = False
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("url"), str):
            continue
        raw_url = item["url"].strip()
        if not raw_url:
            continue
        norm_url, _pdict = parse_proxy_string(raw_url)
        final_url = norm_url or raw_url
        if norm_url and norm_url != raw_url:
            repaired = True
        raw_id = str(item.get("id") or "").strip()
        if not raw_id:
            raw_id = secrets.token_hex(4)
            repaired = True
        try:
            created_at = float(item.get("created_at") or time.time())
        except (TypeError, ValueError):
            created_at = time.time()
        pub_entry: Dict[str, Any] = {
            "id": raw_id,
            "label": str(item.get("label") or "Публичный прокси").strip()[:40] or "Публичный прокси",
            "url": final_url,
            "enabled": _coerce_proxy_enabled(item.get("enabled", True), default=True),
            "created_at": created_at,
        }
        if isinstance(item.get("country_code"), str) and len(item["country_code"].strip()) == 2:
            pub_entry["country_code"] = item["country_code"].strip().upper()
        if isinstance(item.get("external_ip"), str) and item["external_ip"].strip():
            pub_entry["external_ip"] = item["external_ip"].strip()
        if isinstance(item.get("last_test_ok"), bool):
            pub_entry["last_test_ok"] = item["last_test_ok"]
        if isinstance(item.get("last_test_detail"), str):
            pub_entry["last_test_detail"] = item["last_test_detail"][:300]
        if item.get("last_tested_at") is not None:
            try:
                pub_entry["last_tested_at"] = float(item["last_tested_at"])
            except (TypeError, ValueError):
                pass
        cleaned.append(pub_entry)
    return cleaned, repaired


def load_public_proxies_db() -> None:
    """Загружает пул публичных прокси с диска и автоматически чинит неэкранированные URL."""
    global public_proxies_db
    if not os.path.exists(PUBLIC_PROXIES_FILE):
        public_proxies_db = []
        return
    try:
        with open(PUBLIC_PROXIES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        cleaned, repaired = _normalize_public_proxies_list(data)
        public_proxies_db = cleaned
        if repaired and cleaned:
            save_public_proxies_db()
            logger.info(f"Автоматически нормализованы URL публичных прокси: {len(cleaned)} шт.")
    except Exception as e:
        logger.error(f"Ошибка загрузки публичных прокси {PUBLIC_PROXIES_FILE}: {e}")
        public_proxies_db = []


def find_public_proxy(proxy_id: Optional[str]) -> Optional[Dict[str, Any]]:
    target = str(proxy_id or "").strip()
    if not target:
        return None
    for item in public_proxies_db:
        if str(item.get("id") or "").strip() == target:
            return item
    return None


def get_active_public_proxies() -> List[Dict[str, Any]]:
    return [
        p
        for p in public_proxies_db
        if _coerce_proxy_enabled(p.get("enabled", True), default=True)
        and isinstance(p.get("url"), str)
        and bool(p["url"].strip())
    ]


def mask_public_proxy_for_user(url: str) -> str:
    """Показывает пользователям только протокол, хост и порт публичного прокси без логина и пароля."""
    try:
        parsed = urlparse(url)
        host = parsed.hostname or ""
        host_disp = f"[{host}]" if ":" in host else host
        port = parsed.port
        scheme = parsed.scheme or "socks5"
        return f"{scheme}://{host_disp}:{port}"
    except Exception:
        return "proxy"


def parse_public_proxy_line(
    raw_line: str, default_label: Optional[str] = None
) -> Tuple[Optional[str], Optional[str], Optional[Dict[str, Any]]]:
    """
    Разбирает строку вида:
      'Название | socks5://user:pass@ip:port'
      'socks5://user:pass@ip:port # Название'
      'socks5://user:pass@ip:port'
    Возвращает (label, normalized_url, proxy_dict).
    """
    line = (raw_line or "").strip()
    if not line:
        return None, None, None

    label = (default_label or "").strip() or None
    raw_proxy = line
    if "|" in line:
        left, right = line.split("|", 1)
        if "://" in left or left.strip().count(":") >= 1 and any(c.isdigit() for c in left):
            raw_proxy = left.strip()
            label = label or right.strip()
        else:
            label = label or left.strip()
            raw_proxy = right.strip()
    elif " #" in line:
        left, right = line.split(" #", 1)
        raw_proxy = left.strip()
        label = label or right.strip()

    norm_url, proxy_dict = parse_proxy_string(raw_proxy)
    if not norm_url or not proxy_dict:
        return None, None, None

    if not label:
        label = f"{proxy_dict['proxy_type'].upper()} {proxy_dict['addr']}:{proxy_dict['port']}"
    return label[:40], norm_url, proxy_dict


def add_public_proxies_from_text(
    raw_text: str, explicit_label: Optional[str] = None
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Добавляет один или несколько публичных прокси (по строкам) в public_proxies_db."""
    added: List[Dict[str, Any]] = []
    errors: List[str] = []
    lines = [ln.strip() for ln in (raw_text or "").splitlines() if ln.strip()]
    for idx, line in enumerate(lines):
        use_label = explicit_label.strip() if (explicit_label and len(lines) == 1) else (
            f"{explicit_label.strip()} #{idx + 1}" if (explicit_label and explicit_label.strip()) else None
        )
        label, norm_url, _pdict = parse_public_proxy_line(line, default_label=use_label)
        if not norm_url or not label:
            errors.append(line)
            continue
        item = {
            "id": secrets.token_hex(4),
            "label": label,
            "url": norm_url,
            "enabled": True,
            "created_at": time.time(),
        }
        public_proxies_db.append(item)
        added.append(item)

    if added:
        save_public_proxies_db()
    return added, errors


def delete_public_proxy_by_id(pid: str) -> bool:
    """Удаляет один публичный прокси и очищает ссылки на него у пользователей."""
    pid_str = str(pid or "").strip()
    if not pid_str:
        return False
    before = len(public_proxies_db)
    public_proxies_db[:] = [p for p in public_proxies_db if str(p.get("id")) != pid_str]
    if len(public_proxies_db) == before:
        return False
    save_public_proxies_db()
    proxies_changed = False
    for uid_key in list(user_proxies_db.keys()):
        rec = user_proxies_db.get(uid_key)
        if not isinstance(rec, dict):
            continue
        if str(rec.get("public_id") or "") == pid_str:
            if isinstance(rec.get("url"), str) and rec.get("url"):
                rec["mode"] = "personal"
                rec.pop("public_id", None)
                rec["enabled"] = False
                rec["updated_at"] = time.time()
            else:
                user_proxies_db.pop(uid_key, None)
            proxies_changed = True
    if proxies_changed:
        save_proxies_db()
    return True


def delete_all_public_proxies() -> int:
    """Удаляет все публичные прокси и очищает ссылки на них у пользователей."""
    count = len(public_proxies_db)
    if count == 0:
        return 0
    public_proxies_db.clear()
    save_public_proxies_db()
    proxies_changed = False
    for uid_key in list(user_proxies_db.keys()):
        rec = user_proxies_db.get(uid_key)
        if not isinstance(rec, dict):
            continue
        if rec.get("mode") == "public" or rec.get("public_id"):
            if isinstance(rec.get("url"), str) and rec.get("url"):
                rec["mode"] = "personal"
                rec.pop("public_id", None)
                rec["enabled"] = False
                rec["updated_at"] = time.time()
            else:
                user_proxies_db.pop(uid_key, None)
            proxies_changed = True
    if proxies_changed:
        save_proxies_db()
    return count



def delete_invalid_public_proxies(extra_invalid_ids: Optional[List[str]] = None) -> int:
    """Удаляет невалидные и нерабочие публичные прокси (по last_test_ok=False, битому URL или переданным ID)."""
    extra_set = {str(x).strip() for x in (extra_invalid_ids or []) if str(x).strip()}
    removed_ids = set()
    kept: List[Dict[str, Any]] = []
    for pub in public_proxies_db:
        if not isinstance(pub, dict):
            continue
        pid = str(pub.get("id") or "")
        raw_url = str(pub.get("url") or "")
        _, p_dict = parse_proxy_string(raw_url)
        is_invalid = (not p_dict) or (pub.get("last_test_ok") is False) or (pid in extra_set)
        if is_invalid:
            removed_ids.add(pid)
        else:
            kept.append(pub)
    if not removed_ids:
        return 0
    public_proxies_db[:] = kept
    save_public_proxies_db()
    proxies_changed = False
    for uid_key in list(user_proxies_db.keys()):
        rec = user_proxies_db.get(uid_key)
        if not isinstance(rec, dict):
            continue
        if str(rec.get("public_id") or "") in removed_ids:
            if isinstance(rec.get("url"), str) and rec.get("url"):
                rec["mode"] = "personal"
                rec.pop("public_id", None)
                rec["enabled"] = False
                rec["updated_at"] = time.time()
            else:
                user_proxies_db.pop(uid_key, None)
            proxies_changed = True
    if proxies_changed:
        save_proxies_db()
    return len(removed_ids)

def _split_host_port_literal(host_port: str) -> Tuple[Optional[str], Optional[int]]:
    hp = (host_port or "").strip().rstrip("/")
    if not hp:
        return None, None
    if hp.startswith("["):
        m = re.fullmatch(r"\[([^\]]+)\]:(\d{1,5})", hp)
        if not m:
            return None, None
        host = m.group(1).strip()
        port = int(m.group(2))
        return (host, port) if host and 1 <= port <= 65535 else (None, None)
    if hp.count(":") == 1:
        host, port_s = hp.split(":", 1)
        host = host.strip()
        if host and port_s.isdigit():
            port = int(port_s)
            if 1 <= port <= 65535:
                return host, port
    return None, None


def parse_proxy_string(raw: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    """
    Парсит строку прокси (URL или host:port[:user:pass], user:pass@host:port,
    scheme://host:port:user:pass, host:port;user;pass), корректно экранирует
    спецсимволы в логине/пароле и возвращает (normalized_url, telethon_proxy_dict).
    """
    text = (raw or "").strip().strip('"\' ')
    if not text:
        return None, None

    scheme_raw = "socks5"
    body = text
    if "://" in text:
        scheme_part, rest = text.split("://", 1)
        scheme_raw = scheme_part.strip().lower()
        body = rest.strip()
    elif ";" in text:
        semi_parts = [p.strip() for p in text.split(";")]
        if len(semi_parts) == 3 and ":" in semi_parts[0]:
            hp_h, hp_p = _split_host_port_literal(semi_parts[0])
            if hp_h and hp_p:
                body = f"{quote(semi_parts[1], safe='')}:{quote(semi_parts[2], safe='')}@{hp_h}:{hp_p}"
        elif len(semi_parts) == 4 and semi_parts[1].isdigit():
            body = f"{quote(semi_parts[2], safe='')}:{quote(semi_parts[3], safe='')}@{semi_parts[0]}:{semi_parts[1]}"

    if scheme_raw in ("socks5", "socks5h"):
        ptype = "socks5"
        norm_scheme = "socks5"
    elif scheme_raw in ("socks4", "socks4a"):
        ptype = "socks4"
        norm_scheme = "socks4"
    elif scheme_raw in ("http", "https"):
        ptype = "http"
        norm_scheme = "http"
    else:
        return None, None

    hostname: Optional[str] = None
    port: Optional[int] = None
    username: Optional[str] = None
    password: Optional[str] = None

    try:
        # 1. Explicit user[:pass]@host:port (using rsplit so '@' inside passwords is safe!)
        if "@" in body:
            creds_part, host_part = body.rsplit("@", 1)
            host_clean = host_part.split("/", 1)[0].split("?", 1)[0].strip()
            h, p = _split_host_port_literal(host_clean)
            if h and p:
                hostname, port = h, p
                if ":" in creds_part:
                    u_raw, p_raw = creds_part.split(":", 1)
                    username = unquote(u_raw) if "%" in u_raw else u_raw
                    password = unquote(p_raw) if "%" in p_raw else p_raw
                elif creds_part:
                    username = unquote(creds_part) if "%" in creds_part else creds_part
            else:
                # Try reversed host:port@user:pass format
                h2, p2 = _split_host_port_literal(creds_part.strip())
                if h2 and p2 and ":" in host_part:
                    hostname, port = h2, p2
                    u_raw, p_raw = host_part.split(":", 1)
                    username = unquote(u_raw) if "%" in u_raw else u_raw
                    password = unquote(p_raw) if "%" in p_raw else p_raw

        # 2. Colon formats without '@': host:port, host:port:user:pass (password may contain ':')
        if hostname is None or port is None:
            h, p = _split_host_port_literal(body.split("/", 1)[0])
            if h and p:
                hostname, port = h, p
            else:
                parts3 = body.split(":", 3)
                if (
                    len(parts3) == 4
                    and parts3[0]
                    and parts3[1].isdigit()
                    and 1 <= int(parts3[1]) <= 65535
                ):
                    hostname = parts3[0].strip()
                    port = int(parts3[1])
                    username = unquote(parts3[2]) if "%" in parts3[2] else parts3[2]
                    password = unquote(parts3[3]) if "%" in parts3[3] else parts3[3]
                elif "://" not in text:
                    parts_proto = body.split(":", 4)
                    if (
                        len(parts_proto) == 3
                        and parts_proto[0].lower() in ("socks5", "socks5h", "socks4", "socks4a", "http", "https")
                        and parts_proto[2].isdigit()
                    ):
                        return parse_proxy_string(f"{parts_proto[0]}://{parts_proto[1]}:{parts_proto[2]}")
                    if (
                        len(parts_proto) == 5
                        and parts_proto[0].lower() in ("socks5", "socks5h", "socks4", "socks4a", "http", "https")
                        and parts_proto[2].isdigit()
                    ):
                        u_enc = quote(parts_proto[3], safe="")
                        p_enc = quote(parts_proto[4], safe="")
                        return parse_proxy_string(
                            f"{parts_proto[0]}://{u_enc}:{p_enc}@{parts_proto[1]}:{parts_proto[2]}"
                        )

        # 3. Fallback to standard urlparse
        if hostname is None or port is None:
            parsed = urlparse(f"{norm_scheme}://{body}")
            hostname = parsed.hostname
            port = int(parsed.port) if parsed.port else None
            if parsed.username is not None:
                username = unquote(parsed.username)
            if parsed.password is not None:
                password = unquote(parsed.password)

        if not hostname or not port or not (1 <= int(port) <= 65535):
            return None, None

        proxy_dict: Dict[str, Any] = {
            "proxy_type": ptype,
            "addr": hostname,
            "port": int(port),
            "rdns": True,
        }
        if username:
            proxy_dict["username"] = username
        if password is not None and password != "":
            proxy_dict["password"] = password

        host_disp = f"[{hostname}]" if ":" in hostname else hostname
        if username and password is not None:
            norm_url = f"{norm_scheme}://{quote(username, safe='')}:{quote(password, safe='')}@{host_disp}:{int(port)}"
        elif username:
            norm_url = f"{norm_scheme}://{quote(username, safe='')}@{host_disp}:{int(port)}"
        else:
            norm_url = f"{norm_scheme}://{host_disp}:{int(port)}"

        return norm_url, proxy_dict
    except Exception:
        return None, None


def mask_proxy_url(url: str) -> str:
    """Скрывает пароль в прокси-URL для безопасного отображения."""
    try:
        parsed = urlparse(url)
        host = parsed.hostname or ""
        host_disp = f"[{host}]" if ":" in host else host
        port = parsed.port
        scheme = parsed.scheme or "socks5"
        if parsed.username is not None:
            auth = f"{parsed.username}:***" if parsed.password is not None else parsed.username
            return f"{scheme}://{auth}@{host_disp}:{port}"
        return f"{scheme}://{host_disp}:{port}"
    except Exception:
        return "***"


def get_user_proxy_record(user_id: int) -> Optional[Dict[str, Any]]:
    return user_proxies_db.get(str(user_id))


def resolve_user_proxy_config(
    user_id: Optional[int] = None,
) -> Tuple[Optional[str], Optional[Dict[str, Any]], str, Optional[Dict[str, Any]], bool]:
    """
    Возвращает (url, telethon_proxy_dict, mode, public_entry, is_enabled).
    mode: 'public' | 'personal' | 'global' | 'none'.
    """
    if user_id is not None:
        rec = user_proxies_db.get(str(user_id))
        if rec:
            mode = str(rec.get("mode") or ("public" if rec.get("public_id") else "personal"))
            enabled = bool(rec.get("enabled", True))
            if mode == "public" and rec.get("public_id"):
                pub = find_public_proxy(rec.get("public_id"))
                if pub and pub.get("url"):
                    pub_enabled = bool(pub.get("enabled", True))
                    if enabled and pub_enabled:
                        _, pdict = parse_proxy_string(pub["url"])
                        if pdict is not None:
                            return pub["url"], pdict, "public", pub, True
                    return pub["url"], None, "public", pub, False
            elif rec.get("url"):
                if enabled:
                    _, pdict = parse_proxy_string(rec["url"])
                    if pdict is not None:
                        return rec["url"], pdict, "personal", None, True
                return rec["url"], None, "personal", None, False

    if PROXY_URL:
        _, global_dict = parse_proxy_string(PROXY_URL)
        if global_dict is None:
            logger.warning(f"Некорректный PROXY_URL '{PROXY_URL}'")
        else:
            return PROXY_URL, global_dict, "global", None, True

    return None, None, "none", None, False


def get_telethon_proxy(user_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """
    Возвращает словарь настроек прокси для Telethon:
    сначала проверяет выбранный персональный или публичный прокси пользователя, иначе глобальный PROXY_URL.
    """
    _url, pdict, _mode, _pub, _enabled = resolve_user_proxy_config(user_id)
    return pdict


def get_proxy_status_label(user_id: Optional[int] = None) -> str:
    url, _pdict, mode, pub, enabled = resolve_user_proxy_config(user_id)
    if mode == "public" and pub:
        lbl = html.escape(str(pub.get("label") or "Публичный"))
        if enabled:
            return f"🌐 Публичный ({lbl})"
        return f"⏸ Публичный выкл. ({lbl})"
    if mode == "personal" and url:
        masked = mask_proxy_url(url)
        if enabled:
            return f"🟢 Персональный (<code>{html.escape(masked)}</code>)"
        return f"⏸ Персональный выкл. (<code>{html.escape(masked)}</code>)"
    if mode == "global":
        return "🌐 Серверный прокси (по умолчанию)"
    return "🔗 Прямое подключение сервера"


async def test_proxy_connection(
    proxy_dict: Dict[str, Any], timeout: float = 8.0
) -> Tuple[bool, str]:
    """Проверяет доступность SOCKS4/SOCKS5/HTTP прокси и пытается определить внешний IP."""
    host = str(proxy_dict["addr"])
    port = int(proxy_dict["port"])
    ptype = str(proxy_dict.get("proxy_type", "socks5")).lower()
    username = proxy_dict.get("username")
    password = proxy_dict.get("password")

    started = time.monotonic()
    writer: Optional[asyncio.StreamWriter] = None

    async def _run_test() -> Tuple[bool, str]:
        nonlocal writer
        reader, writer = await asyncio.open_connection(host, port)

        if ptype == "http":
            auth_hdr = ""
            if username is not None:
                creds = f"{username}:{password or ''}".encode("utf-8")
                token = base64.b64encode(creds).decode("ascii")
                auth_hdr = f"Proxy-Authorization: Basic {token}\r\n"

            req = (
                "GET http://api.ipify.org/ HTTP/1.1\r\n"
                "Host: api.ipify.org\r\n"
                f"{auth_hdr}"
                "Connection: close\r\n\r\n"
            ).encode("utf-8")
            writer.write(req)
            await writer.drain()
            raw_resp = await reader.read(4096)
            latency_ms = int((time.monotonic() - started) * 1000)
            if not raw_resp:
                return False, "HTTP-прокси закрыл соединение без ответа."
            resp_text = raw_resp.decode("utf-8", errors="ignore")
            status_line = resp_text.splitlines()[0] if resp_text.splitlines() else ""
            if " 407 " in status_line:
                return False, "❌ Прокси отклонил логин/пароль (HTTP 407)."
            if " 200 " in status_line and "\r\n\r\n" in resp_text:
                ip_body = resp_text.split("\r\n\r\n", 1)[1].strip().splitlines()[0].strip()
                if re.fullmatch(r"[0-9a-fA-F:.]{3,45}", ip_body):
                    return True, f"✅ Прокси работает! Внешний IP: <code>{html.escape(ip_body)}</code> ({latency_ms} мс)"
            if status_line.startswith("HTTP/"):
                return True, f"✅ HTTP-прокси доступен ({html.escape(status_line)}, {latency_ms} мс)"
            return False, f"⚠️ Неожиданный ответ HTTP-прокси: {html.escape(status_line[:80])}"

        if ptype == "socks4":
            # SOCKS4 CONNECT 1.1.1.1:80
            user_b = (username or "").encode("utf-8")
            writer.write(b"\x04\x01\x00\x50\x01\x01\x01\x01" + user_b + b"\x00")
            await writer.drain()
            resp = await reader.readexactly(8)
            latency_ms = int((time.monotonic() - started) * 1000)
            if len(resp) == 8 and resp[1] == 0x5A:
                return True, f"✅ SOCKS4-прокси работает! ({latency_ms} мс)"
            return False, "❌ SOCKS4-прокси отклонил подключение."

        # SOCKS5
        if username is not None:
            writer.write(b"\x05\x02\x00\x02")
        else:
            writer.write(b"\x05\x01\x00")
        await writer.drain()
        greet = await reader.readexactly(2)
        if greet[0] != 0x05:
            return False, "❌ Сервер не отвечает по протоколу SOCKS5."
        method = greet[1]
        if method == 0xFF:
            return False, "❌ SOCKS5-прокси отклонил предложенные методы авторизации."
        if method == 0x02:
            if username is None:
                return False, "❌ Прокси требует логин и пароль."
            u_b = str(username).encode("utf-8")[:255]
            p_b = str(password or "").encode("utf-8")[:255]
            writer.write(bytes([1, len(u_b)]) + u_b + bytes([len(p_b)]) + p_b)
            await writer.drain()
            auth_resp = await reader.readexactly(2)
            if auth_resp[1] != 0x00:
                return False, "❌ Неверный логин или пароль для SOCKS5-прокси."

        target_host = b"api.ipify.org"
        connect_pkt = b"\x05\x01\x00\x03" + bytes([len(target_host)]) + target_host + b"\x00\x50"
        writer.write(connect_pkt)
        await writer.drain()
        conn_hdr = await reader.readexactly(4)
        if conn_hdr[1] != 0x00:
            # Некоторые SOCKS5-прокси разрешают только порты Telegram (443) и блокируют порт 80
            try:
                writer.close()
            except Exception:
                pass
            reader, writer = await asyncio.open_connection(host, port)
            writer.write(b"\x05\x02\x00\x02" if username is not None else b"\x05\x01\x00")
            await writer.drain()
            g2 = await reader.readexactly(2)
            if g2[0] == 0x05 and g2[1] == 0x02 and username is not None:
                u_b = str(username).encode("utf-8")[:255]
                p_b = str(password or "").encode("utf-8")[:255]
                writer.write(bytes([1, len(u_b)]) + u_b + bytes([len(p_b)]) + p_b)
                await writer.drain()
                a2 = await reader.readexactly(2)
                if a2[1] != 0x00:
                    return False, "❌ Неверный логин или пароль для SOCKS5-прокси."
            tg_dc_pkt = b"\x05\x01\x00\x01" + socket.inet_aton("149.154.167.51") + struct.pack("!H", 443)
            writer.write(tg_dc_pkt)
            await writer.drain()
            tg_hdr = await reader.readexactly(4)
            latency_ms = int((time.monotonic() - started) * 1000)
            if tg_hdr[1] == 0x00:
                return True, f"✅ SOCKS5-прокси доступен для Telegram DC! ({latency_ms} мс)"
            return False, f"❌ SOCKS5 не смог установить туннель (код {conn_hdr[1]})."
        atyp = conn_hdr[3]
        if atyp == 1:
            await reader.readexactly(6)
        elif atyp == 3:
            ln = (await reader.readexactly(1))[0]
            await reader.readexactly(ln + 2)
        elif atyp == 4:
            await reader.readexactly(18)

        writer.write(b"GET / HTTP/1.1\r\nHost: api.ipify.org\r\nConnection: close\r\n\r\n")
        await writer.drain()
        http_raw = await reader.read(2048)
        latency_ms = int((time.monotonic() - started) * 1000)
        http_txt = http_raw.decode("utf-8", errors="ignore")
        if "\r\n\r\n" in http_txt:
            ip_body = http_txt.split("\r\n\r\n", 1)[1].strip().splitlines()[0].strip()
            if re.fullmatch(r"[0-9a-fA-F:.]{3,45}", ip_body):
                return True, f"✅ SOCKS5-прокси работает! Внешний IP: <code>{html.escape(ip_body)}</code> ({latency_ms} мс)"
        return True, f"✅ SOCKS5-прокси доступен! ({latency_ms} мс)"

    try:
        return await asyncio.wait_for(_run_test(), timeout=timeout)
    except asyncio.TimeoutError:
        return False, f"❌ Превышено время ожидания ответа прокси ({int(timeout)} сек)."
    except Exception as e:
        return False, f"❌ Ошибка подключения к прокси: <code>{html.escape(str(e))}</code>"
    finally:
        if writer is not None:
            try:
                writer.close()
                await asyncio.wait_for(writer.wait_closed(), timeout=1.0)
            except Exception:
                pass


def extract_tested_ip_from_detail(detail: Optional[str]) -> Optional[str]:
    if not detail:
        return None
    m = re.search(r"Внешний IP:\s*(?:<code>)?([0-9a-fA-F:.]{3,45})", str(detail))
    return m.group(1).strip() if m else None


CANADA_NANP_AREA_CODES = (
    "204", "226", "236", "249", "250", "263", "289", "306", "343", "354",
    "365", "367", "368", "382", "403", "416", "418", "428", "431", "437",
    "438", "450", "468", "474", "506", "514", "519", "548", "579", "581",
    "584", "587", "604", "613", "639", "647", "672", "683", "705", "709",
    "742", "753", "778", "780", "782", "807", "819", "825", "867", "873",
    "902", "905",
)

COUNTRY_RULES: List[Dict[str, Any]] = [
    # --- СНГ и Восточная Европа ---
    {"prefix": "+375", "code": "BY", "name": "Беларусь", "genitive": "Беларуси", "keywords": ("by", "belarus", "беларусь", "белорус", "минск", "minsk", "375")},
    {"prefix": "+380", "code": "UA", "name": "Украина", "genitive": "Украины", "keywords": ("ua", "ukraine", "украин", "kyiv", "kiev", "380")},
    {"prefix": "+998", "code": "UZ", "name": "Узбекистан", "genitive": "Узбекистана", "keywords": ("uz", "uzbekistan", "узбекистан", "tashkent", "998")},
    {"prefix": "+996", "code": "KG", "name": "Кыргызстан", "genitive": "Кыргызстана", "keywords": ("kg", "kyrgyzstan", "кыргыз", "киргиз", "bishkek")},
    {"prefix": "+995", "code": "GE", "name": "Грузия", "genitive": "Грузии", "keywords": ("ge", "georgia", "груз", "tbilisi")},
    {"prefix": "+994", "code": "AZ", "name": "Азербайджан", "genitive": "Азербайджана", "keywords": ("az", "azerbaijan", "азерб", "baku")},
    {"prefix": "+993", "code": "TM", "name": "Туркменистан", "genitive": "Туркменистана", "keywords": ("tm", "turkmenistan", "туркмен")},
    {"prefix": "+992", "code": "TJ", "name": "Таджикистан", "genitive": "Таджикистана", "keywords": ("tj", "tajikistan", "таджик")},
    {"prefix": "+374", "code": "AM", "name": "Армения", "genitive": "Армении", "keywords": ("am", "armenia", "армен", "yerevan")},
    {"prefix": "+373", "code": "MD", "name": "Молдова", "genitive": "Молдовы", "keywords": ("md", "moldova", "молдов", "chisinau")},
    {"prefix": "+77", "code": "KZ", "name": "Казахстан", "genitive": "Казахстана", "keywords": ("kz", "kazakhstan", "казахстан", "almaty", "astana")},
    {"prefix": "+76", "code": "KZ", "name": "Казахстан", "genitive": "Казахстана", "keywords": ("kz", "kazakhstan", "казахстан", "almaty", "astana")},
    {"prefix": "+7", "code": "RU", "name": "Россия", "genitive": "России", "keywords": ("ru", "russia", "россия", "рф", "moscow", "msk", "spb")},
    # --- Европа ---
    {"prefix": "+43", "code": "AT", "name": "Австрия", "genitive": "Австрии", "keywords": ("at", "austria", "австри", "vienna", "wien", "43")},
    {"prefix": "+44", "code": "GB", "name": "Великобритания", "genitive": "Великобритании", "keywords": ("gb", "uk", "britain", "england", "великобр", "англия", "london")},
    {"prefix": "+49", "code": "DE", "name": "Германия", "genitive": "Германии", "keywords": ("de", "germany", "герман", "berlin", "frankfurt")},
    {"prefix": "+48", "code": "PL", "name": "Польша", "genitive": "Польши", "keywords": ("pl", "poland", "польш", "warsaw")},
    {"prefix": "+33", "code": "FR", "name": "Франция", "genitive": "Франции", "keywords": ("fr", "france", "франц", "paris")},
    {"prefix": "+34", "code": "ES", "name": "Испания", "genitive": "Испании", "keywords": ("es", "spain", "испан", "madrid")},
    {"prefix": "+39", "code": "IT", "name": "Италия", "genitive": "Италии", "keywords": ("it", "italy", "итал", "rome", "milan")},
    {"prefix": "+31", "code": "NL", "name": "Нидерланды", "genitive": "Нидерландов", "keywords": ("nl", "netherlands", "holland", "нидерланд", "голлан", "amsterdam")},
    {"prefix": "+32", "code": "BE", "name": "Бельгия", "genitive": "Бельгии", "keywords": ("be", "belgium", "бельг", "brussels")},
    {"prefix": "+41", "code": "CH", "name": "Швейцария", "genitive": "Швейцарии", "keywords": ("ch", "switzerland", "швейцар", "zurich", "geneva")},
    {"prefix": "+46", "code": "SE", "name": "Швеция", "genitive": "Швеции", "keywords": ("se", "sweden", "швец", "stockholm")},
    {"prefix": "+47", "code": "NO", "name": "Норвегия", "genitive": "Норвегии", "keywords": ("no", "norway", "норвег", "oslo")},
    {"prefix": "+45", "code": "DK", "name": "Дания", "genitive": "Дании", "keywords": ("dk", "denmark", "дани", "copenhagen")},
    {"prefix": "+358", "code": "FI", "name": "Финляндия", "genitive": "Финляндии", "keywords": ("fi", "finland", "финлянд", "helsinki")},
    {"prefix": "+351", "code": "PT", "name": "Португалия", "genitive": "Португалии", "keywords": ("pt", "portugal", "португал", "lisbon")},
    {"prefix": "+353", "code": "IE", "name": "Ирландия", "genitive": "Ирландии", "keywords": ("ie", "ireland", "ирланд", "dublin")},
    {"prefix": "+30", "code": "GR", "name": "Греция", "genitive": "Греции", "keywords": ("gr", "greece", "грец", "athens")},
    {"prefix": "+420", "code": "CZ", "name": "Чехия", "genitive": "Чехии", "keywords": ("cz", "czech", "чехи", "prague")},
    {"prefix": "+421", "code": "SK", "name": "Словакия", "genitive": "Словакии", "keywords": ("sk", "slovakia", "словак", "bratislava")},
    {"prefix": "+36", "code": "HU", "name": "Венгрия", "genitive": "Венгрии", "keywords": ("hu", "hungary", "венгр", "budapest")},
    {"prefix": "+40", "code": "RO", "name": "Румыния", "genitive": "Румынии", "keywords": ("ro", "romania", "румын", "bucharest")},
    {"prefix": "+359", "code": "BG", "name": "Болгария", "genitive": "Болгарии", "keywords": ("bg", "bulgaria", "болгар", "sofia")},
    {"prefix": "+381", "code": "RS", "name": "Сербия", "genitive": "Сербии", "keywords": ("rs", "serbia", "серби", "belgrade")},
    {"prefix": "+385", "code": "HR", "name": "Хорватия", "genitive": "Хорватии", "keywords": ("hr", "croatia", "хорват", "zagreb")},
    {"prefix": "+386", "code": "SI", "name": "Словения", "genitive": "Словении", "keywords": ("si", "slovenia", "словен", "ljubljana")},
    {"prefix": "+387", "code": "BA", "name": "Босния и Герцеговина", "genitive": "Боснии и Герцеговины", "keywords": ("ba", "bosnia", "босни", "sarajevo")},
    {"prefix": "+389", "code": "MK", "name": "Северная Македония", "genitive": "Северной Македонии", "keywords": ("mk", "macedonia", "македон", "skopje")},
    {"prefix": "+382", "code": "ME", "name": "Черногория", "genitive": "Черногории", "keywords": ("me", "montenegro", "черногор", "podgorica")},
    {"prefix": "+383", "code": "XK", "name": "Косово", "genitive": "Косово", "keywords": ("xk", "kosovo", "косово")},
    {"prefix": "+355", "code": "AL", "name": "Албания", "genitive": "Албании", "keywords": ("al", "albania", "албан", "tirana")},
    {"prefix": "+370", "code": "LT", "name": "Литва", "genitive": "Литвы", "keywords": ("lt", "lithuania", "литв", "vilnius")},
    {"prefix": "+371", "code": "LV", "name": "Латвия", "genitive": "Латвии", "keywords": ("lv", "latvia", "латв", "riga")},
    {"prefix": "+372", "code": "EE", "name": "Эстония", "genitive": "Эстонии", "keywords": ("ee", "estonia", "эстон", "tallinn")},
    {"prefix": "+352", "code": "LU", "name": "Люксембург", "genitive": "Люксембурга", "keywords": ("lu", "luxembourg", "люксембург")},
    {"prefix": "+354", "code": "IS", "name": "Исландия", "genitive": "Исландии", "keywords": ("is", "iceland", "исланд", "reykjavik")},
    {"prefix": "+356", "code": "MT", "name": "Мальта", "genitive": "Мальты", "keywords": ("mt", "malta", "мальт")},
    {"prefix": "+357", "code": "CY", "name": "Кипр", "genitive": "Кипра", "keywords": ("cy", "cyprus", "кипр", "nicosia")},
    {"prefix": "+350", "code": "GI", "name": "Гибралтар", "genitive": "Гибралтара", "keywords": ("gi", "gibraltar", "гибралтар")},
    {"prefix": "+376", "code": "AD", "name": "Андорра", "genitive": "Андорры", "keywords": ("ad", "andorra", "андорр")},
    {"prefix": "+377", "code": "MC", "name": "Монако", "genitive": "Монако", "keywords": ("mc", "monaco", "монако")},
    {"prefix": "+378", "code": "SM", "name": "Сан-Марино", "genitive": "Сан-Марино", "keywords": ("sm", "san marino", "сан-марино")},
    {"prefix": "+379", "code": "VA", "name": "Ватикан", "genitive": "Ватикана", "keywords": ("va", "vatican", "ватикан")},
    {"prefix": "+423", "code": "LI", "name": "Лихтенштейн", "genitive": "Лихтенштейна", "keywords": ("li", "liechtenstein", "лихтенштейн")},
    {"prefix": "+298", "code": "FO", "name": "Фарерские острова", "genitive": "Фарерских островов", "keywords": ("fo", "faroe", "фарер")},
    {"prefix": "+299", "code": "GL", "name": "Гренландия", "genitive": "Гренландии", "keywords": ("gl", "greenland", "гренланд")},
    # --- Ближний Восток и Азия ---
    {"prefix": "+90", "code": "TR", "name": "Турция", "genitive": "Турции", "keywords": ("tr", "turkey", "turkiye", "турц", "istanbul", "ankara")},
    {"prefix": "+971", "code": "AE", "name": "ОАЭ", "genitive": "ОАЭ", "keywords": ("ae", "uae", "emirates", "оаэ", "эмират", "dubai")},
    {"prefix": "+966", "code": "SA", "name": "Саудовская Аравия", "genitive": "Саудовской Аравии", "keywords": ("sa", "saudi", "сауд", "riyadh")},
    {"prefix": "+972", "code": "IL", "name": "Израиль", "genitive": "Израиля", "keywords": ("il", "israel", "израил", "telaviv")},
    {"prefix": "+974", "code": "QA", "name": "Катар", "genitive": "Катара", "keywords": ("qa", "qatar", "катар", "doha")},
    {"prefix": "+965", "code": "KW", "name": "Кувейт", "genitive": "Кувейта", "keywords": ("kw", "kuwait", "кувейт")},
    {"prefix": "+973", "code": "BH", "name": "Бахрейн", "genitive": "Бахрейна", "keywords": ("bh", "bahrain", "бахрейн")},
    {"prefix": "+968", "code": "OM", "name": "Оман", "genitive": "Омана", "keywords": ("om", "oman", "оман", "muscat")},
    {"prefix": "+962", "code": "JO", "name": "Иордания", "genitive": "Иордании", "keywords": ("jo", "jordan", "иордан", "amman")},
    {"prefix": "+961", "code": "LB", "name": "Ливан", "genitive": "Ливана", "keywords": ("lb", "lebanon", "ливан", "beirut")},
    {"prefix": "+964", "code": "IQ", "name": "Ирак", "genitive": "Ирака", "keywords": ("iq", "iraq", "ирак", "baghdad")},
    {"prefix": "+963", "code": "SY", "name": "Сирия", "genitive": "Сирии", "keywords": ("sy", "syria", "сири", "damascus")},
    {"prefix": "+967", "code": "YE", "name": "Йемен", "genitive": "Йемена", "keywords": ("ye", "yemen", "йемен")},
    {"prefix": "+970", "code": "PS", "name": "Палестина", "genitive": "Палестины", "keywords": ("ps", "palestine", "палестин")},
    {"prefix": "+98", "code": "IR", "name": "Иран", "genitive": "Ирана", "keywords": ("ir", "iran", "иран", "tehran")},
    {"prefix": "+93", "code": "AF", "name": "Афганистан", "genitive": "Афганистана", "keywords": ("af", "afghanistan", "афган", "kabul")},
    {"prefix": "+92", "code": "PK", "name": "Пакистан", "genitive": "Пакистана", "keywords": ("pk", "pakistan", "пакистан", "karachi")},
    {"prefix": "+91", "code": "IN", "name": "Индия", "genitive": "Индии", "keywords": ("in", "india", "инди", "mumbai", "delhi")},
    {"prefix": "+880", "code": "BD", "name": "Бангладеш", "genitive": "Бангладеш", "keywords": ("bd", "bangladesh", "бангладеш", "dhaka")},
    {"prefix": "+94", "code": "LK", "name": "Шри-Ланка", "genitive": "Шри-Ланки", "keywords": ("lk", "sri lanka", "шри-ланк", "colombo")},
    {"prefix": "+977", "code": "NP", "name": "Непал", "genitive": "Непала", "keywords": ("np", "nepal", "непал", "kathmandu")},
    {"prefix": "+975", "code": "BT", "name": "Бутан", "genitive": "Бутана", "keywords": ("bt", "bhutan", "бутан")},
    {"prefix": "+960", "code": "MV", "name": "Мальдивы", "genitive": "Мальдив", "keywords": ("mv", "maldives", "мальдив")},
    {"prefix": "+976", "code": "MN", "name": "Монголия", "genitive": "Монголии", "keywords": ("mn", "mongolia", "монгол")},
    {"prefix": "+86", "code": "CN", "name": "Китай", "genitive": "Китая", "keywords": ("cn", "china", "кита", "beijing", "shanghai")},
    {"prefix": "+852", "code": "HK", "name": "Гонконг", "genitive": "Гонконга", "keywords": ("hk", "hong kong", "hongkong", "гонконг")},
    {"prefix": "+853", "code": "MO", "name": "Макао", "genitive": "Макао", "keywords": ("mo", "macau", "macao", "макао")},
    {"prefix": "+886", "code": "TW", "name": "Тайвань", "genitive": "Тайваня", "keywords": ("tw", "taiwan", "тайван", "taipei")},
    {"prefix": "+81", "code": "JP", "name": "Япония", "genitive": "Японии", "keywords": ("jp", "japan", "япон", "tokyo", "osaka")},
    {"prefix": "+82", "code": "KR", "name": "Южная Корея", "genitive": "Южной Кореи", "keywords": ("kr", "korea", "коре", "seoul")},
    {"prefix": "+850", "code": "KP", "name": "КНДР", "genitive": "КНДР", "keywords": ("kp", "north korea", "кндр")},
    {"prefix": "+84", "code": "VN", "name": "Вьетнам", "genitive": "Вьетнама", "keywords": ("vn", "vietnam", "вьетнам", "hanoi", "saigon")},
    {"prefix": "+66", "code": "TH", "name": "Таиланд", "genitive": "Таиланда", "keywords": ("th", "thailand", "таиланд", "тайланд", "bangkok")},
    {"prefix": "+65", "code": "SG", "name": "Сингапур", "genitive": "Сингапура", "keywords": ("sg", "singapore", "сингапур")},
    {"prefix": "+60", "code": "MY", "name": "Малайзия", "genitive": "Малайзии", "keywords": ("my", "malaysia", "малайз", "kuala lumpur")},
    {"prefix": "+62", "code": "ID", "name": "Индонезия", "genitive": "Индонезии", "keywords": ("id", "indonesia", "индонез", "jakarta")},
    {"prefix": "+63", "code": "PH", "name": "Филиппины", "genitive": "Филиппин", "keywords": ("ph", "philippines", "филиппин", "manila")},
    {"prefix": "+95", "code": "MM", "name": "Мьянма", "genitive": "Мьянмы", "keywords": ("mm", "myanmar", "burma", "мьянм")},
    {"prefix": "+855", "code": "KH", "name": "Камбоджа", "genitive": "Камбоджи", "keywords": ("kh", "cambodia", "камбодж")},
    {"prefix": "+856", "code": "LA", "name": "Лаос", "genitive": "Лаоса", "keywords": ("la", "laos", "лаос")},
    {"prefix": "+673", "code": "BN", "name": "Бруней", "genitive": "Брунея", "keywords": ("bn", "brunei", "бруней")},
    {"prefix": "+670", "code": "TL", "name": "Восточный Тимор", "genitive": "Восточного Тимора", "keywords": ("tl", "timor", "тимор")},
    # --- Африка ---
    {"prefix": "+20", "code": "EG", "name": "Египет", "genitive": "Египта", "keywords": ("eg", "egypt", "егип", "cairo")},
    {"prefix": "+27", "code": "ZA", "name": "ЮАР", "genitive": "ЮАР", "keywords": ("za", "south africa", "юар", "johannesburg", "cape town")},
    {"prefix": "+212", "code": "MA", "name": "Марокко", "genitive": "Марокко", "keywords": ("ma", "morocco", "марокко", "casablanca")},
    {"prefix": "+213", "code": "DZ", "name": "Алжир", "genitive": "Алжира", "keywords": ("dz", "algeria", "алжир")},
    {"prefix": "+216", "code": "TN", "name": "Тунис", "genitive": "Туниса", "keywords": ("tn", "tunisia", "тунис")},
    {"prefix": "+218", "code": "LY", "name": "Ливия", "genitive": "Ливии", "keywords": ("ly", "libya", "ливи")},
    {"prefix": "+211", "code": "SS", "name": "Южный Судан", "genitive": "Южного Судана", "keywords": ("ss", "south sudan")},
    {"prefix": "+220", "code": "GM", "name": "Гамбия", "genitive": "Гамбии", "keywords": ("gm", "gambia", "гамби")},
    {"prefix": "+221", "code": "SN", "name": "Сенегал", "genitive": "Сенегала", "keywords": ("sn", "senegal", "сенегал", "dakar")},
    {"prefix": "+222", "code": "MR", "name": "Мавритания", "genitive": "Мавритании", "keywords": ("mr", "mauritania", "мавритан")},
    {"prefix": "+223", "code": "ML", "name": "Мали", "genitive": "Мали", "keywords": ("ml", "mali", "мали")},
    {"prefix": "+224", "code": "GN", "name": "Гвинея", "genitive": "Гвинеи", "keywords": ("gn", "guinea", "гвине")},
    {"prefix": "+225", "code": "CI", "name": "Кот-д’Ивуар", "genitive": "Кот-д’Ивуара", "keywords": ("ci", "ivory", "cote d'ivoire", "ивуар")},
    {"prefix": "+226", "code": "BF", "name": "Буркина-Фасо", "genitive": "Буркина-Фасо", "keywords": ("bf", "burkina")},
    {"prefix": "+227", "code": "NE", "name": "Нигер", "genitive": "Нигера", "keywords": ("ne", "niger", "нигер")},
    {"prefix": "+228", "code": "TG", "name": "Того", "genitive": "Того", "keywords": ("tg", "togo", "того")},
    {"prefix": "+229", "code": "BJ", "name": "Бенин", "genitive": "Бенина", "keywords": ("bj", "benin", "бенин")},
    {"prefix": "+230", "code": "MU", "name": "Маврикий", "genitive": "Маврикия", "keywords": ("mu", "mauritius", "маврик")},
    {"prefix": "+231", "code": "LR", "name": "Либерия", "genitive": "Либерии", "keywords": ("lr", "liberia", "либер")},
    {"prefix": "+232", "code": "SL", "name": "Сьерра-Леоне", "genitive": "Сьерра-Леоне", "keywords": ("sl", "sierra leone", "сьерра")},
    {"prefix": "+233", "code": "GH", "name": "Гана", "genitive": "Ганы", "keywords": ("gh", "ghana", "гана", "accra")},
    {"prefix": "+234", "code": "NG", "name": "Нигерия", "genitive": "Нигерии", "keywords": ("ng", "nigeria", "нигер", "lagos")},
    {"prefix": "+235", "code": "TD", "name": "Чад", "genitive": "Чада", "keywords": ("td", "chad", "чад")},
    {"prefix": "+236", "code": "CF", "name": "ЦАР", "genitive": "ЦАР", "keywords": ("cf", "central african")},
    {"prefix": "+237", "code": "CM", "name": "Камерун", "genitive": "Камеруна", "keywords": ("cm", "cameroon", "камерун")},
    {"prefix": "+238", "code": "CV", "name": "Кабо-Верде", "genitive": "Кабо-Верде", "keywords": ("cv", "cape verde")},
    {"prefix": "+239", "code": "ST", "name": "Сан-Томе и Принсипи", "genitive": "Сан-Томе и Принсипи", "keywords": ("st", "sao tome")},
    {"prefix": "+240", "code": "GQ", "name": "Экваториальная Гвинея", "genitive": "Экваториальной Гвинеи", "keywords": ("gq", "equatorial guinea")},
    {"prefix": "+241", "code": "GA", "name": "Габон", "genitive": "Габона", "keywords": ("ga", "gabon", "габон")},
    {"prefix": "+242", "code": "CG", "name": "Республика Конго", "genitive": "Республики Конго", "keywords": ("cg", "congo", "конго")},
    {"prefix": "+243", "code": "CD", "name": "ДР Конго", "genitive": "ДР Конго", "keywords": ("cd", "dr congo", "конго")},
    {"prefix": "+244", "code": "AO", "name": "Ангола", "genitive": "Анголы", "keywords": ("ao", "angola", "ангол")},
    {"prefix": "+245", "code": "GW", "name": "Гвинея-Бисау", "genitive": "Гвинеи-Бисау", "keywords": ("gw", "bissau")},
    {"prefix": "+248", "code": "SC", "name": "Сейшелы", "genitive": "Сейшел", "keywords": ("sc", "seychelles", "сейшел")},
    {"prefix": "+249", "code": "SD", "name": "Судан", "genitive": "Судана", "keywords": ("sd", "sudan", "судан")},
    {"prefix": "+250", "code": "RW", "name": "Руанда", "genitive": "Руанды", "keywords": ("rw", "rwanda", "руанд")},
    {"prefix": "+251", "code": "ET", "name": "Эфиопия", "genitive": "Эфиопии", "keywords": ("et", "ethiopia", "эфиоп")},
    {"prefix": "+252", "code": "SO", "name": "Сомали", "genitive": "Сомали", "keywords": ("so", "somalia", "сомал")},
    {"prefix": "+253", "code": "DJ", "name": "Джибути", "genitive": "Джибути", "keywords": ("dj", "djibouti", "джибути")},
    {"prefix": "+254", "code": "KE", "name": "Кения", "genitive": "Кении", "keywords": ("ke", "kenya", "кени", "nairobi")},
    {"prefix": "+255", "code": "TZ", "name": "Танзания", "genitive": "Танзании", "keywords": ("tz", "tanzania", "танзан")},
    {"prefix": "+256", "code": "UG", "name": "Уганда", "genitive": "Уганды", "keywords": ("ug", "uganda", "уганд")},
    {"prefix": "+257", "code": "BI", "name": "Бурунди", "genitive": "Бурунди", "keywords": ("bi", "burundi", "бурунд")},
    {"prefix": "+258", "code": "MZ", "name": "Мозамбик", "genitive": "Мозамбика", "keywords": ("mz", "mozambique", "мозамбик")},
    {"prefix": "+260", "code": "ZM", "name": "Замбия", "genitive": "Замбии", "keywords": ("zm", "zambia", "замби")},
    {"prefix": "+261", "code": "MG", "name": "Мадагаскар", "genitive": "Мадагаскара", "keywords": ("mg", "madagascar", "мадагаскар")},
    {"prefix": "+262", "code": "RE", "name": "Реюньон / Майотта", "genitive": "Реюньона", "keywords": ("re", "reunion", "mayotte")},
    {"prefix": "+263", "code": "ZW", "name": "Зимбабве", "genitive": "Зимбабве", "keywords": ("zw", "zimbabwe", "зимбабве")},
    {"prefix": "+264", "code": "NA", "name": "Намибия", "genitive": "Намибии", "keywords": ("na", "namibia", "намиб")},
    {"prefix": "+265", "code": "MW", "name": "Малави", "genitive": "Малави", "keywords": ("mw", "malawi", "малави")},
    {"prefix": "+266", "code": "LS", "name": "Лесото", "genitive": "Лесото", "keywords": ("ls", "lesotho", "лесото")},
    {"prefix": "+267", "code": "BW", "name": "Ботсвана", "genitive": "Ботсваны", "keywords": ("bw", "botswana", "ботсван")},
    {"prefix": "+268", "code": "SZ", "name": "Эсватини", "genitive": "Эсватини", "keywords": ("sz", "eswatini", "swaziland")},
    {"prefix": "+269", "code": "KM", "name": "Коморы", "genitive": "Комор", "keywords": ("km", "comoros", "комор")},
    {"prefix": "+290", "code": "SH", "name": "Остров Святой Елены", "genitive": "Острова Святой Елены", "keywords": ("sh", "helena")},
    {"prefix": "+291", "code": "ER", "name": "Эритрея", "genitive": "Эритреи", "keywords": ("er", "eritrea", "эритре")},
    {"prefix": "+297", "code": "AW", "name": "Аруба", "genitive": "Арубы", "keywords": ("aw", "aruba", "аруб")},
    # --- Северная, Центральная и Южная Америка + Карибы ---
    {"prefix": "+1242", "code": "BS", "name": "Багамы", "genitive": "Багамских островов", "keywords": ("bs", "bahamas", "багам")},
    {"prefix": "+1246", "code": "BB", "name": "Барбадос", "genitive": "Барбадоса", "keywords": ("bb", "barbados", "барбадос")},
    {"prefix": "+1264", "code": "AI", "name": "Ангилья", "genitive": "Ангильи", "keywords": ("ai", "anguilla")},
    {"prefix": "+1268", "code": "AG", "name": "Антигуа и Барбуда", "genitive": "Антигуа и Барбуды", "keywords": ("ag", "antigua")},
    {"prefix": "+1284", "code": "VG", "name": "Британские Виргинские о-ва", "genitive": "Британских Виргинских о-вов", "keywords": ("vg", "bvi")},
    {"prefix": "+1340", "code": "VI", "name": "Американские Виргинские о-ва", "genitive": "Виргинских островов", "keywords": ("vi", "usvi")},
    {"prefix": "+1345", "code": "KY", "name": "Каймановы острова", "genitive": "Каймановых островов", "keywords": ("ky", "cayman", "кайман")},
    {"prefix": "+1441", "code": "BM", "name": "Бермуды", "genitive": "Бермуд", "keywords": ("bm", "bermuda", "бермуд")},
    {"prefix": "+1473", "code": "GD", "name": "Гренада", "genitive": "Гренады", "keywords": ("gd", "grenada", "гренад")},
    {"prefix": "+1649", "code": "TC", "name": "Тёркс и Кайкос", "genitive": "Тёркс и Кайкос", "keywords": ("tc", "turks")},
    {"prefix": "+1658", "code": "JM", "name": "Ямайка", "genitive": "Ямайки", "keywords": ("jm", "jamaica", "ямайк")},
    {"prefix": "+1876", "code": "JM", "name": "Ямайка", "genitive": "Ямайки", "keywords": ("jm", "jamaica", "ямайк")},
    {"prefix": "+1664", "code": "MS", "name": "Монтсеррат", "genitive": "Монтсеррата", "keywords": ("ms", "montserrat")},
    {"prefix": "+1670", "code": "MP", "name": "Северные Марианские о-ва", "genitive": "Марианских островов", "keywords": ("mp", "mariana")},
    {"prefix": "+1671", "code": "GU", "name": "Гуам", "genitive": "Гуама", "keywords": ("gu", "guam", "гуам")},
    {"prefix": "+1684", "code": "AS", "name": "Американское Самоа", "genitive": "Американского Самоа", "keywords": ("as", "samoa")},
    {"prefix": "+1721", "code": "SX", "name": "Синт-Мартен", "genitive": "Синт-Мартена", "keywords": ("sx", "maarten")},
    {"prefix": "+1758", "code": "LC", "name": "Сент-Люсия", "genitive": "Сент-Люсии", "keywords": ("lc", "lucia")},
    {"prefix": "+1767", "code": "DM", "name": "Доминика", "genitive": "Доминики", "keywords": ("dm", "dominica")},
    {"prefix": "+1784", "code": "VC", "name": "Сент-Винсент и Гренадины", "genitive": "Сент-Винсента", "keywords": ("vc", "vincent")},
    {"prefix": "+1787", "code": "PR", "name": "Пуэрто-Рико", "genitive": "Пуэрто-Рико", "keywords": ("pr", "puerto rico", "пуэрто")},
    {"prefix": "+1939", "code": "PR", "name": "Пуэрто-Рико", "genitive": "Пуэрто-Рико", "keywords": ("pr", "puerto rico", "пуэрто")},
    {"prefix": "+1809", "code": "DO", "name": "Доминикана", "genitive": "Доминиканы", "keywords": ("do", "dominican", "доминикан")},
    {"prefix": "+1829", "code": "DO", "name": "Доминикана", "genitive": "Доминиканы", "keywords": ("do", "dominican", "доминикан")},
    {"prefix": "+1849", "code": "DO", "name": "Доминикана", "genitive": "Доминиканы", "keywords": ("do", "dominican", "доминикан")},
    {"prefix": "+1868", "code": "TT", "name": "Тринидад и Тобаго", "genitive": "Тринидада и Тобаго", "keywords": ("tt", "trinidad")},
    {"prefix": "+1869", "code": "KN", "name": "Сент-Китс и Невис", "genitive": "Сент-Китса и Невиса", "keywords": ("kn", "kitts")},
    *[
        {"prefix": f"+1{ac}", "code": "CA", "name": "Канада", "genitive": "Канады", "keywords": ("ca", "canada", "канад", "toronto", "montreal", "vancouver")}
        for ac in CANADA_NANP_AREA_CODES
    ],
    {"prefix": "+1", "code": "US", "name": "США", "genitive": "США", "keywords": ("us", "usa", "united states", "сша", "америк", "new york", "miami", "los angeles")},
    {"prefix": "+52", "code": "MX", "name": "Мексика", "genitive": "Мексики", "keywords": ("mx", "mexico", "мексик", "mexico city")},
    {"prefix": "+53", "code": "CU", "name": "Куба", "genitive": "Кубы", "keywords": ("cu", "cuba", "куба", "кубы", "havana")},
    {"prefix": "+54", "code": "AR", "name": "Аргентина", "genitive": "Аргентины", "keywords": ("ar", "argentina", "аргентин", "buenos aires")},
    {"prefix": "+55", "code": "BR", "name": "Бразилия", "genitive": "Бразилии", "keywords": ("br", "brazil", "brasil", "бразил", "sao paulo")},
    {"prefix": "+56", "code": "CL", "name": "Чили", "genitive": "Чили", "keywords": ("cl", "chile", "чили", "santiago")},
    {"prefix": "+57", "code": "CO", "name": "Колумбия", "genitive": "Колумбии", "keywords": ("co", "colombia", "колумб", "bogota")},
    {"prefix": "+58", "code": "VE", "name": "Венесуэла", "genitive": "Венесуэлы", "keywords": ("ve", "venezuela", "венесуэл", "caracas")},
    {"prefix": "+51", "code": "PE", "name": "Перу", "genitive": "Перу", "keywords": ("pe", "peru", "перу", "lima")},
    {"prefix": "+591", "code": "BO", "name": "Боливия", "genitive": "Боливии", "keywords": ("bo", "bolivia", "болив")},
    {"prefix": "+592", "code": "GY", "name": "Гайана", "genitive": "Гайаны", "keywords": ("gy", "guyana", "гайан")},
    {"prefix": "+593", "code": "EC", "name": "Эквадор", "genitive": "Эквадора", "keywords": ("ec", "ecuador", "эквадор", "quito")},
    {"prefix": "+594", "code": "GF", "name": "Французская Гвиана", "genitive": "Французской Гвианы", "keywords": ("gf", "guiana")},
    {"prefix": "+595", "code": "PY", "name": "Парагвай", "genitive": "Парагвая", "keywords": ("py", "paraguay", "парагв")},
    {"prefix": "+596", "code": "MQ", "name": "Мартиника", "genitive": "Мартиники", "keywords": ("mq", "martinique")},
    {"prefix": "+597", "code": "SR", "name": "Суринам", "genitive": "Суринама", "keywords": ("sr", "suriname", "суринам")},
    {"prefix": "+598", "code": "UY", "name": "Уругвай", "genitive": "Уругвая", "keywords": ("uy", "uruguay", "уругв")},
    {"prefix": "+599", "code": "CW", "name": "Кюрасао", "genitive": "Кюрасао", "keywords": ("cw", "curacao", "кюрасао")},
    {"prefix": "+590", "code": "GP", "name": "Гваделупа", "genitive": "Гваделупы", "keywords": ("gp", "guadeloupe")},
    {"prefix": "+500", "code": "FK", "name": "Фолклендские острова", "genitive": "Фолклендских островов", "keywords": ("fk", "falkland")},
    {"prefix": "+501", "code": "BZ", "name": "Белиз", "genitive": "Белиза", "keywords": ("bz", "belize", "белиз")},
    {"prefix": "+502", "code": "GT", "name": "Гватемала", "genitive": "Гватемалы", "keywords": ("gt", "guatemala", "гватемал")},
    {"prefix": "+503", "code": "SV", "name": "Сальвадор", "genitive": "Сальвадора", "keywords": ("sv", "el salvador", "сальвадор")},
    {"prefix": "+504", "code": "HN", "name": "Гондурас", "genitive": "Гондураса", "keywords": ("hn", "honduras", "гондурас")},
    {"prefix": "+505", "code": "NI", "name": "Никарагуа", "genitive": "Никарагуа", "keywords": ("ni", "nicaragua", "никарагуа")},
    {"prefix": "+506", "code": "CR", "name": "Коста-Рика", "genitive": "Коста-Рики", "keywords": ("cr", "costa rica", "коста-рик")},
    {"prefix": "+507", "code": "PA", "name": "Панама", "genitive": "Панамы", "keywords": ("pa", "panama", "панам")},
    {"prefix": "+508", "code": "PM", "name": "Сен-Пьер и Микелон", "genitive": "Сен-Пьера и Микелона", "keywords": ("pm", "pierre")},
    {"prefix": "+509", "code": "HT", "name": "Гаити", "genitive": "Гаити", "keywords": ("ht", "haiti", "гаити")},
    # --- Австралия и Океания ---
    {"prefix": "+61", "code": "AU", "name": "Австралия", "genitive": "Австралии", "keywords": ("au", "australia", "австрал", "sydney", "melbourne")},
    {"prefix": "+64", "code": "NZ", "name": "Новая Зеландия", "genitive": "Новой Зеландии", "keywords": ("nz", "new zealand", "зеланд", "auckland")},
    {"prefix": "+672", "code": "NF", "name": "Остров Норфолк", "genitive": "Острова Норфолк", "keywords": ("nf", "norfolk")},
    {"prefix": "+674", "code": "NR", "name": "Науру", "genitive": "Науру", "keywords": ("nr", "nauru")},
    {"prefix": "+675", "code": "PG", "name": "Папуа — Новая Гвинея", "genitive": "Папуа — Новой Гвинеи", "keywords": ("pg", "papua", "папуа")},
    {"prefix": "+676", "code": "TO", "name": "Тонга", "genitive": "Тонга", "keywords": ("to", "tonga", "тонга")},
    {"prefix": "+677", "code": "SB", "name": "Соломоновы острова", "genitive": "Соломоновых островов", "keywords": ("sb", "solomon")},
    {"prefix": "+678", "code": "VU", "name": "Вануату", "genitive": "Вануату", "keywords": ("vu", "vanuatu", "вануату")},
    {"prefix": "+679", "code": "FJ", "name": "Фиджи", "genitive": "Фиджи", "keywords": ("fj", "fiji", "фиджи")},
    {"prefix": "+680", "code": "PW", "name": "Палау", "genitive": "Палау", "keywords": ("pw", "palau", "палау")},
    {"prefix": "+681", "code": "WF", "name": "Уоллис и Футуна", "genitive": "Уоллис и Футуны", "keywords": ("wf", "wallis")},
    {"prefix": "+682", "code": "CK", "name": "Острова Кука", "genitive": "Островов Кука", "keywords": ("ck", "cook")},
    {"prefix": "+683", "code": "NU", "name": "Ниуэ", "genitive": "Ниуэ", "keywords": ("nu", "niue")},
    {"prefix": "+685", "code": "WS", "name": "Самоа", "genitive": "Самоа", "keywords": ("ws", "samoa", "самоа")},
    {"prefix": "+686", "code": "KI", "name": "Кирибати", "genitive": "Кирибати", "keywords": ("ki", "kiribati")},
    {"prefix": "+687", "code": "NC", "name": "Новая Каледония", "genitive": "Новой Каледонии", "keywords": ("nc", "caledonia")},
    {"prefix": "+688", "code": "TV", "name": "Тувалу", "genitive": "Тувалу", "keywords": ("tv", "tuvalu")},
    {"prefix": "+689", "code": "PF", "name": "Французская Полинезия", "genitive": "Французской Полинезии", "keywords": ("pf", "polynesia", "tahiti")},
    {"prefix": "+690", "code": "TK", "name": "Токелау", "genitive": "Токелау", "keywords": ("tk", "tokelau")},
    {"prefix": "+691", "code": "FM", "name": "Микронезия", "genitive": "Микронезии", "keywords": ("fm", "micronesia")},
    {"prefix": "+692", "code": "MH", "name": "Маршалловы острова", "genitive": "Маршалловых островов", "keywords": ("mh", "marshall")},
]
COUNTRY_RULES_SORTED: List[Dict[str, Any]] = sorted(
    COUNTRY_RULES, key=lambda r: len(r["prefix"]), reverse=True
)
COUNTRY_DISPLAY_OVERRIDES: Dict[str, Tuple[str, str]] = {
    "US": ("USA", "+1"),
    "CA": ("Канада", "+1"),
    "KZ": ("Казахстан", "+7"),
    "RU": ("Россия", "+7"),
    "PR": ("Пуэрто-Рико", "+1"),
    "DO": ("Доминикана", "+1"),
    "JM": ("Ямайка", "+1"),
    "BS": ("Багамы", "+1"),
    "BB": ("Барбадос", "+1"),
    "TT": ("Тринидад и Тобаго", "+1"),
    "KY": ("Каймановы о-ва", "+1"),
    "BM": ("Бермуды", "+1"),
    "AG": ("Антигуа и Барбуда", "+1"),
    "GD": ("Гренада", "+1"),
    "LC": ("Сент-Люсия", "+1"),
    "VC": ("Сент-Винсент", "+1"),
    "DM": ("Доминика", "+1"),
    "KN": ("Сент-Китс и Невис", "+1"),
    "TC": ("Тёркс и Кайкос", "+1"),
    "AI": ("Ангилья", "+1"),
    "VG": ("Британские Виргинские о-ва", "+1"),
    "VI": ("Американские Виргинские о-ва", "+1"),
    "MS": ("Монтсеррат", "+1"),
    "MP": ("Северные Марианские о-ва", "+1"),
    "GU": ("Гуам", "+1"),
    "AS": ("Американское Самоа", "+1"),
    "SX": ("Синт-Мартен", "+1"),
}
COUNTRY_META_BY_CODE: Dict[str, Dict[str, str]] = {}
for _cr in COUNTRY_RULES:
    _cc = str(_cr["code"]).upper()
    if _cc in COUNTRY_DISPLAY_OVERRIDES:
        _nm, _pf = COUNTRY_DISPLAY_OVERRIDES[_cc]
        COUNTRY_META_BY_CODE[_cc] = {"name": _nm, "dial_code": _pf}
    elif _cc not in COUNTRY_META_BY_CODE:
        COUNTRY_META_BY_CODE[_cc] = {"name": str(_cr["name"]), "dial_code": str(_cr["prefix"])}

ip_country_cache: Dict[str, str] = {}
_host_ipv4_cache: Dict[str, Tuple[Optional[str], float]] = {}
_ip_geo_fail_cache: Dict[str, float] = {}
_PROXY_GEO_FAIL_TTL_SEC = 300.0
_proxy_geo_bg_task: Optional[asyncio.Task] = None
ip_country_name_cache: Dict[str, str] = {}
country_name_fallback_cache: Dict[str, str] = {}


def country_code_to_flag(code: Optional[str]) -> str:
    cc = (code or "").strip().upper()
    if len(cc) != 2 or not cc.isascii() or not cc.isalpha():
        return ""
    return chr(0x1F1E6 + ord(cc[0]) - ord("A")) + chr(0x1F1E6 + ord(cc[1]) - ord("A"))


def detect_phone_country(phone: str) -> Optional[Dict[str, Any]]:
    norm = (phone or "").strip()
    if not norm.startswith("+") or norm.startswith("+888"):
        return None
    for rule in COUNTRY_RULES_SORTED:
        if norm.startswith(rule["prefix"]):
            return rule
    return None


def proxy_label_matches_country(label: str, country: Dict[str, Any]) -> bool:
    low = (label or "").lower()
    if not low:
        return False
    for kw in country.get("keywords", ()):
        if len(kw) <= 3:
            if re.search(rf"(?<![a-zа-яё0-9]){re.escape(kw)}(?![a-zа-яё0-9])", low):
                return True
        elif kw in low:
            return True
    return False


def infer_country_code_from_label(label: Optional[str]) -> Optional[str]:
    if not label:
        return None
    cleaned = re.sub(
        r"\b(?:socks[45]|http|https)\b|\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b",
        " ",
        str(label),
        flags=re.IGNORECASE,
    ).strip()
    if not cleaned:
        return None
    for rule in COUNTRY_RULES:
        if proxy_label_matches_country(cleaned, rule):
            return str(rule["code"]).upper()
    return None


def _is_ipv4_literal(val: Optional[str]) -> bool:
    s = (val or "").strip()
    if not re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", s):
        return False
    return all(0 <= int(part) <= 255 for part in s.split("."))


async def lookup_ip_country_code(ip_addr: str) -> Optional[str]:
    ip_clean = (ip_addr or "").strip()
    if not _is_ipv4_literal(ip_clean):
        return None
    cached = ip_country_cache.get(ip_clean)
    if cached:
        return cached
    try:
        timeout = aiohttp.ClientTimeout(total=2.5)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(f"http://ip-api.com/json/{ip_clean}?fields=status,countryCode,country") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data.get("status") == "success" and data.get("countryCode"):
                        cc = str(data["countryCode"]).upper()
                        ip_country_cache[ip_clean] = cc
                        if data.get("country"):
                            cname = str(data["country"]).strip()
                            ip_country_name_cache[ip_clean] = cname
                            country_name_fallback_cache.setdefault(cc, cname)
                        return cc
    except Exception:
        pass
    return None


async def batch_lookup_ips_geo(ips: List[str], timeout_sec: float = 2.5) -> Dict[str, str]:
    pending: List[str] = []
    seen = set()
    now_ts = time.time()
    for raw_ip in ips:
        ip_clean = (raw_ip or "").strip()
        if (
            _is_ipv4_literal(ip_clean)
            and ip_clean not in ip_country_cache
            and ip_clean not in seen
            and (now_ts - _ip_geo_fail_cache.get(ip_clean, 0.0)) >= _PROXY_GEO_FAIL_TTL_SEC
        ):
            seen.add(ip_clean)
            pending.append(ip_clean)
    if not pending:
        return {}

    resolved: Dict[str, str] = {}
    try:
        timeout = aiohttp.ClientTimeout(total=timeout_sec)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for idx in range(0, len(pending), 100):
                chunk = pending[idx : idx + 100]
                payload = [{"query": ip} for ip in chunk]
                async with session.post(
                    "http://ip-api.com/batch?fields=status,query,countryCode,country",
                    json=payload,
                ) as resp:
                    if resp.status == 200:
                        rows = await resp.json()
                        if isinstance(rows, list):
                            for row in rows:
                                if not isinstance(row, dict):
                                    continue
                                if row.get("status") == "success" and row.get("query") and row.get("countryCode"):
                                    ip_q = str(row["query"]).strip()
                                    cc = str(row["countryCode"]).upper()
                                    ip_country_cache[ip_q] = cc
                                    resolved[ip_q] = cc
                                    if row.get("country"):
                                        cname = str(row["country"]).strip()
                                        ip_country_name_cache[ip_q] = cname
                                        country_name_fallback_cache.setdefault(cc, cname)
    except Exception:
        pass
    fail_ts = time.time()
    for ip_q in pending:
        if ip_q not in ip_country_cache:
            _ip_geo_fail_cache[ip_q] = fail_ts
    return resolved


async def _resolve_host_ipv4(host: str) -> Optional[str]:
    clean = (host or "").strip()
    if not clean:
        return None
    if _is_ipv4_literal(clean):
        return clean
    try:
        loop = asyncio.get_running_loop()
        infos = await asyncio.wait_for(
            loop.getaddrinfo(clean, None, family=socket.AF_INET),
            timeout=1.5,
        )
        if infos:
            ip_val = str(infos[0][4][0]).strip()
            if _is_ipv4_literal(ip_val):
                return ip_val
    except Exception:
        pass
    return None


async def enrich_proxies_country_metadata(
    user_id: Optional[int] = None,
    timeout_sec: float = 2.5,
) -> None:
    """Массово определяет страну прокси по IP/GeoIP и сохраняет country_code для быстрого отображения."""
    targets: List[Tuple[Dict[str, Any], str, bool]] = []
    for pub in public_proxies_db:
        if not pub.get("url") or pub.get("country_code"):
            continue
        targets.append((pub, str(pub["url"]), True))

    if user_id is not None:
        rec = get_user_proxy_record(user_id)
        if rec and rec.get("url") and not rec.get("country_code"):
            targets.append((rec, str(rec["url"]), False))

    if not targets:
        return

    entry_ips: List[Tuple[Dict[str, Any], Optional[str], bool]] = []
    ips_to_lookup: List[str] = []
    dns_candidates: List[Tuple[int, str]] = []

    for idx, (entry, url, is_pub) in enumerate(targets):
        ext_ip = str(entry.get("external_ip") or "").strip()
        _, pdict = parse_proxy_string(url)
        host = str(pdict.get("addr") or "").strip() if pdict else ""
        candidate_ip = ext_ip if _is_ipv4_literal(ext_ip) else (host if _is_ipv4_literal(host) else None)
        entry_ips.append((entry, candidate_ip, is_pub))
        if candidate_ip:
            if candidate_ip not in ip_country_cache:
                ips_to_lookup.append(candidate_ip)
        elif host:
            dns_candidates.append((idx, host))

    if dns_candidates:
        now_dns = time.time()
        unique_hosts: List[str] = []
        seen_hosts = set()
        for _, h in dns_candidates:
            hl = h.lower()
            if hl in seen_hosts:
                continue
            seen_hosts.add(hl)
            cached_dns = _host_ipv4_cache.get(hl)
            if cached_dns and (now_dns - cached_dns[1]) < _PROXY_GEO_FAIL_TTL_SEC:
                continue
            unique_hosts.append(h)

        if unique_hosts:
            dns_sem = asyncio.Semaphore(25)

            async def _resolve_cached(hostname_val: str) -> None:
                async with dns_sem:
                    ip_out = await _resolve_host_ipv4(hostname_val)
                _host_ipv4_cache[hostname_val.lower()] = (ip_out, time.time())

            await asyncio.gather(*(_resolve_cached(h) for h in unique_hosts), return_exceptions=True)

        for target_idx, h in dns_candidates:
            cached_dns = _host_ipv4_cache.get(h.lower())
            res = cached_dns[0] if cached_dns else None
            if isinstance(res, str) and _is_ipv4_literal(res):
                entry, _old_ip, is_pub = entry_ips[target_idx]
                entry_ips[target_idx] = (entry, res, is_pub)
                if res not in ip_country_cache:
                    ips_to_lookup.append(res)

    if ips_to_lookup:
        await batch_lookup_ips_geo(ips_to_lookup, timeout_sec=timeout_sec)

    pub_changed = False
    user_changed = False
    for entry, ip_val, is_pub in entry_ips:
        cc: Optional[str] = None
        if ip_val and ip_val in ip_country_cache:
            cc = ip_country_cache[ip_val]
        elif is_pub:
            cc = infer_country_code_from_label(str(entry.get("label") or ""))
        if cc:
            entry["country_code"] = cc
            if is_pub:
                pub_changed = True
            else:
                user_changed = True

    if pub_changed:
        save_public_proxies_db()
    if user_changed:
        save_proxies_db()


def schedule_proxy_geo_enrichment(
    user_id: Optional[int] = None,
    timeout_sec: float = 3.0,
) -> None:
    """Запускает фоновое определение стран для всех публичных прокси без блокировки HTTP-ответа."""
    global _proxy_geo_bg_task
    if _proxy_geo_bg_task is not None and not _proxy_geo_bg_task.done():
        return
    try:
        _proxy_geo_bg_task = asyncio.create_task(
            enrich_proxies_country_metadata(user_id=user_id, timeout_sec=timeout_sec)
        )
    except RuntimeError:
        pass


def format_proxy_geo_display(
    url: Optional[str],
    entry: Optional[Dict[str, Any]] = None,
) -> Dict[str, Optional[str]]:
    """
    Формирует краткое представление прокси:
    '{Country} {Flag} {DialCode}  ▪  iP: {IP}' (пример: 'USA 🇺🇸 +1  ▪  iP: 208.70.8.182').
    """
    ext_ip = str(entry.get("external_ip") or "").strip() if isinstance(entry, dict) else ""
    host: Optional[str] = None
    if url:
        _, pdict = parse_proxy_string(url)
        if pdict and pdict.get("addr"):
            host = str(pdict["addr"]).strip()

    ip_disp = ext_ip or host or None
    cc: Optional[str] = None
    if isinstance(entry, dict) and entry.get("country_code"):
        raw_cc = str(entry["country_code"]).strip().upper()
        if len(raw_cc) == 2 and raw_cc.isascii() and raw_cc.isalpha():
            cc = raw_cc
    if not cc and ip_disp and ip_disp in ip_country_cache:
        cc = ip_country_cache[ip_disp]
    if not cc and host and host in ip_country_cache:
        cc = ip_country_cache[host]
    if not cc and isinstance(entry, dict) and entry.get("label"):
        cc = infer_country_code_from_label(str(entry.get("label") or ""))

    country_name: Optional[str] = None
    dial_code: Optional[str] = None
    flag = country_code_to_flag(cc) if cc else ""

    if cc:
        meta = COUNTRY_META_BY_CODE.get(cc)
        if meta:
            country_name = meta["name"]
            dial_code = meta["dial_code"]
        else:
            country_name = (
                (ip_country_name_cache.get(ip_disp) if ip_disp else None)
                or (ip_country_name_cache.get(host) if host else None)
                or country_name_fallback_cache.get(cc)
                or cc
            )

    parts = [p for p in (country_name, flag, dial_code) if p]
    if parts and ip_disp:
        display_label = f"{' '.join(parts)}  ▪  iP: {ip_disp}"
    elif parts:
        display_label = " ".join(parts)
    elif ip_disp:
        display_label = f"🌐 iP: {ip_disp}"
    else:
        display_label = "🌐 Прокси"

    return {
        "country_code": cc,
        "country_name": country_name,
        "dial_code": dial_code,
        "flag": flag or None,
        "ip": ip_disp,
        "display_label": display_label,
    }


async def resolve_proxy_country_code(proxy_url: str, cached_entry: Optional[Dict[str, Any]] = None) -> Optional[str]:
    if cached_entry and cached_entry.get("country_code"):
        return str(cached_entry["country_code"]).upper()
    _, pdict = parse_proxy_string(proxy_url)
    if not pdict:
        return None
    ok, detail = await test_proxy_connection(pdict, timeout=4.0)
    cc: Optional[str] = None
    if ok:
        ext_ip = extract_tested_ip_from_detail(detail)
        if ext_ip:
            if cached_entry is not None:
                cached_entry["external_ip"] = ext_ip
            cc = await lookup_ip_country_code(ext_ip)
    if cc is None and _is_ipv4_literal(str(pdict.get("addr") or "")):
        cc = await lookup_ip_country_code(str(pdict["addr"]))
    if cc and cached_entry is not None:
        cached_entry["country_code"] = cc
    return cc


async def current_proxy_matches_country(user_id: int, country: Dict[str, Any]) -> bool:
    url, pdict, mode, pub, enabled = resolve_user_proxy_config(user_id)
    if not enabled or not pdict or not url:
        return False
    target_cc = str(country["code"]).upper()
    if mode == "public" and pub:
        if pub.get("country_code"):
            return str(pub["country_code"]).upper() == target_cc
        if proxy_label_matches_country(str(pub.get("label") or ""), country):
            pub["country_code"] = target_cc
            save_public_proxies_db()
            return True
        cc = await resolve_proxy_country_code(url, pub)
        if cc:
            save_public_proxies_db()
            return cc == target_cc
        return False
    if mode == "personal":
        rec = get_user_proxy_record(user_id)
        if rec and rec.get("country_code"):
            return str(rec["country_code"]).upper() == target_cc
        cc = await resolve_proxy_country_code(url, rec)
        if cc and rec is not None:
            save_proxies_db()
            return cc == target_cc
        return False
    if mode == "global":
        cc = await resolve_proxy_country_code(url)
        return cc == target_cc
    return False


async def find_and_activate_country_vpn(
    user_id: int, country: Dict[str, Any]
) -> Tuple[bool, str]:
    """
    Ищет ВПН/прокси нужной страны среди сохранённого персонального и пула публичных прокси.
    При нахождении автоматически активирует его для user_id.
    """
    target_cc = str(country["code"]).upper()
    rec = get_user_proxy_record(user_id)

    # 1. Проверяем сохранённый личный прокси пользователя (даже если он был на паузе или перекрыт другим)
    if rec and rec.get("url"):
        personal_cc = rec.get("country_code")
        if not personal_cc:
            personal_cc = await resolve_proxy_country_code(str(rec["url"]), rec)
        if personal_cc and str(personal_cc).upper() == target_cc:
            rec["mode"] = "personal"
            rec["enabled"] = True
            rec["updated_at"] = time.time()
            rec.pop("public_id", None)
            save_proxies_db()
            return True, f"Персональный прокси ({mask_proxy_url(str(rec['url']))})"

    # 2. Ищем среди активных публичных прокси — сначала по метке/кэшу, потом по GeoIP
    active_pubs = get_active_public_proxies()
    matched_pub: Optional[Dict[str, Any]] = None
    for pub in active_pubs:
        if pub.get("country_code") and str(pub["country_code"]).upper() == target_cc:
            matched_pub = pub
            break
        if proxy_label_matches_country(str(pub.get("label") or ""), country):
            pub["country_code"] = target_cc
            save_public_proxies_db()
            matched_pub = pub
            break

    if matched_pub is None:
        uncached_pubs = [p for p in active_pubs if not p.get("country_code")]
        if uncached_pubs:
            await enrich_proxies_country_metadata(user_id=user_id, timeout_sec=3.0)
            for pub in active_pubs:
                if pub.get("country_code") and str(pub["country_code"]).upper() == target_cc:
                    matched_pub = pub
                    break

    if matched_pub is None:
        still_uncached = [p for p in active_pubs if not p.get("country_code")][:15]
        if still_uncached:
            probe_sem = asyncio.Semaphore(8)

            async def _probe_country(p_item: Dict[str, Any]) -> Tuple[Dict[str, Any], Optional[str]]:
                async with probe_sem:
                    cc_val = await resolve_proxy_country_code(str(p_item.get("url") or ""), p_item)
                return p_item, cc_val

            try:
                probe_results = await asyncio.wait_for(
                    asyncio.gather(*(_probe_country(p) for p in still_uncached), return_exceptions=True),
                    timeout=6.0,
                )
            except asyncio.TimeoutError:
                probe_results = []

            updated_any = False
            for res_item in probe_results:
                if isinstance(res_item, tuple):
                    p_item, cc_val = res_item
                    if cc_val:
                        updated_any = True
                        if matched_pub is None and cc_val == target_cc:
                            matched_pub = p_item
            if updated_any:
                save_public_proxies_db()

    if matched_pub is not None:
        entry: Dict[str, Any] = {
            "mode": "public",
            "public_id": str(matched_pub["id"]),
            "enabled": True,
            "updated_at": time.time(),
        }
        if rec and isinstance(rec.get("url"), str):
            entry["url"] = rec["url"]
        if rec and rec.get("country_code"):
            entry["country_code"] = rec["country_code"]
        user_proxies_db[str(user_id)] = entry
        save_proxies_db()
        return True, f"Публичный ВПН: {matched_pub['label']}"

    return False, ""


# --- ЭКСПОРТ STRINGSESSION (TELETHON / PYROGRAM) ---


def build_telethon_string_session(session: Any) -> Optional[str]:
    """Формирует Telethon StringSession из активной/загруженной сессии."""
    if session is None:
        return None
    auth_key = getattr(session, "auth_key", None)
    key_bytes = getattr(auth_key, "key", None) if auth_key is not None else None
    if not key_bytes:
        return None
    dc_id = getattr(session, "dc_id", None)
    server_address = getattr(session, "server_address", None)
    port = getattr(session, "port", None)
    if not dc_id or not server_address or not port:
        return None

    str_sess = StringSession()
    str_sess.set_dc(int(dc_id), str(server_address), int(port))
    str_sess.auth_key = auth_key
    result = str_sess.save()
    return result or None


def build_pyrogram_string_session(
    session: Any,
    api_id: int,
    user_id: Optional[int],
    is_bot: bool = False,
) -> Optional[str]:
    """Формирует Pyrogram v2 session_string (формат >BI?256sQ?) из ключа MTProto."""
    if session is None or not user_id or int(user_id) <= 0:
        return None
    auth_key = getattr(session, "auth_key", None)
    key_bytes = getattr(auth_key, "key", None) if auth_key is not None else None
    if not isinstance(key_bytes, (bytes, bytearray)) or len(key_bytes) != 256:
        return None
    dc_id = int(getattr(session, "dc_id", 0) or 0)
    if dc_id <= 0:
        return None

    packed = struct.pack(
        ">BI?256sQ?",
        dc_id,
        int(api_id),
        False,
        bytes(key_bytes),
        int(user_id),
        bool(is_bot),
    )
    return base64.urlsafe_b64encode(packed).decode("ascii").rstrip("=")


def format_strings_result_text(
    label: str,
    telethon_str: Optional[str],
    pyrogram_str: Optional[str],
    api_id: Optional[int] = None,
    user_id: Optional[int] = None,
    two_fa: Optional[str] = None,
) -> str:
    lines = [f"🔑 <b>StringSession для аккаунта {html.escape(label)}</b>"]
    meta_parts: List[str] = []
    if user_id:
        meta_parts.append(f"ID: <code>{user_id}</code>")
    if api_id:
        meta_parts.append(f"API ID: <code>{api_id}</code>")
    if two_fa:
        meta_parts.append(f"2FA: <code>{html.escape(two_fa)}</code>")
    if meta_parts:
        lines.append(" • ".join(meta_parts))

    lines.append("")
    if telethon_str:
        lines.append("<b>Telethon StringSession:</b>")
        lines.append(f"<code>{html.escape(telethon_str)}</code>")
    else:
        lines.append("<b>Telethon StringSession:</b> <i>не удалось сформировать</i>")

    lines.append("")
    if pyrogram_str:
        lines.append("<b>Pyrogram StringSession (v2):</b>")
        lines.append(f"<code>{html.escape(pyrogram_str)}</code>")
    else:
        lines.append(
            "<b>Pyrogram StringSession (v2):</b> <i>требуется user_id (недоступен в оффлайн-режиме)</i>"
        )

    return "\n".join(lines)


def build_strings_txt_content(
    label: str,
    telethon_str: Optional[str],
    pyrogram_str: Optional[str],
    api_id: Optional[int] = None,
    api_hash: Optional[str] = None,
    user_id: Optional[int] = None,
    two_fa: Optional[str] = None,
) -> str:
    lines = [
        f"Account: {label}",
        f"User ID: {user_id or '-'}",
        f"API ID: {api_id or '-'}",
        f"API Hash: {api_hash or '-'}",
        f"2FA: {two_fa or '-'}",
        "",
        "[Telethon StringSession]",
        telethon_str or "N/A",
        "",
        "[Pyrogram StringSession v2]",
        pyrogram_str or "N/A (user_id unavailable)",
        "",
    ]
    return "\n".join(lines)


OFFICIAL_DESKTOP_API_ID = 2040
OFFICIAL_DESKTOP_API_HASH = "b18441a1ff607e10a989891a5462e627"


CIS_PHONE_PREFIXES = (
    "+7",
    "+375",
    "+380",
    "+998",
    "+996",
    "+992",
    "+994",
    "+374",
    "+373",
    "+993",
)


COUNTRY_LOCALES: Dict[str, Tuple[str, str]] = {
    "AT": ("de", "de-AT"),
    "DE": ("de", "de-DE"),
    "CH": ("de", "de-CH"),
    "LI": ("de", "de-LI"),
    "FR": ("fr", "fr-FR"),
    "MC": ("fr", "fr-MC"),
    "LU": ("fr", "fr-LU"),
    "BE": ("nl", "nl-BE"),
    "NL": ("nl", "nl-NL"),
    "ES": ("es", "es-ES"),
    "MX": ("es", "es-MX"),
    "AR": ("es", "es-AR"),
    "CO": ("es", "es-CO"),
    "CL": ("es", "es-CL"),
    "PE": ("es", "es-PE"),
    "VE": ("es", "es-VE"),
    "EC": ("es", "es-EC"),
    "BO": ("es", "es-BO"),
    "PY": ("es", "es-PY"),
    "UY": ("es", "es-UY"),
    "CR": ("es", "es-CR"),
    "PA": ("es", "es-PA"),
    "GT": ("es", "es-GT"),
    "SV": ("es", "es-SV"),
    "HN": ("es", "es-HN"),
    "NI": ("es", "es-NI"),
    "DO": ("es", "es-DO"),
    "CU": ("es", "es-CU"),
    "PR": ("es", "es-PR"),
    "IT": ("it", "it-IT"),
    "SM": ("it", "it-IT"),
    "VA": ("it", "it-IT"),
    "PT": ("pt-br", "pt-PT"),
    "BR": ("pt-br", "pt-BR"),
    "PL": ("pl", "pl-PL"),
    "TR": ("tr", "tr-TR"),
    "ID": ("id", "id-ID"),
    "JP": ("ja", "ja-JP"),
    "KR": ("ko", "ko-KR"),
    "CN": ("zh-hans", "zh-CN"),
    "HK": ("zh-hant", "zh-HK"),
    "MO": ("zh-hant", "zh-MO"),
    "TW": ("zh-hant", "zh-TW"),
    "IR": ("fa", "fa-IR"),
    "IL": ("he", "he-IL"),
    "AE": ("ar", "ar-AE"),
    "SA": ("ar", "ar-SA"),
    "EG": ("ar", "ar-EG"),
    "QA": ("ar", "ar-QA"),
    "KW": ("ar", "ar-KW"),
    "BH": ("ar", "ar-BH"),
    "OM": ("ar", "ar-OM"),
    "JO": ("ar", "ar-JO"),
    "LB": ("ar", "ar-LB"),
    "IQ": ("ar", "ar-IQ"),
    "MA": ("ar", "ar-MA"),
    "DZ": ("ar", "ar-DZ"),
    "TN": ("ar", "ar-TN"),
    "GB": ("en", "en-GB"),
    "IE": ("en", "en-IE"),
    "AU": ("en", "en-AU"),
    "NZ": ("en", "en-NZ"),
    "CA": ("en", "en-CA"),
    "US": ("en", "en-US"),
    "SG": ("en", "en-SG"),
    "IN": ("en", "en-IN"),
    "PK": ("en", "en-PK"),
    "BD": ("en", "en-BD"),
    "PH": ("en", "en-PH"),
    "NG": ("en", "en-NG"),
    "ZA": ("en", "en-ZA"),
    "KE": ("en", "en-KE"),
    "VN": ("vi", "vi-VN"),
    "TH": ("th", "th-TH"),
    "MY": ("ms", "ms-MY"),
    "RO": ("ro", "ro-RO"),
    "CZ": ("cs", "cs-CZ"),
    "SK": ("sk", "sk-SK"),
    "HU": ("hu", "hu-HU"),
    "GR": ("el", "el-GR"),
    "SE": ("sv", "sv-SE"),
    "NO": ("nb", "nb-NO"),
    "FI": ("fi", "fi-FI"),
    "DK": ("da", "da-DK"),
    "RS": ("sr", "sr-RS"),
    "HR": ("hr", "hr-HR"),
    "BG": ("bg", "bg-BG"),
}

REALISTIC_DESKTOP_FINGERPRINTS: Tuple[Tuple[str, str, str], ...] = (
    ("Desktop", "Windows 11", "5.16.4 x64"),
    ("ASUS ROG Strix G16", "Windows 11", "5.16.4 x64"),
    ("Lenovo ThinkPad X1 Carbon", "Windows 11", "5.16.4 x64"),
    ("Dell XPS 15 9530", "Windows 11", "5.15.4 x64"),
    ("HP Pavilion 15", "Windows 11", "5.16.4 x64"),
    ("Acer Aspire 5", "Windows 10", "5.15.4 x64"),
    ("MSI Modern 14", "Windows 11", "5.16.4 x64"),
    ("MacBook Pro", "macOS 15.3", "5.16.4"),
    ("MacBook Air", "macOS 15.2", "5.16.4"),
)

COUNTRY_TZ_OFFSETS: Dict[str, int] = {
    "RU": 10800, "BY": 10800, "UA": 7200, "KZ": 18000, "UZ": 18000,
    "KG": 21600, "TJ": 18000, "TM": 18000, "AZ": 14400, "AM": 14400,
    "MD": 7200, "GE": 14400, "TR": 10800, "IN": 19800, "PK": 18000,
    "BD": 21600, "ID": 25200, "VN": 25200, "TH": 25200, "MY": 28800,
    "SG": 28800, "PH": 28800, "CN": 28800, "HK": 28800, "TW": 28800,
    "JP": 32400, "KR": 32400, "AE": 14400, "SA": 10800, "EG": 7200,
    "IL": 7200, "IR": 12600, "IQ": 10800, "GB": 0, "IE": 0, "PT": 0,
    "DE": 3600, "AT": 3600, "CH": 3600, "FR": 3600, "ES": 3600, "IT": 3600,
    "NL": 3600, "BE": 3600, "PL": 3600, "CZ": 3600, "SK": 3600, "HU": 3600,
    "SE": 3600, "NO": 3600, "DK": 3600, "RS": 3600, "HR": 3600, "RO": 7200,
    "BG": 7200, "GR": 7200, "FI": 7200, "US": -18000, "CA": -18000,
    "BR": -10800, "AR": -10800, "MX": -21600, "CO": -18000, "CL": -10800,
    "PE": -18000, "AU": 36000, "NZ": 46800, "ZA": 7200, "NG": 3600, "KE": 10800,
}

_DEFAULT_FP_MARKERS = ("pc 64bit", "linux", "unknown", "telethon", "python", "1.0")


def infer_tz_offset_for_phone(phone: Optional[str] = None) -> int:
    country = detect_phone_country(phone or "") if phone else None
    if country:
        code = str(country.get("code") or "").upper()
        if code in COUNTRY_TZ_OFFSETS:
            return COUNTRY_TZ_OFFSETS[code]
    return 10800


def select_realistic_desktop_fingerprint(seed_key: Optional[str] = None) -> Tuple[str, str, str]:
    """Подбирает согласованный реалистичный отпечаток реального устройства Desktop (модель, ОС, версия)."""
    if seed_key:
        digest = hashlib.sha256(seed_key.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % len(REALISTIC_DESKTOP_FINGERPRINTS)
        return REALISTIC_DESKTOP_FINGERPRINTS[idx]
    return secrets.choice(REALISTIC_DESKTOP_FINGERPRINTS)


def ensure_realistic_api_fingerprint(api_params: Any, phone: Optional[str] = None) -> Any:
    """Гарантирует отсутствие библиотечных заглушек (PC 64bit / Linux kernel) в параметрах устройства."""
    dev = str(getattr(api_params, "device_model", "") or "").strip()
    sys_ver = str(getattr(api_params, "system_version", "") or "").strip()
    app_ver = str(getattr(api_params, "app_version", "") or "").strip()
    lang_code = str(getattr(api_params, "lang_code", "") or "").strip()
    sys_lang = str(getattr(api_params, "system_lang_code", "") or "").strip()

    default_dev, default_os, default_app = select_realistic_desktop_fingerprint(phone)
    if not dev or any(m in dev.lower() for m in _DEFAULT_FP_MARKERS):
        dev = default_dev
    if not sys_ver or any(m in sys_ver.lower() for m in _DEFAULT_FP_MARKERS):
        sys_ver = default_os
    if not app_ver or any(m in app_ver.lower() for m in ("telethon", "unknown", "1.0", "5.12.")):
        app_ver = default_app

    if not lang_code or not sys_lang:
        inferred_lang, inferred_sys = infer_desktop_locale_for_phone(phone)
        lang_code = lang_code or inferred_lang
        sys_lang = sys_lang or inferred_sys

    api_params.device_model = dev
    api_params.system_version = sys_ver
    api_params.app_version = app_ver
    api_params.lang_pack = "tdesktop"
    api_params.lang_code = lang_code
    api_params.system_lang_code = sys_lang
    return api_params


def infer_desktop_locale_for_phone(phone: Optional[str] = None) -> Tuple[str, str]:
    """Подбирает естественную локаль Telegram Desktop под страну номера для снижения риска антифрода."""
    normalized = (phone or "").strip()
    if not normalized or normalized.startswith(CIS_PHONE_PREFIXES):
        return "ru", "ru-RU"
    country = detect_phone_country(normalized)
    if country:
        loc = COUNTRY_LOCALES.get(str(country.get("code") or "").upper())
        if loc:
            return loc
    return "en", "en-US"


def check_auth_send_cooldown(user_id: int, phone: str) -> int:
    """Возвращает остаток секунд паузы, если пользователь слишком часто запрашивает код."""
    now = time.time()
    key = f"{user_id}:{phone}"
    prev = auth_send_cooldowns.get(key)
    if prev is not None and (now - prev) < AUTH_SEND_COOLDOWN_SEC:
        return max(1, int(AUTH_SEND_COOLDOWN_SEC - (now - prev) + 0.999))
    auth_send_cooldowns[key] = now
    if len(auth_send_cooldowns) > 2000:
        cutoff = now - 300
        for k in [kk for kk, ts in auth_send_cooldowns.items() if ts < cutoff]:
            auth_send_cooldowns.pop(k, None)
    return 0


def enforce_official_desktop_api(api_params: Any) -> Any:
    """Фиксирует официальную пару Telegram Desktop (2040 / b18441a1ff607e10a989891a5462e627) и lang_pack='tdesktop'."""
    api_params.api_id = OFFICIAL_DESKTOP_API_ID
    api_params.api_hash = OFFICIAL_DESKTOP_API_HASH
    api_params.lang_pack = "tdesktop"
    return api_params


def create_api_profile(
    _profile_name: str = "desktop",
    phone: Optional[str] = None,
    force_official_desktop: bool = False,
) -> Tuple[str, Any]:
    """
    Создаёт единый стабильный профиль Telegram Desktop с актуальным реалистичным отпечатком устройства
    и естественной локалью страны. Для TData принудительно использует официальную пару 2040 / b18441a1...
    """
    api_obj = API.TelegramDesktop.Generate()
    api_obj.api_id = OFFICIAL_DESKTOP_API_ID
    api_obj.api_hash = OFFICIAL_DESKTOP_API_HASH

    if os.getenv("TELEGRAM_FORCE_CUSTOM_API", "").strip() == "1":
        env_api_id = (os.getenv("TELEGRAM_API_ID") or os.getenv("API_ID") or "").strip()
        env_api_hash = (os.getenv("TELEGRAM_API_HASH") or os.getenv("API_HASH") or "").strip()
        if env_api_id and env_api_hash:
            try:
                parsed_id = int(env_api_id)
                if force_official_desktop and (
                    parsed_id != OFFICIAL_DESKTOP_API_ID or env_api_hash != OFFICIAL_DESKTOP_API_HASH
                ):
                    logger.warning(
                        f"TELEGRAM_FORCE_CUSTOM_API=1 (api_id={parsed_id}) проигнорирован для TData: "
                        f"используется официальный Telegram Desktop ({OFFICIAL_DESKTOP_API_ID})."
                    )
                else:
                    api_obj.api_id = parsed_id
                    api_obj.api_hash = env_api_hash
            except ValueError:
                pass

    if not getattr(api_obj, "api_id", None):
        api_obj.api_id = OFFICIAL_DESKTOP_API_ID
    if not getattr(api_obj, "api_hash", None):
        api_obj.api_hash = OFFICIAL_DESKTOP_API_HASH

    dev_model, sys_ver, app_ver = select_realistic_desktop_fingerprint(phone)
    lang_code, sys_lang = infer_desktop_locale_for_phone(phone)
    api_obj.device_model = dev_model
    api_obj.system_version = sys_ver
    api_obj.app_version = app_ver
    api_obj.lang_pack = "tdesktop"
    api_obj.lang_code = lang_code
    api_obj.system_lang_code = sys_lang
    return "desktop", api_obj


def _flush_client_session_quiet(client: Any) -> None:
    """Безопасно сбрасывает текущий dc_id / server_address / auth_key Telethon-сессии на диск."""
    try:
        sess = getattr(client, "session", None)
        if sess is not None and hasattr(sess, "save"):
            sess.save()
    except Exception:
        pass


def format_proxy_for_session_json(proxy_cfg: Optional[Dict[str, Any]]) -> Optional[List[Any]]:
    """
    Конвертирует словарь прокси Telethon в стандартный 6-элементный формат для .json
    ([proto_code, host, port, rdns, username, password]: socks4=1, socks5=2, http=3).
    """
    if not isinstance(proxy_cfg, dict):
        return None
    addr = str(proxy_cfg.get("addr") or "").strip()
    try:
        port = int(proxy_cfg.get("port") or 0)
    except (TypeError, ValueError):
        return None
    if not addr or port <= 0:
        return None
    raw_type = str(proxy_cfg.get("proxy_type") or "socks5").strip().lower()
    if "socks4" in raw_type or raw_type == "1":
        proto_code = 1
    elif "http" in raw_type or raw_type == "3":
        proto_code = 3
    else:
        proto_code = 2
    rdns = bool(proxy_cfg.get("rdns", True))
    username = proxy_cfg.get("username")
    password = proxy_cfg.get("password")
    return [
        proto_code,
        addr,
        port,
        rdns,
        str(username) if username is not None else "",
        str(password) if password is not None else "",
    ]


def _sync_client_init_fingerprint(
    client: TelegramClient, api_params: Any, phone: Optional[str] = None
) -> TelegramClient:
    """Явно синхронизирует api_id/api_hash и все поля InitConnectionRequest (включая lang_pack='tdesktop' и tz_offset)."""
    try:
        target_api_id = int(getattr(api_params, "api_id", None) or OFFICIAL_DESKTOP_API_ID)
        target_api_hash = str(getattr(api_params, "api_hash", None) or OFFICIAL_DESKTOP_API_HASH)
        if hasattr(client, "api_id") and getattr(client, "api_id", None) != target_api_id:
            try:
                client.api_id = target_api_id
            except Exception:
                pass
        if hasattr(client, "api_hash") and getattr(client, "api_hash", None) != target_api_hash:
            try:
                client.api_hash = target_api_hash
            except Exception:
                pass
        try:
            setattr(client, "_api", api_params)
        except Exception:
            pass
    except Exception:
        target_api_id = OFFICIAL_DESKTOP_API_ID

    init_req = getattr(client, "_init_request", None)
    if init_req is not None:
        try:
            init_req.api_id = target_api_id
            init_req.device_model = str(api_params.device_model)
            init_req.system_version = str(api_params.system_version)
            init_req.app_version = str(api_params.app_version)
            init_req.lang_pack = str(getattr(api_params, "lang_pack", "") or "tdesktop")
            init_req.lang_code = str(api_params.lang_code)
            init_req.system_lang_code = str(api_params.system_lang_code)
            json_obj_cls = getattr(tl_types, "JsonObject", None)
            json_kv_cls = getattr(tl_types, "JsonObjectValue", None)
            json_num_cls = getattr(tl_types, "JsonNumber", None)
            if json_obj_cls and json_kv_cls and json_num_cls and getattr(init_req, "params", None) is None:
                tz_off = infer_tz_offset_for_phone(phone)
                init_req.params = json_obj_cls(
                    value=[json_kv_cls(key="tz_offset", value=json_num_cls(value=float(tz_off)))]
                )
        except Exception:
            pass
    return client


def build_telethon_client(
    session_path: str,
    api_params: Any,
    proxy_cfg: Optional[Dict[str, Any]] = None,
    timeout: float = 15.0,
    phone: Optional[str] = None,
) -> TelegramClient:
    """Создаёт Telethon/opentele клиент с полным отпечатком Telegram Desktop (api_id, lang_pack, tz_offset, device)."""
    ensure_realistic_api_fingerprint(api_params, phone=phone)
    kwargs: Dict[str, Any] = {
        "api": api_params,
        "proxy": proxy_cfg,
        "connection_retries": 2,
        "retry_delay": 1,
        "request_retries": 2,
        "timeout": timeout,
        "flood_sleep_threshold": 0,
        "receive_updates": False,
    }
    client: Optional[TelegramClient] = None
    try:
        client = TelegramClient(session_path, **kwargs)
    except TypeError:
        kwargs.pop("receive_updates", None)
        try:
            client = TelegramClient(session_path, **kwargs)
        except TypeError:
            client = TelegramClient(
                session_path,
                int(getattr(api_params, "api_id", OFFICIAL_DESKTOP_API_ID)),
                str(getattr(api_params, "api_hash", OFFICIAL_DESKTOP_API_HASH)),
                device_model=str(api_params.device_model),
                system_version=str(api_params.system_version),
                app_version=str(api_params.app_version),
                lang_code=str(api_params.lang_code),
                system_lang_code=str(api_params.system_lang_code),
                proxy=proxy_cfg,
                connection_retries=2,
                retry_delay=1,
                request_retries=2,
                timeout=timeout,
                flood_sleep_threshold=0,
            )
            try:
                if getattr(client, "api", None) is None:
                    setattr(client, "api", api_params)
            except Exception:
                pass
    return _sync_client_init_fingerprint(client, api_params, phone=phone)


async def _ensure_client_connected_for_auth(
    client: TelegramClient, api_params: Any = None, phone: Optional[str] = None
) -> None:
    """Переподключает клиент, если прокси разорвал TCP-сокет пока пользователь вводил код/2FA."""
    if api_params is not None:
        _sync_client_init_fingerprint(client, api_params, phone=phone)
    if not client.is_connected():
        logger.info("Auth client socket dropped before sign-in; reconnecting...")
        await asyncio.wait_for(client.connect(), timeout=15.0)
        if api_params is not None:
            _sync_client_init_fingerprint(client, api_params, phone=phone)


async def _warmup_desktop_dc_handshake(
    client: TelegramClient, api_params: Any = None, phone: Optional[str] = None, switch_nearest: bool = True
) -> None:
    """
    Повторяет последовательность рукопожатия Telegram Desktop (InitConnection -> getNearestDc -> getConfig),
    чтобы выбрать ближайший к прокси DC и проинициализировать соединение ДО отправки auth.sendCode.
    """
    if api_params is not None:
        _sync_client_init_fingerprint(client, api_params, phone=phone)
    try:
        if switch_nearest and GetNearestDcRequest is not None:
            nearest = await asyncio.wait_for(client(GetNearestDcRequest()), timeout=10.0)
            nearest_dc = getattr(nearest, "nearest_dc", None)
            current_dc = getattr(getattr(client, "session", None), "dc_id", None)
            if isinstance(nearest_dc, int) and nearest_dc > 0 and nearest_dc != current_dc:
                logger.info(f"Pre-auth DC align -> nearest DC {nearest_dc} (from DC {current_dc})")
                await client._switch_dc(nearest_dc)
                _flush_client_session_quiet(client)
                if api_params is not None:
                    _sync_client_init_fingerprint(client, api_params, phone=phone)
    except Exception as e:
        logger.debug(f"GetNearestDc warmup skipped: {e}")

    try:
        if GetConfigRequest is not None:
            await asyncio.wait_for(client(GetConfigRequest()), timeout=10.0)
        if GetAppConfigRequest is not None:
            try:
                await asyncio.wait_for(client(GetAppConfigRequest(hash=0)), timeout=8.0)
            except TypeError:
                await asyncio.wait_for(client(GetAppConfigRequest()), timeout=8.0)
    except Exception as e:
        logger.debug(f"GetConfig warmup skipped: {e}")


async def _post_auth_desktop_stabilize(
    client: TelegramClient, api_params: Any = None, phone: Optional[str] = None
) -> None:
    """
    Выполняет штатные запросы Telegram Desktop сразу после auth.signIn (updates.getState,
    help.getConfig, account.updateStatus), чтобы свежий auth_key корректно закрепился на сервере
    до сохранения и закрытия соединения.
    """
    _flush_client_session_quiet(client)
    if api_params is not None:
        _sync_client_init_fingerprint(client, api_params, phone=phone)
    try:
        if GetStateRequest is not None:
            await asyncio.wait_for(client(GetStateRequest()), timeout=8.0)
    except Exception as e:
        logger.debug(f"Post-auth GetState skipped: {e}")
    try:
        if GetConfigRequest is not None:
            await asyncio.wait_for(client(GetConfigRequest()), timeout=8.0)
    except Exception as e:
        logger.debug(f"Post-auth GetConfig skipped: {e}")
    try:
        if UpdateStatusRequest is not None:
            await asyncio.wait_for(client(UpdateStatusRequest(offline=False)), timeout=5.0)
    except Exception as e:
        logger.debug(f"Post-auth updateStatus(online) skipped: {e}")
    await asyncio.sleep(0.8)
    _flush_client_session_quiet(client)


async def _send_offline_before_disconnect(client: TelegramClient) -> None:
    """Мягко переводит клиент в offline перед штатным disconnect, как при закрытии Telegram Desktop."""
    if UpdateStatusRequest is None:
        return
    try:
        if client.is_connected():
            await asyncio.wait_for(client(UpdateStatusRequest(offline=True)), timeout=2.5)
    except Exception:
        pass


def verify_tdf_file_integrity(filepath: str) -> Tuple[bool, str]:
    """
    Проверяет бинарную целостность файла формата Telegram Desktop (TDF$):
    magic 'TDF$' (4 байта) + version uint32 LE (4 байта) + payload + trailing MD5 (16 байт).
    """
    try:
        with open(filepath, "rb") as fh:
            data = fh.read()
    except OSError as e:
        return False, f"read error: {e}"
    if len(data) < 24:
        return False, f"too small ({len(data)} bytes)"
    magic = data[:4]
    if magic != b"TDF$":
        return False, f"bad magic {magic!r}"
    version_bytes = data[4:8]
    payload = data[8:-16]
    stored_md5 = data[-16:]
    calc_md5 = hashlib.md5(
        payload + struct.pack("<I", len(payload)) + version_bytes + b"TDF$"
    ).digest()
    if calc_md5 != stored_md5:
        return False, "MD5 checksum mismatch"
    return True, "ok"


def _collect_tdata_files(tdata_dir: str) -> List[Tuple[str, int]]:
    """Возвращает отсортированный список (rel_posix_path, size_bytes) всех файлов внутри tdata_dir."""
    result: List[Tuple[str, int]] = []
    if not os.path.isdir(tdata_dir):
        return result
    for root_d, dirs, files in os.walk(tdata_dir):
        dirs[:] = sorted(d for d in dirs if d not in ("__MACOSX",))
        for fn in sorted(files):
            if fn in (".DS_Store", "Thumbs.db") or fn.endswith((".tmp", ".bak")):
                continue
            full = os.path.join(root_d, fn)
            if not os.path.isfile(full):
                continue
            rel = os.path.relpath(full, tdata_dir).replace(os.sep, "/")
            result.append((rel, os.path.getsize(full)))
    return result


def verify_saved_tdata_dir(
    tdata_dir: str,
    expected_dc_id: int,
    expected_user_id: int,
    expected_auth_key: bytes,
) -> Dict[str, Any]:
    """
    Выполняет полную локальную проверку сохранённой папки tdata:
    наличие key_datas и каталога аккаунта, TDF$ MD5-чексуммы и round-trip загрузку через TDesktop(),
    сверяя MainDcId, 64-bit UserId и 256-байтовый auth_key побайтово.
    """
    files = _collect_tdata_files(tdata_dir)
    if not files:
        return {"ok": False, "reason": "папка tdata пуста", "files": files}

    rel_names_lower = {rel.lower(): rel for rel, _ in files}
    if "key_datas" not in rel_names_lower and "key_data" not in rel_names_lower:
        return {"ok": False, "reason": "отсутствует key_datas", "files": files}

    for rel, size in files:
        if size <= 0:
            return {"ok": False, "reason": f"пустой файл {rel}", "files": files}
        full = os.path.join(tdata_dir, rel.replace("/", os.sep))
        base = os.path.basename(rel).lower()
        if base in ("usertag",):
            continue
        tdf_ok, tdf_reason = verify_tdf_file_integrity(full)
        if not tdf_ok:
            return {"ok": False, "reason": f"повреждён TDF$ файл {rel}: {tdf_reason}", "files": files}

    try:
        check_td = TDesktop(tdata_dir)
        if not check_td.isLoaded() or not getattr(check_td, "accounts", None):
            return {"ok": False, "reason": "TDesktop.isLoaded() == False", "files": files}
        main_acc = getattr(check_td, "mainAccount", None) or check_td.accounts[0]
        got_dc = int(getattr(main_acc, "MainDcId", 0) or 0)
        got_uid = int(getattr(main_acc, "UserId", 0) or 0)
        got_key_obj = getattr(main_acc, "authKey", None)
        got_key = bytes(getattr(got_key_obj, "key", b"") or b"") if got_key_obj is not None else b""

        if got_dc != int(expected_dc_id):
            return {
                "ok": False,
                "reason": f"DC mismatch: в tdata DC {got_dc}, ожидался DC {expected_dc_id}",
                "files": files,
                "dc_id": got_dc,
                "user_id": got_uid,
            }
        if expected_user_id > 0 and got_uid != int(expected_user_id):
            return {
                "ok": False,
                "reason": f"UserId mismatch: в tdata {got_uid}, ожидался {expected_user_id}",
                "files": files,
                "dc_id": got_dc,
                "user_id": got_uid,
            }
        if len(got_key) != 256 or got_key != bytes(expected_auth_key):
            return {
                "ok": False,
                "reason": f"auth_key mismatch (len={len(got_key)})",
                "files": files,
                "dc_id": got_dc,
                "user_id": got_uid,
            }
        return {
            "ok": True,
            "reason": "ok",
            "files": files,
            "dc_id": got_dc,
            "user_id": got_uid,
        }
    except (asyncio.CancelledError, KeyboardInterrupt, SystemExit):
        raise
    except BaseException as e:
        return {"ok": False, "reason": f"ошибка чтения TDesktop: {e}", "files": files}


def _build_tdata_manual_fallback(
    tdata_dir: str,
    dc_id: int,
    user_id: int,
    auth_key_bytes: bytes,
    api_params: Any,
) -> bool:
    """
    Резервная прямая сборка tdata из актуальных (dc_id, user_id, auth_key_bytes),
    если client.ToTDesktop() перенёс устаревший DC или пустой UserId после миграции дата-центра.
    """
    if not (TDesktopAccount and TDesktopAuthKey and TDesktopAuthKeyType and TDesktopDcId):
        return False
    if os.path.exists(tdata_dir):
        shutil.rmtree(tdata_dir, ignore_errors=True)
    td = TDesktop()
    gen_local_key = getattr(td, "_TDesktop__generateLocalKey", None)
    if callable(gen_local_key):
        gen_local_key()
    dc_obj = TDesktopDcId(int(dc_id))
    auth_key_obj = TDesktopAuthKey(bytes(auth_key_bytes), TDesktopAuthKeyType.ReadFromFile, dc_obj)
    account = TDesktopAccount(owner=td, api=api_params)
    account._setMtpAuthorizationCustom(dc_obj, int(user_id), [auth_key_obj])
    td._addSingleAccount(account)
    td.SaveTData(tdata_dir)
    return True


def build_tdata_zip(tdata_dir: str, zip_path: str) -> Tuple[str, List[str]]:
    """
    Упаковывает папку tdata в ZIP строго с корневой директорией tdata/ (без лишней вложенности
    и временных файлов) и проверяет целостность архива через testzip().
    """
    files = _collect_tdata_files(tdata_dir)
    if not files:
        raise ValueError("Не удалось создать архив: папка tdata пуста.")
    if os.path.exists(zip_path):
        os.remove(zip_path)

    written: List[str] = []
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel, _size in files:
            full = os.path.join(tdata_dir, rel.replace("/", os.sep))
            arcname = f"tdata/{rel.lstrip('/')}"
            zf.write(full, arcname=arcname)
            written.append(arcname)

    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise ValueError(f"Повреждённый файл внутри ZIP-архива tdata: {bad}")
        names_lower = {n.lower() for n in zf.namelist()}
        if "tdata/key_datas" not in names_lower and "tdata/key_data" not in names_lower:
            raise ValueError("В архиве tdata отсутствует tdata/key_datas.")
    return zip_path, written


def build_all_formats_zip(source_dir: str, zip_path: str) -> str:
    """Упаковывает полный комплект (tdata/, .session, .json, _strings.txt) без служебных файлов SQLite."""
    if os.path.exists(zip_path):
        os.remove(zip_path)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for root_d, dirs, files in os.walk(source_dir):
            dirs[:] = sorted(d for d in dirs if d not in ("__MACOSX",))
            for fn in sorted(files):
                low = fn.lower()
                if (
                    fn in (".DS_Store", "Thumbs.db")
                    or low.endswith((".session-journal", ".session-wal", ".session-shm", ".tmp", ".bak", ".zip"))
                ):
                    continue
                full = os.path.join(root_d, fn)
                if not os.path.isfile(full):
                    continue
                arcname = os.path.relpath(full, source_dir).replace(os.sep, "/")
                zf.write(full, arcname=arcname)
    return zip_path


def build_session_pair_zip(file_paths: List[str], zip_path: str) -> str:
    """Упаковывает .session + .json (или набор файлов) в один .zip архив без временных файлов SQLite."""
    if os.path.exists(zip_path):
        os.remove(zip_path)
    used_names: set[str] = set()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fp in file_paths:
            if not fp or not os.path.isfile(fp):
                continue
            low = fp.lower()
            if low.endswith((".session-journal", ".session-wal", ".session-shm", ".tmp", ".bak")):
                continue
            base = os.path.basename(fp)
            arcname = base
            if arcname in used_names:
                stem, ext = os.path.splitext(base)
                idx = 2
                while f"{stem}_{idx}{ext}" in used_names:
                    idx += 1
                arcname = f"{stem}_{idx}{ext}"
            used_names.add(arcname)
            zf.write(fp, arcname=arcname)
    return zip_path


async def export_verified_tdata_from_client(
    client: TelegramClient,
    tdata_dir: str,
    *,
    api_params: Any,
    me: Any = None,
    two_fa: Optional[str] = None,
    allow_create_new_for_non_desktop: bool = False,
    timeout: float = 20.0,
) -> Dict[str, Any]:
    """
    Экспортирует авторизованную Telethon-сессию в tdata с сохранением актуального dc_id и auth_key,
    проверяет TDF$ MD5-чексуммы и round-trip чтение через TDesktop().
    При расхождении DC/UserId/auth_key автоматически применяет прямую сборку через Account.
    """
    _flush_client_session_quiet(client)

    sess = getattr(client, "session", None)
    dc_id = int(getattr(sess, "dc_id", 0) or 0)
    server_addr = str(getattr(sess, "server_address", "") or "")
    server_port = int(getattr(sess, "port", 443) or 443)
    auth_key_obj = getattr(sess, "auth_key", None)
    auth_key_bytes = bytes(getattr(auth_key_obj, "key", b"") or b"") if auth_key_obj is not None else b""

    if dc_id not in (1, 2, 3, 4, 5):
        raise ValueError(f"Некорректный DC ID активной сессии ({dc_id}) перед экспортом TData.")
    if len(auth_key_bytes) != 256:
        raise ValueError(
            f"Ключ авторизации (auth_key) отсутствует или повреждён (len={len(auth_key_bytes)})."
        )

    if me is None:
        me = await asyncio.wait_for(client.get_me(), timeout=15.0)
    user_id = int(getattr(me, "id", 0) or 0)
    if user_id <= 0:
        raise ValueError("Сессия не авторизована: Telegram не вернул user_id профиля.")

    cur_api_id = int(getattr(api_params, "api_id", None) or getattr(client, "api_id", None) or OFFICIAL_DESKTOP_API_ID)
    cur_api_hash = str(getattr(api_params, "api_hash", None) or getattr(client, "api_hash", None) or OFFICIAL_DESKTOP_API_HASH)
    used_mode = "UseCurrentSession"

    if os.path.exists(tdata_dir):
        shutil.rmtree(tdata_dir, ignore_errors=True)

    # Если конвертируется внешняя .session с НЕ-2040 api_id, сначала пробуем CreateNewSession под Desktop 2040
    created_new_ok = False
    if (
        allow_create_new_for_non_desktop
        and CreateNewSession is not None
        and (cur_api_id != OFFICIAL_DESKTOP_API_ID or cur_api_hash != OFFICIAL_DESKTOP_API_HASH)
    ):
        logger.warning(
            f"Конвертация .session с non-Desktop api_id={cur_api_id}: "
            f"пробую CreateNewSession под официальный Desktop {OFFICIAL_DESKTOP_API_ID}."
        )
        _, desktop_api = create_api_profile("desktop", phone=getattr(me, "phone", None), force_official_desktop=True)
        try:
            tdesk_new: TDesktop = await asyncio.wait_for(
                client.ToTDesktop(flag=CreateNewSession, api=desktop_api, password=two_fa),
                timeout=min(max(timeout, 8.0), 12.0),
            )
            tdesk_new.SaveTData(tdata_dir)
            files_new = _collect_tdata_files(tdata_dir)
            check_new = TDesktop(tdata_dir)
            if files_new and check_new.isLoaded() and getattr(check_new, "accounts", None):
                new_acc = getattr(check_new, "mainAccount", None) or check_new.accounts[0]
                new_dc = int(getattr(new_acc, "MainDcId", 0) or 0)
                new_key = bytes(getattr(getattr(new_acc, "authKey", None), "key", b"") or b"")
                if new_dc in (1, 2, 3, 4, 5) and len(new_key) == 256:
                    dc_id = new_dc
                    auth_key_bytes = new_key
                    cur_api_id = OFFICIAL_DESKTOP_API_ID
                    used_mode = "CreateNewSession"
                    created_new_ok = True
        except (asyncio.CancelledError, KeyboardInterrupt, SystemExit):
            raise
        except BaseException as cn_err:
            logger.warning(
                f"CreateNewSession не удался ({cn_err}); откат на UseCurrentSession (api_id={cur_api_id})."
            )
            if os.path.exists(tdata_dir):
                shutil.rmtree(tdata_dir, ignore_errors=True)

    if not created_new_ok:
        if cur_api_id != OFFICIAL_DESKTOP_API_ID or cur_api_hash != OFFICIAL_DESKTOP_API_HASH:
            logger.warning(
                f"Экспорт TData через UseCurrentSession с нестандартным api_id={cur_api_id} "
                f"(ожидался {OFFICIAL_DESKTOP_API_ID}) — Telegram Desktop / чеккеры могут отклонить такую сессию."
            )
        try:
            tdesk: TDesktop = await asyncio.wait_for(
                client.ToTDesktop(flag=UseCurrentSession, api=api_params),
                timeout=timeout,
            )
        except TypeError:
            tdesk = await asyncio.wait_for(
                client.ToTDesktop(flag=UseCurrentSession),
                timeout=timeout,
            )
        tdesk.SaveTData(tdata_dir)

    check = verify_saved_tdata_dir(tdata_dir, dc_id, user_id, auth_key_bytes)
    if not check["ok"] and not created_new_ok:
        logger.warning(
            f"TData verification failed after client.ToTDesktop ({check['reason']}); "
            f"rebuilding directly from DC {dc_id}, user_id={user_id}..."
        )
        rebuilt = False
        try:
            rebuilt = _build_tdata_manual_fallback(tdata_dir, dc_id, user_id, auth_key_bytes, api_params)
        except Exception as fb_err:
            logger.warning(f"Manual TData fallback failed: {fb_err}")
        if rebuilt:
            used_mode = "ManualFallback"
            check = verify_saved_tdata_dir(tdata_dir, dc_id, user_id, auth_key_bytes)

    if not check["ok"]:
        raise ValueError(f"Сгенерированная TData не прошла проверку целостности: {check['reason']}")

    key_fp = hashlib.sha256(auth_key_bytes).hexdigest()[:8]
    files_summary = ", ".join(f"{rel}:{sz}B" for rel, sz in check["files"])
    logger.info(
        f"TData verified [{used_mode}]: user_id={user_id}, dc_id={dc_id} ({server_addr}:{server_port}), "
        f"api_id={cur_api_id}, key_fp={key_fp}, files=[{files_summary}]"
    )
    return {
        "dc_id": dc_id,
        "server_address": server_addr,
        "port": server_port,
        "user_id": user_id,
        "api_id": cur_api_id,
        "key_fp": key_fp,
        "mode": used_mode,
        "files": check["files"],
        "verified": True,
    }


async def _invoke_send_code(client: TelegramClient, phone: str, api_params: Any = None) -> Any:
    code_settings_cls = getattr(tl_types, "CodeSettings", None)
    if SendCodeRequest is not None and code_settings_cls is not None:
        api_id = int(getattr(api_params, "api_id", None) or getattr(client, "api_id", None) or OFFICIAL_DESKTOP_API_ID)
        api_hash = str(getattr(api_params, "api_hash", None) or getattr(client, "api_hash", None) or OFFICIAL_DESKTOP_API_HASH)
        settings = code_settings_cls(
            allow_flashcall=False,
            current_number=False,
            allow_app_hash=False,
            allow_missed_call=False,
            allow_firebase=False,
        )
        return await client(
            SendCodeRequest(
                phone_number=phone,
                api_id=api_id,
                api_hash=api_hash,
                settings=settings,
            )
        )
    return await client.send_code_request(phone)


async def send_telegram_code(client: TelegramClient, phone: str, api_params: Any = None) -> Any:
    """
    Инициализирует штатное рукопожатие Telegram Desktop (lang_pack='tdesktop', tz_offset, getConfig)
    и отправляет auth.sendCode БЕЗ лишнего перехода на ближайший к прокси DC (switch_nearest=False),
    чтобы избежать тройного прыжка DC2 -> DC1 -> DC4/5 и смены exit-IP на ротируемых прокси.
    """
    await _warmup_desktop_dc_handshake(client, api_params=api_params, phone=phone, switch_nearest=False)
    await asyncio.sleep(0.25)
    for _ in range(3):
        try:
            return await _invoke_send_code(client, phone, api_params=api_params)
        except (PhoneMigrateError, NetworkMigrateError) as migrate_err:
            logger.info(f"DC migration -> DC {migrate_err.new_dc} for {phone}")
            await client._switch_dc(migrate_err.new_dc)
            _flush_client_session_quiet(client)
            await _warmup_desktop_dc_handshake(client, api_params=api_params, phone=phone, switch_nearest=False)
            await asyncio.sleep(0.25)
    return await _invoke_send_code(client, phone, api_params=api_params)


ASIAN_8_COUNTRY_PREFIXES = (
    "81", "82", "84", "850", "852", "853", "855", "856", "86", "880", "886", "888",
)


def normalize_phone(raw_phone: str) -> Optional[str]:
    """
    Универсальная нормализация телефонных номеров любых стран мира (E.164, включая +43, +77, +7, +1, +852 и др.).
    Возвращает номер формата '+<цифры>' или None.
    """
    raw = (raw_phone or "").strip()
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return None

    # Если ввели 00... (международный префикс без +), убираем ведущие 00
    if not raw.startswith("+") and digits.startswith("00") and len(digits) >= 9:
        digits = digits[2:]
    # Если ввели 80XXXXXXXXX (11 цифр, локальный формат Беларуси без +), преобразуем 80 -> 375
    elif not raw.startswith("+") and len(digits) == 11 and digits.startswith("80"):
        digits = "375" + digits[2:]
    # Если ввели 8XXXXXXXXXX (11 цифр, локальный формат РФ/РК без +), преобразуем 8 -> 7,
    # не затрагивая международные коды Восточной/ЮВА Азии (81, 82, 84, 852, 86, 886 и т.п.)
    elif (
        not raw.startswith("+")
        and len(digits) == 11
        and digits.startswith("8")
        and not digits.startswith(ASIAN_8_COUNTRY_PREFIXES)
    ):
        digits = "7" + digits[1:]

    if len(digits) < 6 or len(digits) > 15:
        return None

    return f"+{digits}"


def generate_qr_png_bytes(url: str) -> bytes:
    """Генерирует PNG-изображение QR-кода в памяти."""
    try:
        import qrcode
    except ImportError:
        raise RuntimeError(
            "Библиотека qrcode не установлена. Добавьте 'qrcode[pil]' в requirements.txt."
        )

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=3,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def build_qr_caption(attempt: int, max_attempts: int) -> str:
    return (
        f"📷 <b>Вход по QR-коду</b> (обновление {attempt} из {max_attempts})\n\n"
        "1. Откройте приложение Telegram на телефоне.\n"
        "2. Перейдите: <b>Настройки → Устройства → Подключить устройство</b>.\n"
        "3. Наведите камеру на этот QR-код.\n\n"
        "<i>Если QR-код устареет, он обновится автоматически (или нажмите «🔄 Обновить QR-код»).</i>"
    )


# --- АДМИН-ХЕЛПЕРЫ И КОМАНДЫ (/admin, /license, /database) ---


def parse_target_str(target: str) -> Tuple[Optional[int], Optional[str]]:
    raw = (target or "").strip()
    if not raw:
        return None, None
    if raw.isdigit():
        return int(raw), None
    clean = raw.lstrip("@").lower()
    if re.fullmatch(r"[a-z0-9_]{3,64}", clean):
        return None, clean
    return None, None


def build_licenses_list_text() -> str:
    if not licenses_db:
        return "📋 <b>Список лицензий пуст.</b>"

    now = time.time()
    lines = ["📋 <b>Список выданных лицензий и статистика:</b>\n"]
    for idx, rec in enumerate(licenses_db, start=1):
        label = format_target_label(rec)
        conv_cnt = int(rec.get("converted_count") or 0)
        sub_active = has_active_subscription(rec, now)
        quota_active = has_active_quota(rec, now)
        exp = rec.get("expires_at")
        q_rem = int(rec.get("quota_remaining") or 0)
        q_exp = rec.get("quota_expires_at")

        status_icon = "✅" if (sub_active or quota_active) else "❌"
        parts: List[str] = []
        if sub_active and exp is not None:
            parts.append(f"Безлимит: <b>{format_remaining(exp - now)}</b>")
        elif exp is not None:
            parts.append("Подписка истекла")

        if quota_active:
            if q_exp is not None:
                parts.append(f"Лимит: <b>{q_rem} шт.</b> (до {format_remaining(q_exp - now)})")
            else:
                parts.append(f"Лимит: <b>{q_rem} шт.</b> (бессрочно)")
        elif rec.get("ever_had_quota"):
            if rec.get("quota_burned") or (q_exp is not None and q_exp <= now):
                parts.append("Лимит сгорел")
            else:
                parts.append("Лимит исчерпан (0 шт.)")

        if has_clear_access_record(rec, now):
            c_exp = rec.get("clear_expires_at")
            if c_exp is not None:
                parts.append(f"Очистка: <b>до {format_remaining(c_exp - now)}</b>")
            else:
                parts.append("Очистка: <b>Да</b>")

        if has_passkey_license_record(rec):
            rec_uid = rec.get("user_id")
            pk_slots = get_passkey_slots_for_record(rec)
            pk_used = len(list_user_passkeys(int(rec_uid))) if rec_uid is not None else 0
            parts.append(f"Passkey: <b>{pk_used}/{pk_slots} сл.</b>")

        access_info = " | ".join(parts) if parts else "Нет активного доступа"
        lines.append(
            f"{idx}. {status_icon} {label}\n"
            f"    🔐 {access_info}\n"
            f"    📊 Сконвертировано файлов: <b>{conv_cnt}</b>"
        )

    text = "\n".join(lines)
    if len(text) > 3900:
        text = text[:3850] + "\n\n... (список обрезан, полный отчёт в <code>/database down</code>)"
    return text


def grant_subscription_to_target(
    uid: Optional[int], uname: Optional[str], duration_arg: str
) -> Tuple[bool, str]:
    now = time.time()
    existing = find_license_record(user_id=uid, username=uname)
    base_ts = existing["expires_at"] if (existing and has_active_subscription(existing, now)) else now
    new_expires_at, norm_label = parse_duration(duration_arg, base_ts=base_ts)
    if new_expires_at is None or norm_label is None:
        return False, (
            "⚠️ Неверный формат времени.\n"
            "Примеры: <code>1m</code> (1 мес.), <code>9m</code> (9 мес.), "
            "<code>14d</code> (14 дн.), <code>2w</code> (2 нед.), <code>12h</code> (12 ч.)."
        )

    if existing:
        existing["expires_at"] = new_expires_at
        existing["duration_label"] = norm_label
        existing["notified_expired"] = False
        if uid is not None and existing.get("user_id") is None:
            existing["user_id"] = uid
        if uname is not None and not existing.get("username"):
            existing["username"] = uname
        target_label = format_target_label(existing)
        verb = "продлена"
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
            "clear_access": False,
            "clear_granted_at": None,
            "clear_expires_at": None,
            "passkey_access": False,
            "passkey_slots": 1,
            "passkey_granted_at": None,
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
            "clear_access": False,
            "clear_granted_at": None,
            "clear_expires_at": None,
            "passkey_access": False,
            "passkey_slots": 1,
            "passkey_granted_at": None,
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
    active_pub = len(get_active_public_proxies())
    total_pub = len(public_proxies_db)
    active_ann = sum(1 for a in announcements_db if a.get("active", True))
    total_ann = len(announcements_db)
    recipients_cnt = len(get_broadcast_recipient_ids())
    offer = serialize_stars_offer()
    stars_stats = get_stars_stats()
    stars_status = "вкл." if offer["enabled"] else "выкл."
    online = get_online_stats_snapshot()
    return (
        "🛠 <b>Панель администратора</b>\n\n"
        f"🟢 Онлайн сейчас: <b>{online['online_total']}</b> "
        f"(бот: <b>{online['online_bot']}</b> · MiniApp: <b>{online['online_miniapp']}</b> · создают TData: <b>{online['online_creating_tdata']}</b>)\n"
        f"👥 Лицензий: <b>{total_lic}</b> (активных: <b>{active_lic}</b>) · В базе бота: <b>{recipients_cnt}</b>\n"
        f"📊 Всего конвертаций: <b>{total_conv}</b>\n"
        f"⭐ Оплата Stars: <b>{stars_status}</b> ({offer['stars_price']} ⭐ → {offer['conversions_count']} шт. | оплат: {stars_stats['payments_count']}, собрано: {stars_stats['total_stars']} ⭐)\n"
        f"🌐 Публичные прокси: <b>{active_pub}</b>/{total_pub} активных\n"
        f"📢 Объявления: <b>{active_ann}</b>/{total_ann} активных\n"
        f"🎫 Тикеты: <b>{open_t}</b> открытых / <b>{closed_t}</b> закрытых\n\n"
        "Выберите раздел или действие:"
    )


def get_admin_pub_proxies_total_pages() -> int:
    return max(1, (len(public_proxies_db) + ADMIN_PUB_PROXIES_PER_PAGE - 1) // ADMIN_PUB_PROXIES_PER_PAGE)


def clamp_admin_pub_proxy_page(page: int) -> int:
    return max(0, min(int(page), get_admin_pub_proxies_total_pages() - 1))


def build_admin_public_proxies_text(page: int = 0) -> str:
    if not public_proxies_db:
        return (
            "🌐 <b>Публичные прокси для пользователей</b>\n\n"
            "Список пуст. Вы можете добавить один или несколько SOCKS5/HTTP прокси — "
            "все лицензионные пользователи смогут выбрать их в настройках прокси в 1 клик."
        )
    total = len(public_proxies_db)
    active_cnt = len(get_active_public_proxies())
    total_pages = get_admin_pub_proxies_total_pages()
    safe_page = clamp_admin_pub_proxy_page(page)
    start = safe_page * ADMIN_PUB_PROXIES_PER_PAGE
    chunk = public_proxies_db[start : start + ADMIN_PUB_PROXIES_PER_PAGE]

    lines = [
        "🌐 <b>Публичные прокси для пользователей</b>",
        f"Всего: <b>{total}</b> (активных: <b>{active_cnt}</b>) · Стр. <b>{safe_page + 1}/{total_pages}</b>\n",
    ]
    for offset, pub in enumerate(chunk, start=1):
        idx = start + offset
        icon = "🟢" if pub.get("enabled", True) else "⏸"
        masked = mask_proxy_url(pub["url"])
        lines.append(
            f"{idx}. {icon} <b>{html.escape(str(pub.get('label') or 'Прокси')[:40])}</b> — <code>{html.escape(masked)}</code>"
        )
    lines.append("\nНажмите на прокси ниже для проверки, включения/паузы или удаления:")
    return clamp_telegram_html_lines(lines, max_len=3500)


def get_admin_public_proxies_keyboard(page: int = 0) -> InlineKeyboardMarkup:
    total_pages = get_admin_pub_proxies_total_pages()
    safe_page = clamp_admin_pub_proxy_page(page)
    start = safe_page * ADMIN_PUB_PROXIES_PER_PAGE
    chunk = public_proxies_db[start : start + ADMIN_PUB_PROXIES_PER_PAGE]

    rows: List[List[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="➕ Добавить публичный прокси", callback_data="admin_pub_proxy_add")]
    ]
    for pub in chunk:
        pid = pub["id"]
        status_icon = "🟢" if pub.get("enabled", True) else "⏸"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{status_icon} {pub['label']}"[:28],
                    callback_data=f"admin_pub_proxy_toggle:{pid}:{safe_page}",
                ),
                InlineKeyboardButton(text="🧪 Тест", callback_data=f"admin_pub_proxy_test:{pid}:{safe_page}"),
                InlineKeyboardButton(text="🗑", callback_data=f"admin_pub_proxy_del:{pid}:{safe_page}"),
            ]
        )
    if total_pages > 1:
        nav_row: List[InlineKeyboardButton] = []
        if safe_page > 0:
            nav_row.append(
                InlineKeyboardButton(text="◀️ Пред.", callback_data=f"admin_pub_proxies_page:{safe_page - 1}")
            )
        else:
            nav_row.append(InlineKeyboardButton(text="·", callback_data="admin_noop"))
        nav_row.append(
            InlineKeyboardButton(text=f"Стр. {safe_page + 1}/{total_pages}", callback_data="admin_noop")
        )
        if safe_page + 1 < total_pages:
            nav_row.append(
                InlineKeyboardButton(text="След. ▶️", callback_data=f"admin_pub_proxies_page:{safe_page + 1}")
            )
        else:
            nav_row.append(InlineKeyboardButton(text="·", callback_data="admin_noop"))
        rows.append(nav_row)
    if public_proxies_db:
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"🗑 Удалить все прокси ({len(public_proxies_db)})",
                    callback_data="admin_pub_proxy_clear_all",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(text="🛠 В админ-панель", callback_data="admin_panel"),
            InlineKeyboardButton(text="⬅️ В меню", callback_data="cancel_action"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_admin_announcements_text(page: int = 0) -> str:
    recipients_cnt = len(get_broadcast_recipient_ids())
    if not announcements_db:
        return (
            "📢 <b>Объявления и рассылка пользователям</b>\n\n"
            f"👥 Получателей в базе: <b>{recipients_cnt}</b>\n\n"
            "Объявлений пока нет. Вы можете создать объявление — оно сразу появится в Mini App "
            "с возможностью скрыть у пользователя, а также отправить его всем в личные сообщения."
        )
    total = len(announcements_db)
    total_pages = max(1, (total + ADMIN_ANNOUNCEMENTS_PER_PAGE - 1) // ADMIN_ANNOUNCEMENTS_PER_PAGE)
    safe_page = max(0, min(page, total_pages - 1))
    start = safe_page * ADMIN_ANNOUNCEMENTS_PER_PAGE
    chunk = announcements_db[start : start + ADMIN_ANNOUNCEMENTS_PER_PAGE]
    lines = [
        "📢 <b>Объявления и рассылка пользователям</b>",
        f"Всего: <b>{total}</b> · Получателей в ЛС: <b>{recipients_cnt}</b> · Стр. <b>{safe_page + 1}/{total_pages}</b>\n",
    ]
    for offset, ann in enumerate(chunk, start=1):
        idx = start + offset
        icon = "🟢" if ann.get("active", True) else "⏸"
        title_esc = html.escape(str(ann.get("title") or "Объявление")[:80])
        body_raw = str(ann.get("body") or "").strip().replace("\n", " ")
        preview = html.escape((body_raw[:90] + "...") if len(body_raw) > 90 else body_raw)
        sent_note = ""
        if ann.get("last_sent_at"):
            sent_note = f" <i>(ЛС: ✅ {ann.get('last_sent_ok', 0)} / ❌ {ann.get('last_sent_fail', 0)})</i>"
        line = f"{idx}. {icon} <b>{title_esc}</b>{sent_note}"
        if preview:
            line += f"\n   {preview}"
        lines.append(line)
    return clamp_telegram_html_lines(lines, max_len=3600)


def get_admin_announcements_keyboard(page: int = 0) -> InlineKeyboardMarkup:
    total = len(announcements_db)
    total_pages = max(1, (total + ADMIN_ANNOUNCEMENTS_PER_PAGE - 1) // ADMIN_ANNOUNCEMENTS_PER_PAGE)
    safe_page = max(0, min(page, total_pages - 1))
    start = safe_page * ADMIN_ANNOUNCEMENTS_PER_PAGE
    chunk = announcements_db[start : start + ADMIN_ANNOUNCEMENTS_PER_PAGE]

    rows: List[List[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="➕ Создать объявление", callback_data="admin_ann_add")]
    ]
    for ann in chunk:
        aid = ann["id"]
        active = bool(ann.get("active", True))
        status_icon = "🟢" if active else "⏸"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{status_icon} {ann['title']}"[:26],
                    callback_data=f"admin_ann_toggle:{aid}:{safe_page}",
                ),
                InlineKeyboardButton(text="📨 В ЛС", callback_data=f"admin_ann_send:{aid}:{safe_page}"),
                InlineKeyboardButton(text="🗑", callback_data=f"admin_ann_del:{aid}:{safe_page}"),
            ]
        )
    if total_pages > 1:
        nav_row: List[InlineKeyboardButton] = []
        if safe_page > 0:
            nav_row.append(InlineKeyboardButton(text="◀️", callback_data=f"admin_ann_page:{safe_page - 1}"))
        else:
            nav_row.append(InlineKeyboardButton(text="·", callback_data="admin_noop"))
        nav_row.append(InlineKeyboardButton(text=f"{safe_page + 1}/{total_pages}", callback_data="admin_noop"))
        if safe_page + 1 < total_pages:
            nav_row.append(InlineKeyboardButton(text="▶️", callback_data=f"admin_ann_page:{safe_page + 1}"))
        else:
            nav_row.append(InlineKeyboardButton(text="·", callback_data="admin_noop"))
        rows.append(nav_row)
    rows.append(
        [
            InlineKeyboardButton(text="🛠 В админ-панель", callback_data="admin_panel"),
            InlineKeyboardButton(text="⬅️ В меню", callback_data="cancel_action"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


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


@router.callback_query(F.data == "admin_stars", StateFilter("*"))
async def process_admin_stars(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await state.clear()
    await enter_menu_mode(state)
    text = build_admin_stars_text()
    kb = get_admin_stars_keyboard()
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "admin_stars_toggle", StateFilter("*"))
async def process_admin_stars_toggle(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    stars_settings_db["enabled"] = not bool(stars_settings_db.get("enabled", True))
    stars_settings_db["updated_at"] = time.time()
    save_stars_settings_db()
    text = build_admin_stars_text()
    kb = get_admin_stars_keyboard()
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer(
        "Оплата Stars включена" if stars_settings_db["enabled"] else "Оплата Stars выключена"
    )


@router.callback_query(F.data == "admin_stars_set_price", StateFilter("*"))
async def process_admin_stars_set_price(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await state.set_state(AdminStates.waiting_stars_price)
    offer = serialize_stars_offer()
    kb = get_admin_back_keyboard("admin_stars", "❌ Отмена")
    text = (
        f"💰 <b>Цена пакета в Telegram Stars</b>\n\n"
        f"Текущая цена: <b>{offer['stars_price']} ⭐</b>\n\n"
        "Введите новое целое число звёзд (например: <code>50</code>):"
    )
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.message(AdminStates.waiting_stars_price)
async def process_admin_stars_price_input(message: Message, state: FSMContext):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return
    raw = (message.text or "").strip()
    if not raw.isdigit() or int(raw) < 1 or int(raw) > 100000:
        await message.answer(
            "⚠️ Введите корректное целое число звёзд от <code>1</code> до <code>100000</code>:",
            reply_markup=get_admin_back_keyboard("admin_stars", "❌ Отмена"),
        )
        return
    cfg_norm = normalize_stars_settings(stars_settings_db)
    if cfg_norm["packages"]:
        cfg_norm["packages"][0]["stars_price"] = int(raw)
    cfg_norm["stars_price"] = int(raw)
    cfg_norm["updated_at"] = time.time()
    stars_settings_db.clear()
    stars_settings_db.update(normalize_stars_settings(cfg_norm))
    save_stars_settings_db()
    await state.clear()
    await enter_menu_mode(state)
    await message.answer(
        f"✅ Новая цена установлена: <b>{stars_settings_db['stars_price']} ⭐</b>\n\n"
        + build_admin_stars_text(),
        reply_markup=get_admin_stars_keyboard(),
    )


@router.callback_query(F.data == "admin_stars_set_count", StateFilter("*"))
async def process_admin_stars_set_count(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await state.set_state(AdminStates.waiting_stars_conversions)
    offer = serialize_stars_offer()
    kb = get_admin_back_keyboard("admin_stars", "❌ Отмена")
    text = (
        f"🎟 <b>Количество конвертаций за покупку</b>\n\n"
        f"Сейчас за <b>{offer['stars_price']} ⭐</b> выдаётся: <b>{offer['conversions_count']}</b> шт.\n\n"
        "Введите новое количество конвертаций (целое число, например: <code>10</code>):"
    )
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.message(AdminStates.waiting_stars_conversions)
async def process_admin_stars_count_input(message: Message, state: FSMContext):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return
    raw = (message.text or "").strip()
    if not raw.isdigit() or int(raw) < 1 or int(raw) > 100000:
        await message.answer(
            "⚠️ Введите корректное целое число конвертаций от <code>1</code> до <code>100000</code>:",
            reply_markup=get_admin_back_keyboard("admin_stars", "❌ Отмена"),
        )
        return
    cfg_norm = normalize_stars_settings(stars_settings_db)
    if cfg_norm["packages"]:
        cfg_norm["packages"][0]["conversions_count"] = int(raw)
    cfg_norm["conversions_count"] = int(raw)
    cfg_norm["updated_at"] = time.time()
    stars_settings_db.clear()
    stars_settings_db.update(normalize_stars_settings(cfg_norm))
    save_stars_settings_db()
    await state.clear()
    await enter_menu_mode(state)
    await message.answer(
        f"✅ Новое количество конвертаций за покупку: <b>{stars_settings_db['conversions_count']} шт.</b>\n\n"
        + build_admin_stars_text(),
        reply_markup=get_admin_stars_keyboard(),
    )


@router.callback_query(F.data == "admin_stars_history", StateFilter("*"))
async def process_admin_stars_history(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await state.clear()
    await enter_menu_mode(state)
    recent = list(reversed(stars_payments_db[-15:]))
    if not recent:
        text = "📜 <b>История оплат Telegram Stars</b>\n\nПока не было ни одной оплаты."
    else:
        lines = ["📜 <b>Последние оплаты Telegram Stars</b>\n"]
        for i, p in enumerate(recent, start=1):
            uid = p.get("user_id")
            uname = f"@{html.escape(str(p['username']))}" if p.get("username") else "-"
            dt_str = format_timestamp(float(p.get("created_at") or 0))
            if p.get("kind") == "addon":
                fk = str(p.get("feature_key") or "")
                ftitle = ADDON_FEATURE_META.get(fk, {}).get("short", fk or "доп. опция")
                if p.get("mode") == "unlimited":
                    what = f"безлимит «{ftitle}»"
                else:
                    what = f"+{int(p.get('amount_granted') or 1)} шт. «{ftitle}»"
            else:
                what = f"+<b>{p.get('conversions_granted')}</b> конв."
            lines.append(
                f"{i}. <code>{uid}</code> ({uname}) — <b>{p.get('stars_paid')} ⭐</b> "
                f"→ {what} ({dt_str})"
            )
        text = clamp_telegram_html_lines(lines)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад к Stars", callback_data="admin_stars")],
            [InlineKeyboardButton(text="🛠 В админ-панель", callback_data="admin_panel")],
        ]
    )
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


def grant_clear_license_to_target(
    uid: Optional[int], uname: Optional[str], duration_arg: Optional[str] = None
) -> Tuple[bool, str]:
    now = time.time()
    existing = find_license_record(user_id=uid, username=uname)

    new_c_exp: Optional[float] = None
    norm_c_label = ""
    if duration_arg:
        base_ts = (
            existing["clear_expires_at"]
            if existing and has_clear_access_record(existing, now) and existing.get("clear_expires_at")
            else now
        )
        new_c_exp, norm_c_label = parse_duration(duration_arg, base_ts=base_ts)
        if new_c_exp is None or norm_c_label is None:
            return False, "⚠️ Неверный формат срока для подписки очистки (например: <code>1m</code>, <code>14d</code>)."

    if existing:
        existing["clear_access"] = True
        existing["clear_granted_at"] = now
        existing["clear_expires_at"] = new_c_exp
        if uid is not None and existing.get("user_id") is None:
            existing["user_id"] = uid
        if uname is not None and not existing.get("username"):
            existing["username"] = uname
        target_label = format_target_label(existing)
    else:
        new_rec = {
            "user_id": uid,
            "username": uname,
            "granted_at": now,
            "expires_at": None,
            "duration_label": "",
            "notified_expired": False,
            "quota_remaining": 0,
            "quota_expires_at": None,
            "quota_duration_label": "",
            "notified_quota_expired": False,
            "notified_quota_exhausted": False,
            "quota_burned": False,
            "ever_had_quota": False,
            "converted_count": 0,
            "clear_access": True,
            "clear_granted_at": now,
            "clear_expires_at": new_c_exp,
            "passkey_access": False,
            "passkey_slots": 1,
            "passkey_granted_at": None,
        }
        licenses_db.append(new_rec)
        target_label = format_target_label(new_rec)

    save_licenses_db()
    if new_c_exp is not None:
        return True, (
            f"🧹 Дополнительная подписка <b>«Очистка аккаунта»</b> выдана пользователю {target_label} "
            f"(+<code>{norm_c_label}</code>, до <code>{format_timestamp(new_c_exp)}</code>)."
        )
    return True, (
        f"🧹 Дополнительная подписка <b>«Очистка аккаунта»</b> выдана пользователю {target_label} (бессрочно)."
    )


def revoke_clear_license_from_target(
    uid: Optional[int], uname: Optional[str]
) -> Tuple[bool, str]:
    existing = find_license_record(user_id=uid, username=uname)
    if not existing or not existing.get("clear_access"):
        return False, "⚠️ У этого пользователя нет активной подписки на очистку аккаунта."
    label = format_target_label(existing)
    existing["clear_access"] = False
    existing["clear_expires_at"] = None
    save_licenses_db()
    return True, f"🗑 Дополнительная подписка <b>«Очистка аккаунта»</b> удалена у пользователя {label}."


def grant_passkey_license_to_target(
    uid: Optional[int], uname: Optional[str], slots: int = 1
) -> Tuple[bool, str]:
    now = time.time()
    slots_val = max(1, min(1000, int(slots)))
    existing = find_license_record(user_id=uid, username=uname)

    if existing:
        existing["passkey_access"] = True
        existing["passkey_slots"] = slots_val
        if not existing.get("passkey_granted_at"):
            existing["passkey_granted_at"] = now
        if uid is not None and existing.get("user_id") is None:
            existing["user_id"] = uid
        if uname is not None and not existing.get("username"):
            existing["username"] = uname
        target_label = format_target_label(existing)
        has_sub = has_active_subscription(existing, now)
    else:
        new_rec = {
            "user_id": uid,
            "username": uname,
            "granted_at": now,
            "expires_at": None,
            "duration_label": "",
            "notified_expired": False,
            "quota_remaining": 0,
            "quota_expires_at": None,
            "quota_duration_label": "",
            "notified_quota_expired": False,
            "notified_quota_exhausted": False,
            "quota_burned": False,
            "ever_had_quota": False,
            "converted_count": 0,
            "clear_access": False,
            "clear_granted_at": None,
            "clear_expires_at": None,
            "passkey_access": True,
            "passkey_slots": slots_val,
            "passkey_granted_at": now,
        }
        licenses_db.append(new_rec)
        target_label = format_target_label(new_rec)
        has_sub = False

    save_licenses_db()
    sub_note = (
        ""
        if has_sub
        else "\nℹ️ Напоминание: функция Passkey активируется у пользователя при наличии подписки на время (не по количеству)."
    )
    return True, (
        f"🔑 Доступ к <b>Ключам доступа (Passkey)</b> выдан пользователю {target_label} "
        f"(слотов: <b>{slots_val}</b>).{sub_note}"
    )


def revoke_passkey_license_from_target(
    uid: Optional[int], uname: Optional[str]
) -> Tuple[bool, str]:
    existing = find_license_record(user_id=uid, username=uname)
    if not existing or not existing.get("passkey_access"):
        return False, "⚠️ У этого пользователя нет выданного доступа к Ключам доступа (Passkey)."
    label = format_target_label(existing)
    existing["passkey_access"] = False
    save_licenses_db()
    return True, f"🗑 Доступ к <b>Ключам доступа (Passkey)</b> снят у пользователя {label}."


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
            "<code>/license clear add ID_или_@username</code> — выдать доп. подписку очистки аккаунта\n"
            "<code>/license clear del ID_или_@username</code> — забрать подписку очистки аккаунта\n\n"
            "<code>/license passkey add ID_или_@username [слоты]</code> — выдать доступ к Passkey (по умолч. 1 слот)\n"
            "<code>/license passkey slots ID_или_@username &lt;кол-во&gt;</code> — изменить количество слотов Passkey\n"
            "<code>/license passkey del ID_или_@username</code> — забрать доступ к Passkey\n\n"
            "<code>/license del ID_или_@username</code> — забрать доступ\n"
            "<code>/license list</code> — список лицензий, остаток и статистика конвертаций\n"
            "<code>/license clean</code> — удалить неактивные лицензии",
            reply_markup=get_admin_back_keyboard(),
        )
        return

    action = args[1].lower()
    now = time.time()

    if action == "clear":
        if len(args) < 4 or args[2].lower() not in ("add", "del"):
            await message.answer(
                "🧹 <b>Дополнительная подписка «Очистка аккаунта»:</b>\n\n"
                "<code>/license clear add ID</code> — выдать доступ к очистке\n"
                "<code>/license clear del ID</code> — забрать доступ к очистке"
            )
            return
        sub_action = args[2].lower()
        c_uid, c_uname = parse_target_str(args[3])
        if c_uid is None and not c_uname:
            await message.answer("⚠️ Некорректный ID или @username.")
            return
        if sub_action == "add":
            dur_arg = args[4].strip() if len(args) >= 5 else None
            _, resp_text = grant_clear_license_to_target(c_uid, c_uname, dur_arg)
            await message.answer(resp_text)
        else:
            _, resp_text = revoke_clear_license_from_target(c_uid, c_uname)
            await message.answer(resp_text)
        return

    if action == "passkey":
        if len(args) < 4 or args[2].lower() not in ("add", "del", "slots"):
            await message.answer(
                "🔑 <b>Доступ к Ключам доступа (Passkey):</b>\n\n"
                "<code>/license passkey add ID [слоты]</code> — выдать доступ (по стандарту 1 слот)\n"
                "<code>/license passkey slots ID &lt;кол-во&gt;</code> — изменить количество слотов\n"
                "<code>/license passkey del ID</code> — забрать доступ"
            )
            return
        sub_action = args[2].lower()
        p_uid, p_uname = parse_target_str(args[3])
        if p_uid is None and not p_uname:
            await message.answer("⚠️ Некорректный ID или @username.")
            return
        if sub_action == "del":
            _, resp_text = revoke_passkey_license_from_target(p_uid, p_uname)
            await message.answer(resp_text)
        elif sub_action == "slots":
            if len(args) < 5 or not args[4].isdigit() or int(args[4]) <= 0:
                await message.answer("⚠️ Укажите положительное количество слотов: <code>/license passkey slots ID 3</code>")
                return
            _, resp_text = grant_passkey_license_to_target(p_uid, p_uname, int(args[4]))
            await message.answer(resp_text)
        else:
            slots_val = int(args[4]) if len(args) >= 5 and args[4].isdigit() and int(args[4]) > 0 else 1
            _, resp_text = grant_passkey_license_to_target(p_uid, p_uname, slots_val)
            await message.answer(resp_text)
        return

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
                "• <code>/license amount @username 5</code>\n"
                "• <code>/license amount @username 5 2h</code>\n"
                "• <code>/license amount 123456789 10 3d</code>"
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
            await message.answer("⚠️ Пользователь не найден в списке лицензий.")
    else:
        await message.answer("⚠️ Неизвестное действие. Используйте add, amount, clear, del, list или clean.")


async def send_database_backup_to_owner(target_message: Message) -> None:
    zip_path = ""
    try:
        zip_path, total, active_cnt, expired_cnt = create_database_zip()
        await target_message.answer_document(
            document=FSInputFile(zip_path, filename=os.path.basename(zip_path)),
            caption=(
                "🗄 <b>Резервная копия базы данных</b>\n\n"
                f"📦 Всего записей: <b>{total}</b>\n"
                f"✅ Активных: <b>{active_cnt}</b>\n"
                f"⌛️ Истекших: <b>{expired_cnt}</b>\n"
                f"🎫 Тикетов: <b>{len(tickets_db.get('tickets', []))}</b>\n\n"
                "Для восстановления после перезагрузки нажмите «⬆️ Загрузить базу (.zip)» "
                "или используйте <code>/database upload</code>."
            ),
            reply_markup=get_database_keyboard(),
        )
    except Exception as e:
        logger.error(f"Ошибка выгрузки базы данных: {e}")
        await target_message.answer(
            f"❌ Ошибка при создании архива базы данных: <code>{html.escape(str(e))}</code>",
            reply_markup=get_admin_back_keyboard("admin_database", "⬅️ Назад к БД"),
        )
    finally:
        if zip_path and os.path.exists(zip_path):
            os.remove(zip_path)


async def handle_uploaded_db_document(
    reply_target: Message, state: FSMContext, doc_message: Message
) -> None:
    doc = doc_message.document
    if not doc or not (doc.file_name or "").lower().endswith(".zip"):
        await reply_target.answer(
            "⚠️ Пожалуйста, отправьте файл формата <code>.zip</code>, ранее выгруженный кнопкой скачивания или командой <code>/database down</code>.",
            reply_markup=get_admin_back_keyboard("admin_database", "⬅️ Назад к БД"),
        )
        return

    wait_msg = await reply_target.answer("⏳ Проверяю и загружаю базу данных...")
    os.makedirs("/tmp", exist_ok=True)
    tmp_zip = f"/tmp/restore_db_{int(time.time())}.zip"
    try:
        await doc_message.bot.download(doc, destination=tmp_zip)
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
            [InlineKeyboardButton(text="❌ Отмена", callback_data="admin_panel")],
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
        msg_text = "⚠️ Пользователь не найден."
    await callback.message.edit_text(msg_text, reply_markup=get_admin_panel_keyboard())
    await callback.answer("Удалено" if existing else "Не найден")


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
        await message.answer(
            f"🗑 Лицензия пользователя {label} удалена.",
            reply_markup=get_admin_panel_keyboard(),
        )
    else:
        await message.answer(
            "⚠️ Пользователь не найден в списке лицензий.",
            reply_markup=get_admin_panel_keyboard(),
        )


@router.callback_query(F.data == "admin_noop", StateFilter("*"))
async def process_admin_noop(callback: CallbackQuery):
    await callback.answer()


@router.callback_query(F.data == "admin_public_proxies", StateFilter("*"))
async def process_admin_public_proxies(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await state.clear()
    await enter_menu_mode(state)
    text = build_admin_public_proxies_text(page=0)
    kb = get_admin_public_proxies_keyboard(page=0)
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("admin_pub_proxies_page:"), StateFilter("*"))
async def process_admin_pub_proxies_page(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    raw_page = callback.data.split(":", 1)[1]
    page = int(raw_page) if raw_page.isdigit() else 0
    text = build_admin_public_proxies_text(page=page)
    kb = get_admin_public_proxies_keyboard(page=page)
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "admin_pub_proxy_clear_all", StateFilter("*"))
async def process_admin_pub_proxy_clear_all(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    total = len(public_proxies_db)
    if total == 0:
        await callback.answer("Список публичных прокси уже пуст.", show_alert=True)
        return
    text = (
        "⚠️ <b>Удаление всех публичных прокси</b>\n\n"
        f"Вы уверены, что хотите безвозвратно удалить все публичные прокси (<b>{total}</b> шт.)?\n"
        "Пользователи, выбравшие публичный прокси, будут отключены от него."
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=f"✅ Да, удалить все ({total})", callback_data="admin_pub_proxy_clear_confirm")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="admin_public_proxies")],
        ]
    )
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "admin_pub_proxy_clear_confirm", StateFilter("*"))
async def process_admin_pub_proxy_clear_confirm(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    removed = delete_all_public_proxies()
    text = f"🗑 Удалено публичных прокси: <b>{removed}</b>.\n\n{build_admin_public_proxies_text(page=0)}"
    kb = get_admin_public_proxies_keyboard(page=0)
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer(f"Удалено прокси: {removed}")


@router.callback_query(F.data == "admin_pub_proxy_add", StateFilter("*"))
async def process_admin_pub_proxy_add_start(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await state.set_state(AdminStates.waiting_for_public_proxy)
    text = (
        "➕ <b>Добавление публичных прокси</b>\n\n"
        "Отправьте один или несколько прокси (по одному на строке) в формате:\n"
        "• <code>Беларусь #1 | socks5://user:pass@ip:port</code>\n"
        "• <code>socks5://user:pass@ip:port</code>\n"
        "• <code>ip:port:user:pass</code> или <code>http://ip:port</code>\n\n"
        "Все добавленные прокси станут доступны лицензионным пользователям без раскрытия пароля."
    )
    kb = get_admin_back_keyboard("admin_public_proxies", "⬅️ Назад к прокси")
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.message(AdminStates.waiting_for_public_proxy)
async def process_admin_pub_proxy_input(message: Message, state: FSMContext):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return
    added, errors = add_public_proxies_from_text(message.text or "")
    if not added:
        await message.answer(
            "⚠️ Не удалось распознать ни одного прокси.\n"
            "Пример: <code>Беларусь #1 | socks5://user:pass@1.2.3.4:1080</code>",
            reply_markup=get_admin_back_keyboard("admin_public_proxies", "⬅️ Назад к прокси"),
        )
        return

    try:
        await message.delete()
    except Exception:
        pass

    await enrich_proxies_country_metadata(timeout_sec=2.5)
    await state.clear()
    await enter_menu_mode(state)
    summary = f"✅ Добавлено публичных прокси: <b>{len(added)}</b>."
    if errors:
        summary += f"\n⚠️ Пропущено некорректных строк: <b>{len(errors)}</b>."
    await message.answer(
        f"{summary}\n\n{build_admin_public_proxies_text(page=0)}",
        reply_markup=get_admin_public_proxies_keyboard(page=0),
    )


@router.callback_query(F.data.startswith("admin_pub_proxy_toggle:"), StateFilter("*"))
async def process_admin_pub_proxy_toggle(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    parts = callback.data.split(":")
    pid = parts[1] if len(parts) > 1 else ""
    page = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
    pub = find_public_proxy(pid)
    if not pub:
        await callback.answer("⚠️ Прокси не найден.", show_alert=True)
        return
    pub["enabled"] = not bool(pub.get("enabled", True))
    save_public_proxies_db()
    try:
        await callback.message.edit_text(
            build_admin_public_proxies_text(page=page),
            reply_markup=get_admin_public_proxies_keyboard(page=page),
        )
    except Exception:
        pass
    await callback.answer("Прокси включён" if pub["enabled"] else "Прокси отключён")


@router.callback_query(F.data.startswith("admin_pub_proxy_del:"), StateFilter("*"))
async def process_admin_pub_proxy_del(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    parts = callback.data.split(":")
    pid = parts[1] if len(parts) > 1 else ""
    page = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
    if not delete_public_proxy_by_id(pid):
        await callback.answer("⚠️ Прокси не найден.", show_alert=True)
        return
    try:
        await callback.message.edit_text(
            build_admin_public_proxies_text(page=page),
            reply_markup=get_admin_public_proxies_keyboard(page=page),
        )
    except Exception:
        pass
    await callback.answer("🗑 Публичный прокси удалён")


@router.callback_query(F.data.startswith("admin_pub_proxy_test:"), StateFilter("*"))
async def process_admin_pub_proxy_test(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    parts = callback.data.split(":")
    pid = parts[1] if len(parts) > 1 else ""
    page = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
    pub = find_public_proxy(pid)
    if not pub or not pub.get("url"):
        await callback.answer("⚠️ Прокси не найден.", show_alert=True)
        return
    _, pdict = parse_proxy_string(pub["url"])
    if not pdict:
        await callback.answer("⚠️ Некорректные параметры прокси.", show_alert=True)
        return
    await callback.answer("🧪 Проверяю соединение...")
    ok, result_text = await test_proxy_connection(pdict, timeout=8.0)
    full_text = f"<b>{html.escape(pub['label'])}</b>: {result_text}\n\n{build_admin_public_proxies_text(page=page)}"
    kb = get_admin_public_proxies_keyboard(page=page)
    try:
        await callback.message.edit_text(full_text, reply_markup=kb)
    except Exception:
        await callback.message.answer(full_text, reply_markup=kb)


@router.callback_query(F.data == "admin_announcements", StateFilter("*"))
async def process_admin_announcements(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await state.clear()
    await enter_menu_mode(state)
    text = build_admin_announcements_text(page=0)
    kb = get_admin_announcements_keyboard(page=0)
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("admin_ann_page:"), StateFilter("*"))
async def process_admin_ann_page(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    raw_page = callback.data.split(":", 1)[1]
    page = int(raw_page) if raw_page.isdigit() else 0
    try:
        await callback.message.edit_text(
            build_admin_announcements_text(page=page),
            reply_markup=get_admin_announcements_keyboard(page=page),
        )
    except Exception:
        pass
    await callback.answer()


@router.callback_query(F.data == "admin_ann_add", StateFilter("*"))
async def process_admin_ann_add_start(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    await state.set_state(AdminStates.waiting_for_announcement)
    text = (
        "📢 <b>Новое объявление</b>\n\n"
        "Отправьте текст объявления в формате:\n"
        "• <code>Заголовок | Текст объявления</code>\n"
        "• или просто текст (заголовок станет «Объявление»)\n\n"
        "Объявление сразу появится в Mini App (пользователи смогут его скрыть), "
        "и вы сможете отправить его всем пользователям в личные сообщения."
    )
    kb = get_admin_back_keyboard("admin_announcements", "⬅️ К объявлениям")
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.message(AdminStates.waiting_for_announcement)
async def process_admin_ann_input(message: Message, state: FSMContext):
    if not message.from_user or message.from_user.id != OWNER_ID:
        return
    raw = (message.text or "").strip()
    if not raw:
        await message.answer(
            "⚠️ Отправьте текстовое объявление.",
            reply_markup=get_admin_back_keyboard("admin_announcements", "⬅️ К объявлениям"),
        )
        return
    if "|" in raw:
        left, right = raw.split("|", 1)
        title = left.strip() or "Объявление"
        body = right.strip()
    elif "\n" in raw:
        first_line, rest = raw.split("\n", 1)
        if len(first_line.strip()) <= 80 and rest.strip():
            title = first_line.strip()
            body = rest.strip()
        else:
            title = "Объявление"
            body = raw
    else:
        title = "Объявление"
        body = raw

    ann = create_announcement_record(title=title, body=body, tone="info", active=True)
    await state.clear()
    await enter_menu_mode(state)
    await message.answer(
        f"✅ Объявление «<b>{html.escape(ann['title'])}</b>» создано и включено в Mini App.\n\n"
        f"{build_admin_announcements_text(page=0)}",
        reply_markup=get_admin_announcements_keyboard(page=0),
    )


@router.callback_query(F.data.startswith("admin_ann_toggle:"), StateFilter("*"))
async def process_admin_ann_toggle(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    parts = callback.data.split(":")
    aid = parts[1] if len(parts) > 1 else ""
    page = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
    ann = find_announcement(aid)
    if not ann:
        await callback.answer("⚠️ Объявление не найдено.", show_alert=True)
        return
    ann["active"] = not bool(ann.get("active", True))
    ann["updated_at"] = time.time()
    save_announcements_db()
    try:
        await callback.message.edit_text(
            build_admin_announcements_text(page=page),
            reply_markup=get_admin_announcements_keyboard(page=page),
        )
    except Exception:
        pass
    await callback.answer("Показано в Mini App" if ann["active"] else "Скрыто из Mini App")


@router.callback_query(F.data.startswith("admin_ann_del:"), StateFilter("*"))
async def process_admin_ann_del(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    parts = callback.data.split(":")
    aid = parts[1] if len(parts) > 1 else ""
    page = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
    ann = find_announcement(aid)
    if not ann:
        await callback.answer("⚠️ Объявление не найдено.", show_alert=True)
        return
    announcements_db[:] = [a for a in announcements_db if str(a.get("id")) != aid]
    save_announcements_db()
    try:
        await callback.message.edit_text(
            build_admin_announcements_text(page=page),
            reply_markup=get_admin_announcements_keyboard(page=page),
        )
    except Exception:
        pass
    await callback.answer("🗑 Объявление удалено")


@router.callback_query(F.data.startswith("admin_ann_send:"), StateFilter("*"))
async def process_admin_ann_send(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or callback.from_user.id != OWNER_ID or not callback.message:
        return
    parts = callback.data.split(":")
    aid = parts[1] if len(parts) > 1 else ""
    page = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
    ann = find_announcement(aid)
    if not ann:
        await callback.answer("⚠️ Объявление не найдено.", show_alert=True)
        return
    await callback.answer("📨 Запускаю рассылку пользователям...")
    total, sent_ok, sent_fail = await broadcast_announcement_to_users(callback.bot, ann)
    summary = (
        f"📨 <b>Рассылка завершена</b> («{html.escape(ann['title'])}»):\n"
        f"• Доставлено: <b>{sent_ok}</b> из <b>{total}</b> (ошибок/блок: <b>{sent_fail}</b>)\n\n"
    )
    try:
        await callback.message.edit_text(
            summary + build_admin_announcements_text(page=page),
            reply_markup=get_admin_announcements_keyboard(page=page),
        )
    except Exception:
        await callback.message.answer(
            summary + build_admin_announcements_text(page=page),
            reply_markup=get_admin_announcements_keyboard(page=page),
        )


# --- ВСПОМОГАТЕЛЬНАЯ ЛОГИКА СЕССИЙ И ОЧИСТКИ ---


async def safe_disconnect_client(
    client: Optional[TelegramClient], save_session: bool = False
) -> None:
    """Безопасно сохраняет SQLite-сессию и отключает Telethon-клиент без вечного зависания."""
    if client is None:
        return
    if save_session:
        try:
            sess = getattr(client, "session", None)
            if sess is not None and hasattr(sess, "save"):
                sess.save()
        except Exception:
            pass
    try:
        if not hasattr(client, "is_connected") or client.is_connected():
            await asyncio.wait_for(client.disconnect(), timeout=3.0)
            if save_session:
                await asyncio.sleep(0.15)
    except Exception:
        pass
    try:
        sess = getattr(client, "session", None)
        if sess is not None and hasattr(sess, "close"):
            sess.close()
    except Exception:
        pass


async def create_client_from_tdesktop(
    acc: Any,
    session_path: str,
    timeout: float = 8.0,
    user_id: Optional[int] = None,
) -> TelegramClient:
    """Создаёт TelegramClient из аккаунта TDesktop с таймаутами и прокси (при наличии)."""
    extra_kwargs: Dict[str, Any] = {
        "session": session_path,
        "flag": UseCurrentSession,
        "connection_retries": 1,
        "retry_delay": 1,
        "request_retries": 1,
        "timeout": timeout,
        "flood_sleep_threshold": 0,
    }
    proxy = get_telethon_proxy(user_id)
    if proxy is not None:
        extra_kwargs["proxy"] = proxy
    try:
        return await asyncio.wait_for(
            TelegramClient.FromTDesktop(acc, **extra_kwargs),
            timeout=15.0,
        )
    except TypeError:
        return await asyncio.wait_for(
            TelegramClient.FromTDesktop(
                acc, session=session_path, flag=UseCurrentSession
            ),
            timeout=15.0,
        )


async def enter_menu_mode(state: FSMContext) -> None:
    await state.set_state(AuthStates.choosing_format)


async def cleanup_convert_session(user_id: int) -> None:
    conv_data = convert_sessions.pop(user_id, None)
    if conv_data:
        temp_dir = conv_data.get("temp_dir")
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)


async def cleanup_session(user_id: int) -> None:
    """Отключает клиент Telethon, останавливает QR-задачу и удаляет временные файлы."""
    await cleanup_convert_session(user_id)
    session_data = active_sessions.pop(user_id, None)
    if not session_data:
        return

    qr_task = session_data.get("qr_task")
    if qr_task and not qr_task.done():
        qr_task.cancel()
        try:
            await qr_task
        except asyncio.CancelledError:
            pass
        except Exception:
            pass

    client: Optional[TelegramClient] = session_data.get("client")
    if (
        CancelCodeRequest is not None
        and client is not None
        and not session_data.get("authorized")
        and session_data.get("phone")
        and session_data.get("phone_code_hash")
    ):
        try:
            if client.is_connected():
                await asyncio.wait_for(
                    client(
                        CancelCodeRequest(
                            phone_number=str(session_data["phone"]),
                            phone_code_hash=str(session_data["phone_code_hash"]),
                        )
                    ),
                    timeout=2.0,
                )
        except Exception:
            pass
    await safe_disconnect_client(client, save_session=False)

    temp_dir = session_data.get("temp_dir")
    if temp_dir and os.path.exists(temp_dir):
        shutil.rmtree(temp_dir, ignore_errors=True)


# --- СТАРТ, ОТМЕНА И ВЫБОР ФОРМАТА ---


@router.callback_query(F.data == "cancel_action", StateFilter("*"))
async def cancel_action(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user:
        return
    user_id = callback.from_user.id
    await cleanup_session(user_id)
    await state.clear()

    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await deny_access_callback(callback, status, record)
        return

    await enter_menu_mode(state)
    cancel_text = (
        "❌ Действие отменено.\n\n"
        "Выберите нужный раздел:"
    )
    if callback.message:
        if callback.message.photo or callback.message.document:
            try:
                await callback.message.edit_reply_markup(reply_markup=None)
            except Exception:
                pass
            await callback.message.answer(cancel_text, reply_markup=get_format_keyboard(user_id))
        else:
            await callback.message.edit_text(cancel_text, reply_markup=get_format_keyboard(user_id))
    await callback.answer("Отменено")


@router.message(Command("cancel"), StateFilter("*"))
async def cmd_cancel(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    await cleanup_session(user_id)
    await state.clear()

    status, record = get_user_access_status(user_id, message.from_user.username)
    if status not in ("owner", "active"):
        await deny_access_message(message, status, record)
        return

    await enter_menu_mode(state)
    await message.answer(
        "❌ Действие отменено.\n\nВыберите нужный раздел:",
        reply_markup=get_format_keyboard(user_id),
    )


@router.message(Command("app"), StateFilter("*"))
async def cmd_app(message: Message, state: FSMContext):
    if not message.from_user:
        return
    track_known_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
    webapp_url = get_webapp_url()
    if not webapp_url:
        await message.answer(
            "⚙️ Адрес Mini App не задан. Укажите переменную окружения <code>WEBAPP_URL</code> "
            "и перезапустите бота."
        )
        return
    await message.answer(
        "<b>Session &amp; Converter</b>\n\n"
        "Нажмите кнопку ниже, чтобы открыть Mini App:",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="✨ Запустить Mini App",
                        web_app=WebAppInfo(url=webapp_url),
                    )
                ]
            ]
        ),
    )


@router.message(CommandStart(), StateFilter("*"))
async def cmd_start(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    track_known_user(user_id, message.from_user.username, message.from_user.full_name)
    await cleanup_session(user_id)
    await state.clear()

    status, record = get_user_access_status(user_id, message.from_user.username)
    if status not in ("owner", "active"):
        await deny_access_message(message, status, record)
        return

    await enter_menu_mode(state)

    access_hint = ""
    if status == "active" and record is not None:
        now = time.time()
        if has_active_subscription(record, now):
            access_hint = (
                f"\n⏳ Подписка активна: <b>{format_remaining(record['expires_at'] - now)}</b> "
                f"(до <code>{format_timestamp(record['expires_at'])}</code>)"
            )
        else:
            q_rem = int(record.get("quota_remaining") or 0)
            q_exp = record.get("quota_expires_at")
            if q_exp is not None:
                access_hint = (
                    f"\n🎟 Осталось конвертаций: <b>{q_rem} шт.</b> "
                    f"(срок: <b>{format_remaining(q_exp - now)}</b>)"
                )
            else:
                access_hint = f"\n🎟 Осталось конвертаций: <b>{q_rem} шт.</b> (бессрочно)"

    await message.answer(
        "👋 <b>Добро пожаловать в генератор и конвертер сессий Telegram!</b>\n\n"
        f"🌐 Прокси: {get_proxy_status_label(user_id)}\n\n"
        "Выберите нужный раздел:" + access_hint,
        reply_markup=get_format_keyboard(user_id),
    )


async def send_stars_conversions_invoice(
    target_message: Message, user_id: int, package_id: Optional[str] = None
) -> None:
    offer = serialize_stars_offer()
    pkgs = get_enabled_stars_packages()
    if not offer["enabled"] or not pkgs:
        await target_message.answer(
            "⏸ Покупка конвертаций за Telegram Stars временно отключена администратором.\n"
            f"Обратитесь к {html.escape(ADMIN_CONTACT)} или в поддержку.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text="💬 Поддержка", callback_data="open_support")]]
            ),
        )
        return

    pkg = find_stars_package(package_id)
    if not pkg:
        await target_message.answer(
            "⚠️ Выбранный пакет недоступен. Выберите актуальный пакет ниже:",
            reply_markup=get_support_only_keyboard(),
        )
        return

    price = int(pkg["stars_price"])
    count = int(pkg["conversions_count"])
    word = format_conversions_word(count)
    label_suffix = f" ({pkg['label']})" if pkg.get("label") else ""
    payload = f"stars_conv:{user_id}:{price}:{count}:{secrets.token_hex(4)}"

    await target_message.answer_invoice(
        title=f"Пакет {count} конв.{label_suffix}",
        description=f"Пополнение лимита бота: +{count} {word} без ограничения по сроку.",
        payload=payload,
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label=f"{count} {word}", amount=price)],
    )


@router.message(Command("buy"), StateFilter("*"))
async def cmd_buy_stars(message: Message, state: FSMContext):
    if not message.from_user:
        return
    track_known_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
    pkgs = get_enabled_stars_packages()
    if len(pkgs) > 1:
        await message.answer(
            append_stars_offer_hint("⭐️ <b>Покупка конвертаций за Telegram Stars</b>"),
            reply_markup=get_support_only_keyboard(),
        )
        return
    await send_stars_conversions_invoice(message, message.from_user.id)


@router.callback_query(F.data == "buy_stars_conversions", StateFilter("*"))
async def process_buy_stars_conversions(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    track_known_user(callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
    await callback.answer()
    await send_stars_conversions_invoice(callback.message, callback.from_user.id)


@router.callback_query(F.data.startswith("buy_stars_pkg:"), StateFilter("*"))
async def process_buy_stars_package(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    track_known_user(callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
    pkg_id = (callback.data or "").split(":", 1)[1].strip()
    await callback.answer()
    await send_stars_conversions_invoice(callback.message, callback.from_user.id, package_id=pkg_id)


@router.pre_checkout_query()
async def process_stars_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    payload = str(pre_checkout_query.invoice_payload or "")
    parts = payload.split(":")
    valid_conv = (
        pre_checkout_query.currency == "XTR"
        and len(parts) == 5
        and parts[0] == "stars_conv"
        and parts[1].isdigit()
        and parts[2].isdigit()
        and parts[3].isdigit()
        and int(parts[2]) == int(pre_checkout_query.total_amount)
        and int(parts[2]) >= 1
        and int(parts[3]) >= 1
    )
    valid_addon = (
        pre_checkout_query.currency == "XTR"
        and len(parts) == 7
        and parts[0] == "stars_addon"
        and parts[1].isdigit()
        and parts[2] in ADDON_FEATURE_KEYS
        and parts[3] in ("unlimited", "unit", "pkg")
        and parts[4].isdigit()
        and parts[5].isdigit()
        and int(parts[4]) == int(pre_checkout_query.total_amount)
        and int(parts[4]) >= 1
    )
    if not (valid_conv or valid_addon):
        await pre_checkout_query.answer(
            ok=False,
            error_message="Счёт устарел или недействителен. Запросите новый счёт на оплату.",
        )
        return
    await pre_checkout_query.answer(ok=True)


@router.message(F.successful_payment, StateFilter("*"))
async def process_stars_successful_payment(message: Message, state: FSMContext):
    if not message.from_user or not message.successful_payment:
        return
    sp = message.successful_payment
    if sp.currency != "XTR":
        return

    payload = str(sp.invoice_payload or "")
    parts = payload.split(":")
    user_id = message.from_user.id
    username = message.from_user.username
    track_known_user(user_id, username, message.from_user.full_name)

    charge_id = str(sp.telegram_payment_charge_id or "").strip()
    if charge_id and has_stars_payment_charge(charge_id):
        await enter_menu_mode(state)
        await message.answer(
            "✅ Этот платёж уже был зачислен на ваш аккаунт.\n\nВыберите нужный раздел:",
            reply_markup=get_format_keyboard(user_id),
        )
        return

    stars_paid = max(1, int(sp.total_amount))

    # Покупка дополнительной функции (clear / passkey / autosetup)
    if len(parts) == 7 and parts[0] == "stars_addon" and parts[2] in ADDON_FEATURE_KEYS:
        feature_key = parts[2]
        mode = parts[3]
        amount_val = max(0, int(parts[5])) if parts[5].isdigit() else 0
        meta = ADDON_FEATURE_META[feature_key]

        if mode == "unlimited":
            ok, grant_msg = grant_addon_unlimited_to_target(user_id, username, feature_key)
            granted_amt = 0
            detail_text = f"Вам активирован <b>безлимитный доступ</b> к функции «{meta['title']}»."
        else:
            granted_amt = max(1, amount_val if amount_val > 0 else 1)
            ok, grant_msg = grant_addon_quota_to_target(user_id, username, feature_key, granted_amt)
            detail_text = f"Вам начислено +<b>{granted_amt}</b> использований для функции «{meta['title']}»."

        if not ok:
            logger.error(f"Не удалось начислить доп. функцию {feature_key} пользователю {user_id}: {grant_msg}")
            await message.answer(
                "⚠️ Оплата получена, но возникла ошибка при активации функции. "
                f"Обратитесь в поддержку и передайте ID транзакции: <code>{html.escape(charge_id)}</code>",
                reply_markup=get_support_only_keyboard(),
            )
            return

        record_stars_payment(
            charge_id=charge_id or f"nocharge_{user_id}_{int(time.time())}",
            user_id=user_id,
            username=username,
            stars_paid=stars_paid,
            conversions_granted=0,
            payload=payload,
            kind="addon",
            feature_key=feature_key,
            mode=mode,
            amount_granted=granted_amt if mode != "unlimited" else None,
        )

        await state.clear()
        await enter_menu_mode(state)
        await message.answer(
            f"✅ <b>Оплата {stars_paid} ⭐ прошла успешно!</b>\n\n"
            f"{detail_text}\n\n"
            "Обновите Mini App, если она открыта.",
            reply_markup=get_format_keyboard(user_id),
        )
        if user_id != OWNER_ID:
            uname_str = f"@{html.escape(username)}" if username else "без username"
            what_str = "безлимит" if mode == "unlimited" else f"+{granted_amt} шт."
            try:
                await message.bot.send_message(
                    chat_id=OWNER_ID,
                    text=(
                        "⭐ <b>Покупка доп. функции за Telegram Stars!</b>\n\n"
                        f"👤 Пользователь: <code>{user_id}</code> ({uname_str})\n"
                        f"🧩 Функция: <b>{html.escape(meta['title'])}</b> ({what_str})\n"
                        f"💰 Оплачено: <b>{stars_paid} ⭐</b>\n"
                        f"🧾 Charge ID: <code>{html.escape(charge_id)}</code>"
                    ),
                )
            except Exception as e:
                logger.warning(f"Не удалось уведомить владельца о Stars-оплате доп. функции: {e}")
        return

    if len(parts) != 5 or parts[0] != "stars_conv" or not parts[3].isdigit():
        return

    count = max(1, int(parts[3]))
    ok, grant_msg = grant_quota_to_target(user_id, username, count, None)
    if not ok:
        logger.error(f"Не удалось начислить Stars-конвертации пользователю {user_id}: {grant_msg}")
        await message.answer(
            "⚠️ Оплата получена, но возникла ошибка при начислении. "
            f"Обратитесь в поддержку и передайте ID транзакции: <code>{html.escape(charge_id)}</code>",
            reply_markup=get_support_only_keyboard(),
        )
        return

    record_stars_payment(
        charge_id=charge_id or f"nocharge_{user_id}_{int(time.time())}",
        user_id=user_id,
        username=username,
        stars_paid=stars_paid,
        conversions_granted=count,
        payload=payload,
        kind="conversions",
    )

    rec = find_license_record(user_id=user_id, username=username)
    total_q = int((rec or {}).get("quota_remaining") or count)
    word = format_conversions_word(count)

    await state.clear()
    await enter_menu_mode(state)
    await message.answer(
        f"✅ <b>Оплата {stars_paid} ⭐ прошла успешно!</b>\n\n"
        f"Вам начислено: +<b>{count}</b> {word}.\n"
        f"🎟 Доступно сейчас: <b>{total_q} шт.</b> (бессрочно)\n\n"
        "Теперь вы можете пользоваться всеми функциями бота:",
        reply_markup=get_format_keyboard(user_id),
    )

    if user_id != OWNER_ID:
        uname_str = f"@{html.escape(username)}" if username else "без username"
        try:
            await message.bot.send_message(
                chat_id=OWNER_ID,
                text=(
                    "⭐ <b>Новая оплата Telegram Stars!</b>\n\n"
                    f"👤 Пользователь: <code>{user_id}</code> ({uname_str})\n"
                    f"💰 Оплачено: <b>{stars_paid} ⭐</b>\n"
                    f"🎟 Начислено конвертаций: +<b>{count}</b> шт.\n"
                    f"🧾 Charge ID: <code>{html.escape(charge_id)}</code>"
                ),
            )
        except Exception as e:
            logger.warning(f"Не удалось уведомить владельца о Stars-оплате: {e}")


def build_bot_passkeys_overview(user_id: int, username: Optional[str]) -> Tuple[str, InlineKeyboardMarkup]:
    pk_status = get_user_passkey_status(user_id, username)
    if not pk_status["eligible"]:
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="💬 Написать в поддержку", callback_data="open_support")],
                [InlineKeyboardButton(text="⬅️ В главное меню", callback_data="cancel_action")],
            ]
        )
        return (
            "🔑 <b>Ключи доступа (Passkey)</b>\n\n"
            "Ключ доступа (Passkey) в Telegram позволяет входить в аккаунт без ожидания SMS-кодов "
            "и кодов из других сессий, подтверждая вход биометрией (Face ID, отпечаток пальца) или PIN-кодом устройства.\n\n"
            f"🔒 <b>Доступ закрыт:</b> {html.escape(pk_status['denial_reason'])}"
        ), kb

    items = [serialize_passkey_item(r) for r in list_user_passkeys(user_id)]
    slots_used = pk_status["slots_used"]
    slots_limit = pk_status["slots_limit"]
    rows: List[List[InlineKeyboardButton]] = []
    if pk_status["can_create"]:
        rows.append(
            [InlineKeyboardButton(text="➕ Создать Passkey из TData / .session", callback_data="pk_create_prompt")]
        )
    for item in items:
        acc_label = item.get("phone") or (f"@{item['username']}" if item.get("username") else None) or f"ID {item.get('tg_user_id') or '?'}"
        rows.append(
            [InlineKeyboardButton(text=f"🔑 {acc_label} ({item['source']})", callback_data=f"pk_item:{item['id']}")]
        )
    if not pk_status["can_create"] and user_id != OWNER_ID:
        rows.append([InlineKeyboardButton(text="💬 Купить доп. слоты в поддержке", callback_data="open_support")])
    rows.append([InlineKeyboardButton(text="⬅️ В главное меню", callback_data="cancel_action")])

    upsell_note = ""
    if user_id != OWNER_ID:
        upsell_note = (
            "\n\n💡 <i>По стандарту в вашем тарифе доступен 1 слот для Ключа доступа. "
            "Если вам нужно создавать и хранить больше Ключей доступа — вы можете в любой момент "
            "докупить дополнительные слоты через службу поддержки.</i>"
        )

    text = (
        "🔑 <b>Ключи доступа (Passkey)</b>\n\n"
        "<b>Ключ доступа (Passkey) в Telegram</b> — способ входа в аккаунт без SMS и кодов из других сессий.\n"
        f"📊 Слоты: <b>{slots_used} / {slots_limit}</b> (создатель: <code>{user_id}</code>)\n\n"
        "⚠️ <b>Важное правило Telegram (24+ часов):</b>\n"
        "Создать Passkey можно только на сессии возрастом <b>более 24 часов</b>. "
        "Поэтому для создания Ключа доступа лучше загружать аккаунт через <b>TData (.zip)</b> или <b>.session + .json</b>."
        f"{upsell_note}"
    )
    return text, InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(F.data == "open_passkeys", StateFilter("*"))
async def process_open_passkeys(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    username = callback.from_user.username
    status, record = get_user_access_status(user_id, username)
    if status not in ("owner", "active"):
        await state.clear()
        await deny_access_callback(callback, status, record)
        return
    await cleanup_session(user_id)
    await enter_menu_mode(state)
    text, kb = build_bot_passkeys_overview(user_id, username)
    if callback.message.photo or callback.message.document:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        await callback.message.answer(text, reply_markup=kb)
    else:
        await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "pk_create_prompt", StateFilter("*"))
async def process_passkey_create_prompt(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    username = callback.from_user.username
    pk_status = get_user_passkey_status(user_id, username)
    if not pk_status["eligible"]:
        await callback.answer(pk_status["denial_reason"][:180], show_alert=True)
        return
    if not pk_status["can_create"]:
        await callback.answer(
            f"Достигнут лимит слотов ({pk_status['slots_used']}/{pk_status['slots_limit']}). Обратитесь в поддержку за доп. слотами.",
            show_alert=True,
        )
        return

    await state.set_state(PasskeyStates.waiting_for_files)
    await state.update_data(pk_pending_files=[], pk_temp_dir=f"/tmp/bot_pk_{user_id}_{int(time.time())}_{secrets.token_hex(3)}")
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад к ключам", callback_data="open_passkeys")],
            [InlineKeyboardButton(text="✖️ Отмена", callback_data="cancel_action")],
        ]
    )
    text = (
        "📥 <b>Создание Ключа доступа (Passkey)</b>\n\n"
        "Отправьте сюда архив <b>TData (.zip)</b> или файл <b>.session</b> (можно вместе с <b>.json</b> или в ZIP-архиве).\n\n"
        "⚠️ <i>Напоминание: возраст сессии должен быть больше 24 часов, иначе Telegram отклонит регистрацию Passkey.</i>"
    )
    if callback.message.photo or callback.message.document:
        await callback.message.answer(text, reply_markup=kb)
    else:
        await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()


@router.message(PasskeyStates.waiting_for_files)
async def process_passkey_files_upload(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    username = message.from_user.username
    pk_status = get_user_passkey_status(user_id, username)
    if not pk_status["eligible"] or not pk_status["can_create"]:
        await enter_menu_mode(state)
        text, kb = build_bot_passkeys_overview(user_id, username)
        await message.answer(text, reply_markup=kb)
        return

    if not message.document:
        await message.answer(
            "📎 Отправьте файл документом: <code>TData (.zip)</code> либо <code>.session</code> (+ <code>.json</code>).",
            reply_markup=get_cancel_keyboard(),
        )
        return

    fname = os.path.basename(message.document.file_name or "file.bin")
    low = fname.lower()
    if not (low.endswith(".zip") or low.endswith(".session") or low.endswith(".json")):
        await message.answer("⚠️ Поддерживаются только файлы <code>.zip</code>, <code>.session</code> и <code>.json</code>.")
        return

    data = await state.get_data()
    work_dir = str(data.get("pk_temp_dir") or f"/tmp/bot_pk_{user_id}_{int(time.time())}_{secrets.token_hex(3)}")
    os.makedirs(work_dir, exist_ok=True)
    dst = os.path.join(work_dir, fname)
    await message.bot.download(message.document, destination=dst)

    pending: List[str] = list(data.get("pk_pending_files") or [])
    if dst not in pending:
        pending.append(dst)
    await state.update_data(pk_pending_files=pending, pk_temp_dir=work_dir)

    has_zip = any(p.lower().endswith(".zip") for p in pending)
    has_session = any(p.lower().endswith(".session") for p in pending)
    if not has_zip and not has_session:
        await message.answer("✅ Файл <code>.json</code> получен! Теперь отправьте файл <code>.session</code>.")
        return

    mode = "session" if has_session else "tdata"
    if has_zip and not has_session:
        # Check if ZIP contains .session instead of tdata
        try:
            with zipfile.ZipFile(next(p for p in pending if p.lower().endswith(".zip")), "r") as zf:
                names = [n.lower() for n in zf.namelist()]
                if any(n.endswith(".session") for n in names) and not any("key_data" in n for n in names):
                    mode = "session"
        except Exception:
            pass

    wait_msg = await message.answer("⏳ Подключаюсь к Telegram и регистрирую Ключ доступа (Passkey)...")
    try:
        created_pk = await create_passkey_from_uploaded_files(
            user_id,
            username,
            mode,
            pending,
            work_dir,
            account_index=0,
        )
        await enter_menu_mode(state)
        acc_label = created_pk.get("phone") or (f"@{created_pk['username']}" if created_pk.get("username") else None) or f"ID {created_pk.get('tg_user_id') or '?'}"
        await wait_msg.edit_text(
            f"✅ <b>Ключ доступа (Passkey) создан и сохранён!</b>\n\n"
            f"👤 Аккаунт: <code>{html.escape(str(acc_label))}</code>\n"
            f"🪪 Создатель: <code>{user_id}</code>\n"
            f"📂 Теперь вы можете получить <code>TData</code> или <code>.session + .json</code> прямо из списка ниже.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="📁 Получить TData", callback_data=f"pk_export_tdata:{created_pk['id']}")],
                    [InlineKeyboardButton(text="📄 Получить .session + .json", callback_data=f"pk_export_session:{created_pk['id']}")],
                    [InlineKeyboardButton(text="🔑 К списку ключей", callback_data="open_passkeys")],
                ]
            ),
        )
    except Exception as e:
        await enter_menu_mode(state)
        await wait_msg.edit_text(
            f"❌ <b>Не удалось создать Passkey:</b>\n<code>{html.escape(str(e))}</code>",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="🔁 Попробовать ещё раз", callback_data="pk_create_prompt")],
                    [InlineKeyboardButton(text="🔑 К ключам доступа", callback_data="open_passkeys")],
                ]
            ),
        )
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


@router.callback_query(F.data.startswith("pk_item:"), StateFilter("*"))
async def process_passkey_item(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    username = callback.from_user.username
    pk_id = callback.data.split(":", 1)[1]
    pk = load_user_passkey(user_id, pk_id)
    if not pk:
        await callback.answer("Ключ доступа не найден.", show_alert=True)
        return
    item = serialize_passkey_item(pk)
    acc_label = item.get("phone") or (f"@{item['username']}" if item.get("username") else None) or f"ID {item.get('tg_user_id') or '?'}"
    created_str = format_timestamp(item["created_at"]) if item.get("created_at") else "—"
    last_used_str = format_timestamp(item["last_used_at"]) if item.get("last_used_at") else "ещё не использовался"

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📁 Создать TData (.zip)", callback_data=f"pk_export_tdata:{pk_id}")],
            [InlineKeyboardButton(text="📄 Создать .session + .json", callback_data=f"pk_export_session:{pk_id}")],
            [InlineKeyboardButton(text="🗑 Удалить Ключ доступа", callback_data=f"pk_delete:{pk_id}")],
            [InlineKeyboardButton(text="⬅️ Назад к списку", callback_data="open_passkeys")],
        ]
    )
    text = (
        f"🔑 <b>Ключ доступа: {html.escape(str(acc_label))}</b>\n\n"
        f"🪪 Привязан к создателю: <code>{item['creator_user_id']}</code>\n"
        f"📲 TG User ID: <code>{item.get('tg_user_id') or '—'}</code>\n"
        f"🧩 Источник: <code>{html.escape(item['source'])}</code>\n"
        f"📅 Создан: <code>{created_str}</code>\n"
        f"⏱ Последний вход: <code>{last_used_str}</code>\n\n"
        "Выберите действие:"
    )
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith(("pk_export_tdata:", "pk_export_session:")), StateFilter("*"))
async def process_passkey_export(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    username = callback.from_user.username
    action, pk_id = callback.data.split(":", 1)
    fmt = "tdata" if action == "pk_export_tdata" else "session"
    touch_online_user(user_id, username, surface="bot", action="создаёт TData / сессию", is_creating_tdata=True)
    await callback.answer("⏳ Вхожу по Passkey...")
    wait_msg = await callback.message.answer("⏳ Выполняю вход по Ключу доступа (Passkey) и собираю файлы...")
    try:
        res = await export_artifacts_from_passkey(user_id, username, pk_id, fmt)
        for art in res.get("artifacts", []):
            tok = art["token"]
            meta = webapp_downloads.get(tok)
            if meta and os.path.exists(meta["file_path"]):
                await callback.message.answer_document(
                    document=FSInputFile(meta["file_path"], filename=meta["filename"]),
                    caption=f"🔑 Сессия по Passkey ({html.escape(res['phone_label'])})",
                )
        await wait_msg.edit_text(
            f"✅ <b>Готово!</b> Файлы <code>{'TData' if fmt == 'tdata' else '.session + .json'}</code> для <code>{html.escape(res['phone_label'])}</code> отправлены.",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text="🔑 К ключам доступа", callback_data="open_passkeys")]]
            ),
        )
    except Exception as e:
        await wait_msg.edit_text(
            f"❌ <b>Ошибка входа по Passkey:</b>\n<code>{html.escape(str(e))}</code>",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад к ключу", callback_data=f"pk_item:{pk_id}")]]
            ),
        )


@router.callback_query(F.data.startswith("pk_delete:"), StateFilter("*"))
async def process_passkey_delete_confirm(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    pk_id = callback.data.split(":", 1)[1]
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Да, удалить навсегда", callback_data=f"pk_delete_do:{pk_id}")],
            [InlineKeyboardButton(text="⬅️ Отмена", callback_data=f"pk_item:{pk_id}")],
        ]
    )
    await callback.message.edit_text(
        "⚠️ <b>Удалить выбранный Ключ доступа?</b>\n\nЛокальный приватный ключ будет безвозвратно удалён из вашего хранилища.",
        reply_markup=kb,
    )
    await callback.answer()


@router.callback_query(F.data.startswith("pk_delete_do:"), StateFilter("*"))
async def process_passkey_delete_do(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    username = callback.from_user.username
    pk_id = callback.data.split(":", 1)[1]
    deleted = delete_user_passkey(user_id, pk_id)
    await callback.answer("🗑 Ключ удалён" if deleted else "Ключ не найден")
    text, kb = build_bot_passkeys_overview(user_id, username)
    await callback.message.edit_text(text, reply_markup=kb)


@router.callback_query(
    StateFilter(None, AuthStates.choosing_format),
    F.data == "open_create_session",
)
async def process_open_create_session(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    username = callback.from_user.username
    status, record = get_user_access_status(user_id, username)
    if status not in ("owner", "active"):
        await state.clear()
        await deny_access_callback(callback, status, record)
        return

    await cleanup_session(user_id)
    await enter_menu_mode(state)
    data = await state.get_data()
    auto_pk = bool(data.get("auto_passkey", False))
    pk_status = get_user_passkey_status(user_id, username)
    if not pk_status.get("can_create"):
        auto_pk = False
        await state.update_data(auto_passkey=False)
    pk_note = (
        "\n⚠️ <i>Для авто-создания Passkey при входе сессия должна быть старше 24 часов; иначе лучше загрузить TData / .session + .json в разделе «Ключи доступа».</i>"
        if auto_pk
        else ""
    )
    text = (
        "🔐 <b>Получение сессии Telegram</b>\n\n"
        f"🌐 Прокси: {get_proxy_status_label(user_id)}"
        f"{pk_note}\n\n"
        "Выберите нужный формат вывода:"
    )
    kb = get_session_formats_keyboard(user_id, username, auto_passkey=auto_pk)
    if callback.message.photo or callback.message.document:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        await callback.message.answer(text, reply_markup=kb)
    else:
        await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(
    StateFilter(None, AuthStates.choosing_format),
    F.data == "toggle_bot_auto_passkey",
)
async def process_toggle_bot_auto_passkey(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    username = callback.from_user.username
    pk_status = get_user_passkey_status(user_id, username)
    if not pk_status.get("eligible"):
        await callback.answer(pk_status["denial_reason"][:180], show_alert=True)
        return
    data = await state.get_data()
    cur = bool(data.get("auto_passkey", False))
    new_val = not cur
    if new_val and not pk_status.get("can_create"):
        await callback.answer("Нет свободных слотов Passkey. Докупите слоты в поддержке.", show_alert=True)
        return
    await state.update_data(auto_passkey=new_val)
    pk_note = (
        "\n⚠️ <i>Для авто-создания Passkey при входе сессия должна быть старше 24 часов; иначе лучше загрузить TData / .session + .json в разделе «Ключи доступа».</i>"
        if new_val
        else ""
    )
    text = (
        "🔐 <b>Получение сессии Telegram</b>\n\n"
        f"🌐 Прокси: {get_proxy_status_label(user_id)}"
        f"{pk_note}\n\n"
        "Выберите нужный формат вывода:"
    )
    kb = get_session_formats_keyboard(user_id, username, auto_passkey=new_val)
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer("🗝 Авто-Passkey включён" if new_val else "🗝 Авто-Passkey выключен")


@router.callback_query(F.data == "open_settings_hub", StateFilter("*"))
async def process_open_settings_hub(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(user_id)
        await deny_access_callback(callback, status, record)
        return

    await cleanup_session(user_id)
    await enter_menu_mode(state)
    text = (
        "⚙️ <b>Настройки и поддержка</b>\n\n"
        f"🌐 Прокси: {get_proxy_status_label(user_id)}\n\n"
        "Выберите действие:"
    )
    kb = get_settings_hub_keyboard()
    if callback.message.photo or callback.message.document:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        await callback.message.answer(text, reply_markup=kb)
    else:
        await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()


def build_proxy_menu_text(user_id: int) -> str:
    url, _pdict, mode, pub, enabled = resolve_user_proxy_config(user_id)
    active_pub_list = get_active_public_proxies()
    if mode == "public" and pub:
        geo = format_proxy_geo_display(pub.get("url"), pub)
        pub_disp = html.escape(geo["display_label"] or "Публичный прокси")
        status_line = (
            "🟢 Включён (используется для входов и проверок)"
            if enabled
            else "⏸ Отключён или снят админом (используется режим сервера)"
        )
        personal_block = (
            f"📌 <b>Текущий прокси:</b> {pub_disp}\n"
            f"⚙️ <b>Статус:</b> {status_line}\n"
        )
    elif mode == "personal" and url:
        geo = format_proxy_geo_display(url, get_user_proxy_record(user_id))
        pers_disp = html.escape(geo["display_label"] or mask_proxy_url(url))
        status_line = (
            "🟢 Включён (используется для входов и проверок)"
            if enabled
            else "⏸ Отключён (используется режим сервера)"
        )
        personal_block = (
            f"📌 <b>Текущий прокси:</b> {pers_disp}\n"
            f"⚙️ <b>Статус:</b> {status_line}\n"
        )
    else:
        server_fallback = "серверный PROXY_URL" if PROXY_URL else "прямое подключение сервера"
        personal_block = (
            "📌 <b>Текущий прокси:</b> <i>не задан</i>\n"
            f"⚙️ <b>Режим сейчас:</b> используется {server_fallback}\n"
        )

    pub_hint = ""
    if active_pub_list:
        pub_hint = (
            f"\n🌐 <b>Доступны публичные прокси от админа ({len(active_pub_list)}):</b> "
            "можно выбрать любой кнопкой ниже в 1 клик.\n"
        )
    return (
        "🌐 <b>Настройки прокси</b>\n\n"
        f"{personal_block}"
        f"{pub_hint}\n"
        "Поддерживаются протоколы <code>SOCKS5</code>, <code>SOCKS4</code> и <code>HTTP</code>.\n"
        "Если прокси включён, все запросы кода, QR-входы, проверки и конвертации идут через выбранный IP."
    )


def _get_proxy_kb_for_user(user_id: int, page: int = 0) -> InlineKeyboardMarkup:
    url, _pdict, mode, pub, enabled = resolve_user_proxy_config(user_id)
    has_proxy = mode in ("personal", "public") and bool(url)
    is_public = mode == "public"
    active_pub_id = str(pub.get("id")) if pub else None
    return get_proxy_keyboard(
        has_proxy=has_proxy,
        enabled=enabled,
        is_public=is_public,
        public_proxies=get_active_public_proxies(),
        active_public_id=active_pub_id,
        page=page,
    )


async def show_proxy_settings(
    target_message: Message, state: FSMContext, user_id: int, edit: bool = False, page: int = 0
) -> None:
    await enter_menu_mode(state)
    await enrich_proxies_country_metadata(user_id=user_id, timeout_sec=2.5)
    text = build_proxy_menu_text(user_id)
    kb = _get_proxy_kb_for_user(user_id, page=page)
    if edit:
        try:
            await target_message.edit_text(text, reply_markup=kb)
            return
        except Exception:
            pass
    await target_message.answer(text, reply_markup=kb)


@router.message(Command("proxy"), StateFilter("*"))
async def cmd_proxy(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    status, record = get_user_access_status(user_id, message.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(user_id)
        await deny_access_message(message, status, record)
        return
    await cleanup_session(user_id)
    await show_proxy_settings(message, state, user_id, edit=False)


@router.callback_query(F.data == "open_proxy_settings", StateFilter("*"))
async def process_open_proxy_settings(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await cleanup_session(user_id)
        await deny_access_callback(callback, status, record)
        return

    await cleanup_session(user_id)
    is_media = bool(callback.message.photo or callback.message.document)
    if is_media:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
    await show_proxy_settings(callback.message, state, user_id, edit=not is_media)
    await callback.answer()


@router.callback_query(F.data == "proxy_set", StateFilter("*"))
async def process_proxy_set_start(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await deny_access_callback(callback, status, record)
        return

    await state.set_state(ProxyStates.waiting_for_proxy)
    text = (
        "✏️ <b>Установка персонального прокси</b>\n\n"
        "Отправьте данные прокси в одном из форматов:\n"
        "• <code>socks5://логин:пароль@ip:порт</code>\n"
        "• <code>socks5://ip:порт</code>\n"
        "• <code>http://логин:пароль@ip:порт</code>\n"
        "• <code>ip:порт:логин:пароль</code> или <code>ip:порт</code> (по умолчанию SOCKS5)"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Назад к прокси", callback_data="open_proxy_settings")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_action")],
        ]
    )
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@router.message(ProxyStates.waiting_for_proxy)
async def process_proxy_input(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    status, record = get_user_access_status(user_id, message.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await deny_access_message(message, status, record)
        return

    norm_url, proxy_dict = parse_proxy_string(message.text or "")
    if not norm_url or not proxy_dict:
        await message.answer(
            "⚠️ Не удалось распознать прокси.\n\n"
            "Примеры корректного формата:\n"
            "• <code>socks5://user:pass@1.2.3.4:1080</code>\n"
            "• <code>http://user:pass@1.2.3.4:8080</code>\n"
            "• <code>1.2.3.4:1080:user:pass</code>",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(text="⬅️ Назад к прокси", callback_data="open_proxy_settings")]
                ]
            ),
        )
        return

    user_proxies_db[str(user_id)] = {
        "mode": "personal",
        "url": norm_url,
        "enabled": True,
        "updated_at": time.time(),
    }
    save_proxies_db()

    try:
        await message.delete()
    except Exception:
        pass

    await enrich_proxies_country_metadata(user_id=user_id, timeout_sec=2.5)
    await enter_menu_mode(state)
    pers_geo = format_proxy_geo_display(norm_url, user_proxies_db.get(str(user_id)))
    await message.answer(
        f"✅ Персональный прокси сохранён и включён:\n<b>{html.escape(pers_geo['display_label'] or '')}</b>\n\n"
        + build_proxy_menu_text(user_id),
        reply_markup=_get_proxy_kb_for_user(user_id),
    )


@router.callback_query(F.data.startswith("proxy_pub_page:"), StateFilter("*"))
async def process_proxy_pub_page(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await deny_access_callback(callback, status, record)
        return
    raw_page = callback.data.split(":", 1)[1]
    page = int(raw_page) if raw_page.isdigit() else 0
    await show_proxy_settings(callback.message, state, user_id, edit=True, page=page)
    await callback.answer()


@router.callback_query(F.data.startswith("proxy_use_public:"), StateFilter("*"))
async def process_proxy_use_public(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await deny_access_callback(callback, status, record)
        return

    parts = callback.data.split(":")
    pub_id = parts[1] if len(parts) > 1 else ""
    page = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
    pub = find_public_proxy(pub_id)
    if not pub or not pub.get("enabled", True):
        await callback.answer("⚠️ Этот публичный прокси недоступен.", show_alert=True)
        await show_proxy_settings(callback.message, state, user_id, edit=True, page=page)
        return

    prev = user_proxies_db.get(str(user_id)) or {}
    entry: Dict[str, Any] = {
        "mode": "public",
        "public_id": pub_id,
        "enabled": True,
        "updated_at": time.time(),
    }
    if isinstance(prev.get("url"), str):
        entry["url"] = prev["url"]
    if prev.get("country_code"):
        entry["country_code"] = prev["country_code"]
    if prev.get("external_ip"):
        entry["external_ip"] = prev["external_ip"]
    user_proxies_db[str(user_id)] = entry
    save_proxies_db()

    await show_proxy_settings(callback.message, state, user_id, edit=True, page=page)
    geo = format_proxy_geo_display(pub.get("url"), pub)
    await callback.answer(f"🌐 Выбран: {geo['display_label']}")


@router.callback_query(F.data == "proxy_toggle", StateFilter("*"))
async def process_proxy_toggle(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await deny_access_callback(callback, status, record)
        return

    rec = get_user_proxy_record(user_id)
    if not rec or (not rec.get("url") and not rec.get("public_id")):
        await callback.answer("⚠️ Прокси не задан.", show_alert=True)
        await show_proxy_settings(callback.message, state, user_id, edit=True)
        return

    if str(rec.get("mode") or "") == "public":
        pub = find_public_proxy(rec.get("public_id"))
        if not pub or not pub.get("enabled", True):
            await callback.answer("⚠️ Этот публичный прокси отключён или удалён администратором.", show_alert=True)
            await show_proxy_settings(callback.message, state, user_id, edit=True)
            return

    rec["enabled"] = not bool(rec.get("enabled", True))
    rec["updated_at"] = time.time()
    save_proxies_db()
    await show_proxy_settings(callback.message, state, user_id, edit=True)
    await callback.answer("Прокси включён" if rec["enabled"] else "Прокси отключён")


@router.callback_query(F.data == "proxy_delete", StateFilter("*"))
async def process_proxy_delete(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await deny_access_callback(callback, status, record)
        return

    rec = get_user_proxy_record(user_id)
    removed = None
    if rec and rec.get("mode") == "public" and rec.get("url"):
        rec["mode"] = "personal"
        rec.pop("public_id", None)
        rec["enabled"] = False
        rec["updated_at"] = time.time()
        save_proxies_db()
        removed = rec
    else:
        removed = user_proxies_db.pop(str(user_id), None)
        if removed is not None:
            save_proxies_db()
    await show_proxy_settings(callback.message, state, user_id, edit=True)
    await callback.answer("🗑 Прокси удалён" if removed else "Прокси не найден")


@router.callback_query(F.data == "proxy_test", StateFilter("*"))
async def process_proxy_test(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await deny_access_callback(callback, status, record)
        return

    url, _pdict, mode, pub, _enabled = resolve_user_proxy_config(user_id)
    if mode not in ("personal", "public") or not url:
        await callback.answer("⚠️ Сначала добавьте или выберите прокси.", show_alert=True)
        return
    if mode == "public" and pub and not pub.get("enabled", True):
        await callback.answer("⚠️ Этот публичный прокси отключён администратором.", show_alert=True)
        return

    _, proxy_dict = parse_proxy_string(url)
    if not proxy_dict:
        await callback.answer("⚠️ Некорректная конфигурация прокси.", show_alert=True)
        return

    await callback.answer("🧪 Проверяю соединение...")
    ok, result_text = await test_proxy_connection(proxy_dict, timeout=8.0)
    if ok:
        ext_ip = extract_tested_ip_from_detail(result_text)
        if ext_ip:
            cc = await lookup_ip_country_code(ext_ip)
            if mode == "public" and pub:
                pub["external_ip"] = ext_ip
                if cc:
                    pub["country_code"] = cc
                save_public_proxies_db()
            elif mode == "personal":
                rec = get_user_proxy_record(user_id)
                if rec is not None:
                    rec["external_ip"] = ext_ip
                    if cc:
                        rec["country_code"] = cc
                    save_proxies_db()
    await enrich_proxies_country_metadata(user_id=user_id, timeout_sec=2.0)
    await enter_menu_mode(state)
    kb = _get_proxy_kb_for_user(user_id)
    full_text = f"{result_text}\n\n{build_proxy_menu_text(user_id)}"
    try:
        await callback.message.edit_text(full_text, reply_markup=kb)
    except Exception:
        await callback.message.answer(full_text, reply_markup=kb)


@router.callback_query(
    StateFilter(None, AuthStates.choosing_format),
    F.data.in_(("fmt_tdata", "fmt_session", "fmt_string", "fmt_both")),
)
async def process_format_choice(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return

    user_id = callback.from_user.id
    status, record = get_user_access_status(user_id, callback.from_user.username)
    if status not in ("owner", "active"):
        await state.clear()
        await deny_access_callback(callback, status, record)
        return

    chosen_format = callback.data.replace("fmt_", "")
    await state.update_data(chosen_format=chosen_format)
    await state.set_state(AuthStates.waiting_for_phone)

    format_names = {
        "tdata": "📁 TDATA",
        "session": "📄 .session + .json",
        "string": "🔑 StringSession (Telethon / Pyrogram)",
        "both": "📦 Все форматы (TData + .session + StringSession)",
    }

    st_data = await state.get_data()
    auto_pk_on = bool(st_data.get("auto_passkey", False))
    pk_warn = (
        "\n🗝 <b>Авто-Passkey: Включён</b> — <i>учтите, что Telegram разрешает создать Passkey только на сессии старше 24 часов; "
        "при свежем входе по номеру лучше загружать аккаунт через TData или .session + .json в «🔑 Ключи доступа».</i>"
        if auto_pk_on
        else ""
    )

    has_proxy = get_telethon_proxy(user_id) is not None
    proxy_warn = (
        ""
        if has_proxy
        else "\n🛡 <i>Совет от заморозки: перед входом включите прокси страны номера (🌐 Прокси в меню), иначе вход идёт с общего IP сервера.</i>"
    )
    text = (
        f"Выбран формат: <b>{format_names[chosen_format]}</b>\n"
        f"🌐 Прокси: {get_proxy_status_label(user_id)}"
        f"{pk_warn}"
        f"{proxy_warn}\n\n"
        "<b>Шаг 1 из 3:</b> Введите номер телефона в международном формате "
        "(например: <code>+77051234567</code>, <code>+79991234567</code>, <code>+14155552671</code>)\n"
        "или нажмите кнопку ниже для <b>входа по QR-коду</b>:"
    )

    if callback.message.photo or callback.message.document:
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.answer(text, reply_markup=get_phone_keyboard())
    else:
        await callback.message.edit_text(text, reply_markup=get_phone_keyboard())

    await callback.answer()


# --- КОНВЕРТЕР ФАЙЛОВ (.session + .json <-> TData) ---


_TDATA_SKIP_CACHE_DIRS = {
    "user_data",
    "user_data#2",
    "user_data#3",
    "user_data#4",
    "user_data#5",
    "user_data#6",
    "emoji",
    "dumps",
    "temp",
    "webview",
    "tdummy",
    "cache",
    "media_cache",
    "dictionaries",
    "logs",
    "tupdates",
    "updates",
    "tdownloads",
    "downloads",
    "wallpapers",
    "themes",
}

_TDATA_LOAD_ERROR_MSG = (
    "Не удалось загрузить аккаунт из TData: возможно, на TData установлен "
    "локальный код-пароль, архив повреждён или внутри нет активной сессии."
)

_TDATA_MAX_AUTH_FILE_SIZE = 5 * 1024 * 1024  # 5 MB per file inside tdata
_TG_DC_IPV4 = {
    1: "149.154.175.53",
    2: "149.154.167.51",
    3: "149.154.175.100",
    4: "149.154.167.91",
    5: "91.108.56.130",
}


class TDataPasscodeRequiredError(ValueError):
    """TData содержит файлы ключей, но для расшифровки требуется локальный код-пароль."""


def _has_tdata_key_file(tdata_dir: str) -> bool:
    """Проверяет наличие key_datas / key_data (или key_data*) в каталоге TData."""
    try:
        for name in os.listdir(tdata_dir):
            low = name.lower()
            if low in ("key_datas", "key_data") or low.startswith("key_data"):
                if os.path.isfile(os.path.join(tdata_dir, name)):
                    return True
    except OSError:
        pass
    return False


def load_tdesktop_with_passcode(tdata_dir: str, passcode: Optional[str] = None) -> Any:
    """Единая загрузка TDesktop с поддержкой локального код-пароля и перехватом BaseException."""
    clean_pass = str(passcode or "")
    tdesk: Any = None
    try:
        try:
            tdesk = TDesktop(tdata_dir, passcode=clean_pass or None)
        except TypeError:
            tdesk = TDesktop(tdata_dir)
    except (asyncio.CancelledError, KeyboardInterrupt, SystemExit):
        raise
    except BaseException as exc:
        logger.warning(
            f"Ошибка TDesktop({tdata_dir}) [passcode={'yes' if clean_pass else 'no'}]: "
            f"{type(exc).__name__}: {exc}"
        )

    is_loaded = False
    if tdesk is not None:
        try:
            is_loaded = bool(tdesk.isLoaded() and getattr(tdesk, "accounts", None))
        except (asyncio.CancelledError, KeyboardInterrupt, SystemExit):
            raise
        except BaseException as exc:
            logger.warning(f"Ошибка проверки tdesk.isLoaded() ({tdata_dir}): {type(exc).__name__}: {exc}")
            is_loaded = False

    if is_loaded:
        return tdesk

    if not clean_pass and _has_tdata_key_file(tdata_dir):
        raise TDataPasscodeRequiredError("Требуется локальный код-пароль TData")
    if clean_pass:
        raise ValueError("Неверный локальный код-пароль от TData или архив повреждён") from None
    raise ValueError(_TDATA_LOAD_ERROR_MSG) from None


def _load_tdesktop_safe(tdata_dir: str, passcode: Optional[str] = None) -> Any:
    """Обратно-совместимая обёртка над load_tdesktop_with_passcode."""
    return load_tdesktop_with_passcode(tdata_dir, passcode=passcode)


def _is_tdata_cache_dir_name(name: str) -> bool:
    low = name.lower()
    return (
        low in _TDATA_SKIP_CACHE_DIRS
        or low.startswith("user_data")
        or low.startswith("media_cache")
        or low.startswith("cache")
    )


def _find_tdata_zip_prefix(infolist: List[zipfile.ZipInfo]) -> Optional[Tuple[str, ...]]:
    """Определяет префикс каталога tdata (или папки с key_datas) внутри zip без распаковки."""
    tdata_prefixes: List[Tuple[int, Tuple[str, ...]]] = []
    key_prefixes: List[Tuple[int, Tuple[str, ...]]] = []
    for info in infolist:
        norm = info.filename.replace("\\", "/")
        if not norm or norm.startswith("__MACOSX/"):
            continue
        parts = [p for p in norm.split("/") if p]
        if not parts or ".." in parts:
            continue
        if any(_is_tdata_cache_dir_name(p) for p in parts[:-1]):
            continue
        for idx, seg in enumerate(parts):
            if seg.lower() == "tdata" and (idx < len(parts) - 1 or info.is_dir()):
                pref = tuple(parts[: idx + 1])
                tdata_prefixes.append((len(pref), pref))
                break
        if not info.is_dir() and parts[-1].lower().startswith("key_data"):
            pref = tuple(parts[:-1])
            key_prefixes.append((len(pref), pref))
    if tdata_prefixes:
        tdata_prefixes.sort(key=lambda x: x[0])
        return tdata_prefixes[0][1]
    if key_prefixes:
        key_prefixes.sort(key=lambda x: x[0])
        return key_prefixes[0][1]
    return None


def _is_needed_tdata_entry(
    parts: List[str],
    is_dir: bool,
    file_size: int,
    tdata_prefix: Optional[Tuple[str, ...]],
) -> bool:
    """Blacklist-фильтр: пропускаем все файлы и папки внутри tdata (до 5 МБ), кроме кэша и log.txt."""
    if tdata_prefix is not None:
        plen = len(tdata_prefix)
        if plen > 0:
            if len(parts) < plen or tuple(parts[:plen]) != tdata_prefix:
                return False
            rel = parts[plen:]
        else:
            rel = parts
    else:
        rel = parts

    if not rel:
        return is_dir

    # Пропускаем любые вложенные кэш-папки (user_data*, emoji, cache*, media_cache*, webview, dumps и т.п.)
    if any(_is_tdata_cache_dir_name(seg) for seg in rel):
        return False

    if is_dir:
        return True

    if rel[-1].lower() == "log.txt":
        return False

    return file_size <= _TDATA_MAX_AUTH_FILE_SIZE


def _write_sqlite_session_from_tdesktop_acc(acc: Any, session_base: str) -> bool:
    """Записывает Telethon SQLite .session напрямую из аккаунта TDesktop без сети и зависаний."""
    try:
        from telethon.crypto import AuthKey as _TelethonAuthKey

        dc_raw = getattr(acc, "MainDcId", None)
        if dc_raw is None:
            dc_raw = getattr(acc, "mainDcId", None)
        dc_id = int(dc_raw)
        if dc_id not in _TG_DC_IPV4:
            return False

        auth_key_obj = getattr(acc, "authKey", None)
        auth_bytes = getattr(auth_key_obj, "key", None)
        if not isinstance(auth_bytes, (bytes, bytearray)) or len(auth_bytes) != 256:
            return False

        sess = SQLiteSession(session_base)
        try:
            sess.set_dc(dc_id, _TG_DC_IPV4[dc_id], 443)
            sess.auth_key = _TelethonAuthKey(bytes(auth_bytes))
            sess.save()
        finally:
            try:
                sess.close()
            except Exception:
                pass
        return True
    except Exception as direct_err:
        logger.debug(f"Прямая запись SQLiteSession из TDesktop не удалась: {direct_err}")
        return False


def safe_extract_zip(
    zip_path: str,
    dest_dir: str,
    max_total_size: int = 300 * 1024 * 1024,
    skip_tdata_cache: bool = False,
) -> None:
    """Безопасно распаковывает .zip архив, защищая от Zip Slip и zip-бомб.

    При skip_tdata_cache=True применяет строгий allowlist файлов авторизации TData,
    чтобы архивы с любым размером user_data, emoji, dictionaries и кэша распаковывались
    за доли секунды без необходимости что-либо удалять вручную.
    """
    os.makedirs(dest_dir, exist_ok=True)
    dest_abs = os.path.abspath(dest_dir)
    total_size = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = zf.infolist()
        tdata_prefix = _find_tdata_zip_prefix(infos) if skip_tdata_cache else None

        for info in infos:
            normalized_name = info.filename.replace("\\", "/")
            if not normalized_name or normalized_name.startswith("__MACOSX/"):
                continue

            parts = [p for p in normalized_name.split("/") if p]
            if not parts or ".." in parts:
                continue

            if skip_tdata_cache:
                if not _is_needed_tdata_entry(parts, info.is_dir(), info.file_size, tdata_prefix):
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

        # Fallback: если строгий фильтр не извлёк ни одного key_datas, распакуем без allowlist,
        # пропуская только известные кэш-каталоги (на случай нестандартной вложенности).
        if skip_tdata_cache and total_size == 0:
            for info in infos:
                normalized_name = info.filename.replace("\\", "/")
                if not normalized_name or normalized_name.startswith("__MACOSX/"):
                    continue
                parts = [p for p in normalized_name.split("/") if p]
                if not parts or ".." in parts:
                    continue
                if any(_is_tdata_cache_dir_name(p) for p in parts):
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

    for current_root, _, files in os.walk(root_dir):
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
    _, api_params = create_api_profile("desktop")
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
    session_path: str,
    json_path: Optional[str],
    work_dir: str,
    user_id: Optional[int] = None,
) -> Tuple[str, str]:
    """
    Конвертирует .session (+ опциональный .json) в архив tdata.zip.
    Не блокирует event loop; при таймауте/недоступности Telegram и наличии валидного
    auth_key + dc_id + user_id собирает TData локально без зависания.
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

    # Читаем локальные dc_id и auth_key для резервной оффлайн-сборки, если Telegram/прокси зависнет
    local_dc_id = 0
    local_auth_key = b""
    local_uid: Optional[int] = None
    if json_data:
        if json_data.get("phone"):
            base_name = str(json_data["phone"]).lstrip("+") or base_name
        if json_data.get("user_id"):
            try:
                parsed_uid = int(json_data["user_id"])
                if parsed_uid > 0:
                    local_uid = parsed_uid
            except (TypeError, ValueError):
                pass
    try:
        tmp_sess = SQLiteSession(session_base)
        try:
            local_dc_id = int(getattr(tmp_sess, "dc_id", 0) or 0)
            ak_obj = getattr(tmp_sess, "auth_key", None)
            local_auth_key = bytes(getattr(ak_obj, "key", b"") or b"") if ak_obj is not None else b""
        finally:
            if hasattr(tmp_sess, "close"):
                tmp_sess.close()
    except Exception as ls_err:
        logger.debug(f"Не удалось прочитать локальный SQLiteSession ({session_base}): {ls_err}")

    out_dir = os.path.join(work_dir, f"out_{base_name}_{int(time.time())}")
    os.makedirs(out_dir, exist_ok=True)
    tdata_dir = os.path.join(out_dir, "tdata")

    def _try_offline_build(reason: str) -> bool:
        if local_dc_id not in (1, 2, 3, 4, 5) or len(local_auth_key) != 256 or not local_uid:
            return False
        logger.warning(
            f"Онлайн-конвертация .session->tdata не удалась ({reason}); "
            f"перехожу на оффлайн-сборку TData (dc={local_dc_id}, uid={local_uid})."
        )
        ok_fb = _build_tdata_manual_fallback(tdata_dir, local_dc_id, local_uid, local_auth_key, api_params)
        if not ok_fb:
            return False
        check_fb = verify_saved_tdata_dir(tdata_dir, local_dc_id, local_uid, local_auth_key)
        return bool(check_fb.get("ok"))

    client = build_telethon_client(
        session_base,
        api_params,
        proxy_cfg=get_telethon_proxy(user_id),
        timeout=8.0,
    )
    online_ok = False
    online_err: Optional[Exception] = None
    try:
        async def _convert_online() -> Tuple[str, str]:
            nonlocal base_name, out_dir, tdata_dir
            await client.connect()
            if not await client.is_user_authorized():
                raise ValueError("Сессия не авторизована или аннулирована Telegram.")

            me = None
            try:
                me = await asyncio.wait_for(client.get_me(), timeout=8.0)
                if me and getattr(me, "phone", None):
                    base_name = str(me.phone).lstrip("+") or base_name
            except Exception:
                pass

            out_dir = os.path.join(work_dir, f"out_{base_name}_{int(time.time())}")
            os.makedirs(out_dir, exist_ok=True)
            tdata_dir = os.path.join(out_dir, "tdata")

            two_fa_val = (
                str(json_data.get("twoFA") or json_data.get("twofa") or "").strip() or None
                if isinstance(json_data, dict)
                else None
            )
            await export_verified_tdata_from_client(
                client,
                tdata_dir,
                api_params=api_params,
                me=me,
                two_fa=two_fa_val,
                allow_create_new_for_non_desktop=True,
                timeout=14.0,
            )
            return out_dir, base_name

        try:
            out_dir, base_name = await asyncio.wait_for(_convert_online(), timeout=26.0)
            online_ok = True
        except asyncio.TimeoutError as te:
            online_err = te
        except Exception as oe:
            # Явно отозванную сессию не маскируем оффлайн-сборкой
            err_low = str(oe).lower()
            if "не авторизована" in err_low or "аннулирована" in err_low or "authkey" in err_low:
                raise
            online_err = oe
    finally:
        await safe_disconnect_client(client, save_session=False)

    if not online_ok:
        # Вызываем в основном потоке: opentele/PyQt5 TDesktop не потокобезопасен на Linux.
        built_offline = _try_offline_build(
            "таймаут 26 сек" if isinstance(online_err, asyncio.TimeoutError) else str(online_err),
        )
        if not built_offline:
            if isinstance(online_err, asyncio.TimeoutError):
                raise ValueError(
                    "Превышено время ожидания ответа от серверов Telegram (26 сек). "
                    "Проверьте актуальность сессии, прокси или прикрепите .json с user_id для оффлайн-сборки."
                )
            if online_err is not None:
                raise online_err
            raise ValueError("Не удалось сконвертировать сессию в TData.")

    zip_path = os.path.join(work_dir, f"{base_name}_tdata.zip")
    tdata_dir_final = os.path.join(out_dir, "tdata")
    zip_path, _entries = await asyncio.to_thread(build_tdata_zip, tdata_dir_final, zip_path)
    return zip_path, base_name


async def convert_session_pair_to_strings(
    session_path: str,
    json_path: Optional[str],
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Конвертирует .session (+ опциональный .json) в Telethon и Pyrogram StringSession.
    При отсутствии user_id в .json пытается получить профиль через Telegram (с таймаутом).
    """
    json_data: Optional[Dict[str, Any]] = None
    if json_path and os.path.exists(json_path):
        with open(json_path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
            if isinstance(loaded, dict):
                json_data = loaded

    api_params = build_api_from_json(json_data)
    api_id = int(getattr(api_params, "api_id", 2040) or 2040)
    api_hash = str(getattr(api_params, "api_hash", "") or "")
    two_fa = json_data.get("twoFA") if json_data else None

    session_base = os.path.splitext(session_path)[0]
    base_name = os.path.basename(session_base)

    resolved_uid: Optional[int] = None
    if json_data and json_data.get("user_id"):
        try:
            resolved_uid = int(json_data["user_id"])
        except (TypeError, ValueError):
            resolved_uid = None

    phone_label: Optional[str] = None
    if json_data and json_data.get("phone"):
        phone_label = str(json_data["phone"]).lstrip("+")

    telethon_str: Optional[str] = None
    pyrogram_str: Optional[str] = None

    # Сначала пробуем прочитать SQLite .session локально
    local_sess: Optional[Any] = None
    try:
        local_sess = SQLiteSession(session_base)
        telethon_str = build_telethon_string_session(local_sess)
        if telethon_str and resolved_uid:
            pyrogram_str = build_pyrogram_string_session(local_sess, api_id, resolved_uid)
    except Exception as e:
        logger.warning(f"Локальное чтение SQLiteSession ({session_base}) не удалось: {e}")
    finally:
        if local_sess is not None and hasattr(local_sess, "close"):
            try:
                local_sess.close()
            except Exception:
                pass

    # Если чего-то не хватает (например user_id для Pyrogram или auth_key), добираем онлайн через прокси
    if not telethon_str or not pyrogram_str:
        client: Optional[TelegramClient] = None
        try:
            client = build_telethon_client(
                session_base,
                api_params,
                proxy_cfg=get_telethon_proxy(user_id),
                timeout=8.0,
            )

            async def _fetch() -> None:
                nonlocal telethon_str, pyrogram_str, resolved_uid, phone_label
                assert client is not None
                await client.connect()
                if not await client.is_user_authorized():
                    raise ValueError("Сессия не авторизована или аннулирована Telegram.")
                me = await client.get_me()
                if me:
                    resolved_uid = int(me.id)
                    if getattr(me, "phone", None):
                        phone_label = str(me.phone).lstrip("+")
                if not telethon_str:
                    telethon_str = build_telethon_string_session(client.session)
                if not pyrogram_str and resolved_uid:
                    pyrogram_str = build_pyrogram_string_session(client.session, api_id, resolved_uid)

            try:
                await asyncio.wait_for(_fetch(), timeout=12.0)
            except asyncio.TimeoutError:
                if not telethon_str:
                    raise ValueError(
                        "Превышено время ожидания ответа Telegram и не удалось прочитать локальный ключ .session."
                    )
                logger.warning("Таймаут get_me при конвертации .session в StringSession; возвращаю локальные данные.")
        finally:
            await safe_disconnect_client(client, save_session=False)

    if not telethon_str:
        raise ValueError("Файл .session не содержит действительного ключа авторизации (auth_key).")

    file_label = phone_label or (str(resolved_uid) if resolved_uid else base_name)
    display_label = f"+{phone_label}" if phone_label else (f"ID {resolved_uid}" if resolved_uid else base_name)
    return {
        "file_label": file_label,
        "display_label": display_label,
        "telethon": telethon_str,
        "pyrogram": pyrogram_str,
        "api_id": api_id,
        "api_hash": api_hash,
        "user_id": resolved_uid,
        "two_fa": two_fa,
    }


async def convert_single_tdata_account(
    acc: Any,
    acc_index: int,
    work_dir: str,
    user_id: Optional[int] = None,
) -> Tuple[str, str, str]:
    """
    Конвертирует один аккаунт из TDesktop в пару .session + .json.
    Если серверы Telegram не отвечают вовремя, не зависает и сохраняет оффлайн-данные.
    Возвращает (session_file_path, json_file_path, display_label).
    """
    tmp_base = os.path.join(work_dir, f"acc_{acc_index}_{int(time.time())}")
    client: Optional[TelegramClient] = None

    phone_str: Optional[str] = None
    resolved_uid = getattr(acc, "UserId", None)
    first_name = None
    last_name = None
    username = None
    register_time = None

    api_obj = getattr(acc, "api", None) or API.TelegramDesktop

    try:
        wrote_direct = await asyncio.to_thread(_write_sqlite_session_from_tdesktop_acc, acc, tmp_base)
        proxy_cfg = get_telethon_proxy(user_id)

        if wrote_direct:
            if resolved_uid is None or proxy_cfg is not None:
                client = build_telethon_client(
                    tmp_base,
                    api_obj,
                    proxy_cfg=proxy_cfg,
                    timeout=6.0,
                )
        else:
            client = await create_client_from_tdesktop(acc, tmp_base, timeout=6.0, user_id=user_id)

        if client is not None and (resolved_uid is None or proxy_cfg is not None):
            async def _fetch_profile() -> None:
                nonlocal resolved_uid, first_name, last_name, username, phone_str, register_time
                assert client is not None
                await client.connect()
                if await client.is_user_authorized():
                    me = await client.get_me()
                    if me:
                        resolved_uid = me.id
                        first_name = me.first_name
                        last_name = me.last_name
                        username = me.username
                        phone_str = str(me.phone).lstrip("+") if getattr(me, "phone", None) else None
                        register_time = (
                            int(me.date.timestamp()) if getattr(me, "date", None) else None
                        )

            try:
                await asyncio.wait_for(_fetch_profile(), timeout=8.0)
            except asyncio.TimeoutError:
                logger.warning(
                    f"Таймаут запроса профиля Telegram для TData-аккаунта #{acc_index + 1}; "
                    "сохраняю .session + .json по локальным данным TData."
                )
            except Exception as net_err:
                logger.warning(
                    f"Не удалось получить профиль Telegram для TData-аккаунта #{acc_index + 1} ({net_err}); "
                    "сохраняю .session + .json по локальным данным TData."
                )
        else:
            logger.info(
                f"Мгновенная оффлайн-конвертация TData #{acc_index + 1} без входа с IP сервера (UID={resolved_uid})."
            )
    finally:
        await safe_disconnect_client(client, save_session=True)

    file_label = phone_str or (str(resolved_uid) if resolved_uid else f"account_{acc_index + 1}")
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
        "user_id": resolved_uid,
        "first_name": first_name,
        "last_name": last_name,
        "username": username,
        "proxy": None,
    }

    final_json_file = os.path.join(work_dir, f"{final_base}.json")
    with open(final_json_file, "w", encoding="utf-8") as f:
        json.dump(json_data, f, ensure_ascii=False, indent=4)

    display_label = f"+{phone_str}" if phone_str else (f"ID {resolved_uid}" if resolved_uid else final_base)
    return final_session_file, final_json_file, display_label


async def convert_single_tdata_to_strings(
    acc: Any,
    acc_index: int,
    work_dir: str,
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Конвертирует один аккаунт из TDesktop в Telethon и Pyrogram StringSession.
    """
    tmp_base = os.path.join(work_dir, f"str_acc_{acc_index}_{int(time.time())}")
    client: Optional[TelegramClient] = None
    phone_str: Optional[str] = None
    resolved_uid = getattr(acc, "UserId", None)
    api_obj = getattr(acc, "api", None) or API.TelegramDesktop
    api_id = int(getattr(api_obj, "api_id", API.TelegramDesktop.api_id) or 2040)
    api_hash = str(getattr(api_obj, "api_hash", API.TelegramDesktop.api_hash) or "")

    telethon_str: Optional[str] = None
    pyrogram_str: Optional[str] = None

    try:
        wrote_direct = await asyncio.to_thread(_write_sqlite_session_from_tdesktop_acc, acc, tmp_base)
        proxy_cfg = get_telethon_proxy(user_id)

        if wrote_direct:
            local_sess: Optional[SQLiteSession] = None
            try:
                local_sess = SQLiteSession(tmp_base)
                telethon_str = build_telethon_string_session(local_sess)
                if telethon_str and resolved_uid:
                    pyrogram_str = build_pyrogram_string_session(local_sess, api_id, int(resolved_uid))
            finally:
                if local_sess is not None:
                    try:
                        local_sess.close()
                    except Exception:
                        pass
            if not telethon_str or (resolved_uid is None) or (proxy_cfg is not None and not phone_str):
                client = build_telethon_client(
                    tmp_base,
                    api_obj,
                    proxy_cfg=proxy_cfg,
                    timeout=6.0,
                )
        else:
            client = await create_client_from_tdesktop(acc, tmp_base, timeout=6.0, user_id=user_id)

        if client is not None and (not telethon_str or resolved_uid is None or proxy_cfg is not None):
            async def _fetch_profile() -> None:
                nonlocal resolved_uid, phone_str
                assert client is not None
                await client.connect()
                if await client.is_user_authorized():
                    me = await client.get_me()
                    if me:
                        resolved_uid = me.id
                        phone_str = str(me.phone).lstrip("+") if getattr(me, "phone", None) else None

            try:
                await asyncio.wait_for(_fetch_profile(), timeout=8.0)
            except Exception as net_err:
                logger.warning(
                    f"Оффлайн-экспорт StringSession из TData #{acc_index + 1} ({net_err})."
                )
            if not telethon_str:
                telethon_str = build_telethon_string_session(client.session)
            if not pyrogram_str and resolved_uid:
                pyrogram_str = build_pyrogram_string_session(client.session, api_id, int(resolved_uid))
        elif not wrote_direct:
            logger.info(
                f"Оффлайн-экспорт StringSession из TData #{acc_index + 1} без входа с IP сервера (UID={resolved_uid})."
            )
    finally:
        await safe_disconnect_client(client, save_session=False)
        for ext in (".session", ".session-journal"):
            if os.path.exists(tmp_base + ext):
                try:
                    os.remove(tmp_base + ext)
                except Exception:
                    pass

    if not telethon_str:
        raise ValueError("Не удалось извлечь ключ авторизации для StringSession из выбранного TData.")

    file_label = phone_str or (str(resolved_uid) if resolved_uid else f"account_{acc_index + 1}")
    display_label = f"+{phone_str}" if phone_str else (f"ID {resolved_uid}" if resolved_uid else file_label)

    txt_path = os.path.join(work_dir, f"{file_label}_strings.txt")
    if os.path.exists(txt_path):
        txt_path = os.path.join(work_dir, f"{file_label}_{acc_index + 1}_strings.txt")
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(
            build_strings_txt_content(
                display_label, telethon_str, pyrogram_str, api_id=api_id, api_hash=api_hash, user_id=resolved_uid
            )
        )

    return {
        "txt_path": txt_path,
        "display_label": display_label,
        "telethon": telethon_str,
        "pyrogram": pyrogram_str,
        "api_id": api_id,
        "api_hash": api_hash,
        "user_id": resolved_uid,
    }


@router.callback_query(StateFilter(None, AuthStates.choosing_format, ConvertStates.choosing_direction), F.data == "open_converter")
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

    if callback.message.document or callback.message.photo:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        await callback.message.answer(text, reply_markup=get_converter_keyboard())
    else:
        await callback.message.edit_text(text, reply_markup=get_converter_keyboard())

    await callback.answer()


@router.callback_query(
    ConvertStates.choosing_direction,
    F.data.in_(
        (
            "conv_session_to_tdata",
            "conv_tdata_to_session",
            "conv_session_to_string",
            "conv_tdata_to_string",
        )
    ),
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
    if direction in ("conv_session_to_tdata", "conv_session_to_string"):
        target_fmt = "string" if direction == "conv_session_to_string" else "tdata"
        convert_sessions[user_id] = {
            "temp_dir": temp_dir,
            "session_path": None,
            "json_path": None,
            "target_format": target_fmt,
            "converting": False,
            "lock": asyncio.Lock(),
        }
        await state.set_state(ConvertStates.waiting_for_session_files)
        title = (
            ".session + .json ➤ StringSession"
            if target_fmt == "string"
            else ".session + .json ➤ TData"
        )
        text = (
            f"🔄 <b>Конвертация: {title}</b>\n\n"
            "Отправьте файлы <code>.session</code> и <code>.json</code> (можно двумя сообщениями, альбомом или одним <code>.zip</code> архивом):"
        )
    else:
        target_fmt = "string" if direction == "conv_tdata_to_string" else "session"
        convert_sessions[user_id] = {
            "temp_dir": temp_dir,
            "tdata_dir": None,
            "accounts": [],
            "target_format": target_fmt,
            "converting": False,
            "lock": asyncio.Lock(),
        }
        await state.set_state(ConvertStates.waiting_for_tdata_zip)
        title = (
            "TData ➤ StringSession"
            if target_fmt == "string"
            else "TData ➤ .session + .json"
        )
        text = (
            f"🔄 <b>Конвертация: {title}</b>\n\n"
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
    target_format: Optional[str] = None,
) -> None:
    if target_format is None:
        conv_data = convert_sessions.get(user_id)
        target_format = (conv_data or {}).get("target_format", "tdata")

    if target_format == "string":
        wait_msg = await message.answer("⏳ Конвертирую <code>.session</code> в <code>StringSession</code>...")
        try:
            res = await convert_session_pair_to_strings(
                session_path=session_path, json_path=json_path, user_id=user_id
            )
            still_active, notice_text = record_user_conversion(user_id, username, count=1)
            txt_path = os.path.join(work_dir, f"{res['file_label']}_strings.txt")
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(
                    build_strings_txt_content(
                        res["display_label"],
                        res["telethon"],
                        res["pyrogram"],
                        api_id=res["api_id"],
                        api_hash=res["api_hash"],
                        user_id=res["user_id"],
                        two_fa=res["two_fa"],
                    )
                )
            msg_text = format_strings_result_text(
                res["display_label"],
                res["telethon"],
                res["pyrogram"],
                api_id=res["api_id"],
                user_id=res["user_id"],
                two_fa=res["two_fa"],
            )
            await message.answer(msg_text)
            await message.answer_document(
                document=FSInputFile(txt_path, filename=os.path.basename(txt_path)),
                caption=(
                    f"🎉 <b>Готово!</b> Строки сессии для <code>{html.escape(res['display_label'])}</code>."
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
            logger.error(f"Ошибка конвертации .session -> StringSession для {user_id}: {e}")
            await cleanup_convert_session(user_id)
            await enter_menu_mode(state)
            await wait_msg.edit_text(
                f"❌ Ошибка при конвертации в <code>StringSession</code>: <code>{html.escape(str(e))}</code>\n\n"
                "Выберите действие:",
                reply_markup=get_format_keyboard(user_id),
            )
        return

    wait_msg = await message.answer("⏳ Конвертирую <code>.session + .json</code> в <code>TData</code>...")
    try:
        zip_path, base_label = await convert_session_pair_to_tdata(
            session_path=session_path, json_path=json_path, work_dir=work_dir, user_id=user_id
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
    target_format: str = "session",
) -> None:
    if target_format == "string":
        wait_msg = await target_message.answer(
            f"⏳ Конвертирую выбранные аккаунты ({len(selected_indices)}) в <code>StringSession</code>..."
        )
        str_results: List[Dict[str, Any]] = []
        try:
            for idx in selected_indices:
                res = await convert_single_tdata_to_strings(
                    accounts[idx], idx, work_dir, user_id=user_id
                )
                str_results.append(res)

            still_active, notice_text = record_user_conversion(
                user_id, username, count=len(str_results)
            )

            if len(str_results) <= 4:
                for i, res in enumerate(str_results):
                    is_last = i == len(str_results) - 1
                    await target_message.answer(
                        format_strings_result_text(
                            res["display_label"],
                            res["telethon"],
                            res["pyrogram"],
                            api_id=res["api_id"],
                            user_id=res["user_id"],
                        )
                    )
                    caption = (
                        f"🔑 Файл со строками <code>StringSession</code> для <code>{html.escape(res['display_label'])}</code>."
                    )
                    if is_last:
                        caption = (
                            f"🎉 <b>Готово!</b> Конвертация <code>TData ➤ StringSession</code> завершена."
                            + ("\n\nВыберите следующее действие:" if still_active else "")
                        )
                    await target_message.answer_document(
                        document=FSInputFile(res["txt_path"], filename=os.path.basename(res["txt_path"])),
                        caption=caption,
                        reply_markup=(get_format_keyboard(user_id) if (is_last and still_active) else None),
                    )
            else:
                pack_dir = os.path.join(work_dir, "strings_pack")
                os.makedirs(pack_dir, exist_ok=True)
                for res in str_results:
                    shutil.copy2(res["txt_path"], os.path.join(pack_dir, os.path.basename(res["txt_path"])))
                zip_path = shutil.make_archive(
                    os.path.join(work_dir, "converted_strings"), "zip", root_dir=pack_dir
                )
                await target_message.answer_document(
                    document=FSInputFile(zip_path, filename="converted_strings.zip"),
                    caption=(
                        f"🎉 <b>Готово!</b> Экспортировано аккаунтов в <code>StringSession</code>: <b>{len(str_results)}</b>."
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
            logger.error(f"Ошибка конвертации TData -> StringSession для {user_id}: {e}")
            await cleanup_convert_session(user_id)
            await enter_menu_mode(state)
            await wait_msg.edit_text(
                f"❌ Ошибка при конвертации <code>TData</code>: <code>{html.escape(str(e))}</code>\n\n"
                "Выберите действие:",
                reply_markup=get_format_keyboard(user_id),
            )
        return

    wait_msg = await target_message.answer(
        f"⏳ Конвертирую выбранные аккаунты ({len(selected_indices)}) в <code>.session + .json</code>..."
    )
    converted_results: List[Tuple[str, str, str]] = []

    try:
        for idx in selected_indices:
            res = await convert_single_tdata_account(
                accounts[idx], idx, work_dir, user_id=user_id
            )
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

    async with conv_data["lock"]:
        if conv_data.get("converting"):
            await message.answer("⏳ Конвертация уже выполняется, подождите немного...")
            return

        wait_msg = await message.answer("⏳ Распаковываю и проверяю <code>TData</code>...")
        temp_dir = conv_data["temp_dir"]
        target_format = conv_data.get("target_format", "session")
        zip_path = os.path.join(temp_dir, "input_tdata.zip")
        extract_dir = os.path.join(temp_dir, "extracted_tdata")

        try:
            shutil.rmtree(extract_dir, ignore_errors=True)
            await message.bot.download(message.document, destination=zip_path)
            await asyncio.wait_for(
                asyncio.to_thread(safe_extract_zip, zip_path, extract_dir, 300 * 1024 * 1024, True),
                timeout=30.0,
            )
            try:
                os.remove(zip_path)
            except OSError:
                pass

            tdata_dir = await asyncio.to_thread(find_tdata_directory, extract_dir)
            if not tdata_dir:
                await wait_msg.edit_text(
                    "❌ Внутри архива не найдена папка <code>tdata</code> (или файл <code>key_datas</code>).\n"
                    "Проверьте архив и отправьте его снова:",
                    reply_markup=get_cancel_keyboard(),
                )
                return

            # Загружаем TDesktop безопасно (с опциональным passcode из подписи к архиву).
            caption_passcode = str(message.caption or "").strip() or None
            conv_data["tdata_dir"] = tdata_dir
            try:
                tdesk = load_tdesktop_with_passcode(tdata_dir, passcode=caption_passcode)
            except TDataPasscodeRequiredError:
                await state.set_state(ConvertStates.waiting_for_tdata_passcode)
                await wait_msg.edit_text(
                    "🔒 <b>На этой TData установлен локальный код-пароль.</b>\n\n"
                    "Отправьте код-пароль ответным сообщением (или нажмите «Отмена»):",
                    reply_markup=get_cancel_keyboard(),
                )
                return

            await _finalize_bot_tdata_loaded(
                message=message,
                state=state,
                wait_msg=wait_msg,
                user_id=user_id,
                conv_data=conv_data,
                tdata_dir=tdata_dir,
                tdesk=tdesk,
                target_format=target_format,
            )

        except zipfile.BadZipFile:
            await wait_msg.edit_text(
                "❌ Файл поврежден или не является <code>.zip</code> архивом. Попробуйте снова:",
                reply_markup=get_cancel_keyboard(),
            )
        except (asyncio.CancelledError, KeyboardInterrupt, SystemExit):
            raise
        except BaseException as e:
            logger.error(f"Ошибка разбора TData для {user_id}: {type(e).__name__}: {e}")
            await wait_msg.edit_text(
                f"❌ Ошибка при чтении <code>TData</code>: <code>{html.escape(str(e))}</code>",
                reply_markup=get_cancel_keyboard(),
            )


async def _finalize_bot_tdata_loaded(
    message: Message,
    state: FSMContext,
    wait_msg: Message,
    user_id: int,
    conv_data: Dict[str, Any],
    tdata_dir: str,
    tdesk: Any,
    target_format: str,
) -> None:
    temp_dir = conv_data["temp_dir"]
    accounts = list(tdesk.accounts)
    conv_data["tdata_dir"] = tdata_dir
    conv_data["accounts"] = accounts

    if len(accounts) == 1:
        conv_data["converting"] = True
        await wait_msg.delete()
        await send_converted_tdata_accounts(
            message,
            state,
            user_id,
            [0],
            accounts,
            temp_dir,
            username=message.from_user.username if message.from_user else None,
            target_format=target_format,
        )
        return

    buttons: List[List[InlineKeyboardButton]] = []
    account_lines: List[str] = []

    for idx, acc in enumerate(accounts):
        acc_uid = getattr(acc, "UserId", None)
        label = f"Аккаунт {idx + 1} (ID: {acc_uid})" if acc_uid else f"Аккаунт {idx + 1}"

        probe_client: Optional[TelegramClient] = None
        probe_session = os.path.join(temp_dir, f"probe_{idx}")
        try:
            probe_client = await create_client_from_tdesktop(
                acc, probe_session, timeout=4.0, user_id=user_id
            )

            async def _probe_me() -> None:
                nonlocal label
                assert probe_client is not None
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

            await asyncio.wait_for(_probe_me(), timeout=6.0)
        except Exception:
            pass
        finally:
            await safe_disconnect_client(probe_client, save_session=False)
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

    target_label = "StringSession" if target_format == "string" else ".session + .json"
    await state.set_state(ConvertStates.choosing_tdata_account)
    await wait_msg.edit_text(
        f"👥 <b>В загруженном TData найдено аккаунтов: {len(accounts)}</b>\n\n"
        + "\n".join(account_lines)
        + f"\n\nВыберите, какой аккаунт конвертировать в <code>{target_label}</code>:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )


@router.message(ConvertStates.waiting_for_tdata_passcode)
async def process_tdata_passcode_input(message: Message, state: FSMContext):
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
    tdata_dir = conv_data.get("tdata_dir") if conv_data else None
    if not conv_data or not tdata_dir or not os.path.isdir(tdata_dir):
        await enter_menu_mode(state)
        await message.answer(
            "⚠️ Сессия конвертера истекла. Отправьте архив <code>TData</code> заново:",
            reply_markup=get_format_keyboard(user_id),
        )
        return

    entered = (message.text or "").strip()
    if not entered:
        await message.answer(
            "⚠️ Отправьте текстовый локальный код-пароль от <code>TData</code> (или нажмите «Отмена»):",
            reply_markup=get_cancel_keyboard(),
        )
        return

    async with conv_data["lock"]:
        if conv_data.get("converting"):
            await message.answer("⏳ Конвертация уже выполняется, подождите немного...")
            return

        wait_msg = await message.answer("🔓 Проверяю код-пароль и расшифровываю <code>TData</code>...")
        target_format = conv_data.get("target_format", "session")
        try:
            tdesk = load_tdesktop_with_passcode(tdata_dir, passcode=entered)
            await _finalize_bot_tdata_loaded(
                message=message,
                state=state,
                wait_msg=wait_msg,
                user_id=user_id,
                conv_data=conv_data,
                tdata_dir=tdata_dir,
                tdesk=tdesk,
                target_format=target_format,
            )
        except (asyncio.CancelledError, KeyboardInterrupt, SystemExit):
            raise
        except BaseException as e:
            logger.warning(f"Неудачная попытка расшифровки TData по паролю для {user_id}: {type(e).__name__}: {e}")
            msg = str(e) if isinstance(e, ValueError) else "Неверный локальный код-пароль от TData или архив повреждён"
            await wait_msg.edit_text(
                f"❌ {html.escape(msg)}\n\nПопробуйте ввести код-пароль ещё раз или нажмите «Отмена»:",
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

    if status == "active" and record is not None and not has_active_subscription(record):
        q_rem = int(record.get("quota_remaining") or 0)
        if len(selected_indices) > q_rem:
            await callback.answer(
                f"⚠️ Недостаточно конвертаций! Осталось: {q_rem}, выбрано: {len(selected_indices)}.",
                show_alert=True,
            )
            return

    async with conv_data["lock"]:
        if conv_data.get("converting"):
            await callback.answer("⏳ Конвертация уже выполняется...")
            return
        conv_data["converting"] = True

    await callback.answer()
    try:
        await callback.message.delete()
    except Exception:
        pass

    await send_converted_tdata_accounts(
        callback.message,
        state,
        user_id,
        selected_indices,
        accounts,
        conv_data["temp_dir"],
        username=callback.from_user.username,
        target_format=conv_data.get("target_format", "session"),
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


def describe_sent_code(
    sent_code: Any, has_proxy: bool = False, phone: Optional[str] = None
) -> Tuple[str, Optional[str], bool, bool]:
    sent_type = type(getattr(sent_code, "type", None)).__name__
    next_type = getattr(sent_code, "next_type", None)
    has_next = next_type is not None
    is_sms = "Sms" in sent_type or "Call" in sent_type
    country = detect_phone_country(phone or "") if phone else None
    country_gen = country["genitive"] if country else "страны номера"

    type_labels = {
        "SentCodeTypeApp": "Чат Telegram (777000)",
        "SentCodeTypeSms": "SMS на номер",
        "SentCodeTypeCall": "Звонок с кодом",
        "SentCodeTypeFlashCall": "Входящий звонок (Flash Call)",
        "SentCodeTypeMissedCall": "Пропущенный звонок",
        "SentCodeTypeFragmentSms": "Fragment SMS",
        "SentCodeTypeFirebaseSms": "Firebase SMS",
        "SentCodeTypeEmailCode": "Код на e-mail",
        "SentCodeTypeSetUpEmailRequired": "Требуется e-mail",
    }
    code_type_label = type_labels.get(sent_type, f"Telegram ({sent_type})")

    delivery_note: Optional[str] = None
    if "FlashCall" in sent_type or "MissedCall" in sent_type:
        delivery_note = "Введите последние цифры номера входящего звонка."
    elif "FragmentSms" in sent_type:
        delivery_note = "Код отправлен через платформу Fragment (проверьте уведомления Fragment / кошелёк)."
    elif "EmailCode" in sent_type or "SetUpEmailRequired" in sent_type:
        delivery_note = (
            "Telegram запросил подтверждение через привязанный e-mail. Проверьте почту (включая «Спам») "
            "или войдите по QR-коду."
        )
    elif "App" in sent_type:
        if has_next:
            delivery_note = (
                "Код отправлен в сервисный чат Telegram (777000). "
                "Проверьте «Архив» и другие устройства; если код не приходит — нажмите кнопку повторной отправки / SMS ниже."
            )
        else:
            proxy_hint = (
                f"или подключите чистый резидентский прокси {country_gen} в разделе «Прокси»."
                if has_proxy
                else f"или подключите прокси {country_gen} (без него с IP сервера Telegram часто скрывает код в 777000)."
            )
            delivery_note = (
                "Telegram отправил код только внутрь приложения (чат 777000, проверьте «Архив» и все активные сессии) "
                "и отключил SMS (next_type=None). Если прокси не совпадает со страной номера или является ротируемым (rp.*), "
                "Telegram может тихо скрыть код — войдите по QR-коду (работает без 777000) "
                + proxy_hint
            )
    elif not is_sms and not has_next:
        delivery_note = (
            f"Telegram не предложил SMS для Desktop-клиента. Проверьте чат 777000, "
            f"используйте вход по QR-коду или настройте прокси {country_gen}."
        )

    return code_type_label, delivery_note, has_next, is_sms


def format_sent_code_info(sent_code: Any, phone: str, profile_name: str, has_proxy: bool = False) -> Tuple[str, bool, bool]:
    sent_type = type(getattr(sent_code, "type", None)).__name__
    next_type = getattr(sent_code, "next_type", None)
    next_type_name = type(next_type).__name__ if next_type is not None else "None"
    timeout = getattr(sent_code, "timeout", None)
    logger.info(
        f"send_code_request {phone} [desktop]: type={sent_type}, next_type={next_type_name}, timeout={timeout}"
    )

    _code_label, delivery_note, has_next, is_sms = describe_sent_code(
        sent_code, has_proxy=has_proxy, phone=phone
    )
    if is_sms:
        delivery_hint = "📲 <b>Код отправлен по SMS (или звонком)</b> на номер "
    elif "App" in sent_type:
        delivery_hint = "💬 <b>Код отправлен в приложение Telegram</b> для номера "
    else:
        delivery_hint = "📨 <b>Код подтверждения отправлен</b> для номера "

    extra = ""
    if has_next and not is_sms:
        extra = "\n<i>Если код в Telegram не приходит, нажмите «📲 Отправить код повторно / по SMS».</i>\n"
    elif not is_sms:
        extra = (
            f"\n<i>{html.escape(delivery_note or 'Telegram не предложил SMS — проверьте чат 777000 или войдите по QR-коду.')}</i>\n"
        )

    msg_text = (
        f"{delivery_hint}<code>{html.escape(phone)}</code>\n"
        f"🖥 <b>Клиент:</b> <code>Telegram Desktop</code>\n"
        f"{extra}\n"
        "<b>Шаг 2 из 3:</b> Введите полученный код.\n\n"
        "⚠️ <i>Важно: если код пришёл на этот же аккаунт Telegram, вводите его "
        "<b>словами</b> (например: <code>пять два ноль один четыре</code>) или через пробелы, "
        "иначе Telegram заблокирует вход.</i>"
    )
    return msg_text, has_next, is_sms


# --- ШАГ 1: ПОЛУЧЕНИЕ НОМЕРА ТЕЛЕФОНА И ЗАПРОС КОДА ---


async def start_bot_phone_auth(
    target_msg: Message,
    state: FSMContext,
    user_id: int,
    phone: str,
    chosen_format: str,
    edit_target: bool = False,
) -> None:
    wait_sec = check_auth_send_cooldown(user_id, phone)
    if wait_sec > 0:
        err_text = (
            f"⏳ Подождите {wait_sec} сек. перед повторным запросом кода — "
            "частые запросы вызывают заморозку аккаунта."
        )
        if edit_target:
            await target_msg.edit_text(err_text, reply_markup=get_phone_keyboard())
        else:
            await target_msg.answer(err_text, reply_markup=get_phone_keyboard())
        return

    await cleanup_session(user_id)
    if edit_target:
        wait_msg = await target_msg.edit_text("⏳ Подключаюсь к Telegram и отправляю запрос на код...")
    else:
        wait_msg = await target_msg.answer("⏳ Подключаюсь к Telegram и отправляю запрос на код...")

    temp_dir = f"/tmp/td_{user_id}_{int(time.time())}"
    os.makedirs(temp_dir, exist_ok=True)
    clean_phone = phone.replace("+", "")
    session_path = os.path.join(temp_dir, clean_phone)

    proxy_cfg = get_telethon_proxy(user_id)
    profile_name, api_params = create_api_profile(
        "desktop", phone=phone, force_official_desktop=(chosen_format in ("tdata", "both"))
    )
    attempt_logs: List[str] = []
    device_summary = f"{api_params.device_model} / {api_params.system_version} / {api_params.app_version} ({api_params.lang_code}/{api_params.system_lang_code})"
    proxy_summary = format_proxy_geo_display(
        resolve_user_proxy_config(user_id)[0],
        resolve_user_proxy_config(user_id)[3] or get_user_proxy_record(user_id),
    )["display_label"] if proxy_cfg else "Прямое подключение"
    webapp_auth_logs[user_id] = {
        "phone": phone,
        "code_type": None,
        "proxy_summary": proxy_summary,
        "device_info": device_summary,
        "logs": attempt_logs,
        "started_at": time.time(),
    }

    client = build_telethon_client(session_path, api_params, proxy_cfg=proxy_cfg, phone=phone)
    log_token = _CURRENT_AUTH_LOG_BUFFER.set(attempt_logs)
    try:
        logger.info(
            f"Bot auth init {phone}: device={api_params.device_model}, system={api_params.system_version}, "
            f"app={api_params.app_version}, lang={api_params.lang_code}/{api_params.system_lang_code}, proxy={'yes' if proxy_cfg else 'none'}"
        )
        await client.connect()
        sent_code = await send_telegram_code(client, phone, api_params)

        state_data_bot = await state.get_data()
        active_sessions[user_id] = {
            "client": client,
            "temp_dir": temp_dir,
            "phone": phone,
            "format": chosen_format,
            "auto_passkey": bool(state_data_bot.get("auto_passkey", False)),
            "2fa": None,
            "api": api_params,
            "api_profile": profile_name,
            "proxy_cfg": proxy_cfg,
            "session_path": session_path,
            "phone_code_hash": sent_code.phone_code_hash,
            "logs": attempt_logs,
            "qr_login": None,
            "qr_msg": None,
            "qr_task": None,
        }

        await state.set_state(AuthStates.waiting_for_code)
        text, has_next, is_sms = format_sent_code_info(
            sent_code, phone, profile_name, has_proxy=proxy_cfg is not None
        )
        webapp_auth_logs[user_id]["code_type"] = type(getattr(sent_code, "type", None)).__name__
        await wait_msg.edit_text(text, reply_markup=get_code_keyboard(has_next, is_sms))

    except PhoneNumberInvalidError:
        await safe_disconnect_client(client)
        shutil.rmtree(temp_dir, ignore_errors=True)
        await state.set_state(AuthStates.waiting_for_phone)
        await wait_msg.edit_text(
            "❌ Неверный номер телефона. Проверьте правильность номера и отправьте его снова:",
            reply_markup=get_phone_keyboard(),
        )
    except FloodWaitError as e:
        logger.warning(f"Bot FloodWaitError for {phone}: wait {e.seconds}s")
        await safe_disconnect_client(client)
        shutil.rmtree(temp_dir, ignore_errors=True)
        await state.set_state(AuthStates.waiting_for_phone)
        await wait_msg.edit_text(
            f"⏳ Слишком много попыток для этого номера. Telegram просит подождать {e.seconds} сек.",
            reply_markup=get_phone_keyboard(),
        )
    except Exception as e:
        logger.error(f"Ошибка при отправке кода для {user_id} ({phone}): {e}")
        await safe_disconnect_client(client)
        shutil.rmtree(temp_dir, ignore_errors=True)
        await state.set_state(AuthStates.waiting_for_phone)
        await wait_msg.edit_text(
            f"❌ Ошибка при запросе кода: <code>{html.escape(str(e))}</code>",
            reply_markup=get_phone_keyboard(),
        )
    finally:
        _CURRENT_AUTH_LOG_BUFFER.reset(log_token)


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

    phone = normalize_phone(message.text or "")
    if not phone:
        await message.answer(
            "⚠️ Некорректный формат номера.\n"
            "Введите номер любой страны в международном формате, например: <code>+436641234567</code>, <code>+79991234567</code> или <code>+14155552671</code>.",
            reply_markup=get_phone_keyboard(),
        )
        return

    state_data = await state.get_data()
    chosen_format = state_data.get("chosen_format", "tdata")

    country = detect_phone_country(phone)
    if country is not None and not await current_proxy_matches_country(user_id, country):
        await state.update_data(pending_phone=phone, pending_country=country)
        await state.set_state(AuthStates.confirming_country_vpn)
        await message.answer(
            f"⚠️ <b>Проверка ВПН для страны {html.escape(country['name'])}</b>\n\n"
            f"Номер: <code>{html.escape(phone)}</code>\n"
            f"Текущее подключение: {get_proxy_status_label(user_id)}\n\n"
            f"Вход в аккаунт <b>{html.escape(country['genitive'])}</b> с IP другой страны или без прокси "
            "может привести к <b>заморозке или блокировке аккаунта Telegram</b>.\n\n"
            f"Выберите вариант ниже:",
            reply_markup=get_country_vpn_keyboard(country["name"]),
        )
        return

    await start_bot_phone_auth(message, state, user_id, phone, chosen_format, edit_target=False)


@router.callback_query(AuthStates.confirming_country_vpn, F.data == "vpn_auto_connect")
async def process_vpn_auto_connect(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    data = await state.get_data()
    phone = data.get("pending_phone")
    country = data.get("pending_country")
    chosen_format = data.get("chosen_format", "tdata")
    if not phone or not country:
        await state.set_state(AuthStates.waiting_for_phone)
        await callback.answer("⚠️ Введите номер телефона заново.", show_alert=True)
        return

    await callback.answer(f"🔍 Ищу ВПН для страны {country['name']}...")
    try:
        await callback.message.edit_text(
            f"🔍 Подбираю и проверяю ВПН/прокси для страны <b>{html.escape(country['name'])}</b>..."
        )
    except Exception:
        pass

    found, vpn_label = await find_and_activate_country_vpn(user_id, country)
    if found:
        await callback.message.edit_text(
            f"✅ Подключён ВПН: <b>{html.escape(vpn_label)}</b>\n"
            f"⏳ Отправляю код на <code>{html.escape(phone)}</code>..."
        )
        await start_bot_phone_auth(
            callback.message, state, user_id, phone, chosen_format, edit_target=True
        )
        return

    await callback.message.edit_text(
        f"❌ <b>ВПН для страны {html.escape(country['name'])} не найден в системе</b>\n\n"
        f"⚠️ Вход в номер <code>{html.escape(phone)}</code> без ВПН {html.escape(country['genitive'])} "
        "может привести к <b>блокировке или заморозке аккаунта Telegram</b>!\n\n"
        "Рекомендуем добавить свой SOCKS5/HTTP прокси этой страны перед входом.",
        reply_markup=get_vpn_risk_confirm_keyboard(),
    )


@router.callback_query(AuthStates.confirming_country_vpn, F.data == "vpn_missing_warn")
async def process_vpn_missing_warn(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    data = await state.get_data()
    phone = data.get("pending_phone") or ""
    country = data.get("pending_country") or {"name": "нужной страны", "genitive": "нужной страны"}
    await callback.message.edit_text(
        f"🚨 <b>Предупреждение о риске блокировки</b>\n\n"
        f"Без ВПН / прокси страны <b>{html.escape(country['name'])}</b> для номера <code>{html.escape(phone)}</code> "
        "Telegram может расценить вход с чужого IP как подозрительную активность и "
        "<b>заморозить или заблокировать аккаунт</b>.\n\n"
        "Лучше сначала подключить прокси нужной страны. Если хотите рискнуть и продолжить без ВПН — подтвердите действие ниже:",
        reply_markup=get_vpn_risk_confirm_keyboard(),
    )
    await callback.answer()


@router.callback_query(AuthStates.confirming_country_vpn, F.data == "vpn_force_proceed")
async def process_vpn_force_proceed(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id
    data = await state.get_data()
    phone = data.get("pending_phone")
    chosen_format = data.get("chosen_format", "tdata")
    if not phone:
        await state.set_state(AuthStates.waiting_for_phone)
        await callback.answer("⚠️ Сессия номера устарела, введите номер заново.", show_alert=True)
        return
    await callback.answer("Отправляю код...")
    await start_bot_phone_auth(
        callback.message, state, user_id, phone, chosen_format, edit_target=True
    )


@router.callback_query(AuthStates.waiting_for_code, F.data == "resend_sms")
async def process_resend_sms(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user or not callback.message:
        return
    user_id = callback.from_user.id

    session_data = active_sessions.get(user_id)
    if not session_data:
        await callback.answer("⚠️ Сессия истекла.", show_alert=True)
        return

    client: TelegramClient = session_data["client"]
    phone: str = session_data["phone"]
    phone_code_hash: str = session_data["phone_code_hash"]

    attempt_logs = session_data.get("logs")
    log_token = _CURRENT_AUTH_LOG_BUFFER.set(attempt_logs)
    try:
        sent_code = await client(ResendCodeRequest(phone_number=phone, phone_code_hash=phone_code_hash))
        session_data["phone_code_hash"] = sent_code.phone_code_hash
    except FloodWaitError as e:
        logger.warning(f"ResendCodeRequest FloodWait for {phone}: {e.seconds}s")
        await callback.answer(f"⏳ Подождите {e.seconds} сек.", show_alert=True)
        return
    except Exception as e:
        logger.warning(f"ResendCodeRequest error for {phone}: {e}")
        if SendCodeUnavailableError is not None and isinstance(e, SendCodeUnavailableError):
            await callback.answer(
                "⚠️ Telegram запретил повторную отправку / SMS для этой попытки. Используйте вход по QR-коду или прокси страны номера.",
                show_alert=True,
            )
            return
        await callback.answer(
            "⚠️ Не удалось переотправить код. Попробуйте вход по QR-коду.",
            show_alert=True,
        )
        return
    finally:
        _CURRENT_AUTH_LOG_BUFFER.reset(log_token)

    text, has_next, is_sms = format_sent_code_info(
        sent_code,
        phone,
        "desktop",
        has_proxy=get_telethon_proxy(user_id) is not None,
    )
    if user_id in webapp_auth_logs:
        webapp_auth_logs[user_id]["code_type"] = type(getattr(sent_code, "type", None)).__name__
    try:
        await callback.message.edit_text(text, reply_markup=get_code_keyboard(has_next, is_sms))
    except Exception as edit_err:
        if "message is not modified" not in str(edit_err).lower():
            logger.warning(f"Resend edit_text error for {phone}: {edit_err}")
    await callback.answer("📲 Запрос на повторную отправку кода отправлен!")


@router.callback_query(StateFilter("*"), F.data == "report_code_issue")
async def process_bot_report_code_issue(callback: CallbackQuery, state: FSMContext):
    if not callback.from_user:
        return
    uid = callback.from_user.id
    uname = callback.from_user.username
    full_name = callback.from_user.full_name or "Пользователь"
    sess = active_sessions.get(uid) or webapp_auth_sessions.get(uid)
    meta = webapp_auth_logs.get(uid) or {}
    phone = str((sess or {}).get("phone") or meta.get("phone") or "Не указан")
    logs = list((sess or {}).get("logs") or meta.get("logs") or [])
    report = create_error_report(
        user_id=uid,
        username=uname,
        full_name=full_name,
        phone=phone,
        user_comment="Пользователь сообщил из бота: не приходит код подтверждения",
        issue_type="code_not_received",
        code_type=meta.get("code_type"),
        proxy_summary=meta.get("proxy_summary"),
        device_info=meta.get("device_info"),
        console_logs=logs,
    )
    try:
        uname_str = f"@{uname}" if uname else "без username"
        await callback.bot.send_message(
            chat_id=OWNER_ID,
            text=(
                f"🚨 <b>Новая жалоба #{report['id']} (не пришёл код)</b>\n"
                f"👤 {html.escape(full_name)} ({html.escape(uname_str)}) · <code>{uid}</code>\n"
                f"📱 Номер: <code>{html.escape(phone)}</code>\n"
                f"🪵 Логов: {len(logs)} строк — откройте «Админ → Ошибки» в Mini App."
            ),
        )
    except Exception:
        pass
    await callback.answer(
        f"✅ Отчёт #{report['id']} отправлен администратору! Также используйте вход по QR-коду.",
        show_alert=True,
    )


@router.callback_query(AuthStates.waiting_for_code, F.data == "switch_api_send_code")
async def process_switch_api_send_code(callback: CallbackQuery, state: FSMContext):
    await callback.answer(
        "ℹ️ Смена профиля устройства отключена — для защиты аккаунта используется только Telegram Desktop.",
        show_alert=True,
    )


# --- ВХОД ПО QR-КОДУ ---


async def qr_login_waiter(user_id: int, state: FSMContext, max_attempts: int = 5) -> None:
    session_data = active_sessions.get(user_id)
    if not session_data:
        return

    client: TelegramClient = session_data["client"]
    qr_login = session_data.get("qr_login")
    qr_msg: Message = session_data.get("qr_msg")
    if not qr_login or not qr_msg:
        return

    try:
        for attempt in range(1, max_attempts + 1):
            try:
                await qr_login.wait(timeout=30)

                current = active_sessions.get(user_id)
                if not current or current.get("client") is not client:
                    return

                try:
                    await qr_msg.edit_reply_markup(reply_markup=None)
                except Exception:
                    pass

                status_msg = await qr_msg.answer("✅ QR-код отсканирован!\n⚙️ Подготавливаю файлы...")
                current["authorized"] = True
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
    qr_proxy_cfg = get_telethon_proxy(user_id)
    _, api_params = create_api_profile(
        "desktop", phone=str(user_id), force_official_desktop=(chosen_format in ("tdata", "both"))
    )
    client = build_telethon_client(session_path, api_params, proxy_cfg=qr_proxy_cfg)

    try:
        await client.connect()
        await _warmup_desktop_dc_handshake(client, api_params=api_params, switch_nearest=True)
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

        state_data_qr_bot = await state.get_data()
        active_sessions[user_id] = {
            "client": client,
            "temp_dir": temp_dir,
            "phone": None,
            "format": chosen_format,
            "auto_passkey": bool(state_data_qr_bot.get("auto_passkey", False)),
            "2fa": None,
            "api": api_params,
            "api_profile": "desktop",
            "proxy_cfg": qr_proxy_cfg,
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
        await safe_disconnect_client(client)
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
        await _ensure_client_connected_for_auth(client, session_data.get("api"), phone=phone)
        if not (session_data.get("authorized") and await asyncio.wait_for(client.is_user_authorized(), timeout=10.0)):
            await asyncio.wait_for(
                client.sign_in(phone=phone, code=code, phone_code_hash=phone_code_hash),
                timeout=15.0,
            )
            _flush_client_session_quiet(client)
            if not await asyncio.wait_for(client.is_user_authorized(), timeout=10.0):
                raise ValueError("Сессия не подтверждена Telegram (возможно, номер не зарегистрирован).")
        session_data["authorized"] = True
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
        await _ensure_client_connected_for_auth(client, session_data.get("api"), phone=session_data.get("phone"))
        if not (session_data.get("authorized") and await asyncio.wait_for(client.is_user_authorized(), timeout=10.0)):
            await asyncio.wait_for(client.sign_in(password=password), timeout=15.0)
            _flush_client_session_quiet(client)
            if not await asyncio.wait_for(client.is_user_authorized(), timeout=10.0):
                raise ValueError("Сессия не подтверждена Telegram после проверки 2FA.")
        session_data["2fa"] = password
        session_data["authorized"] = True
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
        _flush_client_session_quiet(client)
        if not await asyncio.wait_for(client.is_user_authorized(), timeout=10.0):
            raise ValueError("Сессия не авторизована Telegram.")
        me = await asyncio.wait_for(client.get_me(), timeout=15.0)
        if not me or not getattr(me, "id", None):
            raise ValueError("Не удалось получить профиль аккаунта после входа.")
        raw_phone = session_data.get("phone") or (getattr(me, "phone", None) if me else None)
        await _post_auth_desktop_stabilize(client, api_params=api_params, phone=raw_phone)
        clean_phone = (
            str(raw_phone).replace("+", "")
            if raw_phone
            else str(getattr(me, "id", user_id))
        )
        display_label = f"+{clean_phone}" if raw_phone else f"ID {getattr(me, 'id', user_id)}"

        telethon_str: Optional[str] = None
        pyrogram_str: Optional[str] = None
        if chosen_format in ("string", "both"):
            telethon_str = build_telethon_string_session(client.session)
            pyrogram_str = build_pyrogram_string_session(
                client.session,
                int(getattr(api_params, "api_id", 2040) or 2040),
                getattr(me, "id", None) if me else None,
            )
            strings_txt_path = os.path.join(temp_dir, f"{clean_phone}_strings.txt")
            with open(strings_txt_path, "w", encoding="utf-8") as f:
                f.write(
                    build_strings_txt_content(
                        display_label,
                        telethon_str,
                        pyrogram_str,
                        api_id=getattr(api_params, "api_id", None),
                        api_hash=getattr(api_params, "api_hash", None),
                        user_id=getattr(me, "id", None) if me else None,
                        two_fa=two_fa_password,
                    )
                )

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
                "tz_offset": infer_tz_offset_for_phone(raw_phone),
                "dc_id": int(getattr(getattr(client, "session", None), "dc_id", 0) or 0) or None,
                "ipv6": False,
                "twoFA": two_fa_password,
                "user_id": me.id,
                "first_name": me.first_name,
                "last_name": me.last_name,
                "username": me.username,
                "proxy": format_proxy_for_session_json(session_data.get("proxy_cfg")),
            }

            json_path = os.path.join(temp_dir, f"{clean_phone}.json")
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(json_data, f, ensure_ascii=False, indent=4)

        passkey_note_html = ""
        if session_data.get("auto_passkey") and not session_data.get("_passkey_attempted"):
            session_data["_passkey_attempted"] = True
            uname_pk = message.from_user.username if message.from_user and message.from_user.id == user_id else None
            try:
                pk_item = await register_passkey_for_client(
                    client,
                    user_id,
                    uname_pk,
                    source="login",
                    phone_hint=raw_phone,
                    two_fa=two_fa_password,
                    me=me,
                )
                passkey_note_html = (
                    f"\n\n🔑 <b>Passkey создан и сохранён</b> (ID: <code>{html.escape(pk_item['id'])}</code>)."
                )
            except Exception as pk_err:
                passkey_note_html = f"\n\n⚠️ <b>Passkey не создан:</b> {html.escape(str(pk_err))}"

        if chosen_format in ("tdata", "both"):
            tdata_path = os.path.join(temp_dir, "tdata")
            await export_verified_tdata_from_client(
                client,
                tdata_path,
                api_params=api_params,
                me=me,
                two_fa=two_fa_password,
                timeout=20.0,
            )

        await _send_offline_before_disconnect(client)
        await safe_disconnect_client(client, save_session=True)

        session_base = session_data.get("session_path") or os.path.join(temp_dir, clean_phone)
        actual_session_file = f"{session_base}.session"
        target_session_file = os.path.join(temp_dir, f"{clean_phone}.session")
        if os.path.exists(actual_session_file) and os.path.abspath(actual_session_file) != os.path.abspath(target_session_file):
            shutil.move(actual_session_file, target_session_file)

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

        if chosen_format == "tdata":
            zip_path = os.path.join(temp_dir, f"{clean_phone}_tdata.zip")
            zip_path, _entries = build_tdata_zip(os.path.join(temp_dir, "tdata"), zip_path)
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

        elif chosen_format == "string":
            strings_file = os.path.join(temp_dir, f"{clean_phone}_strings.txt")
            await message.answer(
                format_strings_result_text(
                    display_label,
                    telethon_str,
                    pyrogram_str,
                    api_id=getattr(api_params, "api_id", None),
                    user_id=getattr(me, "id", None) if me else None,
                    two_fa=two_fa_password,
                )
            )
            await message.answer_document(
                document=FSInputFile(strings_file, filename=f"{clean_phone}_strings.txt"),
                caption=(
                    f"🎉 <b>Готово!</b> Строки <code>StringSession</code> (Telethon и Pyrogram) для <code>{html.escape(display_label)}</code>.{next_hint}"
                ),
                reply_markup=done_markup,
            )

        elif chosen_format == "both":
            zip_path = os.path.join("/tmp", f"{clean_phone}_full_{int(time.time())}.zip")
            zip_path = build_all_formats_zip(temp_dir, zip_path)
            try:
                await message.answer_document(
                    document=FSInputFile(zip_path, filename=f"{clean_phone}_all_formats.zip"),
                    caption=(
                        f"🎉 <b>Готово!</b> Внутри архива находятся папка <code>tdata</code>, "
                        f"<code>{clean_phone}.session</code>, <code>{clean_phone}.json</code> "
                        f"и <code>{clean_phone}_strings.txt</code> (Telethon / Pyrogram StringSession).{next_hint}"
                    ),
                    reply_markup=done_markup,
                )
            finally:
                if os.path.exists(zip_path):
                    os.remove(zip_path)

        await status_msg.delete()
        if passkey_note_html:
            await message.answer(passkey_note_html.strip())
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
            "Выберите нужный раздел:"
        )
        try:
            await callback.message.edit_text(text, reply_markup=get_format_keyboard(user_id))
        except Exception:
            await callback.message.answer(text, reply_markup=get_format_keyboard(user_id))
    else:
        text = build_denial_text(user_id, status, record)
        try:
            await callback.message.edit_text(text, reply_markup=get_support_only_keyboard())
        except Exception:
            await callback.message.answer(text, reply_markup=get_support_only_keyboard())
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
        try:
            await callback.bot.send_message(
                chat_id=OWNER_ID,
                text=f"🔒 Пользователь закрыл <b>Тикет #{ticket['ticket_id']}</b> (ID: <code>{user_id}</code>).",
                reply_markup=get_admin_back_keyboard("admin_tickets_open", "🎫 Открытые тикеты"),
            )
        except Exception:
            pass

    await state.clear()
    allow_menu = is_user_allowed(user_id, callback.from_user.username)
    if allow_menu:
        await enter_menu_mode(state)
        await callback.message.answer(
            f"🔒 <b>Тикет #{ticket['ticket_id']} закрыт.</b>\n\nЕсли появится новый вопрос — кнопка «💬 Поддержка» всегда доступна ниже.",
            reply_markup=get_format_keyboard(user_id),
        )
    else:
        await callback.message.answer(
            f"🔒 <b>Тикет #{ticket['ticket_id']} закрыт.</b>",
            reply_markup=get_support_only_keyboard(),
        )
    await callback.answer("Тикет закрыт")


@router.message(SupportStates.in_ticket)
async def process_user_ticket_message(message: Message, state: FSMContext):
    if not message.from_user:
        return
    user_id = message.from_user.id
    username = message.from_user.username
    full_name = message.from_user.full_name or "Пользователь"

    if user_id == OWNER_ID:
        await enter_menu_mode(state)
        return

    open_ticket = find_open_ticket_by_user(user_id)
    is_new_ticket = open_ticket is None
    if open_ticket is None:
        open_ticket = create_support_ticket(user_id, username, full_name)
    else:
        if username:
            open_ticket["username"] = username.lstrip("@").lower()
        open_ticket["full_name"] = full_name

    ticket_id = int(open_ticket["ticket_id"])
    open_ticket["updated_at"] = time.time()
    await state.update_data(ticket_id=ticket_id)

    uname_disp = f"@{html.escape(username.lstrip('@'))}" if username else "без username"
    access_summary = format_user_access_summary(user_id, username)
    header = (
        f"🆕 <b>Новый Тикет #{ticket_id}</b>\n" if is_new_ticket else f"💬 <b>Новое сообщение в Тикет #{ticket_id}</b>\n"
    ) + (
        f"👤 Пользователь: {html.escape(full_name)} ({uname_disp})\n"
        f"🆔 ID: <code>{user_id}</code> | Доступ: <i>{html.escape(access_summary)}</i>"
    )

    is_plain_text = bool(
        message.text and not message.photo and not message.document and not message.video
        and not message.voice and not message.audio and not message.sticker
    )
    msg_hist_text = message.text if is_plain_text else f"[Вложение] {message.caption or ''}".strip()
    append_ticket_message(open_ticket, "user", msg_hist_text)

    try:
        if is_plain_text:
            sent_to_owner = await message.bot.send_message(
                chat_id=OWNER_ID,
                text=f"{header}\n\n📩 <b>Сообщение:</b>\n{html.escape(message.text)}",
                reply_markup=get_owner_ticket_keyboard(ticket_id),
            )
            open_ticket.setdefault("owner_msg_ids", []).append(sent_to_owner.message_id)
        else:
            hdr_msg = await message.bot.send_message(chat_id=OWNER_ID, text=header)
            copied = await message.copy_to(
                chat_id=OWNER_ID,
                reply_to_message_id=hdr_msg.message_id,
                reply_markup=get_owner_ticket_keyboard(ticket_id),
            )
            open_ticket.setdefault("owner_msg_ids", []).extend([hdr_msg.message_id, copied.message_id])

        save_tickets_db()
    except Exception as e:
        logger.error(f"Ошибка пересылки тикета #{ticket_id} владельцу {OWNER_ID}: {e}")
        await message.answer(
            "❌ Не удалось доставить сообщение администратору. Попробуйте чуть позже.",
            reply_markup=get_user_ticket_keyboard(ticket_id, allow_menu=is_user_allowed(user_id, username)),
        )
        return

    allow_menu = is_user_allowed(user_id, username)
    confirm_text = (
        f"✅ <b>Тикет #{ticket_id} создан и отправлен поддержке!</b>\n"
        "Ожидайте ответа здесь — вы можете дописать ещё детали или прикрепить файлы."
        if is_new_ticket
        else f"✅ Сообщение добавлено в <b>Тикет #{ticket_id}</b> и отправлено поддержке."
    )
    await message.answer(
        confirm_text,
        reply_markup=get_user_ticket_keyboard(ticket_id, allow_menu=allow_menu),
    )


def build_tickets_list_view(status_filter: str = "open") -> Tuple[str, InlineKeyboardMarkup]:
    all_t = tickets_db.get("tickets", [])
    if status_filter == "closed":
        filtered = [t for t in all_t if t.get("status") != "open"]
        title = f"📁 <b>Закрытые тикеты ({len(filtered)})</b>"
    else:
        filtered = [t for t in all_t if t.get("status") == "open"]
        title = f"🟢 <b>Открытые тикеты ({len(filtered)})</b>"

    rows: List[List[InlineKeyboardButton]] = []
    if not filtered:
        body = "\n\n<i>Тикетов в этом разделе пока нет.</i>"
    else:
        lines = [""]
        for t in reversed(filtered[-15:]):
            t_id = int(t["ticket_id"])
            t_uid = t.get("user_id")
            t_uname = f"@{t['username']}" if t.get("username") else (t.get("full_name") or f"ID {t_uid}")
            msgs = t.get("messages") or []
            last_preview = msgs[-1]["text"][:45].replace("\n", " ") if msgs else "без текста"
            lines.append(
                f"• <b>#{t_id}</b> — {html.escape(str(t_uname))} (<code>{t_uid}</code>)\n"
                f"  <i>{html.escape(last_preview)}</i>"
            )
            rows.append(
                [
                    InlineKeyboardButton(
                        text=f"🎫 #{t_id} • {str(t_uname)[:24]}",
                        callback_data=f"admin_ticket_view_{t_id}",
                    )
                ]
            )
        body = "\n".join(lines)

    other_cb = "admin_tickets_closed" if status_filter == "open" else "admin_tickets_open"
    other_txt = "📁 Закрытые" if status_filter == "open" else "🟢 Открытые"
    self_cb = "admin_tickets_open" if status_filter == "open" else "admin_tickets_closed"

    rows.append(
        [
            InlineKeyboardButton(text=other_txt, callback_data=other_cb),
            InlineKeyboardButton(text="🔄 Обновить", callback_data=self_cb),
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(text="🛠 В админ-панель", callback_data="admin_panel"),
        ]
    )
    return title + body, InlineKeyboardMarkup(inline_keyboard=rows)


def build_ticket_card_view(ticket: Dict[str, Any]) -> Tuple[str, InlineKeyboardMarkup]:
    t_id = int(ticket["ticket_id"])
    t_uid = ticket.get("user_id")
    t_uname = f"@{html.escape(ticket['username'])}" if ticket.get("username") else "без username"
    t_name = html.escape(ticket.get("full_name") or "Пользователь")
    is_open = ticket.get("status") == "open"
    status_badge = "🟢 Открыт" if is_open else "🔒 Закрыт"
    created_s = format_timestamp(ticket.get("created_at", time.time()))

    msgs = ticket.get("messages") or []
    hist_lines: List[str] = []
    for m in msgs[-10:]:
        who = "👤 Пользователь" if m.get("sender") == "user" else "👨‍💻 Поддержка"
        hist_lines.append(f"{who}: {html.escape(m.get('text', ''))}")
    history_block = "\n".join(hist_lines) if hist_lines else "<i>Сообщений в текстовой истории нет (возможно, только медиа без подписи).</i>"

    text = (
        f"🎫 <b>Карточка Тикета #{t_id}</b> ({status_badge})\n\n"
        f"👤 {t_name} ({t_uname})\n"
        f"🆔 ID: <code>{t_uid}</code>\n"
        f"🕒 Создан: <code>{created_s}</code>\n\n"
        f"💬 <b>История переписки:</b>\n{history_block}"
    )
    if len(text) > 3950:
        text = text[:3900] + "\n..."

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
            "ℹ️ Чтобы начать работу, выберите нужный раздел:",
            reply_markup=get_format_keyboard(uid),
        )


# --- MINI APP BACKEND (TELEGRAM WEBAPP API & STATIC HOSTING) ---


def verify_telegram_webapp_init_data(
    init_data: str, max_age_seconds: int = 86400
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Проверяет подпись Telegram WebApp initData через HMAC-SHA256 и срок действия auth_date.
    Возвращает (user_info, error_message).
    """
    raw = (init_data or "").strip()
    if not raw:
        return None, "Отсутствуют данные авторизации Telegram WebApp (initData)."

    try:
        pairs = parse_qsl(raw, keep_blank_values=True)
    except Exception:
        return None, "Некорректный формат initData."

    data_map: Dict[str, str] = {}
    for k, v in pairs:
        data_map[k] = v

    recv_hash = data_map.get("hash", "")
    if not recv_hash:
        return None, "Отсутствует подпись hash в initData."

    auth_date_raw = data_map.get("auth_date", "")
    try:
        auth_ts = int(auth_date_raw)
    except (TypeError, ValueError):
        return None, "Некорректный параметр auth_date."

    if abs(time.time() - auth_ts) > max_age_seconds:
        return None, "Сессия Mini App устарела. Закройте и откройте приложение снова."

    check_lines = [f"{k}={v}" for k, v in sorted((k, v) for k, v in pairs if k != "hash")]
    data_check_string = "\n".join(check_lines)

    secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode("utf-8"), hashlib.sha256).digest()
    expected_hash = hmac.new(
        secret_key, data_check_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(expected_hash, recv_hash.lower()):
        return None, "Подпись Telegram initData недействительна."

    user_raw = data_map.get("user")
    if not user_raw:
        return None, "В initData отсутствуют данные пользователя."

    try:
        user_obj = json.loads(user_raw)
        uid = int(user_obj["id"])
    except Exception:
        return None, "Не удалось разобрать профиль пользователя из initData."

    first_name = str(user_obj.get("first_name") or "").strip()
    last_name = str(user_obj.get("last_name") or "").strip()
    username = user_obj.get("username")
    if isinstance(username, str):
        username = username.strip().lstrip("@") or None
    else:
        username = None

    full_name = " ".join(p for p in (first_name, last_name) if p) or (
        f"@{username}" if username else f"ID {uid}"
    )

    return {
        "id": uid,
        "username": username,
        "first_name": first_name,
        "last_name": last_name,
        "full_name": full_name,
    }, None


def cleanup_expired_webapp_artifacts(ttl_seconds: int = 1800) -> None:
    now = time.time()
    for token in list(webapp_downloads.keys()):
        entry = webapp_downloads.get(token)
        if not entry or (now - float(entry.get("created_at", 0))) > ttl_seconds:
            removed = webapp_downloads.pop(token, None)
            if removed:
                wdir = removed.get("work_dir")
                if wdir and os.path.exists(wdir) and os.path.realpath(wdir).startswith("/tmp/"):
                    shutil.rmtree(wdir, ignore_errors=True)
                fpath = removed.get("file_path")
                if fpath and os.path.exists(fpath) and os.path.realpath(fpath).startswith("/tmp/"):
                    try:
                        os.remove(fpath)
                    except Exception:
                        pass

    for job_id in list(webapp_convert_jobs.keys()):
        job = webapp_convert_jobs.get(job_id)
        if not job or (now - float(job.get("created_at", 0))) > ttl_seconds:
            removed = webapp_convert_jobs.pop(job_id, None)
            if removed:
                wdir = removed.get("temp_dir")
                if wdir and os.path.exists(wdir) and os.path.realpath(wdir).startswith("/tmp/"):
                    shutil.rmtree(wdir, ignore_errors=True)


def serialize_access_summary(user_id: int, username: Optional[str]) -> Dict[str, Any]:
    now = time.time()
    status, record = get_user_access_status(user_id, username)
    converted_count = int((record or {}).get("converted_count") or 0)
    pk_info = get_user_passkey_status(user_id, username)

    if status == "owner":
        return {
            "status": "owner",
            "is_owner": True,
            "mode": "owner",
            "expires_at": None,
            "remaining_seconds": None,
            "quota_remaining": 0,
            "quota_expires_at": None,
            "quota_remaining_seconds": None,
            "converted_count": converted_count,
            "clear_access": True,
            "clear_unlimited": True,
            "clear_expires_at": None,
            "clear_quota": 0,
            "autosetup_access": True,
            "autosetup_unlimited": True,
            "autosetup_expires_at": None,
            "autosetup_quota": 0,
            "passkey_access": True,
            "passkey_unlimited": True,
            "passkey_expires_at": None,
            "passkey_quota": 0,
            "passkey_eligible": True,
            "passkey_slots": pk_info["slots_limit"],
            "passkey_used": pk_info["slots_used"],
            "passkey_slots_remaining": pk_info["slots_remaining"],
            "passkey_denial_reason": "",
            "denial_message": "",
        }

    mode = "none"
    expires_at = None
    remaining_seconds = None
    quota_remaining = int((record or {}).get("quota_remaining") or 0)
    quota_expires_at = (record or {}).get("quota_expires_at")
    quota_remaining_seconds = (
        max(0, int(quota_expires_at - now)) if quota_expires_at is not None else None
    )

    if record is not None:
        if has_active_subscription(record, now):
            mode = "subscription"
            expires_at = record.get("expires_at")
            remaining_seconds = max(0, int(expires_at - now)) if expires_at else None
        elif has_active_quota(record, now):
            mode = "quota"

    clear_rec = record or find_license_record(user_id=user_id, username=username)
    clear_unlim = has_clear_unlimited_record(clear_rec, now)
    clear_quota = get_clear_quota_for_record(clear_rec)
    clear_active = bool(clear_unlim or clear_quota > 0)
    clear_expires_at = clear_rec.get("clear_expires_at") if (clear_rec and clear_unlim) else None

    auto_unlim = has_autosetup_unlimited_record(clear_rec, now)
    auto_quota = get_autosetup_quota_for_record(clear_rec)
    auto_active = bool(auto_unlim or auto_quota > 0)
    auto_expires_at = clear_rec.get("autosetup_expires_at") if (clear_rec and auto_unlim) else None

    pk_unlim = has_passkey_unlimited_record(clear_rec, now)
    pk_quota = get_passkey_quota_for_record(clear_rec)
    pk_expires_at = clear_rec.get("passkey_expires_at") if (clear_rec and pk_unlim) else None

    denial_msg = ""
    offer = serialize_stars_offer()
    if status not in ("owner", "active"):
        if status == "expired":
            denial_msg = f"Срок действия вашей лицензии истёк. Обратитесь к администратору ({ADMIN_CONTACT})."
        elif status == "quota_expired":
            denial_msg = f"Время действия ваших лимитных конвертаций истекло. Обратитесь к {ADMIN_CONTACT}."
        elif status == "quota_exhausted":
            denial_msg = f"Ваши конвертации закончились (0 шт.). Обратитесь к {ADMIN_CONTACT} для продления."
        else:
            denial_msg = f"У вас нет активного доступа. Отправьте ваш Telegram ID ({user_id}) администратору ({ADMIN_CONTACT})."
        if offer["enabled"]:
            denial_msg += (
                f" Или купите {offer['conversions_count']} {format_conversions_word(offer['conversions_count'])} "
                f"за {offer['stars_price']} ⭐."
            )

    return {
        "status": status,
        "is_owner": False,
        "mode": mode,
        "expires_at": expires_at,
        "remaining_seconds": remaining_seconds,
        "quota_remaining": quota_remaining,
        "quota_expires_at": quota_expires_at,
        "quota_remaining_seconds": quota_remaining_seconds,
        "converted_count": converted_count,
        "clear_access": clear_active,
        "clear_unlimited": clear_unlim,
        "clear_expires_at": clear_expires_at,
        "clear_quota": clear_quota,
        "autosetup_access": auto_active,
        "autosetup_unlimited": auto_unlim,
        "autosetup_expires_at": auto_expires_at,
        "autosetup_quota": auto_quota,
        "passkey_access": pk_info["passkey_access"],
        "passkey_unlimited": pk_unlim,
        "passkey_expires_at": pk_expires_at,
        "passkey_quota": pk_quota,
        "passkey_eligible": pk_info["eligible"],
        "passkey_slots": pk_info["slots_limit"],
        "passkey_used": pk_info["slots_used"],
        "passkey_slots_remaining": pk_info["slots_remaining"],
        "passkey_denial_reason": pk_info["denial_reason"],
        "denial_message": denial_msg,
    }


def serialize_public_proxies_for_user(user_id: int) -> List[Dict[str, Any]]:
    rec = get_user_proxy_record(user_id) or {}
    rec_mode = str(rec.get("mode") or ("public" if rec.get("public_id") else "personal"))
    rec_pub_id = str(rec.get("public_id") or "")
    rec_enabled = bool(rec.get("enabled", True))
    out: List[Dict[str, Any]] = []
    for pub in get_active_public_proxies():
        _, pdict = parse_proxy_string(pub["url"])
        geo = format_proxy_geo_display(pub["url"], pub)
        out.append(
            {
                "id": pub["id"],
                "label": pub["label"],
                "masked_url": mask_public_proxy_for_user(pub["url"]),
                "scheme": pdict.get("proxy_type") if pdict else None,
                "host": pdict.get("addr") if pdict else None,
                "port": pdict.get("port") if pdict else None,
                "country_code": geo["country_code"],
                "country_name": geo["country_name"],
                "dial_code": geo["dial_code"],
                "flag": geo["flag"],
                "ip": geo["ip"],
                "display_label": geo["display_label"],
                "selected": rec_mode == "public" and rec_enabled and rec_pub_id == str(pub["id"]),
            }
        )
    return out


def serialize_public_proxies_for_admin() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for pub in public_proxies_db:
        _, pdict = parse_proxy_string(pub["url"])
        out.append(
            {
                "id": pub["id"],
                "label": pub["label"],
                "enabled": bool(pub.get("enabled", True)),
                "masked_url": mask_proxy_url(pub["url"]),
                "scheme": pdict.get("proxy_type") if pdict else None,
                "host": pdict.get("addr") if pdict else None,
                "port": pdict.get("port") if pdict else None,
                "last_test_ok": pub.get("last_test_ok") if isinstance(pub.get("last_test_ok"), bool) else None,
                "last_test_detail": pub.get("last_test_detail"),
                "last_tested_at": pub.get("last_tested_at"),
                "created_at": pub.get("created_at"),
            }
        )
    return out


def serialize_proxy_summary(user_id: int) -> Dict[str, Any]:
    public_list = serialize_public_proxies_for_user(user_id)
    url, _pdict, mode, pub, enabled = resolve_user_proxy_config(user_id)
    if mode not in ("personal", "public") or not url:
        return {
            "configured": False,
            "enabled": False,
            "mode": "none",
            "public_id": None,
            "public_label": None,
            "masked_url": "",
            "scheme": None,
            "host": None,
            "port": None,
            "country_code": None,
            "country_name": None,
            "dial_code": None,
            "flag": None,
            "ip": None,
            "display_label": None,
            "public_proxies": public_list,
        }
    _, parsed_dict = parse_proxy_string(url)
    target_entry = pub if mode == "public" else get_user_proxy_record(user_id)
    geo = format_proxy_geo_display(url, target_entry)
    return {
        "configured": True,
        "enabled": enabled,
        "mode": mode,
        "public_id": str(pub["id"]) if pub else None,
        "public_label": str(pub["label"]) if pub else None,
        "masked_url": mask_public_proxy_for_user(url) if mode == "public" else mask_proxy_url(url),
        "scheme": parsed_dict.get("proxy_type") if parsed_dict else None,
        "host": parsed_dict.get("addr") if parsed_dict else None,
        "port": parsed_dict.get("port") if parsed_dict else None,
        "country_code": geo["country_code"],
        "country_name": geo["country_name"],
        "dial_code": geo["dial_code"],
        "flag": geo["flag"],
        "ip": geo["ip"],
        "display_label": geo["display_label"],
        "public_proxies": public_list,
    }


def register_webapp_artifact(
    user_id: int,
    file_path: str,
    filename: str,
    kind: str,
    work_dir: Optional[str] = None,
    account_card: Optional[Dict[str, Any]] = None,
    badge_gif_path: Optional[str] = None,
) -> Dict[str, Any]:
    cleanup_expired_webapp_artifacts()
    token = secrets.token_urlsafe(24)
    size_bytes = os.path.getsize(file_path) if os.path.exists(file_path) else 0
    webapp_downloads[token] = {
        "user_id": user_id,
        "file_path": file_path,
        "filename": filename,
        "kind": kind,
        "work_dir": work_dir,
        "account_card": account_card,
        "badge_gif_path": badge_gif_path,
        "created_at": time.time(),
    }
    return {
        "token": token,
        "filename": filename,
        "kind": kind,
        "size_bytes": size_bytes,
    }


async def cleanup_webapp_auth_session(user_id: int, keep_temp_dir: bool = False) -> None:
    session_data = webapp_auth_sessions.pop(user_id, None)
    if not session_data:
        return

    qr_task = session_data.get("qr_task")
    cur_task = asyncio.current_task()
    if qr_task and not qr_task.done() and qr_task is not cur_task:
        qr_task.cancel()
        try:
            await qr_task
        except (asyncio.CancelledError, Exception):
            pass

    client = session_data.get("client")
    if (
        CancelCodeRequest is not None
        and client is not None
        and not session_data.get("authorized")
        and session_data.get("phone")
        and session_data.get("phone_code_hash")
    ):
        try:
            if client.is_connected():
                await asyncio.wait_for(
                    client(
                        CancelCodeRequest(
                            phone_number=str(session_data["phone"]),
                            phone_code_hash=str(session_data["phone_code_hash"]),
                        )
                    ),
                    timeout=2.0,
                )
        except Exception:
            pass
    await safe_disconnect_client(client, save_session=False)

    if not keep_temp_dir:
        temp_dir = session_data.get("temp_dir")
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)


async def require_webapp_user(
    request: web.Request,
    *,
    require_active: bool = True,
    require_owner: bool = False,
) -> Dict[str, Any]:
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    user, err = verify_telegram_webapp_init_data(init_data)
    if err or not user:
        raise web.HTTPUnauthorized(
            text=json.dumps({"error": err or "Неавторизованный запрос."}, ensure_ascii=False),
            content_type="application/json",
        )

    uid = int(user["id"])
    uname = user.get("username")
    track_known_user(uid, uname, user.get("full_name"))
    touch_online_user(uid, uname, user.get("full_name"), surface="miniapp", action="в Mini App")

    if require_owner and uid != OWNER_ID:
        raise web.HTTPForbidden(
            text=json.dumps({"error": "Доступ разрешён только владельцу бота."}, ensure_ascii=False),
            content_type="application/json",
        )

    if require_active:
        status, _rec = get_user_access_status(uid, uname)
        if status not in ("owner", "active"):
            raise web.HTTPForbidden(
                text=json.dumps({"error": "Лицензия неактивна или исчерпана."}, ensure_ascii=False),
                content_type="application/json",
            )

    return user


async def read_json_body(request: web.Request) -> Dict[str, Any]:
    try:
        data = await request.json()
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64url_decode(val: str) -> bytes:
    pad = "=" * ((4 - len(val) % 4) % 4)
    return base64.urlsafe_b64decode(val + pad)


def _cbor_encode(obj: Any) -> bytes:
    if isinstance(obj, int) and not isinstance(obj, bool):
        if obj >= 0:
            major, n = 0 << 5, obj
        else:
            major, n = 1 << 5, -1 - obj
        if n < 24:
            return bytes([major | n])
        if n < 256:
            return bytes([major | 24, n])
        if n < 65536:
            return bytes([major | 25]) + struct.pack(">H", n)
        if n < 4294967296:
            return bytes([major | 26]) + struct.pack(">I", n)
        return bytes([major | 27]) + struct.pack(">Q", n)
    if isinstance(obj, (bytes, bytearray)):
        raw = bytes(obj)
        head = (2 << 5)
        ln = len(raw)
        if ln < 24:
            hdr = bytes([head | ln])
        elif ln < 256:
            hdr = bytes([head | 24, ln])
        elif ln < 65536:
            hdr = bytes([head | 25]) + struct.pack(">H", ln)
        else:
            hdr = bytes([head | 26]) + struct.pack(">I", ln)
        return hdr + raw
    if isinstance(obj, str):
        raw = obj.encode("utf-8")
        head = (3 << 5)
        ln = len(raw)
        if ln < 24:
            hdr = bytes([head | ln])
        elif ln < 256:
            hdr = bytes([head | 24, ln])
        elif ln < 65536:
            hdr = bytes([head | 25]) + struct.pack(">H", ln)
        else:
            hdr = bytes([head | 26]) + struct.pack(">I", ln)
        return hdr + raw
    if isinstance(obj, (list, tuple)):
        head = (4 << 5)
        ln = len(obj)
        hdr = bytes([head | ln]) if ln < 24 else bytes([head | 24, ln])
        return hdr + b"".join(_cbor_encode(x) for x in obj)
    if isinstance(obj, dict):
        head = (5 << 5)
        ln = len(obj)
        hdr = bytes([head | ln]) if ln < 24 else bytes([head | 24, ln])
        return hdr + b"".join(_cbor_encode(k) + _cbor_encode(v) for k, v in obj.items())
    raise TypeError(f"Unsupported CBOR type: {type(obj)}")


def _read_tl_data_json(reader: Any) -> str:
    ctor = reader.read_int(signed=False)
    if ctor == 0x7D9074BA:
        return reader.tgread_string()
    # Fallback: read raw string if schema variant omits inner DataJSON ctor
    return reader.tgread_string()


def _read_tl_passkey_obj(reader: Any, expect_ctor: bool = True) -> Dict[str, Any]:
    if expect_ctor:
        _ctor = reader.read_int(signed=False)
    flags = reader.read_int()
    pk_id = reader.tgread_string()
    name = reader.tgread_string()
    date_ts = reader.read_int()
    sw_emoji_id = reader.read_long() if (flags & 1) else None
    last_usage = reader.read_int() if (flags & 2) else None
    return {
        "id": pk_id,
        "name": name,
        "date": date_ts,
        "software_emoji_id": sw_emoji_id,
        "last_usage_date": last_usage,
    }


class _TLDataJSON(TLObject):
    CONSTRUCTOR_ID = 0x7D9074BA

    def __init__(self, data: str):
        self.data = data

    def to_dict(self) -> Dict[str, Any]:
        return {"_": "DataJSON", "data": self.data}

    def _bytes(self) -> bytes:
        return struct.pack("<I", self.CONSTRUCTOR_ID) + self.serialize_bytes(self.data)


class _TLInputPasskeyResponseRegister(TLObject):
    CONSTRUCTOR_ID = 0x3E63935C

    def __init__(self, client_data: _TLDataJSON, attestation_data: bytes):
        self.client_data = client_data
        self.attestation_data = attestation_data

    def to_dict(self) -> Dict[str, Any]:
        return {"_": "InputPasskeyResponseRegister"}

    def _bytes(self) -> bytes:
        return (
            struct.pack("<I", self.CONSTRUCTOR_ID)
            + self.client_data._bytes()
            + self.serialize_bytes(self.attestation_data)
        )


class _TLInputPasskeyResponseLogin(TLObject):
    CONSTRUCTOR_ID = 0xC31FC14A

    def __init__(
        self,
        client_data: _TLDataJSON,
        authenticator_data: bytes,
        signature: bytes,
        user_handle: str,
    ):
        self.client_data = client_data
        self.authenticator_data = authenticator_data
        self.signature = signature
        self.user_handle = user_handle

    def to_dict(self) -> Dict[str, Any]:
        return {"_": "InputPasskeyResponseLogin"}

    def _bytes(self) -> bytes:
        return (
            struct.pack("<I", self.CONSTRUCTOR_ID)
            + self.client_data._bytes()
            + self.serialize_bytes(self.authenticator_data)
            + self.serialize_bytes(self.signature)
            + self.serialize_bytes(self.user_handle)
        )


class _TLInputPasskeyCredentialPublicKey(TLObject):
    CONSTRUCTOR_ID = 0x3C27B78F

    def __init__(self, cred_id: str, raw_id: str, response: TLObject):
        self.id = cred_id
        self.raw_id = raw_id
        self.response = response

    def to_dict(self) -> Dict[str, Any]:
        return {"_": "InputPasskeyCredentialPublicKey", "id": self.id}

    def _bytes(self) -> bytes:
        return (
            struct.pack("<I", self.CONSTRUCTOR_ID)
            + self.serialize_bytes(self.id)
            + self.serialize_bytes(self.raw_id)
            + self.response._bytes()
        )


class _InitPasskeyRegistrationRequest(TLRequest):
    CONSTRUCTOR_ID = 0x429547E8

    def to_dict(self) -> Dict[str, Any]:
        return {"_": "account.initPasskeyRegistration"}

    def _bytes(self) -> bytes:
        return struct.pack("<I", self.CONSTRUCTOR_ID)

    @classmethod
    def from_reader(cls, reader: Any) -> "_InitPasskeyRegistrationRequest":
        return cls()

    @classmethod
    def read_result(cls, reader: Any) -> str:
        ctor = reader.read_int(signed=False)
        if ctor == 0xE16B5CE1:
            return _read_tl_data_json(reader)
        if ctor == 0x7D9074BA:
            return reader.tgread_string()
        raise ValueError(f"Unexpected ctor for passkeyRegistrationOptions: {hex(ctor)}")


class _RegisterPasskeyRequest(TLRequest):
    CONSTRUCTOR_ID = 0x55B41FD6

    def __init__(self, credential: _TLInputPasskeyCredentialPublicKey):
        self.credential = credential

    def to_dict(self) -> Dict[str, Any]:
        return {"_": "account.registerPasskey"}

    def _bytes(self) -> bytes:
        return struct.pack("<I", self.CONSTRUCTOR_ID) + self.credential._bytes()

    @classmethod
    def from_reader(cls, reader: Any) -> "_RegisterPasskeyRequest":
        raise NotImplementedError()

    @classmethod
    def read_result(cls, reader: Any) -> Dict[str, Any]:
        return _read_tl_passkey_obj(reader, expect_ctor=True)


class _GetPasskeysRequest(TLRequest):
    CONSTRUCTOR_ID = 0xEA1F0C52

    def to_dict(self) -> Dict[str, Any]:
        return {"_": "account.getPasskeys"}

    def _bytes(self) -> bytes:
        return struct.pack("<I", self.CONSTRUCTOR_ID)

    @classmethod
    def read_result(cls, reader: Any) -> List[Dict[str, Any]]:
        ctor = reader.read_int(signed=False)
        if ctor != 0xF8E0AA1C:
            raise ValueError(f"Unexpected ctor for account.passkeys: {hex(ctor)}")
        vec_id = reader.read_int(signed=False)
        if vec_id != 0x1CB5C415:
            raise ValueError(f"Expected vector ctor, got {hex(vec_id)}")
        count = reader.read_int()
        return [_read_tl_passkey_obj(reader, expect_ctor=True) for _ in range(count)]


class _DeletePasskeyRequest(TLRequest):
    CONSTRUCTOR_ID = 0xF5B5563F

    def __init__(self, pk_id: str):
        self.id = pk_id

    def to_dict(self) -> Dict[str, Any]:
        return {"_": "account.deletePasskey", "id": self.id}

    def _bytes(self) -> bytes:
        return struct.pack("<I", self.CONSTRUCTOR_ID) + self.serialize_bytes(self.id)

    @classmethod
    def read_result(cls, reader: Any) -> bool:
        return bool(reader.tgread_object())


class _InitPasskeyLoginRequest(TLRequest):
    CONSTRUCTOR_ID = 0x518AD0B7

    def __init__(self, api_id: int, api_hash: str):
        self.api_id = int(api_id)
        self.api_hash = str(api_hash)

    def to_dict(self) -> Dict[str, Any]:
        return {"_": "auth.initPasskeyLogin", "api_id": self.api_id}

    def _bytes(self) -> bytes:
        return (
            struct.pack("<Ii", self.CONSTRUCTOR_ID, self.api_id)
            + self.serialize_bytes(self.api_hash)
        )

    @classmethod
    def read_result(cls, reader: Any) -> str:
        ctor = reader.read_int(signed=False)
        if ctor == 0xE2037789:
            return _read_tl_data_json(reader)
        if ctor == 0x7D9074BA:
            return reader.tgread_string()
        raise ValueError(f"Unexpected ctor for passkeyLoginOptions: {hex(ctor)}")


class _FinishPasskeyLoginRequest(TLRequest):
    CONSTRUCTOR_ID = 0x9857AD07

    def __init__(
        self,
        credential: _TLInputPasskeyCredentialPublicKey,
        from_dc_id: Optional[int] = None,
        from_auth_key_id: Optional[int] = None,
    ):
        self.credential = credential
        self.from_dc_id = from_dc_id
        self.from_auth_key_id = from_auth_key_id

    def to_dict(self) -> Dict[str, Any]:
        return {"_": "auth.finishPasskeyLogin"}

    def _bytes(self) -> bytes:
        flags = 0
        if self.from_dc_id is not None and self.from_auth_key_id is not None:
            flags |= 1
        out = struct.pack("<II", self.CONSTRUCTOR_ID, flags) + self.credential._bytes()
        if flags & 1:
            out += struct.pack("<iq", int(self.from_dc_id or 0), int(self.from_auth_key_id or 0))
        return out


def _friendly_passkey_error(exc: Exception) -> str:
    msg = str(exc or "").strip()
    rpc_msg = str(getattr(exc, "message", "") or "").strip()
    combined_upper = f"{msg} {rpc_msg} {type(exc).__name__}".upper()
    if any(
        marker in combined_upper
        for marker in (
            "SESSION_TOO_FRESH",
            "FRESH_RESET_AUTHORISATION",
            "TOO NEW",
            "TOO FRESH",
            "RESET OTHER AUTHORISATIONS",
            "24 HOURS",
        )
    ):
        return (
            "Telegram отклонил создание Passkey: текущая сессия слишком новая (возраст авторизации меньше 24 часов). "
            "Даже если вы только что вошли и сразу экспортировали TData или .session — сама сессия всё равно моложе 24 часов. "
            "Загрузите отлежавшуюся сессию старше 24+ часов через TData (.zip) или .session + .json."
        )
    if "PASSKEYS_TOO_MUCH" in combined_upper or "PASSKEY_LIMIT" in combined_upper:
        return "На этом Telegram-аккаунте достигнут максимум сохранённых Passkey."
    if "PASSKEY_CREDENTIAL_NOT_FOUND" in combined_upper or "CREDENTIAL_INVALID" in combined_upper:
        return "Ключ доступа не найден или был удалён в настройках Telegram-аккаунта."
    if "FROZEN_METHOD_INVALID" in combined_upper or "AUTH_KEY_UNREGISTERED" in combined_upper:
        return "Сессия аккаунта недействительна или заморожена Telegram."
    return msg or type(exc).__name__


def _build_passkey_webauthn_registration(options_json: str) -> Dict[str, Any]:
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec
    except ImportError as imp_err:
        raise RuntimeError(
            "Не установлена библиотека cryptography. Выполните pip install -r requirements.txt."
        ) from imp_err

    parsed = json.loads(options_json)
    pub_opts = parsed.get("publicKey") if isinstance(parsed.get("publicKey"), dict) else parsed
    challenge = str(pub_opts.get("challenge") or "")
    rp = pub_opts.get("rp") or {}
    rp_id = str(rp.get("id") or PASSKEY_RP_ID)
    user_info = pub_opts.get("user") or {}
    user_handle = str(user_info.get("id") or "")
    if not challenge:
        raise ValueError("Telegram не передал challenge для регистрации Passkey.")

    private_key = ec.generate_private_key(ec.SECP256R1())
    pub_numbers = private_key.public_key().public_numbers()
    x_bytes = pub_numbers.x.to_bytes(32, "big")
    y_bytes = pub_numbers.y.to_bytes(32, "big")
    priv_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")

    cred_raw = secrets.token_bytes(32)
    cred_id = _b64url_encode(cred_raw)

    client_data_str = json.dumps(
        {
            "type": "webauthn.create",
            "challenge": challenge,
            "origin": f"https://{rp_id}",
            "crossOrigin": False,
        },
        separators=(",", ":"),
    )

    cose_key = _cbor_encode(
        {
            1: 2,   # kty: EC2
            3: -7,  # alg: ES256
            -1: 1,  # crv: P-256
            -2: x_bytes,
            -3: y_bytes,
        }
    )
    rp_hash = hashlib.sha256(rp_id.encode("utf-8")).digest()
    aaguid = b"\x00" * 16
    auth_data = (
        rp_hash
        + b"\x45"  # UP | UV | AT
        + struct.pack(">I", 0)
        + aaguid
        + struct.pack(">H", len(cred_raw))
        + cred_raw
        + cose_key
    )
    attestation_data = _cbor_encode(
        {
            "fmt": "none",
            "attStmt": {},
            "authData": auth_data,
        }
    )
    return {
        "rp_id": rp_id,
        "user_handle": user_handle,
        "cred_id": cred_id,
        "private_key_pem": priv_pem,
        "client_data_str": client_data_str,
        "attestation_data": attestation_data,
    }


def _build_passkey_webauthn_assertion(options_json: str, pk_record: Dict[str, Any]) -> Dict[str, Any]:
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
    except ImportError as imp_err:
        raise RuntimeError(
            "Не установлена библиотека cryptography. Выполните pip install -r requirements.txt."
        ) from imp_err

    parsed = json.loads(options_json)
    pub_opts = parsed.get("publicKey") if isinstance(parsed.get("publicKey"), dict) else parsed
    challenge = str(pub_opts.get("challenge") or "")
    rp_id = str(pub_opts.get("rpId") or pk_record.get("rp_id") or PASSKEY_RP_ID)
    if not challenge:
        raise ValueError("Telegram не передал challenge для входа по Passkey.")

    client_data_str = json.dumps(
        {
            "type": "webauthn.get",
            "challenge": challenge,
            "origin": f"https://{rp_id}",
            "crossOrigin": False,
        },
        separators=(",", ":"),
    )
    client_data_hash = hashlib.sha256(client_data_str.encode("utf-8")).digest()
    sign_count = int(pk_record.get("sign_count") or 0) + 1
    rp_hash = hashlib.sha256(rp_id.encode("utf-8")).digest()
    auth_data = rp_hash + b"\x05" + struct.pack(">I", sign_count)  # UP | UV

    private_key = serialization.load_pem_private_key(
        str(pk_record["private_key_pem"]).encode("utf-8"),
        password=None,
    )
    signature = private_key.sign(auth_data + client_data_hash, ec.ECDSA(hashes.SHA256()))
    cred_id = str(pk_record.get("credential_id") or "")
    user_handle = str(pk_record.get("user_handle") or "")
    return {
        "cred_id": cred_id,
        "user_handle": user_handle,
        "client_data_str": client_data_str,
        "authenticator_data": auth_data,
        "signature": signature,
        "sign_count": sign_count,
    }


async def register_passkey_for_client(
    client: TelegramClient,
    creator_uid: int,
    creator_uname: Optional[str],
    *,
    source: str = "login",
    phone_hint: Optional[str] = None,
    two_fa: Optional[str] = None,
    me: Any = None,
) -> Dict[str, Any]:
    pk_status = get_user_passkey_status(creator_uid, creator_uname)
    if not pk_status["eligible"]:
        raise ValueError(pk_status["denial_reason"])
    if not pk_status["can_create"]:
        raise ValueError(
            f"Достигнут лимит слотов Ключей доступа ({pk_status['slots_used']} из {pk_status['slots_limit']}). "
            "Вы можете докупить дополнительные слоты через службу поддержки."
        )

    try:
        if me is None:
            me = await asyncio.wait_for(client.get_me(), timeout=15.0)
        opts_json = await asyncio.wait_for(client(_InitPasskeyRegistrationRequest()), timeout=15.0)
        webauthn_reg = _build_passkey_webauthn_registration(opts_json)
        cred = _TLInputPasskeyCredentialPublicKey(
            cred_id=webauthn_reg["cred_id"],
            raw_id=webauthn_reg["cred_id"],
            response=_TLInputPasskeyResponseRegister(
                client_data=_TLDataJSON(webauthn_reg["client_data_str"]),
                attestation_data=webauthn_reg["attestation_data"],
            ),
        )
        tl_pk = await asyncio.wait_for(client(_RegisterPasskeyRequest(cred)), timeout=15.0)
    except Exception as e:
        raise ValueError(_friendly_passkey_error(e)) from e

    raw_phone = phone_hint or (getattr(me, "phone", None) if me else None)
    clean_phone = str(raw_phone).lstrip("+") if raw_phone else None
    pk_local_id = f"pk_{secrets.token_hex(8)}"
    record = save_user_passkey(
        creator_uid,
        {
            "id": pk_local_id,
            "creator_user_id": int(creator_uid),
            "creator_username": creator_uname.lstrip("@").lower() if creator_uname else None,
            "name": str(tl_pk.get("name") or "Obsidian Studio"),
            "credential_id": webauthn_reg["cred_id"],
            "telegram_passkey_id": str(tl_pk.get("id") or webauthn_reg["cred_id"]),
            "rp_id": webauthn_reg["rp_id"],
            "user_handle": webauthn_reg["user_handle"],
            "private_key_pem": webauthn_reg["private_key_pem"],
            "sign_count": 0,
            "tg_user_id": int(getattr(me, "id", 0) or 0) or None,
            "phone": f"+{clean_phone}" if clean_phone else None,
            "username": getattr(me, "username", None) if me else None,
            "first_name": getattr(me, "first_name", None) if me else None,
            "last_name": getattr(me, "last_name", None) if me else None,
            "two_fa": two_fa,
            "source": source,
            "created_at": time.time(),
            "last_used_at": None,
        },
    )
    consume_addon_quota(creator_uid, creator_uname, "passkey", 1)
    return serialize_passkey_item(record)


async def create_passkey_from_uploaded_files(
    creator_uid: int,
    creator_uname: Optional[str],
    mode: str,
    uploaded_paths: List[str],
    work_dir: str,
    account_index: int = 0,
) -> Dict[str, Any]:
    pk_status = get_user_passkey_status(creator_uid, creator_uname)
    if not pk_status["eligible"]:
        raise ValueError(pk_status["denial_reason"])
    if not pk_status["can_create"]:
        raise ValueError(
            f"Достигнут лимит слотов Ключей доступа ({pk_status['slots_used']} из {pk_status['slots_limit']})."
        )

    client: Optional[TelegramClient] = None
    two_fa_val: Optional[str] = None
    try:
        if mode == "tdata":
            zip_file = next((p for p in uploaded_paths if p.lower().endswith(".zip")), None)
            if not zip_file:
                raise ValueError("ZIP-архив TData не найден.")
            ext_dir = os.path.join(work_dir, "pk_tdata_ext")
            safe_extract_zip(zip_file, ext_dir)
            tdata_dir = find_tdata_directory(ext_dir)
            if not tdata_dir:
                raise ValueError("Внутри архива не найдена папка tdata или файл key_datas.")
            tdesk = _load_tdesktop_safe(tdata_dir)
            accounts = list(tdesk.accounts)
            idx = max(0, min(account_index, len(accounts) - 1))
            tmp_sess = os.path.join(work_dir, f"pk_td_{idx}")
            client = await create_client_from_tdesktop(accounts[idx], tmp_sess, timeout=12.0, user_id=creator_uid)
            await asyncio.wait_for(client.connect(), timeout=15.0)
            if not await asyncio.wait_for(client.is_user_authorized(), timeout=10.0):
                raise ValueError("Сессия из TData не авторизована или аннулирована Telegram.")
            return await register_passkey_for_client(
                client,
                creator_uid,
                creator_uname,
                source="tdata",
            )

        session_file: Optional[str] = None
        json_file: Optional[str] = None
        zip_file: Optional[str] = None
        for p in uploaded_paths:
            low = p.lower()
            if low.endswith(".zip"):
                zip_file = p
            elif low.endswith(".session"):
                session_file = p
            elif low.endswith(".json"):
                json_file = p
        if zip_file and not session_file:
            ext_dir = os.path.join(work_dir, "pk_sess_ext")
            safe_extract_zip(zip_file, ext_dir)
            all_sessions: List[str] = []
            all_jsons: List[str] = []
            for root_d, _dirs, files in os.walk(ext_dir):
                for fn in files:
                    fp = os.path.join(root_d, fn)
                    if fn.lower().endswith(".session"):
                        all_sessions.append(fp)
                    elif fn.lower().endswith(".json"):
                        all_jsons.append(fp)
            if all_sessions:
                session_file = all_sessions[0]
                stem = os.path.splitext(os.path.basename(session_file))[0]
                for jfp in all_jsons:
                    if os.path.splitext(os.path.basename(jfp))[0] == stem:
                        json_file = jfp
                        break
                if not json_file and len(all_jsons) == 1:
                    json_file = all_jsons[0]

        if not session_file:
            raise ValueError("Файл .session не найден среди загруженных файлов.")

        json_data: Optional[Dict[str, Any]] = None
        if json_file and os.path.exists(json_file):
            with open(json_file, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    json_data = loaded
        if isinstance(json_data, dict):
            two_fa_val = str(json_data.get("twoFA") or json_data.get("twofa") or "").strip() or None

        api_params = build_api_from_json(json_data)
        session_base = os.path.splitext(session_file)[0]
        client = build_telethon_client(
            session_base,
            api_params,
            proxy_cfg=get_telethon_proxy(creator_uid),
            timeout=12.0,
        )
        await asyncio.wait_for(client.connect(), timeout=15.0)
        if not await asyncio.wait_for(client.is_user_authorized(), timeout=10.0):
            raise ValueError("Сессия .session не авторизована или аннулирована Telegram.")
        return await register_passkey_for_client(
            client,
            creator_uid,
            creator_uname,
            source="session",
            two_fa=two_fa_val,
        )
    finally:
        await safe_disconnect_client(client, save_session=False)


async def export_artifacts_from_passkey(
    creator_uid: int,
    creator_uname: Optional[str],
    passkey_id: str,
    target_format: str,
    session_pack: str = "separate",
) -> Dict[str, Any]:
    pk_status = get_user_passkey_status(creator_uid, creator_uname)
    if not pk_status["eligible"]:
        raise ValueError(pk_status["denial_reason"])

    pk_rec = load_user_passkey(creator_uid, passkey_id)
    if not pk_rec:
        raise ValueError("Ключ доступа (Passkey) не найден в вашем хранилище.")

    fmt = "tdata" if target_format == "tdata" else "session"
    work_dir = f"/tmp/wa_pk_export_{creator_uid}_{int(time.time())}_{secrets.token_hex(4)}"
    os.makedirs(work_dir, exist_ok=True)
    proxy_cfg = get_telethon_proxy(creator_uid)
    _prof, api_params = create_api_profile(
        "desktop",
        phone=pk_rec.get("phone"),
        force_official_desktop=True,
    )
    sess_base = os.path.join(work_dir, f"pk_login_{int(time.time())}")
    client = build_telethon_client(sess_base, api_params, proxy_cfg=proxy_cfg, timeout=15.0)

    migrate_errors: Tuple[Any, ...] = tuple(
        err for err in (PhoneMigrateError, NetworkMigrateError, UserMigrateError) if err is not None
    )

    try:
        await asyncio.wait_for(client.connect(), timeout=15.0)
        api_id = int(getattr(api_params, "api_id", OFFICIAL_DESKTOP_API_ID) or OFFICIAL_DESKTOP_API_ID)
        api_hash = str(getattr(api_params, "api_hash", OFFICIAL_DESKTOP_API_HASH) or OFFICIAL_DESKTOP_API_HASH)

        auth_res = None
        last_sign_count = int(pk_rec.get("sign_count") or 0)
        for _mig_attempt in range(3):
            opts_json = await asyncio.wait_for(
                client(_InitPasskeyLoginRequest(api_id=api_id, api_hash=api_hash)),
                timeout=15.0,
            )
            assertion = _build_passkey_webauthn_assertion(opts_json, pk_rec)
            last_sign_count = assertion["sign_count"]
            cred = _TLInputPasskeyCredentialPublicKey(
                cred_id=assertion["cred_id"],
                raw_id=assertion["cred_id"],
                response=_TLInputPasskeyResponseLogin(
                    client_data=_TLDataJSON(assertion["client_data_str"]),
                    authenticator_data=assertion["authenticator_data"],
                    signature=assertion["signature"],
                    user_handle=assertion["user_handle"],
                ),
            )
            try:
                auth_res = await asyncio.wait_for(client(_FinishPasskeyLoginRequest(cred)), timeout=15.0)
                break
            except migrate_errors as mig_err:
                new_dc = getattr(mig_err, "new_dc", None)
                if isinstance(new_dc, int) and new_dc > 0:
                    await client._switch_dc(new_dc)
                    _sync_client_init_fingerprint(client, api_params, phone=pk_rec.get("phone"))
                    continue
                raise
            except Exception as rpc_err:
                m_dc = re.search(r"(?:PHONE|NETWORK|USER)_MIGRATE_(\d+)", str(rpc_err).upper())
                if m_dc:
                    await client._switch_dc(int(m_dc.group(1)))
                    _sync_client_init_fingerprint(client, api_params, phone=pk_rec.get("phone"))
                    continue
                raise

        if auth_res is None:
            raise ValueError("Не удалось завершить авторизацию через Passkey.")

        auth_user = getattr(auth_res, "user", None)
        if auth_user is not None and hasattr(client, "_on_login"):
            await client._on_login(auth_user)
        _flush_client_session_quiet(client)

        if not await asyncio.wait_for(client.is_user_authorized(), timeout=10.0):
            raise ValueError("Telegram не подтвердил сессию после входа по Passkey.")

        me = await asyncio.wait_for(client.get_me(), timeout=15.0)
        raw_phone = getattr(me, "phone", None) if me else pk_rec.get("phone")
        clean_phone = str(raw_phone).lstrip("+") if raw_phone else str(getattr(me, "id", pk_rec.get("tg_user_id") or creator_uid))
        display_label = f"+{clean_phone}" if raw_phone else f"ID {getattr(me, 'id', creator_uid)}"
        two_fa_password = pk_rec.get("two_fa")

        artifacts: List[Dict[str, Any]] = []
        if fmt == "tdata":
            tdata_dir = os.path.join(work_dir, "tdata")
            await export_verified_tdata_from_client(
                client,
                tdata_dir,
                api_params=api_params,
                me=me,
                two_fa=two_fa_password,
                timeout=25.0,
            )
            await _send_offline_before_disconnect(client)
            await safe_disconnect_client(client, save_session=True)
            zip_path = os.path.join(work_dir, f"{clean_phone}_tdata.zip")
            zip_path, _entries = build_tdata_zip(tdata_dir, zip_path)
            artifacts.append(
                register_webapp_artifact(creator_uid, zip_path, f"{clean_phone}_tdata.zip", "tdata", work_dir=work_dir)
            )
        else:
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
                "tz_offset": infer_tz_offset_for_phone(raw_phone),
                "dc_id": int(getattr(getattr(client, "session", None), "dc_id", 0) or 0) or None,
                "ipv6": False,
                "twoFA": two_fa_password,
                "user_id": getattr(me, "id", None),
                "first_name": getattr(me, "first_name", None),
                "last_name": getattr(me, "last_name", None),
                "username": getattr(me, "username", None),
                "proxy": format_proxy_for_session_json(proxy_cfg),
            }
            j_file = os.path.join(work_dir, f"{clean_phone}.json")
            with open(j_file, "w", encoding="utf-8") as f:
                json.dump(json_data, f, ensure_ascii=False, indent=4)
            await _send_offline_before_disconnect(client)
            await safe_disconnect_client(client, save_session=True)
            s_file = os.path.join(work_dir, f"{clean_phone}.session")
            if os.path.exists(f"{sess_base}.session") and os.path.abspath(f"{sess_base}.session") != os.path.abspath(s_file):
                shutil.move(f"{sess_base}.session", s_file)
            if str(session_pack or "").lower() == "zip":
                zip_path = os.path.join(work_dir, f"{clean_phone}_session.zip")
                build_session_pair_zip([s_file, j_file], zip_path)
                artifacts.append(
                    register_webapp_artifact(
                        creator_uid, zip_path, f"{clean_phone}_session.zip", "archive", work_dir=work_dir
                    )
                )
            else:
                artifacts.append(
                    register_webapp_artifact(creator_uid, s_file, f"{clean_phone}.session", "session", work_dir=work_dir)
                )
                artifacts.append(
                    register_webapp_artifact(creator_uid, j_file, f"{clean_phone}.json", "json", work_dir=work_dir)
                )

        pk_rec["sign_count"] = last_sign_count
        pk_rec["last_used_at"] = time.time()
        if raw_phone:
            pk_rec["phone"] = f"+{clean_phone}"
        if me and getattr(me, "username", None):
            pk_rec["username"] = me.username
        saved_pk = save_user_passkey(creator_uid, pk_rec)
        record_user_conversion(creator_uid, creator_uname, count=1)

        return {
            "artifacts": artifacts,
            "phone_label": display_label,
            "format": fmt,
            "passkey": serialize_passkey_item(saved_pk),
        }
    except Exception as e:
        await safe_disconnect_client(client, save_session=False)
        shutil.rmtree(work_dir, ignore_errors=True)
        raise ValueError(_friendly_passkey_error(e)) from e




# ============================================================================
# AUTOMATIC ACCOUNT CARD CHECKS (SPAMBLOCK, AGE, PHOTO, 2FA, PASSKEY, EMAIL)
# ============================================================================

_TG_ID_AGE_ANCHORS = [
    (100_000, (2013, 8)),
    (2_000_000, (2013, 11)),
    (15_000_000, (2014, 2)),
    (50_000_000, (2014, 9)),
    (100_000_000, (2015, 4)),
    (200_000_000, (2016, 4)),
    (350_000_000, (2017, 5)),
    (500_000_000, (2018, 2)),
    (750_000_000, (2018, 12)),
    (1_000_000_000, (2019, 11)),
    (1_300_000_000, (2020, 7)),
    (1_600_000_000, (2021, 3)),
    (1_900_000_000, (2021, 9)),
    (5_000_000_000, (2022, 1)),
    (5_500_000_000, (2022, 9)),
    (6_100_000_000, (2023, 5)),
    (6_800_000_000, (2024, 1)),
    (7_400_000_000, (2024, 9)),
    (8_000_000_000, (2025, 4)),
    (8_600_000_000, (2026, 2)),
]

_RU_MONTHS = (
    "январь", "февраль", "март", "апрель", "май", "июнь",
    "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь",
)


def estimate_telegram_account_age(tg_user_id: int) -> Dict[str, str]:
    """Оценивает приблизительную дату создания и возраст аккаунта по Telegram user_id."""
    try:
        uid = int(tg_user_id)
    except Exception:
        return {"created_date_label": "неизвестно", "account_age_label": "—"}
    if uid <= 0:
        return {"created_date_label": "неизвестно", "account_age_label": "—"}

    def _to_months(ym: tuple) -> float:
        return ym[0] * 12 + (ym[1] - 1)

    if uid <= _TG_ID_AGE_ANCHORS[0][0]:
        est_months = _to_months(_TG_ID_AGE_ANCHORS[0][1])
    elif uid >= _TG_ID_AGE_ANCHORS[-1][0]:
        est_months = _to_months(_TG_ID_AGE_ANCHORS[-1][1])
    else:
        est_months = _to_months(_TG_ID_AGE_ANCHORS[0][1])
        for i in range(len(_TG_ID_AGE_ANCHORS) - 1):
            id_lo, ym_lo = _TG_ID_AGE_ANCHORS[i]
            id_hi, ym_hi = _TG_ID_AGE_ANCHORS[i + 1]
            if id_lo <= uid <= id_hi:
                ratio = (uid - id_lo) / max(1, (id_hi - id_lo))
                est_months = _to_months(ym_lo) + ratio * (_to_months(ym_hi) - _to_months(ym_lo))
                break

    year = int(est_months // 12)
    month_idx = max(0, min(11, int(est_months % 12)))
    created_label = f"{_RU_MONTHS[month_idx]} {year}"

    now_tm = time.localtime()
    total_months_now = now_tm.tm_year * 12 + (now_tm.tm_mon - 1)
    diff = max(0, total_months_now - int(est_months))
    years = diff // 12
    months = diff % 12
    if years > 0 and months > 0:
        age_label = f"{years} л. {months} мес." if years >= 5 else f"{years} г. {months} мес."
    elif years > 0:
        age_label = f"{years} л." if years >= 5 else f"{years} г."
    elif months > 0:
        age_label = f"{months} мес."
    else:
        age_label = "< 1 мес."

    return {
        "created_date_label": created_label,
        "account_age_label": age_label,
    }


async def check_account_spamblock(client: TelegramClient) -> Dict[str, str]:
    """Автоматически проверяет статус спамблока через @SpamBot и удаляет диалог."""
    spambot_entity = None
    try:
        spambot_entity = await asyncio.wait_for(client.get_entity("SpamBot"), timeout=8.0)
        sent_msg = await asyncio.wait_for(
            client.send_message(spambot_entity, "/start"),
            timeout=8.0,
        )
        reply_text = ""
        for _ in range(8):
            await asyncio.sleep(0.55)
            msgs = await asyncio.wait_for(client.get_messages(spambot_entity, limit=3), timeout=8.0)
            for msg in msgs:
                if getattr(msg, "out", False):
                    continue
                if getattr(msg, "id", 0) > getattr(sent_msg, "id", 0) and (getattr(msg, "message", "") or "").strip():
                    reply_text = msg.message.strip()
                    break
            if reply_text:
                break

        low = reply_text.lower()
        if not reply_text:
            return {
                "spamblock_status": "unchecked",
                "spamblock_label": "Не проверен",
                "spamblock_detail": "Таймаут ответа @SpamBot",
            }
        if any(p in low for p in ("good news", "no limits", "свободен", "никаких ограничений", "не ограничен")):
            return {
                "spamblock_status": "clean",
                "spamblock_label": "Спамблока нет",
                "spamblock_detail": "Ограничений нет",
            }
        if any(p in low for p in ("permanently", "навсегда", "бессроч")):
            return {
                "spamblock_status": "permanent",
                "spamblock_label": "Вечный спамблок",
                "spamblock_detail": reply_text[:120],
            }
        if any(p in low for p in ("until ", "temporarily", "временно", "ограничен до", "release")):
            m = re.search(r"(?:until|до)\s+([0-9]{1,2}\s+[A-Za-zА-Яа-яё]+\s+[0-9]{4}(?:,\s*[0-9]{1,2}:[0-9]{2})?)", reply_text, re.I)
            detail = f"До {m.group(1)}" if m else "Временное ограничение"
            return {
                "spamblock_status": "temporary",
                "spamblock_label": "Временный спамблок",
                "spamblock_detail": detail,
            }
        return {
            "spamblock_status": "temporary",
            "spamblock_label": "Есть ограничения",
            "spamblock_detail": reply_text[:120],
        }
    except Exception as e:
        logger.warning(f"Spamblock check skipped: {e}")
        return {
            "spamblock_status": "unchecked",
            "spamblock_label": "Не проверен",
            "spamblock_detail": "Не удалось проверить @SpamBot",
        }
    finally:
        if spambot_entity is not None:
            try:
                await asyncio.wait_for(client.delete_dialog(spambot_entity), timeout=6.0)
            except Exception:
                pass




# ============================================================================
# CRISP ANIMATED GIF ACCOUNT BADGE RENDERER (2x SUPERSAMPLED, NO BLUR)
# ============================================================================

def _find_pil_font(size: int, bold: bool = False, mono: bool = False) -> Any:
    from PIL import ImageFont
    if mono:
        candidates = [
            "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-SemiBold.ttf" if bold else "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
            "C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf",
        ]
    else:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf" if bold else "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
            "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    try:
        return ImageFont.load_default(size=size)
    except Exception:
        return ImageFont.load_default()


def _truncate_text_to_width(draw: Any, text: str, font: Any, max_width: int) -> str:
    txt = (text or "").strip()
    if not txt:
        return ""
    if draw.textlength(txt, font=font) <= max_width:
        return txt
    ell = "…"
    while len(txt) > 1 and draw.textlength(txt + ell, font=font) > max_width:
        txt = txt[:-1]
    return txt.rstrip() + ell


def _draw_mini_flag(draw: Any, x: int, y: int, w: int, h: int, code: str) -> None:
    cc = (code or "").upper()
    stripes_h = {
        "RU": [(255, 255, 255), (0, 57, 166), (213, 43, 30)],
        "UA": [(0, 87, 183), (255, 215, 0)],
        "DE": [(20, 20, 20), (221, 0, 0), (255, 206, 0)],
        "NL": [(174, 28, 40), (255, 255, 255), (33, 70, 139)],
        "PL": [(255, 255, 255), (220, 20, 60)],
        "AT": [(237, 41, 57), (255, 255, 255), (237, 41, 57)],
        "ES": [(170, 21, 27), (241, 191, 0), (241, 191, 0), (170, 21, 27)],
        "BY": [(200, 49, 62), (200, 49, 62), (74, 166, 87)],
        "BG": [(255, 255, 255), (0, 150, 110), (214, 38, 18)],
        "ID": [(206, 17, 38), (255, 255, 255)],
        "AM": [(217, 0, 18), (0, 51, 160), (242, 168, 0)],
    }
    stripes_v = {
        "FR": [(0, 85, 164), (255, 255, 255), (239, 65, 53)],
        "IT": [(0, 146, 70), (255, 255, 255), (206, 43, 55)],
        "RO": [(0, 43, 127), (252, 209, 22), (206, 17, 38)],
        "BE": [(20, 20, 20), (253, 218, 36), (239, 51, 64)],
    }
    if cc in stripes_h:
        cols = stripes_h[cc]
        step = h / len(cols)
        for i, c in enumerate(cols):
            draw.rectangle([x, int(y + i * step), x + w, int(y + (i + 1) * step)], fill=c + (255,))
    elif cc in stripes_v:
        cols = stripes_v[cc]
        step = w / len(cols)
        for i, c in enumerate(cols):
            draw.rectangle([int(x + i * step), y, int(x + (i + 1) * step), y + h], fill=c + (255,))
    elif cc == "US":
        draw.rectangle([x, y, x + w, y + h], fill=(178, 34, 52, 255))
        for i in (1, 3, 5):
            sy = int(y + i * (h / 7))
            draw.rectangle([x, sy, x + w, int(sy + h / 7)], fill=(255, 255, 255, 255))
        draw.rectangle([x, y, int(x + w * 0.45), int(y + h * 0.56)], fill=(60, 59, 110, 255))
    else:
        draw.rectangle([x, y, x + w, y + h], fill=(120, 26, 42, 255))
        draw.rectangle([x, int(y + h * 0.4), x + w, int(y + h * 0.6)], fill=(239, 35, 60, 255))
    draw.rectangle([x, y, x + w, y + h], outline=(255, 255, 255, 70), width=2)


def render_account_badge_gif(account_card: Dict[str, Any], out_path: str) -> Optional[str]:
    """
    Генерирует чёткую, неразмытую анимированную GIF-карточку аккаунта (идентичную бейджу в MiniApp).
    Рендеринг выполняется в 2x supersampling (960x600 -> 480x300 LANCZOS) без зернистого дитеринга.
    Без Passkey и без дублирования Firstname возле @username.
    """
    try:
        import math
        from PIL import Image, ImageDraw
    except Exception as e:
        logger.warning(f"Pillow unavailable for GIF badge: {e}")
        return None

    try:
        OUT_W, OUT_H = 480, 300
        SS = 2
        W, H = OUT_W * SS, OUT_H * SS  # 960 x 600

        # ---- 1. Build crisp static backdrop (Blood Crimson Obsidian) ----
        bg = Image.new("RGBA", (W, H), (4, 1, 2, 255))
        glow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow_layer)
        # Subtle top-left & bottom-right crimson radial ambiance
        for r in range(360, 0, -24):
            alpha = int(26 * (1 - r / 360) ** 1.6)
            gd.ellipse([120 - r, -40 - r, 120 + r, -40 + r], fill=(239, 35, 60, alpha))
        for r in range(320, 0, -24):
            alpha = int(22 * (1 - r / 320) ** 1.6)
            gd.ellipse([W - 90 - r, H + 30 - r, W - 90 + r, H + 30 + r], fill=(153, 27, 27, alpha))
        bg = Image.alpha_composite(bg, glow_layer)

        # ---- 2. Build card + lanyard assembly on transparent canvas ----
        asm = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ad = ImageDraw.Draw(asm)

        card_w, card_h = 740, 444
        card_x = (W - card_w) // 2
        card_y = 92
        cx = W // 2

        # Strap + metallic crimson clasp (anchored near top center)
        strap_w = 42
        ad.rounded_rectangle([cx - strap_w // 2, 0, cx + strap_w // 2, card_y + 10], radius=4, fill=(38, 10, 17, 255), outline=(255, 56, 82, 70), width=2)
        for ox in (-10, -2, 6):
            ad.line([(cx + ox, 0), (cx + ox, card_y)], fill=(255, 220, 225, 26), width=2)
        # Clasp
        ad.rounded_rectangle([cx - 38, card_y - 20, cx + 38, card_y + 14], radius=16, fill=(58, 15, 25, 255), outline=(254, 205, 211, 88), width=2)

        # Soft drop shadow behind card
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
        sd.rounded_rectangle([card_x + 2, card_y + 14, card_x + card_w - 2, card_y + card_h + 18], radius=40, fill=(0, 0, 0, 155))
        asm = Image.alpha_composite(asm, shadow)

        # Card surface with radial crimson tint
        card_surf = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card_surf)
        cd.rounded_rectangle([0, 0, card_w - 1, card_h - 1], radius=40, fill=(14, 4, 7, 250))

        tint = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
        td = ImageDraw.Draw(tint)
        for r in range(360, 0, -28):
            a = int(42 * (1 - r / 360) ** 1.5)
            td.ellipse([110 - r, -40 - r, 110 + r, -40 + r], fill=(239, 35, 60, a))
        for r in range(300, 0, -28):
            a = int(34 * (1 - r / 300) ** 1.5)
            td.ellipse([card_w - 40 - r, card_h + 20 - r, card_w - 40 + r, card_h + 20 + r], fill=(153, 27, 27, a))
        # Diagonal glass sheen
        td.polygon([(110, 0), (320, 0), (140, card_h), (0, card_h), (0, 170)], fill=(255, 255, 255, 11))

        # Mask tint to rounded card shape
        card_mask = Image.new("L", (card_w, card_h), 0)
        ImageDraw.Draw(card_mask).rounded_rectangle([0, 0, card_w - 1, card_h - 1], radius=40, fill=255)
        card_surf.paste(Image.alpha_composite(card_surf, tint), (0, 0), card_mask)

        cd = ImageDraw.Draw(card_surf)
        # Specular top edge & neon crimson border
        cd.rounded_rectangle([1, 1, card_w - 2, card_h - 2], radius=40, outline=(255, 56, 82, 115), width=3)
        cd.line([(46, 3), (card_w - 46, 3)], fill=(254, 205, 211, 88), width=2)

        # Recessed lanyard slot cutout
        slot_w, slot_h = 98, 18
        sx = (card_w - slot_w) // 2
        sy = 24
        cd.rounded_rectangle([sx, sy, sx + slot_w, sy + slot_h], radius=9, fill=(4, 1, 2, 255), outline=(255, 56, 82, 85), width=2)

        # Fonts (2x supersampled)
        f_meta = _find_pil_font(22, bold=True, mono=True)
        f_name = _find_pil_font(36, bold=True, mono=False)
        f_user = _find_pil_font(23, bold=False, mono=True)
        f_pill = _find_pil_font(22, bold=True, mono=False)
        f_age = _find_pil_font(42, bold=True, mono=False)
        f_age_sub = _find_pil_font(21, bold=False, mono=False)
        f_tile = _find_pil_font(20, bold=True, mono=False)
        f_mono_init = _find_pil_font(58, bold=True, mono=False)

        # Account photo (left square rounded)
        av_size = 168
        av_x, av_y = 38, 78
        av_box = Image.new("RGBA", (av_size, av_size), (0, 0, 0, 0))
        av_draw = ImageDraw.Draw(av_box)
        av_draw.rounded_rectangle([0, 0, av_size - 1, av_size - 1], radius=32, fill=(42, 10, 18, 255))

        loaded_avatar = False
        avatar_url = str(account_card.get("avatar_url") or "")
        if avatar_url.startswith("data:image/") and ";base64," in avatar_url:
            try:
                raw_b64 = avatar_url.split(";base64,", 1)[1]
                img_bytes = base64.b64decode(raw_b64)
                av_img = Image.open(io.BytesIO(img_bytes)).convert("RGBA")
                # Center-crop to square
                iw, ih = av_img.size
                side = min(iw, ih)
                left = (iw - side) // 2
                top = (ih - side) // 2
                av_img = av_img.crop((left, top, left + side, top + side)).resize(
                    (av_size, av_size), Image.Resampling.LANCZOS
                )
                av_box = av_img
                loaded_avatar = True
            except Exception:
                loaded_avatar = False

        if not loaded_avatar:
            full_nm = str(account_card.get("full_name") or "").strip()
            parts = [p for p in full_nm.split() if p]
            initials = (parts[0][0] + parts[1][0]).upper() if len(parts) >= 2 else (full_nm or "TG")[:2].upper()
            tw = av_draw.textlength(initials, font=f_mono_init)
            av_draw.text(((av_size - tw) / 2, (av_size - 64) / 2), initials, font=f_mono_init, fill=(254, 226, 226, 240))

        av_mask = Image.new("L", (av_size, av_size), 0)
        ImageDraw.Draw(av_mask).rounded_rectangle([0, 0, av_size - 1, av_size - 1], radius=32, fill=255)
        card_surf.paste(av_box, (av_x, av_y), av_mask)
        cd.rounded_rectangle([av_x, av_y, av_x + av_size, av_y + av_size], radius=32, outline=(254, 205, 211, 88), width=3)

        # Right identity column
        tx = av_x + av_size + 32
        max_tw = card_w - tx - 38

        # Row 1: flag + country + DC  |  ID <user_id>
        cc = str(account_card.get("country_code") or "TG").upper()
        _draw_mini_flag(cd, tx, 82, 30, 20, cc)
        dc_val = account_card.get("dc_id")
        meta_left = f"{cc} · DC{dc_val}" if dc_val else cc
        cd.text((tx + 40, 79), meta_left, font=f_meta, fill=(254, 226, 226, 215))

        id_text = f"ID {account_card.get('user_id') or ''}"
        id_w = cd.textlength(id_text, font=f_meta)
        cd.text((card_w - 38 - id_w, 79), id_text, font=f_meta, fill=(254, 205, 211, 180))

        # Row 2: Name (single bold line, NO duplicate Firstname)
        name_txt = _truncate_text_to_width(cd, str(account_card.get("full_name") or "Без имени"), f_name, max_tw)
        cd.text((tx, 114), name_txt, font=f_name, fill=(255, 255, 255, 255))

        # Row 3: @username ONLY
        uname = (account_card.get("username") or "").strip()
        if uname:
            u_txt = _truncate_text_to_width(cd, f"@{uname.lstrip('@')}", f_user, max_tw)
            u_fill = (254, 205, 211, 215)
        else:
            u_txt = "без username"
            u_fill = (254, 205, 211, 120)
        cd.text((tx, 162), u_txt, font=f_user, fill=u_fill)

        # Row 4: Spamblock pill with crisp vector icon
        sp_status = str(account_card.get("spamblock_status") or "unchecked")
        sp_label = str(account_card.get("spamblock_label") or "Не проверен")
        if sp_status == "clean":
            p_bg, p_bd, p_fg = (16, 185, 129, 44), (52, 211, 153, 120), (167, 243, 208, 255)
        elif sp_status == "temporary":
            p_bg, p_bd, p_fg = (245, 158, 11, 44), (251, 191, 36, 120), (253, 230, 138, 255)
        elif sp_status == "permanent":
            p_bg, p_bd, p_fg = (239, 35, 60, 50), (251, 113, 133, 130), (254, 205, 211, 255)
        else:
            p_bg, p_bd, p_fg = (255, 255, 255, 22), (255, 255, 255, 55), (212, 212, 216, 255)

        sp_txt = _truncate_text_to_width(cd, sp_label, f_pill, max_tw - 58)
        sp_w = int(cd.textlength(sp_txt, font=f_pill)) + 58
        pill_y = 204
        cd.rounded_rectangle([tx, pill_y, tx + sp_w, pill_y + 42], radius=21, fill=p_bg, outline=p_bd, width=2)
        # Small dot/icon inside pill
        ic_x, ic_y = tx + 22, pill_y + 21
        if sp_status == "clean":
            cd.line([(ic_x - 6, ic_y), (ic_x - 1, ic_y + 5), (ic_x + 7, ic_y - 5)], fill=p_fg, width=4)
        else:
            cd.ellipse([ic_x - 5, ic_y - 5, ic_x + 5, ic_y + 5], fill=p_fg)
        cd.text((tx + 40, pill_y + 8), sp_txt, font=f_pill, fill=p_fg)

        # Hairline horizontal divider
        div_y = 286
        cd.line([(38, div_y), (card_w - 38, div_y)], fill=(255, 255, 255, 28), width=2)

        # Lower footer: Account age (left) + ONLY 2 tiles: 2FA and Почта (NO Passkey!)
        age_val = str(account_card.get("account_age_label") or "—")
        created_val = str(account_card.get("created_date_label") or "").strip()
        cd.text((38, 314), age_val, font=f_age, fill=(255, 255, 255, 255))
        age_sub = f"возраст аккаунта · {created_val}" if created_val else "возраст аккаунта"
        cd.text((38, 368), _truncate_text_to_width(cd, age_sub, f_age_sub, 420), font=f_age_sub, fill=(254, 205, 211, 145))

        def _draw_status_tile(cx_tile: int, y_tile: int, active: bool, caption: str) -> None:
            ts = 64
            x0 = cx_tile - ts // 2
            if active:
                bg_t, bd_t, fg_t = (16, 185, 129, 64), (52, 211, 153, 130), (110, 231, 183, 255)
            else:
                bg_t, bd_t, fg_t = (239, 35, 60, 56), (251, 113, 133, 120), (253, 164, 175, 255)
            cd.rounded_rectangle([x0, y_tile, x0 + ts, y_tile + ts], radius=20, fill=bg_t, outline=bd_t, width=3)
            mid_y = y_tile + ts // 2
            if active:
                cd.line([(cx_tile - 14, mid_y + 1), (cx_tile - 4, mid_y + 11), (cx_tile + 15, mid_y - 10)], fill=fg_t, width=6, joint="curve")
            else:
                cd.line([(cx_tile - 12, mid_y - 12), (cx_tile + 12, mid_y + 12)], fill=fg_t, width=6)
                cd.line([(cx_tile + 12, mid_y - 12), (cx_tile - 12, mid_y + 12)], fill=fg_t, width=6)
            lw = cd.textlength(caption, font=f_tile)
            cd.text((cx_tile - lw / 2, y_tile + ts + 10), caption, font=f_tile, fill=(254, 205, 211, 175))

        _draw_status_tile(card_w - 178, 312, bool(account_card.get("has_2fa")), "2FA")
        _draw_status_tile(card_w - 82, 312, bool(account_card.get("has_login_email")), "Почта")

        asm.alpha_composite(card_surf, (card_x, card_y))

        # ---- 3. Render smooth gentle swaying frames at 2x then LANCZOS downsample ----
        N_FRAMES = 28
        frames: List[Image.Image] = []
        pivot = (cx, 0)
        for i in range(N_FRAMES):
            angle = 1.15 * math.sin(2.0 * math.pi * i / N_FRAMES)
            rot = asm.rotate(angle, resample=Image.Resampling.BICUBIC, center=pivot)
            comp = Image.alpha_composite(bg, rot)
            small = comp.resize((OUT_W, OUT_H), Image.Resampling.LANCZOS).convert("RGB")
            pal = small.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
            frames.append(pal)

        os.makedirs(os.path.dirname(os.path.abspath(out_path)) or "/tmp", exist_ok=True)
        frames[0].save(
            out_path,
            format="GIF",
            save_all=True,
            append_images=frames[1:],
            duration=140,
            loop=0,
            optimize=True,
            disposal=2,
        )
        return out_path
    except Exception as e:
        logger.warning(f"Failed to render badge GIF: {e}")
        return None


async def collect_account_card_info(
    client: TelegramClient,
    me: Any,
    raw_phone: Optional[str],
    dc_id: Optional[int],
    passkey_created: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Собирает полную информацию для подвесного ID-бейджа аккаунта."""
    me_id = int(getattr(me, "id", 0) or 0)
    first_name = (getattr(me, "first_name", None) or "").strip()
    last_name = (getattr(me, "last_name", None) or "").strip()
    full_name = " ".join(p for p in (first_name, last_name) if p).strip() or "Без имени"
    tg_username = (getattr(me, "username", None) or "").strip() or None

    norm_phone = str(raw_phone or "").strip()
    if norm_phone and not norm_phone.startswith("+"):
        norm_phone = "+" + norm_phone.lstrip("+")
    country_rule = detect_phone_country(norm_phone) if norm_phone else None
    country_code = str(country_rule["code"]).upper() if country_rule and country_rule.get("code") else "TG"
    country_flag = country_code_to_flag(country_code) if country_code != "TG" else "🌐"

    # Фото аккаунта -> data URL (до ~220 КБ)
    avatar_url: Optional[str] = None
    try:
        buf = io.BytesIO()
        dl = await asyncio.wait_for(client.download_profile_photo(me, file=buf), timeout=8.0)
        if dl and buf.tell() > 0 and buf.tell() <= 240_000:
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            avatar_url = f"data:image/jpeg;base64,{b64}"
    except Exception as e:
        logger.debug(f"Avatar download skipped for {me_id}: {e}")

    # 2FA и почта для входа
    has_2fa = False
    has_login_email = False
    login_email_pattern: Optional[str] = None
    try:
        pwd_info = await asyncio.wait_for(client(GetPasswordRequest()), timeout=8.0)
        has_2fa = bool(getattr(pwd_info, "has_password", False))
        email_pat = getattr(pwd_info, "login_email_pattern", None)
        if email_pat:
            has_login_email = True
            login_email_pattern = str(email_pat)
    except Exception as e:
        logger.debug(f"GetPasswordRequest skipped for {me_id}: {e}")

    # Passkey
    has_passkey = bool(passkey_created)
    if not has_passkey:
        try:
            pk_list = await asyncio.wait_for(client(_GetPasskeysRequest()), timeout=8.0)
            has_passkey = bool(pk_list)
        except Exception as e:
            logger.debug(f"_GetPasskeysRequest skipped for {me_id}: {e}")

    # Возраст аккаунта (автоматически)
    age_info = estimate_telegram_account_age(me_id)

    # Спамблок (автоматически)
    spam_info = await check_account_spamblock(client)

    return {
        "full_name": full_name,
        "first_name": first_name or full_name,
        "username": tg_username,
        "user_id": me_id,
        "phone_label": norm_phone or f"ID {me_id}",
        "country_code": country_code,
        "country_flag": country_flag,
        "avatar_url": avatar_url,
        "dc_id": int(dc_id or 0) or None,
        "spamblock_status": spam_info["spamblock_status"],
        "spamblock_label": spam_info["spamblock_label"],
        "spamblock_detail": spam_info["spamblock_detail"],
        "created_date_label": age_info["created_date_label"],
        "account_age_label": age_info["account_age_label"],
        "has_2fa": has_2fa,
        "has_passkey": has_passkey,
        "has_login_email": has_login_email,
        "login_email_pattern": login_email_pattern,
    }


async def finalize_webapp_auth_session(
    user_id: int, username: Optional[str]
) -> Dict[str, Any]:
    session_data = webapp_auth_sessions.get(user_id)
    if not session_data:
        raise ValueError("Активная сессия авторизации не найдена.")

    client: TelegramClient = session_data["client"]
    temp_dir: str = session_data["temp_dir"]
    chosen_format: str = session_data.get("format", "tdata")
    two_fa_password: Optional[str] = session_data.get("2fa")
    api_params = session_data.get("api") or API.TelegramDesktop

    await _ensure_client_connected_for_auth(client, api_params, phone=session_data.get("phone"))
    _flush_client_session_quiet(client)
    if not await asyncio.wait_for(client.is_user_authorized(), timeout=10.0):
        raise ValueError("Сессия не авторизована Telegram. Повторите вход.")

    me = await asyncio.wait_for(client.get_me(), timeout=15.0)
    if not me or not getattr(me, "id", None):
        raise ValueError("Не удалось получить профиль аккаунта (user_id) после входа.")

    session_data["authorized"] = True
    raw_phone = session_data.get("phone") or (getattr(me, "phone", None) if me else None)
    await _post_auth_desktop_stabilize(client, api_params=api_params, phone=raw_phone)
    clean_phone = (
        str(raw_phone).replace("+", "")
        if raw_phone
        else str(getattr(me, "id", user_id))
    )
    display_label = f"+{clean_phone}" if raw_phone else f"ID {getattr(me, 'id', user_id)}"

    telethon_str: Optional[str] = None
    pyrogram_str: Optional[str] = None
    strings_payload: Optional[Dict[str, Any]] = None

    if chosen_format in ("string", "both"):
        telethon_str = build_telethon_string_session(client.session)
        pyrogram_str = build_pyrogram_string_session(
            client.session,
            int(getattr(api_params, "api_id", 2040) or 2040),
            getattr(me, "id", None) if me else None,
        )
        strings_txt_path = os.path.join(temp_dir, f"{clean_phone}_strings.txt")
        with open(strings_txt_path, "w", encoding="utf-8") as f:
            f.write(
                build_strings_txt_content(
                    display_label,
                    telethon_str,
                    pyrogram_str,
                    api_id=getattr(api_params, "api_id", None),
                    api_hash=getattr(api_params, "api_hash", None),
                    user_id=getattr(me, "id", None) if me else None,
                    two_fa=two_fa_password,
                )
            )
        strings_payload = {
            "display_label": display_label,
            "telethon": telethon_str or "",
            "pyrogram": pyrogram_str,
            "api_id": int(getattr(api_params, "api_id", 0) or 0) or None,
            "api_hash": getattr(api_params, "api_hash", None),
            "user_id": getattr(me, "id", None) if me else None,
            "two_fa": two_fa_password,
        }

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
            "tz_offset": infer_tz_offset_for_phone(raw_phone),
            "dc_id": int(getattr(getattr(client, "session", None), "dc_id", 0) or 0) or None,
            "ipv6": False,
            "twoFA": two_fa_password,
            "user_id": me.id if me else None,
            "first_name": getattr(me, "first_name", None),
            "last_name": getattr(me, "last_name", None),
            "username": getattr(me, "username", None),
            "proxy": format_proxy_for_session_json(session_data.get("proxy_cfg")),
        }
        with open(os.path.join(temp_dir, f"{clean_phone}.json"), "w", encoding="utf-8") as f:
            json.dump(json_data, f, ensure_ascii=False, indent=4)

    tdata_meta: Optional[Dict[str, Any]] = None
    passkey_created: Optional[Dict[str, Any]] = None
    passkey_error: Optional[str] = None
    if session_data.get("auto_passkey") and not session_data.get("_passkey_attempted"):
        session_data["_passkey_attempted"] = True
        try:
            passkey_created = await register_passkey_for_client(
                client,
                user_id,
                username,
                source="login",
                phone_hint=raw_phone,
                two_fa=two_fa_password,
                me=me,
            )
        except Exception as pk_err:
            passkey_error = str(pk_err)
    elif session_data.get("_passkey_attempted"):
        passkey_created = session_data.get("_passkey_created")
        passkey_error = session_data.get("_passkey_error")

    if chosen_format in ("tdata", "both"):
        tdata_path = os.path.join(temp_dir, "tdata")
        tdata_meta = await export_verified_tdata_from_client(
            client,
            tdata_path,
            api_params=api_params,
            me=me,
            two_fa=two_fa_password,
            timeout=20.0,
        )

    sess_dc_id = int(getattr(getattr(client, "session", None), "dc_id", 0) or 0) or None
    account_card = await collect_account_card_info(
        client,
        me=me,
        raw_phone=raw_phone,
        dc_id=sess_dc_id,
        passkey_created=passkey_created,
    )
    await _send_offline_before_disconnect(client)
    await safe_disconnect_client(client, save_session=True)

    session_base = session_data.get("session_path") or os.path.join(temp_dir, clean_phone)
    actual_session_file = f"{session_base}.session"
    target_session_file = os.path.join(temp_dir, f"{clean_phone}.session")
    if os.path.exists(actual_session_file) and os.path.abspath(actual_session_file) != os.path.abspath(target_session_file):
        shutil.move(actual_session_file, target_session_file)

    for fname in os.listdir(temp_dir):
        if fname.endswith((".session", ".session-journal")) and fname != f"{clean_phone}.session":
            try:
                os.remove(os.path.join(temp_dir, fname))
            except Exception:
                pass

    badge_gif_path: Optional[str] = None
    gif_target_dir = temp_dir
    if chosen_format == "both":
        pack_out = os.path.join("/tmp", f"wa_full_{user_id}_{int(time.time())}")
        os.makedirs(pack_out, exist_ok=True)
        gif_target_dir = pack_out
    try:
        candidate_gif = os.path.join(gif_target_dir, f"{clean_phone}_card.gif")
        badge_gif_path = await asyncio.to_thread(render_account_badge_gif, account_card, candidate_gif)
    except Exception as gif_err:
        logger.warning(f"Badge GIF generation failed: {gif_err}")
        badge_gif_path = None

    artifacts: List[Dict[str, Any]] = []
    if chosen_format == "tdata":
        zip_path = os.path.join(temp_dir, f"{clean_phone}_tdata.zip")
        zip_path, zip_entries = build_tdata_zip(os.path.join(temp_dir, "tdata"), zip_path)
        logger.info(
            f"WebApp TData ZIP ready for {display_label}: {os.path.getsize(zip_path)}B, "
            f"dc_id={sess_dc_id}, api_id={getattr(api_params, 'api_id', OFFICIAL_DESKTOP_API_ID)}, "
            f"proxy={'yes' if session_data.get('proxy_cfg') else 'none'}, entries={zip_entries}"
        )
        artifacts.append(
            register_webapp_artifact(
                user_id, zip_path, f"{clean_phone}_tdata.zip", "tdata",
                work_dir=temp_dir, account_card=account_card, badge_gif_path=badge_gif_path,
            )
        )
    elif chosen_format == "session":
        s_file = os.path.join(temp_dir, f"{clean_phone}.session")
        j_file = os.path.join(temp_dir, f"{clean_phone}.json")
        if str(session_data.get("session_pack") or "separate").lower() == "zip":
            zip_path = os.path.join(temp_dir, f"{clean_phone}_session.zip")
            build_session_pair_zip([s_file, j_file], zip_path)
            artifacts.append(
                register_webapp_artifact(
                    user_id, zip_path, f"{clean_phone}_session.zip", "archive",
                    work_dir=temp_dir, account_card=account_card, badge_gif_path=badge_gif_path,
                )
            )
        else:
            artifacts.append(
                register_webapp_artifact(
                    user_id, s_file, f"{clean_phone}.session", "session",
                    work_dir=temp_dir, account_card=account_card, badge_gif_path=badge_gif_path,
                )
            )
            artifacts.append(
                register_webapp_artifact(
                    user_id, j_file, f"{clean_phone}.json", "json",
                    work_dir=temp_dir, account_card=account_card, badge_gif_path=badge_gif_path,
                )
            )
    elif chosen_format == "string":
        txt_file = os.path.join(temp_dir, f"{clean_phone}_strings.txt")
        artifacts.append(
            register_webapp_artifact(
                user_id, txt_file, f"{clean_phone}_strings.txt", "strings",
                work_dir=temp_dir, account_card=account_card, badge_gif_path=badge_gif_path,
            )
        )
    elif chosen_format == "both":
        zip_path = build_all_formats_zip(
            temp_dir, os.path.join(gif_target_dir, f"{clean_phone}_all_formats.zip")
        )
        shutil.rmtree(temp_dir, ignore_errors=True)
        logger.info(
            f"WebApp full ZIP ready for {display_label}: {os.path.getsize(zip_path)}B, "
            f"dc_id={sess_dc_id}, api_id={getattr(api_params, 'api_id', OFFICIAL_DESKTOP_API_ID)}, "
            f"proxy={'yes' if session_data.get('proxy_cfg') else 'none'}"
        )
        artifacts.append(
            register_webapp_artifact(
                user_id, zip_path, f"{clean_phone}_all_formats.zip", "archive",
                work_dir=gif_target_dir, account_card=account_card, badge_gif_path=badge_gif_path,
            )
        )

    _still_active, notice_text = record_user_conversion(user_id, username, count=1)
    await cleanup_webapp_auth_session(user_id, keep_temp_dir=True)

    return {
        "stage": "done",
        "phone_label": display_label,
        "format": chosen_format,
        "dc_id": sess_dc_id,
        "api_id": int(getattr(api_params, "api_id", OFFICIAL_DESKTOP_API_ID) or OFFICIAL_DESKTOP_API_ID),
        "tdata_verified": bool(tdata_meta and tdata_meta.get("verified")) if chosen_format in ("tdata", "both") else None,
        "artifacts": artifacts,
        "strings": strings_payload,
        "passkey_created": passkey_created,
        "passkey_error": passkey_error,
        "account_card": account_card,
        "access": serialize_access_summary(user_id, username),
        "notice": re.sub(r"<[^>]+>", "", notice_text) if notice_text else None,
    }


CLEAR_UNAUTHORIZED_MSG = (
    "Очистка и автонастройка аккаунта не выполнены: у вас нет дополнительной подписки. "
    "Выполнено только разрешённое создание файлов."
)


def init_clear_job(
    user_id: int,
    is_qr: bool = False,
    want_clear: bool = True,
    autosetup_cfg: Optional[Dict[str, Any]] = None,
    want_passkey: bool = False,
) -> Dict[str, Any]:
    auto_cfg = normalize_autosetup_config(autosetup_cfg)
    want_auto = has_autosetup_actions(auto_cfg)
    if want_clear and want_auto:
        mode = "clear_and_autosetup"
    elif want_auto:
        mode = "autosetup"
    else:
        mode = "clear"

    steps: List[Dict[str, Any]] = [
        {"id": "init", "label": "Проверка авторизованной сессии", "status": "active", "detail": ""}
    ]
    if want_clear:
        steps.extend(
            [
                {"id": "chats", "label": "Очистка всех чатов, групп и каналов", "status": "pending", "detail": ""},
                {"id": "contacts", "label": "Удаление всех контактов", "status": "pending", "detail": ""},
                {"id": "blocked", "label": "Разблокировка чёрного списка", "status": "pending", "detail": ""},
            ]
        )
    if auto_cfg["two_fa_mode"] == "set":
        steps.append(
            {"id": "twofa", "label": "Установка облачного пароля 2FA", "status": "pending", "detail": ""}
        )
    elif auto_cfg["two_fa_mode"] == "disable":
        steps.append(
            {"id": "twofa", "label": "Отключение облачного пароля 2FA", "status": "pending", "detail": ""}
        )
    if auto_cfg["privacy_nobody"]:
        steps.append(
            {"id": "privacy", "label": "Конфиденциальность: всё на «Никто»", "status": "pending", "detail": ""}
        )
    if want_passkey:
        steps.append(
            {"id": "passkey", "label": "Создание Ключа доступа (Passkey)", "status": "pending", "detail": ""}
        )

    export_desc = (
        "Создание TData / .session + .json (после очистки и автонастройки)"
        if want_clear and want_auto
        else (
            "Создание TData / .session + .json (после автонастройки)"
            if want_auto
            else "Создание TData / .session + .json (после очистки)"
        )
    )
    steps.append({"id": "export", "label": export_desc, "status": "pending", "detail": ""})

    job = {
        "job_id": secrets.token_hex(8),
        "user_id": user_id,
        "is_qr": is_qr,
        "mode": mode,
        "want_passkey": bool(want_passkey),
        "status": "running",
        "percent": 3,
        "current_step": "init",
        "steps": steps,
        "summary": {
            "chats_deleted": 0,
            "chats_total": 0,
            "contacts_deleted": 0,
            "unblocked": 0,
        },
        "autosetup_summary": {
            "two_fa_action": auto_cfg["two_fa_mode"],
            "two_fa_ok": None,
            "two_fa_detail": "",
            "privacy_enabled": bool(auto_cfg["privacy_nobody"]),
            "privacy_ok": None,
            "privacy_updated": 0,
            "privacy_total": 0,
            "privacy_detail": "",
        },
        "clear_denied_message": None,
        "result": None,
        "error": None,
        "updated_at": time.time(),
    }
    webapp_clear_jobs[user_id] = job
    return job


def update_clear_job_step(
    job: Dict[str, Any],
    active_step_id: str,
    percent: int,
    *,
    detail: str = "",
    completed_steps: Optional[List[str]] = None,
    step_status: str = "active",
) -> None:
    done_set = set(completed_steps or [])
    for st in job["steps"]:
        sid = st["id"]
        if sid in done_set and st["status"] != "error":
            st["status"] = "done"
        elif sid == active_step_id:
            if st["status"] != "error" or step_status == "error":
                st["status"] = step_status
            if detail:
                st["detail"] = detail
        elif st["status"] not in ("done", "error"):
            st["status"] = "pending"
        if sid == active_step_id and detail:
            st["detail"] = detail
    job["current_step"] = active_step_id
    job["percent"] = max(int(job.get("percent") or 0), min(100, int(percent)))
    job["updated_at"] = time.time()


TELEGRAM_SERVICE_ACCOUNT_ID = 777000


async def _cleanup_run_with_floodwait(
    coro_factory,
    *,
    timeout: float = 15.0,
    max_retries: int = 2,
    max_wait_sec: float = 120.0,
    context: str = "",
):
    """Выполняет Telethon-запрос с корректным ожиданием FloodWaitError."""
    for attempt in range(max_retries + 1):
        try:
            return await asyncio.wait_for(coro_factory(), timeout=timeout)
        except FloodWaitError as fw:
            wait_s = max(1.0, float(getattr(fw, "seconds", 1) or 1)) + 1.0
            if attempt >= max_retries or wait_s > max_wait_sec:
                logger.warning(f"Account cleanup FloodWait exceeded ({context}): {wait_s:.1f}s")
                raise
            logger.info(f"Account cleanup FloodWait ({context}): sleeping {wait_s:.1f}s")
            await asyncio.sleep(wait_s)


async def perform_account_cleanup(
    client: TelegramClient,
    job: Dict[str, Any],
    pct_start: int = 6,
    pct_end: int = 90,
    complete_to_export: bool = True,
) -> Dict[str, int]:
    """
    Надёжная полная очистка аккаунта Telegram:
    - все диалоги в цикле (folder=0 основной список + folder=1 архив),
      строго исключая сервисный аккаунт Telegram (id == 777000) и Saved Messages (me_id);
    - личные чаты и боты: delete_dialog(..., revoke=True);
    - группы, супергруппы и каналы: выход (LeaveChannelRequest / DeleteChatUserRequest) + delete_dialog;
    - удаление всех контактов (GetContactsRequest + DeleteContactsRequest батчами и поштучно при ошибке);
    - полная очистка чёрного списка (GetBlockedRequest с offset-пагинацией + UnblockRequest).
    """
    summary = {
        "chats_deleted": 0,
        "chats_total": 0,
        "contacts_deleted": 0,
        "unblocked": 0,
    }
    span = max(10, pct_end - pct_start)
    p_init = pct_start
    p_chats_start = pct_start + int(span * 0.08)
    p_chats_end = pct_start + int(span * 0.58)
    p_contacts_start = pct_start + int(span * 0.62)
    p_contacts_end = pct_start + int(span * 0.80)
    p_blocked_start = pct_start + int(span * 0.82)
    p_blocked_end = pct_end

    update_clear_job_step(job, "init", p_init, detail="Соединение установлено")
    me = await _cleanup_run_with_floodwait(lambda: client.get_me(), timeout=15.0, context="get_me")
    me_id = getattr(me, "id", None)
    protected_ids = {TELEGRAM_SERVICE_ACCOUNT_ID}
    if me_id is not None:
        protected_ids.add(int(me_id))

    update_clear_job_step(job, "chats", p_chats_start, detail="Сканирование диалогов и архива...", completed_steps=["init"])

    def _dialog_entity_key(dialog: Any) -> Tuple[str, int]:
        ent = getattr(dialog, "entity", None)
        eid = getattr(ent, "id", None) or getattr(dialog, "id", 0)
        etype = type(ent).__name__ if ent is not None else "Peer"
        return (etype, int(eid or 0))

    async def _delete_single_dialog(dialog: Any, folder_id: int) -> bool:
        ent = getattr(dialog, "entity", None)
        target_peer = getattr(dialog, "input_entity", None) or ent
        if target_peer is None:
            return False

        ent_id = getattr(ent, "id", None)
        if ent_id is not None and int(ent_id) in protected_ids:
            return False
        if bool(getattr(ent, "is_self", False)):
            return False

        is_user = bool(getattr(dialog, "is_user", False)) or isinstance(ent, tl_types.User)
        is_channel = isinstance(ent, tl_types.Channel)
        is_chat = isinstance(ent, tl_types.Chat)

        # Группы, супергруппы и каналы: сначала выход, затем удаление диалога
        if is_channel:
            if LeaveChannelRequest is not None:
                try:
                    await _cleanup_run_with_floodwait(
                        lambda: client(LeaveChannelRequest(channel=target_peer)),
                        timeout=15.0,
                        context=f"leave_channel:{ent_id}",
                    )
                except Exception as leave_err:
                    logger.warning(f"Cleanup LeaveChannelRequest failed for {ent_id} (folder={folder_id}): {leave_err}")
            try:
                await _cleanup_run_with_floodwait(
                    lambda: client.delete_dialog(target_peer, revoke=True),
                    timeout=15.0,
                    context=f"delete_channel_dialog:{ent_id}",
                )
                return True
            except Exception:
                try:
                    await _cleanup_run_with_floodwait(
                        lambda: client.delete_dialog(target_peer, revoke=False),
                        timeout=15.0,
                        context=f"delete_channel_dialog_norevoke:{ent_id}",
                    )
                    return True
                except Exception as del_err:
                    logger.warning(f"Cleanup delete_dialog failed for channel {ent_id}: {del_err}")
                    return False

        if is_chat:
            if DeleteChatUserRequest is not None and InputUserSelf is not None and ent_id is not None:
                try:
                    await _cleanup_run_with_floodwait(
                        lambda: client(
                            DeleteChatUserRequest(
                                chat_id=int(ent_id),
                                user_id=InputUserSelf(),
                                revoke_history=True,
                            )
                        ),
                        timeout=15.0,
                        context=f"leave_chat:{ent_id}",
                    )
                except Exception as leave_err:
                    logger.warning(f"Cleanup DeleteChatUserRequest failed for {ent_id} (folder={folder_id}): {leave_err}")
            try:
                await _cleanup_run_with_floodwait(
                    lambda: client.delete_dialog(target_peer, revoke=True),
                    timeout=15.0,
                    context=f"delete_chat_dialog:{ent_id}",
                )
                return True
            except Exception:
                try:
                    await _cleanup_run_with_floodwait(
                        lambda: client.delete_dialog(target_peer, revoke=False),
                        timeout=15.0,
                        context=f"delete_chat_dialog_norevoke:{ent_id}",
                    )
                    return True
                except Exception as del_err:
                    logger.warning(f"Cleanup delete_dialog failed for chat {ent_id}: {del_err}")
                    return False

        # Личные чаты и боты: revoke=True, при ошибке fallback на revoke=False
        for revoke_flag in (True, False):
            try:
                await _cleanup_run_with_floodwait(
                    lambda rf=revoke_flag: client.delete_dialog(target_peer, revoke=rf),
                    timeout=15.0,
                    context=f"delete_user_dialog:{ent_id}:revoke={revoke_flag}",
                )
                return True
            except Exception as del_err:
                if not revoke_flag:
                    logger.warning(
                        f"Cleanup delete_dialog failed for user/bot {ent_id} "
                        f"(is_user={is_user}, folder={folder_id}): {del_err}"
                    )
        return False

    # 1. Циклический обход всех диалогов: основной список (folder=0) и архив (folder=1)
    processed_count = 0
    seen_total_keys: set[Tuple[str, int]] = set()
    for folder_id, folder_label in ((0, "чаты"), (1, "архив")):
        skipped_keys: set[Tuple[str, int]] = set()
        for round_idx in range(40):
            try:
                batch = await _cleanup_run_with_floodwait(
                    lambda fid=folder_id: client.get_dialogs(limit=100, folder=fid),
                    timeout=45.0,
                    context=f"get_dialogs:folder={folder_id}:round={round_idx}",
                )
            except Exception as e:
                logger.warning(f"Account cleanup get_dialogs error (folder={folder_id}, round={round_idx}): {e}")
                break

            actionable: List[Any] = []
            for d in batch:
                ent = getattr(d, "entity", None)
                ent_id = getattr(ent, "id", None)
                if ent_id is not None and int(ent_id) in protected_ids:
                    continue
                if bool(getattr(ent, "is_self", False)):
                    continue
                dkey = _dialog_entity_key(d)
                if dkey in skipped_keys:
                    continue
                actionable.append(d)
                seen_total_keys.add(dkey)

            if not actionable:
                break

            summary["chats_total"] = max(summary["chats_total"], len(seen_total_keys))
            job["summary"] = dict(summary)
            round_deleted = 0
            for dialog in actionable:
                dkey = _dialog_entity_key(dialog)
                try:
                    ok = await _delete_single_dialog(dialog, folder_id)
                except Exception as item_err:
                    logger.warning(f"Cleanup unexpected dialog error {dkey} (folder={folder_id}): {item_err}")
                    ok = False

                processed_count += 1
                if ok:
                    summary["chats_deleted"] += 1
                    round_deleted += 1
                else:
                    skipped_keys.add(dkey)

                denom = max(1, summary["chats_total"])
                ratio = min(1.0, processed_count / denom)
                pct = p_chats_start + 2 + int(ratio * max(1, p_chats_end - p_chats_start - 2))
                job["summary"] = dict(summary)
                update_clear_job_step(
                    job,
                    "chats",
                    pct,
                    detail=f"Очистка ({folder_label}): удалено {summary['chats_deleted']} из {summary['chats_total']}",
                )
                await asyncio.sleep(0.08)

            # Если за раунд ничего не удалилось и новых элементов не осталось — выходим
            if round_deleted == 0 and len(actionable) <= len(skipped_keys):
                break

    if summary["chats_total"] == 0:
        update_clear_job_step(job, "chats", p_chats_end, detail="Чаты и архив пусты (777000 сохранён)")

    # 2. Удаление всех контактов
    update_clear_job_step(
        job,
        "contacts",
        p_contacts_start,
        detail="Загрузка контактов...",
        completed_steps=["init", "chats"],
    )
    try:
        contacts_res = await _cleanup_run_with_floodwait(
            lambda: client(GetContactsRequest(hash=0)),
            timeout=25.0,
            context="get_contacts",
        )
        contact_users = [
            u
            for u in (getattr(contacts_res, "users", None) or [])
            if not getattr(u, "is_self", False)
            and getattr(u, "id", None) not in protected_ids
        ]
        total_contacts = len(contact_users)
        if total_contacts > 0:
            batch_size = 50
            for start in range(0, total_contacts, batch_size):
                chunk = contact_users[start : start + batch_size]
                peers = [get_input_peer(u) for u in chunk]
                try:
                    await _cleanup_run_with_floodwait(
                        lambda ps=peers: client(DeleteContactsRequest(id=ps)),
                        timeout=25.0,
                        context=f"delete_contacts_batch:{start}",
                    )
                    summary["contacts_deleted"] += len(chunk)
                except Exception as batch_err:
                    logger.warning(f"DeleteContactsRequest batch error ({start}), retrying individually: {batch_err}")
                    for u in chunk:
                        try:
                            await _cleanup_run_with_floodwait(
                                lambda uu=u: client(DeleteContactsRequest(id=[get_input_peer(uu)])),
                                timeout=15.0,
                                context=f"delete_contact:{getattr(u, 'id', None)}",
                            )
                            summary["contacts_deleted"] += 1
                        except Exception as single_err:
                            logger.warning(f"DeleteContactsRequest single error for {getattr(u, 'id', None)}: {single_err}")
                pct = p_contacts_start + int(
                    (min(total_contacts, start + len(chunk)) / total_contacts)
                    * max(1, p_contacts_end - p_contacts_start)
                )
                job["summary"] = dict(summary)
                update_clear_job_step(
                    job,
                    "contacts",
                    pct,
                    detail=f"Удалено контактов: {summary['contacts_deleted']} из {total_contacts}",
                )
        else:
            update_clear_job_step(job, "contacts", p_contacts_end, detail="Контакты отсутствуют")

        if ResetSavedRequest is not None:
            try:
                await _cleanup_run_with_floodwait(
                    lambda: client(ResetSavedRequest()),
                    timeout=10.0,
                    context="reset_saved",
                )
            except Exception as rs_err:
                logger.debug(f"ResetSavedRequest skipped: {rs_err}")
    except Exception as e:
        logger.warning(f"Account cleanup contacts error: {e}")
        update_clear_job_step(job, "contacts", p_contacts_end, detail="Завершено с пропуском недоступных")

    # 3. Очистка чёрного списка (с корректной пагинацией offset)
    update_clear_job_step(
        job,
        "blocked",
        p_blocked_start,
        detail="Проверка чёрного списка...",
        completed_steps=["init", "chats", "contacts"],
    )
    try:
        offset = 0
        failed_pids: set[int] = set()
        for round_idx in range(100):
            blk = await _cleanup_run_with_floodwait(
                lambda off=offset: client(GetBlockedRequest(offset=off, limit=100)),
                timeout=25.0,
                context=f"get_blocked:offset={offset}",
            )
            blocked_items = getattr(blk, "blocked", None) or []
            if not blocked_items:
                break
            user_map = {getattr(u, "id", None): u for u in (getattr(blk, "users", None) or [])}
            chat_map = {getattr(c, "id", None): c for c in (getattr(blk, "chats", None) or [])}
            round_unblocked = 0
            round_failed = 0
            for item in blocked_items:
                p_obj = getattr(item, "peer_id", None)
                pid = (
                    getattr(p_obj, "user_id", None)
                    or getattr(p_obj, "channel_id", None)
                    or getattr(p_obj, "chat_id", None)
                )
                if pid is not None and int(pid) in failed_pids:
                    round_failed += 1
                    continue
                entity = user_map.get(pid) or chat_map.get(pid)
                try:
                    in_peer = (
                        get_input_peer(entity)
                        if entity is not None
                        else await _cleanup_run_with_floodwait(
                            lambda po=p_obj: client.get_input_entity(po),
                            timeout=10.0,
                            context=f"get_blocked_entity:{pid}",
                        )
                    )
                    await _cleanup_run_with_floodwait(
                        lambda ip=in_peer: client(UnblockRequest(id=ip)),
                        timeout=15.0,
                        context=f"unblock:{pid}",
                    )
                    summary["unblocked"] += 1
                    round_unblocked += 1
                except Exception as ub_err:
                    logger.warning(f"Cleanup UnblockRequest failed for peer {pid}: {ub_err}")
                    if pid is not None:
                        failed_pids.add(int(pid))
                    round_failed += 1
                job["summary"] = dict(summary)
                update_clear_job_step(
                    job,
                    "blocked",
                    min(p_blocked_end - 1, p_blocked_start + 3),
                    detail=f"Разблокировано: {summary['unblocked']}",
                )
                await asyncio.sleep(0.05)

            if round_unblocked == 0:
                if len(blocked_items) < 100:
                    break
                offset += len(blocked_items)
            else:
                offset = round_failed
        if summary["unblocked"] == 0:
            update_clear_job_step(job, "blocked", p_blocked_end, detail="Чёрный список пуст")
    except Exception as e:
        logger.warning(f"Account cleanup blocked users error: {e}")

    job["summary"] = dict(summary)
    if complete_to_export:
        update_clear_job_step(
            job,
            "export",
            pct_end,
            detail="Очистка завершена, собираю файлы аккаунта...",
            completed_steps=["init", "chats", "contacts", "blocked"],
        )
    else:
        update_clear_job_step(
            job,
            "blocked",
            pct_end,
            detail=f"Очистка завершена (чатов: {summary['chats_deleted']}, контактов: {summary['contacts_deleted']})",
            completed_steps=["init", "chats", "contacts", "blocked"],
        )
    return summary


PRIVACY_NOBODY_RULES: List[Tuple[str, str, bool]] = [
    ("InputPrivacyKeyStatusTimestamp", "Время захода", False),
    ("InputPrivacyKeyPhoneNumber", "Номер телефона", False),
    ("InputPrivacyKeyAddedByPhone", "Поиск по номеру", True),
    ("InputPrivacyKeyProfilePhoto", "Фото профиля", False),
    ("InputPrivacyKeyForwards", "Пересылка сообщений", False),
    ("InputPrivacyKeyPhoneCall", "Звонки", False),
    ("InputPrivacyKeyPhoneP2P", "P2P в звонках", False),
    ("InputPrivacyKeyChatInvite", "Группы и каналы", False),
    ("InputPrivacyKeyVoiceMessages", "Голосовые сообщения", False),
    ("InputPrivacyKeyAbout", "О себе", False),
    ("InputPrivacyKeyBirthday", "День рождения", False),
]


async def perform_account_autosetup(
    client: TelegramClient,
    session_data: Dict[str, Any],
    job: Dict[str, Any],
    autosetup_cfg: Dict[str, Any],
    pct_start: int = 15,
    pct_end: int = 90,
) -> Dict[str, Any]:
    """
    Выполняет автонастройку аккаунта Telegram строго ПОСЛЕ очистки (если включена)
    и ДО генерации итоговых файлов (TData / .session + .json / StringSession).
    """
    cfg = normalize_autosetup_config(autosetup_cfg)
    two_fa_mode = cfg["two_fa_mode"]
    want_privacy = bool(cfg["privacy_nobody"])
    summary = dict(job.get("autosetup_summary") or {})
    summary["two_fa_action"] = two_fa_mode
    summary["privacy_enabled"] = want_privacy

    span = max(10, pct_end - pct_start)
    p_twofa = pct_start
    p_privacy_start = pct_start + (int(span * 0.35) if two_fa_mode in ("set", "disable") else 0)
    p_privacy_end = pct_end

    # 1. Настройка 2FA (установка или отключение)
    if two_fa_mode == "set":
        update_clear_job_step(job, "twofa", p_twofa, detail="Устанавливаю облачный пароль 2FA...")
        new_pwd = cfg["two_fa_password"]
        hint = cfg["two_fa_hint"]
        current_pwd = session_data.get("2fa")
        if not new_pwd.strip():
            summary["two_fa_ok"] = False
            summary["two_fa_detail"] = "Не указан пароль 2FA для установки"
            update_clear_job_step(
                job,
                "twofa",
                p_privacy_start,
                detail=summary["two_fa_detail"],
                step_status="error",
            )
        else:
            try:
                if current_pwd:
                    await asyncio.wait_for(
                        client.edit_2fa(current_password=current_pwd, new_password=new_pwd, hint=hint),
                        timeout=20.0,
                    )
                else:
                    await asyncio.wait_for(
                        client.edit_2fa(new_password=new_pwd, hint=hint),
                        timeout=20.0,
                    )
                session_data["2fa"] = new_pwd
                summary["two_fa_ok"] = True
                summary["two_fa_detail"] = "Облачный пароль 2FA установлен"
                update_clear_job_step(
                    job,
                    "twofa",
                    p_privacy_start,
                    detail=summary["two_fa_detail"],
                    completed_steps=["twofa"],
                )
            except PasswordHashInvalidError:
                summary["two_fa_ok"] = False
                summary["two_fa_detail"] = "На аккаунте уже установлен другой пароль 2FA"
                update_clear_job_step(
                    job,
                    "twofa",
                    p_privacy_start,
                    detail=summary["two_fa_detail"],
                    step_status="error",
                )
            except Exception as e:
                logger.warning(f"Autosetup set 2FA error: {e}")
                summary["two_fa_ok"] = False
                summary["two_fa_detail"] = f"Ошибка установки 2FA: {str(e)[:120]}"
                update_clear_job_step(
                    job,
                    "twofa",
                    p_privacy_start,
                    detail=summary["two_fa_detail"],
                    step_status="error",
                )

    elif two_fa_mode == "disable":
        update_clear_job_step(job, "twofa", p_twofa, detail="Проверяю статус облачного пароля...")
        try:
            pwd_info = await asyncio.wait_for(client(GetPasswordRequest()), timeout=15.0)
            has_existing_pwd = bool(getattr(pwd_info, "has_password", False))
        except Exception:
            has_existing_pwd = True

        if not has_existing_pwd:
            session_data["2fa"] = None
            summary["two_fa_ok"] = True
            summary["two_fa_detail"] = "2FA на аккаунте уже отключена"
            update_clear_job_step(
                job,
                "twofa",
                p_privacy_start,
                detail=summary["two_fa_detail"],
                completed_steps=["twofa"],
            )
        else:
            candidates: List[str] = []
            if cfg["two_fa_password"]:
                candidates.append(cfg["two_fa_password"])
            if session_data.get("2fa") and str(session_data.get("2fa")) not in candidates:
                candidates.append(str(session_data.get("2fa")))
            if not candidates:
                summary["two_fa_ok"] = False
                summary["two_fa_detail"] = "Не указан текущий пароль для отключения 2FA"
                update_clear_job_step(
                    job,
                    "twofa",
                    p_privacy_start,
                    detail=summary["two_fa_detail"],
                    step_status="error",
                )
            else:
                disabled_ok = False
                last_err = ""
                for cand in candidates:
                    try:
                        await asyncio.wait_for(
                            client.edit_2fa(current_password=cand, new_password=None),
                            timeout=20.0,
                        )
                        disabled_ok = True
                        break
                    except PasswordHashInvalidError:
                        last_err = "Неверный текущий пароль 2FA"
                    except Exception as e:
                        last_err = str(e)[:120]
                if disabled_ok:
                    session_data["2fa"] = None
                    summary["two_fa_ok"] = True
                    summary["two_fa_detail"] = "Облачный пароль 2FA отключён"
                    update_clear_job_step(
                        job,
                        "twofa",
                        p_privacy_start,
                        detail=summary["two_fa_detail"],
                        completed_steps=["twofa"],
                    )
                else:
                    summary["two_fa_ok"] = False
                    summary["two_fa_detail"] = last_err or "Не удалось отключить 2FA"
                    update_clear_job_step(
                        job,
                        "twofa",
                        p_privacy_start,
                        detail=summary["two_fa_detail"],
                        step_status="error",
                    )

    # 2. Настройка конфиденциальности: всё на "Никто"
    if want_privacy:
        disallow_cls = getattr(tl_types, "InputPrivacyValueDisallowAll", None)
        allow_contacts_cls = getattr(tl_types, "InputPrivacyValueAllowContacts", None)
        resolved_keys: List[Tuple[Any, str, bool]] = []
        for cls_name, label, fallback_contacts in PRIVACY_NOBODY_RULES:
            k_cls = getattr(tl_types, cls_name, None)
            if k_cls is not None:
                resolved_keys.append((k_cls, label, fallback_contacts))

        total_keys = len(resolved_keys)
        updated_count = 0
        summary["privacy_total"] = total_keys
        update_clear_job_step(
            job,
            "privacy",
            p_privacy_start,
            detail="Применяю «Никто» ко всем разделам конфиденциальности...",
        )
        if disallow_cls is not None and total_keys > 0:
            for idx, (k_cls, label, fallback_contacts) in enumerate(resolved_keys, start=1):
                applied = False
                for attempt_rule in ([disallow_cls()] + ([allow_contacts_cls()] if fallback_contacts and allow_contacts_cls else [])):
                    try:
                        await asyncio.wait_for(
                            client(SetPrivacyRequest(key=k_cls(), rules=[attempt_rule])),
                            timeout=12.0,
                        )
                        applied = True
                        break
                    except FloodWaitError as fw:
                        if fw.seconds <= 10:
                            await asyncio.sleep(fw.seconds + 0.5)
                            try:
                                await asyncio.wait_for(
                                    client(SetPrivacyRequest(key=k_cls(), rules=[attempt_rule])),
                                    timeout=12.0,
                                )
                                applied = True
                                break
                            except Exception:
                                pass
                        break
                    except Exception:
                        continue
                if applied:
                    updated_count += 1
                pct = p_privacy_start + int((idx / max(1, total_keys)) * max(1, p_privacy_end - p_privacy_start))
                summary["privacy_updated"] = updated_count
                job["autosetup_summary"] = dict(summary)
                update_clear_job_step(
                    job,
                    "privacy",
                    pct,
                    detail=f"{label}: {'Никто ✓' if applied else 'пропущено'} ({updated_count}/{total_keys})",
                )
                await asyncio.sleep(0.05)

        summary["privacy_ok"] = updated_count > 0
        summary["privacy_updated"] = updated_count
        summary["privacy_detail"] = f"Установлено «Никто» в {updated_count} из {total_keys} разделов"
        update_clear_job_step(
            job,
            "privacy",
            p_privacy_end,
            detail=summary["privacy_detail"],
            completed_steps=["privacy"] if updated_count > 0 else [],
            step_status="active" if updated_count > 0 else "error",
        )

    job["autosetup_summary"] = dict(summary)
    return summary


async def run_webapp_clear_and_export_job(
    user_id: int, username: Optional[str], job: Dict[str, Any]
) -> None:
    try:
        session_data = webapp_auth_sessions.get(user_id)
        if not session_data:
            raise ValueError("Сессия авторизации не найдена.")
        client: TelegramClient = session_data["client"]
        mode = str(job.get("mode") or "clear")
        want_clear = mode in ("clear", "clear_and_autosetup")
        want_auto = mode in ("autosetup", "clear_and_autosetup")
        autosetup_cfg = session_data.get("autosetup") or {}

        clear_summary: Optional[Dict[str, int]] = None
        autosetup_summary: Optional[Dict[str, Any]] = None

        if want_clear:
            clear_summary = await perform_account_cleanup(
                client,
                job,
                pct_start=6,
                pct_end=58 if want_auto else 90,
                complete_to_export=not want_auto,
            )
            consume_addon_quota(user_id, username, "clear", 1)
        else:
            update_clear_job_step(
                job,
                "init",
                12,
                detail="Сессия подтверждена, запуск автонастройки...",
                completed_steps=["init"],
            )

        if want_auto:
            autosetup_summary = await perform_account_autosetup(
                client,
                session_data,
                job,
                autosetup_cfg,
                pct_start=60 if want_clear else 16,
                pct_end=88,
            )
            consume_addon_quota(user_id, username, "autosetup", 1)

        if bool(job.get("want_passkey")) or session_data.get("auto_passkey"):
            done_before_pk = [
                st["id"]
                for st in job.get("steps", [])
                if st.get("id") not in ("passkey", "export") and st.get("status") != "error"
            ]
            update_clear_job_step(
                job,
                "passkey",
                91,
                detail="Регистрация Ключа доступа (Passkey)...",
                completed_steps=done_before_pk,
            )
            session_data["_passkey_attempted"] = True
            try:
                pk_res = await register_passkey_for_client(
                    client,
                    user_id,
                    username,
                    source="login",
                    phone_hint=session_data.get("phone"),
                    two_fa=session_data.get("2fa"),
                )
                session_data["_passkey_created"] = pk_res
                session_data["_passkey_error"] = None
                update_clear_job_step(
                    job,
                    "passkey",
                    92,
                    detail="Ключ доступа (Passkey) сохранён",
                    completed_steps=done_before_pk + ["passkey"],
                    step_status="done",
                )
            except Exception as pk_err:
                err_str = str(pk_err)
                session_data["_passkey_created"] = None
                session_data["_passkey_error"] = err_str
                update_clear_job_step(
                    job,
                    "passkey",
                    92,
                    detail=err_str[:180],
                    completed_steps=done_before_pk,
                    step_status="error",
                )

        completed_before_export = [
            st["id"] for st in job.get("steps", []) if st.get("id") != "export" and st.get("status") != "error"
        ]
        update_clear_job_step(
            job,
            "export",
            94,
            detail="Экспорт TData / .session / StringSession...",
            completed_steps=completed_before_export,
        )
        done_res = await finalize_webapp_auth_session(user_id, username)
        if clear_summary is not None:
            done_res["clear_summary"] = clear_summary
        if autosetup_summary is not None:
            done_res["autosetup_summary"] = autosetup_summary
        if job.get("clear_denied_message"):
            done_res["clear_denied_message"] = job["clear_denied_message"]

        for st in job["steps"]:
            if st["status"] != "error":
                st["status"] = "done"
            if st["id"] == "export":
                st["detail"] = "Файлы успешно собраны"
        job["current_step"] = "export"
        job["percent"] = 100
        job["status"] = "done"
        job["result"] = done_res
        job["updated_at"] = time.time()
    except Exception as e:
        logger.warning(f"WebApp clear+autosetup+export job failed for {user_id}: {e}")
        job["status"] = "error"
        job["error"] = f"Ошибка при обработке аккаунта: {e}"
        job["updated_at"] = time.time()
        await cleanup_webapp_auth_session(user_id)


def _prune_webapp_qr_results() -> None:
    now = time.time()
    expired = [
        uid
        for uid, entry in list(webapp_qr_results.items())
        if now - float(entry.get("created_at") or 0.0) > WEBAPP_QR_RESULT_TTL_SEC
    ]
    for uid in expired:
        webapp_qr_results.pop(uid, None)


def _store_webapp_qr_result(
    user_id: int,
    state: str,
    *,
    result: Optional[Dict[str, Any]] = None,
    error: Optional[str] = None,
    attempt: int = 1,
    max_attempts: int = 5,
) -> None:
    _prune_webapp_qr_results()
    webapp_qr_results[user_id] = {
        "state": state,
        "result": result,
        "error": error,
        "attempt": int(attempt),
        "max_attempts": int(max_attempts),
        "created_at": time.time(),
    }


async def fetch_telegram_2fa_hint(client: TelegramClient, timeout: float = 4.0) -> Optional[str]:
    try:
        pwd_info = await asyncio.wait_for(client(GetPasswordRequest()), timeout=timeout)
        hint = getattr(pwd_info, "hint", None)
        if isinstance(hint, str):
            hint = hint.strip()
            return hint or None
    except Exception as e:
        logger.debug(f"Не удалось получить подсказку 2FA: {e}")
    return None


async def webapp_qr_waiter(user_id: int, username: Optional[str], max_attempts: int = 5) -> None:
    session_data = webapp_auth_sessions.get(user_id)
    if not session_data:
        return
    client: TelegramClient = session_data["client"]
    qr_login = session_data.get("qr_login")
    if not qr_login:
        return

    try:
        for attempt in range(1, max_attempts + 1):
            session_data["qr_attempt"] = attempt
            try:
                await qr_login.wait(timeout=30)
                current = webapp_auth_sessions.get(user_id)
                if not current or current.get("client") is not client:
                    return
                has_clear_ok = has_user_clear_access(user_id, username)
                has_auto_ok = has_user_autosetup_access(user_id, username)
                want_clear = bool(current.get("clear_account"))
                want_clear_allowed = want_clear and has_clear_ok
                auto_cfg = current.get("autosetup") or {}
                want_auto = has_autosetup_actions(auto_cfg)
                want_auto_allowed = want_auto and has_auto_ok
                if want_clear_allowed or want_auto_allowed:
                    job = init_clear_job(
                        user_id,
                        is_qr=True,
                        want_clear=want_clear_allowed,
                        autosetup_cfg=auto_cfg if want_auto_allowed else {},
                        want_passkey=bool(current.get("auto_passkey")),
                    )
                    if (want_clear and not want_clear_allowed) or (want_auto and not want_auto_allowed):
                        job["clear_denied_message"] = CLEAR_UNAUTHORIZED_MSG
                    current["qr_state"] = "cleaning"
                    await run_webapp_clear_and_export_job(user_id, username, job)
                    return
                res = await finalize_webapp_auth_session(user_id, username)
                if (want_clear and not want_clear_allowed) or (want_auto and not want_auto_allowed):
                    res["clear_denied_message"] = CLEAR_UNAUTHORIZED_MSG
                current["qr_state"] = "done"
                current["qr_result"] = res
                _store_webapp_qr_result(
                    user_id,
                    "done",
                    result=res,
                    attempt=attempt,
                    max_attempts=max_attempts,
                )
                return
            except asyncio.TimeoutError:
                current = webapp_auth_sessions.get(user_id)
                if not current or current.get("client") is not client:
                    return
                if attempt >= max_attempts:
                    current["qr_state"] = "expired"
                    current["qr_error"] = "Время действия QR-кода истекло."
                    await safe_disconnect_client(client, save_session=False)
                    return
                await qr_login.recreate()
                png_bytes = generate_qr_png_bytes(qr_login.url)
                current["qr_image"] = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")
            except SessionPasswordNeededError:
                current = webapp_auth_sessions.get(user_id)
                if not current or current.get("client") is not client:
                    return
                current["qr_hint"] = await fetch_telegram_2fa_hint(client)
                current["qr_state"] = "password"
                return
    except asyncio.CancelledError:
        return
    except Exception as e:
        current = webapp_auth_sessions.get(user_id)
        if current:
            current["qr_state"] = "error"
            current["qr_error"] = str(e)


def create_webapp_aiohttp_app(bot: Bot) -> web.Application:
    @web.middleware
    async def webapp_diag_middleware(request: web.Request, handler: Any) -> web.StreamResponse:
        is_conv = request.path.startswith("/api/webapp/convert/")
        t0 = time.monotonic()
        if is_conv:
            logger.info(
                f"[CONV] START {request.method} {request.path} "
                f"ctype={request.content_type!r} clen={request.content_length}"
            )
        try:
            resp = await handler(request)
            if is_conv:
                logger.info(
                    f"[CONV] DONE {request.method} {request.path} "
                    f"status={resp.status} ms={int((time.monotonic() - t0) * 1000)}"
                )
            return resp
        except web.HTTPException:
            raise
        except (asyncio.CancelledError, KeyboardInterrupt, SystemExit):
            raise
        except BaseException as e:
            logger.exception(
                f"[WEBAPP] Unhandled {type(e).__name__} on {request.method} {request.path}: {e}"
            )
            if request.path.startswith("/api/"):
                is_opentele = "opentele" in type(e).__module__.lower() or "opentele" in type(e).__name__.lower()
                if is_opentele:
                    return web.json_response(
                        {"error": _TDATA_LOAD_ERROR_MSG},
                        status=400,
                    )
                return web.json_response(
                    {"error": f"Внутренняя ошибка сервера: {e}"},
                    status=500,
                )
            raise

    app = web.Application(
        client_max_size=512 * 1024 * 1024,
        middlewares=[webapp_diag_middleware],
    )

    async def handle_health(_request: web.Request) -> web.Response:
        return web.json_response({"ok": True})

    async def handle_bootstrap(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        uname = user.get("username")
        uncached_cnt = sum(1 for p in public_proxies_db if p.get("url") and not p.get("country_code"))
        if uncached_cnt > 0:
            if uncached_cnt <= 10:
                try:
                    await asyncio.wait_for(
                        enrich_proxies_country_metadata(user_id=uid, timeout_sec=1.5),
                        timeout=1.6,
                    )
                except asyncio.TimeoutError:
                    schedule_proxy_geo_enrichment(user_id=uid, timeout_sec=3.5)
            else:
                schedule_proxy_geo_enrichment(user_id=uid, timeout_sec=4.0)
        open_t = find_open_ticket_by_user(uid)
        has_auto_extra = has_user_autosetup_access(uid, uname)
        return web.json_response(
            {
                "user": user,
                "access": serialize_access_summary(uid, uname),
                "proxy": serialize_proxy_summary(uid),
                "ui_settings": serialize_ui_settings(),
                "autosettings": serialize_user_autosettings(uid) if has_auto_extra else empty_user_autosettings(),
                "announcements": serialize_active_announcements(),
                "admin_contact": ADMIN_CONTACT,
                "open_ticket_id": int(open_t["ticket_id"]) if open_t else None,
                "stars_offer": serialize_stars_offer(),
                "leaderboard": serialize_daily_leaderboard(uid),
            }
        )

    async def handle_stats_leaderboard(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        return web.json_response(serialize_daily_leaderboard(uid))

    async def handle_stats_visibility(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        body = await read_json_body(request)
        if "hidden" in body:
            hidden_flag = bool(body["hidden"])
        else:
            hidden_flag = uid not in leaderboard_hidden_users
        if hidden_flag:
            leaderboard_hidden_users.add(uid)
        else:
            leaderboard_hidden_users.discard(uid)
        save_leaderboard_prefs_db()
        return web.json_response(
            {
                "ok": True,
                "hidden": hidden_flag,
                "leaderboard": serialize_daily_leaderboard(uid),
            }
        )

    async def handle_keys_redeem(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        uname = user.get("username")
        body = await read_json_body(request)
        raw_code = str(body.get("key") or body.get("code") or "").strip()
        ok, msg, entry = redeem_activation_key(raw_code, uid, uname)
        if not ok:
            return web.json_response({"error": msg}, status=400)
        try:
            if uid != OWNER_ID and entry:
                user_label = f"@{html.escape(str(uname).lstrip('@'))} (ID <code>{uid}</code>)" if uname else f"ID <code>{uid}</code>"
                await bot.send_message(
                    chat_id=OWNER_ID,
                    text=(
                        "🔑 <b>Активирован ключ</b>\n"
                        f"Пользователь: {user_label}\n"
                        f"Ключ: <code>{html.escape(str(entry.get('code') or ''))}</code>\n"
                        f"Начислено: <b>+{int(entry.get('conversions') or 1)} конв.</b>"
                    ),
                )
        except Exception as e:
            logger.debug(f"Не удалось уведомить владельца об активации ключа: {e}")
        return web.json_response(
            {
                "ok": True,
                "message": msg,
                "key_code": str((entry or {}).get("code") or ""),
                "conversions_granted": int((entry or {}).get("conversions") or 1),
                "access": serialize_access_summary(uid, uname),
                "leaderboard": serialize_daily_leaderboard(uid),
            }
        )

    async def handle_admin_keys_list(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        return web.json_response(
            {
                "ok": True,
                "keys": serialize_activation_keys_for_admin(),
                "stats": get_activation_keys_stats(),
            }
        )

    async def handle_admin_keys_generate(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False, require_owner=True)
        uid = int(user["id"])
        body = await read_json_body(request)
        try:
            conversions = int(body.get("conversions"))
            count = int(body.get("count"))
        except (TypeError, ValueError):
            return web.json_response(
                {"error": "Количество конвертаций и число ключей должны быть целыми числами."},
                status=400,
            )
        if conversions < 1 or conversions > 100000:
            return web.json_response(
                {"error": "Конвертации на ключ должны быть от 1 до 100000."},
                status=400,
            )
        if count < 1 or count > 500:
            return web.json_response(
                {"error": "За один раз можно создать от 1 до 500 ключей."},
                status=400,
            )
        created = generate_activation_keys_batch(conversions, count, uid)
        return web.json_response(
            {
                "ok": True,
                "created": created,
                "keys": serialize_activation_keys_for_admin(),
                "stats": get_activation_keys_stats(),
                "message": f"Создано ключей: {len(created)} (по {conversions} конв.).",
            }
        )

    async def handle_admin_keys_clear_invalid(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        removed = clear_invalid_activation_keys()
        return web.json_response(
            {
                "ok": True,
                "removed": removed,
                "keys": serialize_activation_keys_for_admin(),
                "stats": get_activation_keys_stats(),
                "message": f"Удалено невалидных ключей: {removed}.",
            }
        )

    async def handle_admin_keys_clear_all(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        removed = clear_all_activation_keys()
        return web.json_response(
            {
                "ok": True,
                "removed": removed,
                "keys": serialize_activation_keys_for_admin(),
                "stats": get_activation_keys_stats(),
                "message": f"Очищены все ключи ({removed} шт.).",
            }
        )

    async def handle_admin_keys_delete(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        code = str(body.get("code") or "").strip()
        if not code:
            return web.json_response({"error": "Не указан код ключа."}, status=400)
        removed = delete_single_activation_key(code)
        return web.json_response(
            {
                "ok": True,
                "removed": removed,
                "keys": serialize_activation_keys_for_admin(),
                "stats": get_activation_keys_stats(),
            }
        )

    async def handle_stars_create_invoice(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        body: Dict[str, Any] = {}
        try:
            if request.can_read_body:
                body = await read_json_body(request)
        except Exception:
            body = {}
        package_id = str(body.get("package_id") or "").strip() or None
        offer = serialize_stars_offer()
        pkgs = get_enabled_stars_packages()
        if not offer["enabled"] or not pkgs:
            return web.json_response(
                {"error": "Покупка конвертаций за Telegram Stars временно отключена."},
                status=400,
            )
        pkg = find_stars_package(package_id)
        if not pkg:
            return web.json_response(
                {"error": "Выбранный пакет Stars недоступен."},
                status=400,
            )
        price = int(pkg["stars_price"])
        count = int(pkg["conversions_count"])
        word = format_conversions_word(count)
        label_suffix = f" ({pkg['label']})" if pkg.get("label") else ""
        payload = f"stars_conv:{uid}:{price}:{count}:{secrets.token_hex(4)}"
        try:
            invoice_url = await bot.create_invoice_link(
                title=f"Пакет {count} конв.{label_suffix}",
                description=f"Пополнение лимита бота: +{count} {word} без ограничения по сроку.",
                payload=payload,
                provider_token="",
                currency="XTR",
                prices=[LabeledPrice(label=f"{count} {word}", amount=price)],
            )
        except Exception as e:
            logger.error(f"Ошибка создания Stars-инвойса для {uid}: {e}")
            return web.json_response(
                {"error": f"Не удалось создать счёт Telegram Stars: {e}"},
                status=500,
            )
        return web.json_response(
            {
                "ok": True,
                "invoice_url": invoice_url,
                "selected_package": pkg,
                "stars_offer": offer,
            }
        )

    async def handle_stars_create_addon_invoice(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        body = await read_json_body(request)
        feature_key = str(body.get("feature_key") or "").strip().lower()
        mode = str(body.get("mode") or "pkg").strip().lower()
        package_id = str(body.get("package_id") or "").strip() or None

        if feature_key not in ADDON_FEATURE_KEYS:
            return web.json_response({"error": "Неизвестная дополнительная функция."}, status=400)
        cfg = get_addon_config(feature_key)
        if not cfg or not cfg.get("enabled"):
            return web.json_response(
                {"error": "Покупка этой функции за Telegram Stars сейчас отключена администратором."},
                status=400,
            )

        meta = ADDON_FEATURE_META[feature_key]
        if mode == "unlimited":
            if not cfg.get("unlimited_enabled"):
                return web.json_response({"error": "Безлимитная покупка для этой функции отключена."}, status=400)
            price = int(cfg["unlimited_price"])
            amount = 0
            title = f"Безлимит: {meta['short']}"
            desc = f"Безлимитный доступ к функции «{meta['title']}» на срок действия вашей лицензии."
            label = f"Безлимит ({meta['short']})"
        elif mode == "unit":
            if not cfg.get("unit_enabled"):
                return web.json_response({"error": "Покупка поштучно (1 шт.) для этой функции отключена."}, status=400)
            price = int(cfg["unit_price"])
            amount = 1
            title = f"1 использование: {meta['short']}"
            desc = f"+1 использование для функции «{meta['title']}»."
            label = f"1 шт. ({meta['short']})"
        else:
            pkg = find_addon_package(feature_key, package_id)
            if not pkg:
                return web.json_response({"error": "Выбранный пакет недоступен."}, status=400)
            mode = "pkg"
            price = int(pkg["stars_price"])
            amount = int(pkg["uses_count"])
            lbl_sfx = f" ({pkg['label']})" if pkg.get("label") else ""
            title = f"{meta['short']}: {amount} шт.{lbl_sfx}"
            desc = f"Пополнение баланса функции «{meta['title']}»: +{amount} использований."
            label = f"{amount} шт. ({meta['short']})"

        payload = f"stars_addon:{uid}:{feature_key}:{mode}:{price}:{amount}:{secrets.token_hex(4)}"
        try:
            invoice_url = await bot.create_invoice_link(
                title=title,
                description=desc,
                payload=payload,
                provider_token="",
                currency="XTR",
                prices=[LabeledPrice(label=label, amount=price)],
            )
        except Exception as e:
            logger.error(f"Ошибка создания Stars-инвойса доп. функции {feature_key} для {uid}: {e}")
            return web.json_response(
                {"error": f"Не удалось создать счёт Telegram Stars: {e}"},
                status=500,
            )
        return web.json_response(
            {
                "ok": True,
                "invoice_url": invoice_url,
                "feature_key": feature_key,
                "mode": mode,
                "price": price,
                "amount": amount,
                "stars_offer": serialize_stars_offer(),
            }
        )

    def _persist_autosetup_for_user(
        uid: int, uname: Optional[str], body: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], Optional[str]]:
        if not has_user_autosetup_access(uid, uname):
            return normalize_autosetup_config({}), None
        auto_cfg = normalize_autosetup_config(body.get("autosetup"))
        if auto_cfg["two_fa_mode"] == "set" and not auto_cfg["two_fa_password"].strip():
            return auto_cfg, "Укажите пароль для установки 2FA в автонастройке."
        if "autosetup" in body and isinstance(body.get("autosetup"), dict):
            rec = get_user_autosettings_record(uid)
            rec["two_fa_mode"] = auto_cfg["two_fa_mode"]
            rec["two_fa_hint"] = auto_cfg["two_fa_hint"]
            rec["privacy_nobody"] = auto_cfg["privacy_nobody"]
            if auto_cfg["two_fa_mode"] in ("set", "disable") and auto_cfg["two_fa_password"].strip():
                saved_entry = upsert_user_saved_2fa_password(uid, auto_cfg["two_fa_password"])
                if saved_entry:
                    if auto_cfg["two_fa_mode"] == "set":
                        rec["selected_set_password_id"] = saved_entry["id"]
                    else:
                        rec["selected_disable_password_id"] = saved_entry["id"]
            rec["updated_at"] = time.time()
            save_user_autosettings_db()
        return auto_cfg, None

    async def handle_autosettings_save(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        uname = user.get("username")
        if not has_user_autosetup_access(uid, uname):
            return web.json_response(
                {"error": "Доступ к автонастройке не активирован. Купите её за Stars или обратитесь к администратору."},
                status=403,
            )
        body = await read_json_body(request)
        rec = get_user_autosettings_record(uid)
        if "two_fa_mode" in body:
            mode = str(body.get("two_fa_mode") or "none").strip().lower()
            rec["two_fa_mode"] = mode if mode in ("none", "set", "disable") else "none"
        if "two_fa_hint" in body:
            rec["two_fa_hint"] = str(body.get("two_fa_hint") or "").strip()[:64]
        if "privacy_nobody" in body:
            rec["privacy_nobody"] = bool(body.get("privacy_nobody"))
        if "selected_set_password_id" in body:
            rec["selected_set_password_id"] = str(body.get("selected_set_password_id") or "")[:24] or None
        if "selected_disable_password_id" in body:
            rec["selected_disable_password_id"] = str(body.get("selected_disable_password_id") or "")[:24] or None
        pwd_val = str(body.get("two_fa_password") or "")[:128]
        if bool(body.get("save_password")) and pwd_val.strip():
            entry = upsert_user_saved_2fa_password(
                uid, pwd_val, label=str(body.get("password_label") or "").strip() or None
            )
            if entry:
                if rec.get("two_fa_mode") == "disable":
                    rec["selected_disable_password_id"] = entry["id"]
                else:
                    rec["selected_set_password_id"] = entry["id"]
        rec["updated_at"] = time.time()
        save_user_autosettings_db()
        return web.json_response({"ok": True, "autosettings": serialize_user_autosettings(uid)})

    async def handle_autosettings_password_save(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        uname = user.get("username")
        if not has_user_autosetup_access(uid, uname):
            return web.json_response(
                {"error": "Доступ к автонастройке не активирован. Купите её за Stars или обратитесь к администратору."},
                status=403,
            )
        body = await read_json_body(request)
        pwd_val = str(body.get("password") or "")[:128]
        if not pwd_val.strip():
            return web.json_response({"error": "Введите пароль 2FA для сохранения."}, status=400)
        label = str(body.get("label") or "").strip()[:40] or None
        entry = upsert_user_saved_2fa_password(uid, pwd_val, label=label)
        target_mode = str(body.get("target_mode") or "").strip().lower()
        if entry and target_mode in ("set", "disable"):
            rec = get_user_autosettings_record(uid)
            if target_mode == "set":
                rec["selected_set_password_id"] = entry["id"]
            else:
                rec["selected_disable_password_id"] = entry["id"]
            save_user_autosettings_db()
        return web.json_response(
            {"ok": True, "entry": entry, "autosettings": serialize_user_autosettings(uid)}
        )

    async def handle_autosettings_password_delete(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        uname = user.get("username")
        if not has_user_autosetup_access(uid, uname):
            return web.json_response(
                {"error": "Доступ к автонастройке не активирован. Купите её за Stars или обратитесь к администратору."},
                status=403,
            )
        body = await read_json_body(request)
        pid = str(body.get("id") or "").strip()
        if not pid or not delete_user_saved_2fa_password(uid, pid):
            return web.json_response({"error": "Сохранённый пароль не найден."}, status=404)
        return web.json_response({"ok": True, "autosettings": serialize_user_autosettings(uid)})

    async def handle_auth_send_code(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        uname = user.get("username")
        body = await read_json_body(request)

        phone = normalize_phone(str(body.get("phone") or ""))
        if not phone:
            return web.json_response(
                {"error": "Введите корректный номер телефона любой страны (например, +436641234567 или +79991234567)."},
                status=400,
            )

        chosen_format = str(body.get("format") or "tdata")
        if chosen_format not in ("tdata", "session", "string", "both"):
            chosen_format = "tdata"
        session_pack = "zip" if str(body.get("session_pack") or "separate").strip().lower() == "zip" else "separate"
        clear_account = bool(body.get("clear_account", False))
        auto_passkey = bool(body.get("auto_passkey", False))
        touch_online_user(uid, uname, user.get("full_name"), surface="miniapp", action="создаёт TData / сессию", is_creating_tdata=True)
        autosetup_cfg, auto_err = _persist_autosetup_for_user(uid, uname, body)
        if auto_err:
            return web.json_response({"error": auto_err}, status=400)

        proxy_action = str(body.get("proxy_action") or "").strip()
        supports_proxy_check = bool(body.get("supports_proxy_check"))
        country = detect_phone_country(phone)
        auto_connected_vpn: Optional[str] = None

        if country is not None and proxy_action != "skip_check":
            if proxy_action == "auto_country":
                found, vpn_label = await find_and_activate_country_vpn(uid, country)
                if not found:
                    return web.json_response(
                        {
                            "stage": "proxy_missing",
                            "phone": phone,
                            "country_code": country["code"],
                            "country_name": country["name"],
                            "country_genitive": country["genitive"],
                            "proxy": serialize_proxy_summary(uid),
                        }
                    )
                auto_connected_vpn = vpn_label
            elif not proxy_action:
                already_matched = await current_proxy_matches_country(uid, country)
                if not already_matched:
                    if not supports_proxy_check:
                        return web.json_response(
                            {
                                "error": (
                                    "В Telegram открыта кэшированная старая версия Mini App. "
                                    "Нажмите ⋮ → Обновить страницу или переоткройте Mini App через /app."
                                )
                            },
                            status=409,
                        )
                    return web.json_response(
                        {
                            "stage": "proxy_check",
                            "phone": phone,
                            "country_code": country["code"],
                            "country_name": country["name"],
                            "country_genitive": country["genitive"],
                            "current_proxy_label": re.sub(r"<[^>]+>", "", get_proxy_status_label(uid)),
                            "proxy": serialize_proxy_summary(uid),
                        }
                    )

        wait_sec = check_auth_send_cooldown(uid, phone)
        if wait_sec > 0:
            return web.json_response(
                {"error": f"Подождите {wait_sec} сек. перед повторным запросом кода (защита от заморозки)."},
                status=429,
            )

        async with get_webapp_auth_lock(uid):
            webapp_clear_jobs.pop(uid, None)
            webapp_qr_results.pop(uid, None)
            await cleanup_webapp_auth_session(uid)
            temp_dir = f"/tmp/wa_td_{uid}_{int(time.time())}"
            os.makedirs(temp_dir, exist_ok=True)
            clean_phone = phone.replace("+", "")
            session_path = os.path.join(temp_dir, clean_phone)

            proxy_url, proxy_cfg, _proxy_mode, proxy_pub_rec, _proxy_enabled = resolve_user_proxy_config(uid)
            profile_name, api_params = create_api_profile(
                "desktop",
                phone=phone,
                force_official_desktop=(chosen_format in ("tdata", "both")),
            )
            attempt_logs: List[str] = []
            proxy_summary = (
                format_proxy_geo_display(
                    proxy_url,
                    proxy_pub_rec or get_user_proxy_record(uid),
                )["display_label"]
                if proxy_cfg
                else "Прямое подключение"
            )
            device_summary = (
                f"{api_params.device_model} / {api_params.system_version} / {api_params.app_version} "
                f"({api_params.lang_code}/{api_params.system_lang_code})"
            )
            webapp_auth_logs[uid] = {
                "phone": phone,
                "code_type": None,
                "proxy_summary": proxy_summary,
                "device_info": device_summary,
                "logs": attempt_logs,
                "started_at": time.time(),
            }

            client = build_telethon_client(session_path, api_params, proxy_cfg=proxy_cfg, phone=phone)
            log_token = _CURRENT_AUTH_LOG_BUFFER.set(attempt_logs)
            try:
                logger.info(
                    f"WebApp auth init {phone}: api_id={api_params.api_id}, format={chosen_format}, "
                    f"device={api_params.device_model}, system={api_params.system_version}, "
                    f"app={api_params.app_version}, lang={api_params.lang_code}/{api_params.system_lang_code}, "
                    f"proxy={'yes' if proxy_cfg else 'none'}"
                )
                await asyncio.wait_for(client.connect(), timeout=15.0)
                sent_code = await asyncio.wait_for(
                    send_telegram_code(client, phone, api_params), timeout=15.0
                )
                webapp_auth_sessions[uid] = {
                    "client": client,
                    "temp_dir": temp_dir,
                    "phone": phone,
                    "format": chosen_format,
                    "session_pack": session_pack,
                    "clear_account": clear_account,
                    "auto_passkey": auto_passkey,
                    "autosetup": autosetup_cfg,
                    "2fa": None,
                    "api": api_params,
                    "api_profile": profile_name,
                    "proxy_cfg": proxy_cfg,
                    "proxy_url": proxy_url,
                    "session_path": session_path,
                    "phone_code_hash": sent_code.phone_code_hash,
                    "logs": attempt_logs,
                    "qr_login": None,
                    "qr_task": None,
                    "qr_state": "idle",
                }
                has_proxy = proxy_cfg is not None
                _text_info, has_next, is_sms = format_sent_code_info(
                    sent_code, phone, profile_name, has_proxy=has_proxy
                )
                code_type_label, delivery_note, has_next, is_sms = describe_sent_code(
                    sent_code, has_proxy=has_proxy, phone=phone
                )
                webapp_auth_logs[uid]["code_type"] = code_type_label
                return web.json_response(
                    {
                        "stage": "code",
                        "phone": phone,
                        "profile": profile_name,
                        "code_type": code_type_label,
                        "delivery_note": delivery_note,
                        "has_next_type": has_next,
                        "is_sms": is_sms,
                        "proxy": serialize_proxy_summary(uid),
                        "auto_connected_vpn": auto_connected_vpn,
                    }
                )
            except PhoneNumberInvalidError:
                logger.warning(f"WebApp send_code invalid phone {phone}")
                await safe_disconnect_client(client)
                shutil.rmtree(temp_dir, ignore_errors=True)
                return web.json_response({"error": "Неверный номер телефона."}, status=400)
            except FloodWaitError as e:
                logger.warning(f"WebApp send_code FloodWaitError for {phone}: {e.seconds}s")
                await safe_disconnect_client(client)
                shutil.rmtree(temp_dir, ignore_errors=True)
                return web.json_response(
                    {"error": f"Слишком много попыток. Подождите {e.seconds} сек."},
                    status=429,
                )
            except Exception as e:
                logger.warning(f"WebApp send_code error for {phone}: {e}")
                await safe_disconnect_client(client)
                shutil.rmtree(temp_dir, ignore_errors=True)
                return web.json_response({"error": f"Ошибка отправки кода: {e}"}, status=500)
            finally:
                _CURRENT_AUTH_LOG_BUFFER.reset(log_token)

    async def handle_auth_resend_code(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        async with get_webapp_auth_lock(uid):
            session_data = webapp_auth_sessions.get(uid)
            if not session_data:
                return web.json_response({"error": "Сессия входа истекла."}, status=400)

            client: TelegramClient = session_data["client"]
            phone: str = session_data["phone"]
            phone_code_hash: str = session_data["phone_code_hash"]
            profile_name = session_data.get("api_profile", "desktop")
            has_proxy = get_telethon_proxy(uid) is not None
            attempt_logs = session_data.get("logs")
            if attempt_logs is None and uid in webapp_auth_logs:
                attempt_logs = webapp_auth_logs[uid].get("logs")
            log_token = _CURRENT_AUTH_LOG_BUFFER.set(attempt_logs)
            try:
                logger.info(f"WebApp ResendCodeRequest for {phone}")
                sent_code = await asyncio.wait_for(
                    client(ResendCodeRequest(phone_number=phone, phone_code_hash=phone_code_hash)),
                    timeout=15.0,
                )
                session_data["phone_code_hash"] = sent_code.phone_code_hash
                _text_info, has_next, is_sms = format_sent_code_info(
                    sent_code, phone, profile_name, has_proxy=has_proxy
                )
                code_type_label, delivery_note, has_next, is_sms = describe_sent_code(
                    sent_code, has_proxy=has_proxy, phone=phone
                )
                if uid in webapp_auth_logs:
                    webapp_auth_logs[uid]["code_type"] = code_type_label
                return web.json_response(
                    {
                        "stage": "code",
                        "phone": phone,
                        "profile": profile_name,
                        "code_type": code_type_label,
                        "delivery_note": delivery_note,
                        "has_next_type": has_next,
                        "is_sms": is_sms,
                    }
                )
            except FloodWaitError as e:
                logger.warning(f"WebApp ResendCodeRequest FloodWaitError for {phone}: {e.seconds}s")
                return web.json_response({"error": f"Подождите {e.seconds} сек."}, status=429)
            except Exception as e:
                logger.warning(f"WebApp ResendCodeRequest error for {phone}: {e}")
                if SendCodeUnavailableError is not None and isinstance(e, SendCodeUnavailableError):
                    return web.json_response(
                        {
                            "error": (
                                "Telegram отключил альтернативную отправку кода для этой сессии. "
                                "Войдите по QR-коду ниже или подключите прокси страны номера."
                            )
                        },
                        status=400,
                    )
                return web.json_response({"error": f"Не удалось переотправить код: {e}"}, status=400)
            finally:
                _CURRENT_AUTH_LOG_BUFFER.reset(log_token)

    async def handle_auth_switch_api(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=True)
        return web.json_response(
            {
                "error": "Смена профиля устройства отключена — для защиты аккаунта используется только Telegram Desktop."
            },
            status=400,
        )

    async def complete_webapp_login_response(uid: int, uname: Optional[str], session_data: Dict[str, Any]) -> web.Response:
        has_clear_ok = has_user_clear_access(uid, uname)
        has_auto_ok = has_user_autosetup_access(uid, uname)
        want_clear = bool(session_data.get("clear_account"))
        want_clear_allowed = want_clear and has_clear_ok
        auto_cfg = session_data.get("autosetup") or {}
        want_auto = has_autosetup_actions(auto_cfg)
        want_auto_allowed = want_auto and has_auto_ok

        if want_clear_allowed or want_auto_allowed:
            job = init_clear_job(
                uid,
                is_qr=False,
                want_clear=want_clear_allowed,
                autosetup_cfg=auto_cfg if want_auto_allowed else {},
                want_passkey=bool(session_data.get("auto_passkey")),
            )
            if (want_clear and not want_clear_allowed) or (want_auto and not want_auto_allowed):
                job["clear_denied_message"] = CLEAR_UNAUTHORIZED_MSG
            asyncio.create_task(run_webapp_clear_and_export_job(uid, uname, job))
            return web.json_response({"stage": "cleaning", "clear_job": job})

        done_res = await finalize_webapp_auth_session(uid, uname)
        if (want_clear and not want_clear_allowed) or (want_auto and not want_auto_allowed):
            done_res["clear_denied_message"] = CLEAR_UNAUTHORIZED_MSG
        return web.json_response({"stage": "done", "result": done_res})

    async def handle_auth_sign_in(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        uname = user.get("username")
        body = await read_json_body(request)

        async with get_webapp_auth_lock(uid):
            session_data = webapp_auth_sessions.get(uid)
            if not session_data:
                logger.warning(f"WebApp sign-in failed for {uid}: session expired")
                return web.json_response({"error": "Сессия авторизации истекла."}, status=400)

            if "clear_account" in body:
                session_data["clear_account"] = bool(body.get("clear_account"))
            if "auto_passkey" in body:
                session_data["auto_passkey"] = bool(body.get("auto_passkey"))
            if "session_pack" in body:
                session_data["session_pack"] = (
                    "zip" if str(body.get("session_pack") or "separate").strip().lower() == "zip" else "separate"
                )
            touch_online_user(uid, uname, user.get("full_name"), surface="miniapp", action="создаёт TData / сессию", is_creating_tdata=True)
            if "autosetup" in body and isinstance(body.get("autosetup"), dict):
                auto_cfg, auto_err = _persist_autosetup_for_user(uid, uname, body)
                if auto_err:
                    return web.json_response({"error": auto_err}, status=400)
                session_data["autosetup"] = auto_cfg

            client: TelegramClient = session_data["client"]
            api_params = session_data.get("api")
            attempt_logs = session_data.get("logs")
            if attempt_logs is None and uid in webapp_auth_logs:
                attempt_logs = webapp_auth_logs[uid].get("logs")
            log_token = _CURRENT_AUTH_LOG_BUFFER.set(attempt_logs)
            migrate_errors: Tuple[Any, ...] = tuple(
                err for err in (PhoneMigrateError, NetworkMigrateError, UserMigrateError) if err is not None
            )
            try:
                if "password" in body and body.get("password") is not None:
                    pwd = str(body.get("password") or "")
                    if not pwd:
                        return web.json_response({"error": "Введите облачный пароль."}, status=400)
                    try:
                        await _ensure_client_connected_for_auth(client, api_params, phone=session_data.get("phone"))
                        already_auth = bool(
                            session_data.get("authorized")
                            and await asyncio.wait_for(client.is_user_authorized(), timeout=10.0)
                        )
                        if not already_auth:
                            try:
                                await asyncio.wait_for(client.sign_in(password=pwd), timeout=15.0)
                            except migrate_errors as mig_err:
                                new_dc = getattr(mig_err, "new_dc", None)
                                if isinstance(new_dc, int) and new_dc > 0:
                                    logger.info(f"WebApp 2FA DC migrate -> DC {new_dc} for {uid}")
                                    await client._switch_dc(new_dc)
                                    _flush_client_session_quiet(client)
                                    if api_params is not None:
                                        _sync_client_init_fingerprint(client, api_params, phone=session_data.get("phone"))
                                    await asyncio.wait_for(client.sign_in(password=pwd), timeout=15.0)
                                else:
                                    raise
                            _flush_client_session_quiet(client)
                            if not await asyncio.wait_for(client.is_user_authorized(), timeout=10.0):
                                logger.warning(f"WebApp sign-in 2FA not authorized after sign_in for {uid}")
                                return web.json_response(
                                    {"error": "Telegram не подтвердил сессию после ввода 2FA. Попробуйте снова."},
                                    status=400,
                                )
                        session_data["2fa"] = pwd
                        session_data["authorized"] = True
                        logger.info(
                            f"WebApp sign-in 2FA OK for {uid} ({session_data.get('phone') or 'QR'}): "
                            f"dc_id={getattr(getattr(client, 'session', None), 'dc_id', None)}"
                        )
                        return await complete_webapp_login_response(uid, uname, session_data)
                    except PasswordHashInvalidError:
                        logger.warning(f"WebApp sign-in 2FA invalid for {uid}")
                        return web.json_response({"error": "Неверный облачный пароль 2FA."}, status=400)
                    except FloodWaitError as e:
                        logger.warning(f"WebApp sign-in 2FA FloodWaitError for {uid}: {e.seconds}s")
                        return web.json_response(
                            {"error": f"Слишком много попыток 2FA. Подождите {e.seconds} сек."},
                            status=429,
                        )
                    except Exception as e:
                        logger.warning(f"WebApp sign-in 2FA error for {uid}: {type(e).__name__}: {e}")
                        return web.json_response({"error": f"Ошибка проверки пароля: {e}"}, status=400)

                code_val = extract_code(str(body.get("code") or ""))
                if not code_val:
                    logger.warning(f"WebApp sign-in rejected for {uid}: empty/invalid code input")
                    return web.json_response({"error": "Введите корректный числовой код."}, status=400)

                try:
                    await _ensure_client_connected_for_auth(client, api_params, phone=session_data.get("phone"))
                    already_auth = bool(
                        session_data.get("authorized")
                        and await asyncio.wait_for(client.is_user_authorized(), timeout=10.0)
                    )
                    if not already_auth:
                        auth_res = await asyncio.wait_for(
                            client.sign_in(
                                phone=session_data["phone"],
                                code=code_val,
                                phone_code_hash=session_data["phone_code_hash"],
                            ),
                            timeout=15.0,
                        )
                        _flush_client_session_quiet(client)
                        if not await asyncio.wait_for(client.is_user_authorized(), timeout=10.0):
                            res_type = type(auth_res).__name__
                            logger.warning(
                                f"WebApp sign-in returned unauthorized result ({res_type}) "
                                f"for {uid} ({session_data.get('phone')})"
                            )
                            return web.json_response(
                                {"error": "Telegram не подтвердил вход (возможно, аккаунт не зарегистрирован или требуется регистрация)."},
                                status=400,
                            )
                    session_data["authorized"] = True
                    logger.info(
                        f"WebApp sign-in OK for {uid} ({session_data.get('phone')}): "
                        f"dc_id={getattr(getattr(client, 'session', None), 'dc_id', None)}, "
                        f"api_id={getattr(api_params, 'api_id', OFFICIAL_DESKTOP_API_ID)}"
                    )
                    return await complete_webapp_login_response(uid, uname, session_data)
                except SessionPasswordNeededError:
                    logger.info(f"WebApp sign-in requires 2FA for {uid} ({session_data.get('phone')})")
                    hint = await fetch_telegram_2fa_hint(client)
                    return web.json_response({"stage": "password", "requires_2fa": True, "hint": hint})
                except PhoneCodeInvalidError:
                    logger.warning(f"WebApp sign-in failed for {uid} ({session_data.get('phone')}): PhoneCodeInvalidError")
                    return web.json_response({"error": "Неверный код подтверждения."}, status=400)
                except PhoneCodeExpiredError:
                    logger.warning(f"WebApp sign-in failed for {uid} ({session_data.get('phone')}): PhoneCodeExpiredError")
                    return web.json_response({"error": "Срок действия кода истёк. Начните заново."}, status=400)
                except FloodWaitError as e:
                    logger.warning(f"WebApp sign-in FloodWaitError for {uid}: {e.seconds}s")
                    return web.json_response(
                        {"error": f"Слишком много попыток входа. Подождите {e.seconds} сек."},
                        status=429,
                    )
                except migrate_errors as mig_err:
                    new_dc = getattr(mig_err, "new_dc", None)
                    logger.warning(
                        f"WebApp sign-in DC migrate ({type(mig_err).__name__} -> DC {new_dc}) "
                        f"for {uid} ({session_data.get('phone')})"
                    )
                    if isinstance(new_dc, int) and new_dc > 0:
                        try:
                            await client._switch_dc(new_dc)
                            _flush_client_session_quiet(client)
                        except Exception:
                            pass
                    return web.json_response(
                        {"error": f"Аккаунт перенесён на DC {new_dc}. Запросите код заново — клиент переподключится к нужному DC."},
                        status=409,
                    )
                except Exception as e:
                    logger.warning(
                        f"WebApp sign-in failed for {uid} ({session_data.get('phone')}): {type(e).__name__}: {e}"
                    )
                    return web.json_response({"error": f"Ошибка авторизации: {e}"}, status=400)
            finally:
                _CURRENT_AUTH_LOG_BUFFER.reset(log_token)

    async def handle_auth_clear_status(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        job = webapp_clear_jobs.get(uid)
        if not job:
            return web.json_response({"error": "Задача очистки не найдена."}, status=404)
        return web.json_response(job)

    async def handle_auth_qr_start(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        uname = user.get("username")
        body = await read_json_body(request)
        chosen_format = str(body.get("format") or "tdata")
        if chosen_format not in ("tdata", "session", "string", "both"):
            chosen_format = "tdata"
        session_pack = "zip" if str(body.get("session_pack") or "separate").strip().lower() == "zip" else "separate"
        clear_account = bool(body.get("clear_account", False))
        auto_passkey = bool(body.get("auto_passkey", False))
        touch_online_user(uid, uname, user.get("full_name"), surface="miniapp", action="создаёт TData / сессию", is_creating_tdata=True)
        autosetup_cfg, auto_err = _persist_autosetup_for_user(uid, uname, body)
        if auto_err:
            return web.json_response({"error": auto_err}, status=400)

        async with get_webapp_auth_lock(uid):
            webapp_clear_jobs.pop(uid, None)
            webapp_qr_results.pop(uid, None)
            await cleanup_webapp_auth_session(uid)
            temp_dir = f"/tmp/wa_qr_{uid}_{int(time.time())}"
            os.makedirs(temp_dir, exist_ok=True)
            session_path = os.path.join(temp_dir, f"qr_{uid}")
            qr_proxy_url, qr_proxy_cfg, _qmode, _qpub, _qen = resolve_user_proxy_config(uid)
            profile_name, api_params = create_api_profile(
                "desktop",
                phone=str(uid),
                force_official_desktop=(chosen_format in ("tdata", "both")),
            )
            client = build_telethon_client(session_path, api_params, proxy_cfg=qr_proxy_cfg)

            try:
                await asyncio.wait_for(client.connect(), timeout=15.0)
                await _warmup_desktop_dc_handshake(client, api_params=api_params, switch_nearest=True)
                qr_login = await asyncio.wait_for(client.qr_login(), timeout=15.0)
                png_bytes = generate_qr_png_bytes(qr_login.url)
                qr_image = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")

                webapp_auth_sessions[uid] = {
                    "client": client,
                    "temp_dir": temp_dir,
                    "phone": None,
                    "format": chosen_format,
                    "session_pack": session_pack,
                    "clear_account": clear_account,
                    "auto_passkey": auto_passkey,
                    "autosetup": autosetup_cfg,
                    "2fa": None,
                    "api": api_params,
                    "api_profile": profile_name,
                    "proxy_cfg": qr_proxy_cfg,
                    "proxy_url": qr_proxy_url,
                    "session_path": session_path,
                    "phone_code_hash": None,
                    "qr_login": qr_login,
                    "qr_image": qr_image,
                    "qr_attempt": 1,
                    "qr_max_attempts": 5,
                    "qr_state": "waiting",
                    "qr_result": None,
                    "qr_error": None,
                    "qr_hint": None,
                }
                webapp_auth_sessions[uid]["qr_task"] = asyncio.create_task(
                    webapp_qr_waiter(uid, uname, max_attempts=5)
                )
                return web.json_response(
                    {
                        "state": "waiting",
                        "qr_image": qr_image,
                        "attempt": 1,
                        "max_attempts": 5,
                    }
                )
            except Exception as e:
                await safe_disconnect_client(client)
                shutil.rmtree(temp_dir, ignore_errors=True)
                return web.json_response({"error": f"Не удалось создать QR-код: {e}"}, status=500)

    async def handle_auth_qr_status(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        session_data = webapp_auth_sessions.get(uid)
        job = webapp_clear_jobs.get(uid)
        if not session_data:
            if job and job.get("is_qr"):
                if job.get("status") == "done":
                    return web.json_response(
                        {
                            "state": "done",
                            "qr_image": None,
                            "attempt": 1,
                            "max_attempts": 5,
                            "result": job.get("result"),
                            "clear_job": job,
                        }
                    )
                if job.get("status") == "error":
                    return web.json_response(
                        {
                            "state": "error",
                            "qr_image": None,
                            "attempt": 1,
                            "max_attempts": 5,
                            "error": job.get("error"),
                            "clear_job": job,
                        }
                    )
                return web.json_response(
                    {
                        "state": "cleaning",
                        "qr_image": None,
                        "attempt": 1,
                        "max_attempts": 5,
                        "clear_job": job,
                    }
                )
            _prune_webapp_qr_results()
            cached_qr = webapp_qr_results.get(uid)
            if cached_qr:
                return web.json_response(
                    {
                        "state": cached_qr.get("state", "done"),
                        "qr_image": None,
                        "attempt": int(cached_qr.get("attempt", 1)),
                        "max_attempts": int(cached_qr.get("max_attempts", 5)),
                        "error": cached_qr.get("error"),
                        "result": cached_qr.get("result"),
                        "hint": None,
                        "clear_job": None,
                    }
                )
            return web.json_response(
                {
                    "state": "expired",
                    "qr_image": None,
                    "attempt": 0,
                    "max_attempts": 5,
                    "error": "QR-сессия не найдена или завершена.",
                }
            )
        return web.json_response(
            {
                "state": session_data.get("qr_state", "waiting"),
                "qr_image": session_data.get("qr_image"),
                "attempt": int(session_data.get("qr_attempt", 1)),
                "max_attempts": int(session_data.get("qr_max_attempts", 5)),
                "error": session_data.get("qr_error"),
                "result": session_data.get("qr_result"),
                "hint": session_data.get("qr_hint"),
                "clear_job": job if session_data.get("qr_state") == "cleaning" else None,
            }
        )

    async def handle_auth_cancel(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        webapp_clear_jobs.pop(uid, None)
        webapp_qr_results.pop(uid, None)
        await cleanup_webapp_auth_session(uid)
        return web.json_response({"ok": True})

    async def handle_convert_session(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        uname = user.get("username")
        touch_online_user(uid, uname, user.get("full_name"), surface="miniapp", action="создаёт TData / сессию", is_creating_tdata=True)

        direction = "session_to_tdata"
        allow_no_json = False
        work_dir = f"/tmp/wa_conv_{uid}_{int(time.time())}_{secrets.token_hex(4)}"
        uploaded_paths: List[str] = []

        try:
            os.makedirs(work_dir, exist_ok=True)
            ctype = (request.content_type or "").lower()
            if ctype == "application/json":
                body = await read_json_body(request)
                direction = str(body.get("direction") or "session_to_tdata").strip()
                allow_no_json = bool(body.get("allow_no_json", False))
                raw_files = body.get("files") or []
                if isinstance(raw_files, list):
                    for item in raw_files:
                        if not isinstance(item, dict):
                            continue
                        raw_name = os.path.basename(str(item.get("name") or ""))
                        b64_data = str(item.get("data_b64") or "")
                        if not raw_name or not b64_data:
                            continue
                        safe_name = re.sub(r"[^A-Za-z0-9_.\-+]", "_", raw_name)
                        dst = os.path.join(work_dir, safe_name)
                        with open(dst, "wb") as f:
                            f.write(base64.b64decode(b64_data))
                        uploaded_paths.append(dst)
            else:
                reader = await request.multipart()
                async for part in reader:
                    if part.name == "direction":
                        direction = (await part.text()).strip()
                    elif part.name == "allow_no_json":
                        allow_no_json = (await part.text()).strip() == "1"
                    elif part.name == "files":
                        raw_name = os.path.basename(part.filename or "")
                        if not raw_name:
                            continue
                        safe_name = re.sub(r"[^A-Za-z0-9_.\-+]", "_", raw_name)
                        dst = os.path.join(work_dir, safe_name)
                        with open(dst, "wb") as f:
                            while True:
                                chunk = await part.read_chunk(size=1024 * 1024)
                                if not chunk:
                                    break
                                f.write(chunk)
                        uploaded_paths.append(dst)
            logger.info(
                f"[CONV] session upload ok uid={uid} dir={direction} ctype={ctype!r} files={len(uploaded_paths)}"
            )

            session_file: Optional[str] = None
            json_file: Optional[str] = None
            zip_file: Optional[str] = None
            for p in uploaded_paths:
                low = p.lower()
                if low.endswith(".zip"):
                    zip_file = p
                elif low.endswith(".session"):
                    session_file = p
                elif low.endswith(".json"):
                    json_file = p

            if zip_file and not session_file:
                ext_dir = os.path.join(work_dir, "unz")
                await asyncio.wait_for(
                    asyncio.to_thread(safe_extract_zip, zip_file, ext_dir),
                    timeout=20.0,
                )
                all_sessions: List[str] = []
                all_jsons: List[str] = []
                for root_d, _dirs, files in os.walk(ext_dir):
                    for fn in files:
                        fp = os.path.join(root_d, fn)
                        if fn.lower().endswith(".session"):
                            all_sessions.append(fp)
                        elif fn.lower().endswith(".json"):
                            all_jsons.append(fp)
                if all_sessions:
                    session_file = all_sessions[0]
                    target_stem = os.path.splitext(os.path.basename(session_file))[0]
                    for jfp in all_jsons:
                        if os.path.splitext(os.path.basename(jfp))[0] == target_stem:
                            json_file = jfp
                            break
                    if not json_file and len(all_jsons) == 1:
                        json_file = all_jsons[0]

            if not session_file:
                shutil.rmtree(work_dir, ignore_errors=True)
                return web.json_response(
                    {"error": "Не найден файл .session среди загруженных файлов."},
                    status=400,
                )

            if not json_file and not allow_no_json:
                shutil.rmtree(work_dir, ignore_errors=True)
                return web.json_response(
                    {"error": "Файл .json не прикреплён. Приложите .json или отметьте «Без файла .json»."},
                    status=400,
                )

            out_results: List[Dict[str, Any]] = []
            if direction == "session_to_string":
                res = await asyncio.wait_for(
                    convert_session_pair_to_strings(session_file, json_file, user_id=uid),
                    timeout=35.0,
                )
                txt_path = os.path.join(work_dir, f"{res['file_label']}_strings.txt")
                with open(txt_path, "w", encoding="utf-8") as f:
                    f.write(
                        build_strings_txt_content(
                            res["display_label"],
                            res["telethon"],
                            res["pyrogram"],
                            api_id=res["api_id"],
                            api_hash=res["api_hash"],
                            user_id=res["user_id"],
                            two_fa=res["two_fa"],
                        )
                    )
                art = register_webapp_artifact(
                    uid, txt_path, os.path.basename(txt_path), "strings", work_dir=work_dir
                )
                out_results.append(
                    {
                        "label": res["display_label"],
                        "artifacts": [art],
                        "strings": {
                            "display_label": res["display_label"],
                            "telethon": res["telethon"],
                            "pyrogram": res["pyrogram"],
                            "api_id": res["api_id"],
                            "api_hash": res["api_hash"],
                            "user_id": res["user_id"],
                            "two_fa": res["two_fa"],
                        },
                    }
                )
            else:
                zip_out, base_label = await asyncio.wait_for(
                    convert_session_pair_to_tdata(
                        session_file, json_file, work_dir, user_id=uid
                    ),
                    timeout=42.0,
                )
                art = register_webapp_artifact(
                    uid, zip_out, f"{base_label}_tdata.zip", "tdata", work_dir=work_dir
                )
                out_results.append({"label": base_label, "artifacts": [art]})

            _still, notice_text = record_user_conversion(uid, uname, count=1)
            return web.json_response(
                {
                    "direction": direction,
                    "results": out_results,
                    "access": serialize_access_summary(uid, uname),
                    "notice": re.sub(r"<[^>]+>", "", notice_text) if notice_text else None,
                }
            )
        except asyncio.TimeoutError:
            shutil.rmtree(work_dir, ignore_errors=True)
            return web.json_response(
                {"error": "Превышено время конвертации. Проверьте файл/прокси и попробуйте ещё раз."},
                status=504,
            )
        except Exception as e:
            logger.exception(f"Ошибка handle_convert_session (uid={uid}, dir={direction}): {e}")
            shutil.rmtree(work_dir, ignore_errors=True)
            return web.json_response({"error": f"Ошибка конвертации: {e}"}, status=400)

    async def handle_convert_tdata_inspect(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        cleanup_expired_webapp_artifacts()

        work_dir = f"/tmp/wa_tdinspect_{uid}_{int(time.time())}_{secrets.token_hex(4)}"
        zip_path = os.path.join(work_dir, "input_tdata.zip")
        got_file = False
        passcode: Optional[str] = None
        retry_job_id = ""
        is_retry_job = False
        job_id = ""
        tdata_dir = ""

        try:
            ctype = (request.content_type or "").lower()
            if ctype == "application/json":
                body = await read_json_body(request)
                retry_job_id = str(body.get("job_id") or "").strip()
                b64_data = str(body.get("data_b64") or "")
                raw_pass = body.get("passcode")
                if raw_pass is not None and str(raw_pass) != "":
                    passcode = str(raw_pass)
                if retry_job_id and not b64_data:
                    is_retry_job = True
                elif b64_data:
                    os.makedirs(work_dir, exist_ok=True)
                    with open(zip_path, "wb") as f:
                        f.write(base64.b64decode(b64_data))
                    got_file = True
            else:
                os.makedirs(work_dir, exist_ok=True)
                reader = await request.multipart()
                async for part in reader:
                    if part.name == "passcode":
                        raw_pass = await part.text()
                        if raw_pass:
                            passcode = str(raw_pass)
                    elif part.name == "job_id":
                        retry_job_id = (await part.text()).strip()
                    elif part.name == "file":
                        got_file = True
                        with open(zip_path, "wb") as f:
                            while True:
                                chunk = await part.read_chunk(size=1024 * 1024)
                                if not chunk:
                                    break
                                f.write(chunk)
                if retry_job_id and not got_file:
                    is_retry_job = True

            if is_retry_job:
                shutil.rmtree(work_dir, ignore_errors=True)
                existing_job = webapp_convert_jobs.get(retry_job_id)
                if not existing_job or int(existing_job.get("user_id", 0)) != uid:
                    return web.json_response(
                        {"error": "Задача расшифровки TData не найдена или истекла. Загрузите архив снова."},
                        status=404,
                    )
                existing_dir = str(existing_job.get("tdata_dir") or "")
                if not existing_dir or not os.path.isdir(existing_dir):
                    webapp_convert_jobs.pop(retry_job_id, None)
                    return web.json_response(
                        {"error": "Временные файлы TData устарели. Загрузите архив снова."},
                        status=404,
                    )
                job_id = retry_job_id
                work_dir = str(existing_job.get("temp_dir") or "")
                tdata_dir = existing_dir
                logger.info(
                    f"[CONV] tdata_inspect passcode retry uid={uid} job={job_id} passcode={'yes' if passcode else 'no'}"
                )
            else:
                if not got_file:
                    shutil.rmtree(work_dir, ignore_errors=True)
                    return web.json_response({"error": "Архив не передан."}, status=400)

                zip_bytes = os.path.getsize(zip_path) if os.path.exists(zip_path) else 0
                logger.info(
                    f"[CONV] tdata_inspect upload ok uid={uid} ctype={ctype!r} bytes={zip_bytes} passcode={'yes' if passcode else 'no'}"
                )

                ext_dir = os.path.join(work_dir, "extracted")
                await asyncio.wait_for(
                    asyncio.to_thread(safe_extract_zip, zip_path, ext_dir, 300 * 1024 * 1024, True),
                    timeout=35.0,
                )
                # Сразу освобождаем исходный архив с диска (мог содержать тяжёлый user_data/кэш).
                try:
                    os.remove(zip_path)
                except OSError:
                    pass
                found_dir = await asyncio.to_thread(find_tdata_directory, ext_dir)
                if not found_dir:
                    shutil.rmtree(work_dir, ignore_errors=True)
                    return web.json_response(
                        {"error": "Внутри архива не найдена папка tdata или файл key_datas."},
                        status=400,
                    )
                tdata_dir = found_dir
                job_id = secrets.token_urlsafe(16)

            logger.info(f"[CONV] tdata_inspect loading TDesktop uid={uid} dir={tdata_dir}")
            # Загружаем TDesktop в основном потоке с перехватом OpenTeleException (BaseException).
            tdesk = load_tdesktop_with_passcode(tdata_dir, passcode=passcode)
            logger.info(
                f"[CONV] tdata_inspect loaded uid={uid} accounts={len(tdesk.accounts)}"
            )

            accounts = list(tdesk.accounts)
            previews: List[Dict[str, Any]] = []
            for idx, acc in enumerate(accounts):
                acc_uid = getattr(acc, "UserId", None)
                label = f"Аккаунт {idx + 1} (ID: {acc_uid})" if acc_uid else f"Аккаунт {idx + 1}"
                previews.append({"index": idx, "label": label, "user_id": acc_uid})

            webapp_convert_jobs[job_id] = {
                "user_id": uid,
                "temp_dir": work_dir,
                "tdata_dir": tdata_dir,
                "accounts": accounts,
                "awaiting_passcode": False,
                "created_at": time.time(),
            }
            return web.json_response({"stage": "ready", "job_id": job_id, "accounts": previews})
        except TDataPasscodeRequiredError:
            if not job_id:
                job_id = secrets.token_urlsafe(16)
            webapp_convert_jobs[job_id] = {
                "user_id": uid,
                "temp_dir": work_dir,
                "tdata_dir": tdata_dir,
                "awaiting_passcode": True,
                "created_at": time.time(),
            }
            logger.info(f"[CONV] tdata_inspect need_passcode uid={uid} job={job_id}")
            return web.json_response({"stage": "need_passcode", "job_id": job_id})
        except asyncio.TimeoutError:
            if not is_retry_job:
                shutil.rmtree(work_dir, ignore_errors=True)
            return web.json_response(
                {"error": "Превышено время разбора архива TData. Попробуйте ещё раз."},
                status=504,
            )
        except (asyncio.CancelledError, KeyboardInterrupt, SystemExit):
            if not is_retry_job:
                shutil.rmtree(work_dir, ignore_errors=True)
            raise
        except BaseException as e:
            logger.exception(f"Ошибка handle_convert_tdata_inspect (uid={uid}): {type(e).__name__}: {e}")
            if is_retry_job and job_id in webapp_convert_jobs:
                webapp_convert_jobs[job_id]["created_at"] = time.time()
            else:
                shutil.rmtree(work_dir, ignore_errors=True)
            msg = str(e) if isinstance(e, ValueError) else _TDATA_LOAD_ERROR_MSG
            return web.json_response({"error": msg}, status=400)

    async def handle_convert_tdata_run(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        uname = user.get("username")
        touch_online_user(uid, uname, user.get("full_name"), surface="miniapp", action="конвертирует TData", is_creating_tdata=True)
        body = await read_json_body(request)

        job_id = str(body.get("job_id") or "")
        direction = str(body.get("direction") or "tdata_to_session")
        session_pack = "zip" if str(body.get("session_pack") or "separate").strip().lower() == "zip" else "separate"
        raw_indices = body.get("indices") or []

        job = webapp_convert_jobs.get(job_id)
        if not job or int(job.get("user_id", 0)) != uid:
            return web.json_response({"error": "Задача конвертации TData не найдена или истекла."}, status=404)
        if job.get("awaiting_passcode") or not job.get("accounts"):
            return web.json_response({"error": "Сначала введите локальный код-пароль TData."}, status=400)

        accounts = job["accounts"]
        if not isinstance(raw_indices, list):
            return web.json_response({"error": "Некорректный список выбранных аккаунтов."}, status=400)
        valid_indices = list(
            dict.fromkeys(
                int(i)
                for i in raw_indices
                if isinstance(i, int) and not isinstance(i, bool) and 0 <= int(i) < len(accounts)
            )
        )
        if not valid_indices:
            return web.json_response({"error": "Не выбраны аккаунты для конвертации."}, status=400)

        acc_status, acc_record = get_user_access_status(uid, uname)
        if acc_status == "active" and acc_record is not None and not has_active_subscription(acc_record):
            q_rem = int(acc_record.get("quota_remaining") or 0)
            if len(valid_indices) > q_rem:
                return web.json_response(
                    {
                        "error": (
                            f"Недостаточно конвертаций! Осталось: {q_rem}, выбрано: {len(valid_indices)}."
                        )
                    },
                    status=400,
                )

        job = webapp_convert_jobs.pop(job_id, None)
        if not job:
            return web.json_response({"error": "Задача конвертации уже выполняется или завершена."}, status=409)
        work_dir = job["temp_dir"]

        out_dir = os.path.join(work_dir, "output")
        os.makedirs(out_dir, exist_ok=True)
        results: List[Dict[str, Any]] = []

        try:
            async def _run_tdata_batch() -> List[Dict[str, Any]]:
                batch_results: List[Dict[str, Any]] = []
                for idx in valid_indices:
                    acc = accounts[idx]
                    if direction == "tdata_to_string":
                        res = await asyncio.wait_for(
                            convert_single_tdata_to_strings(acc, idx, out_dir, user_id=uid),
                            timeout=22.0,
                        )
                        art = register_webapp_artifact(
                            uid, res["txt_path"], os.path.basename(res["txt_path"]), "strings", work_dir=work_dir
                        )
                        batch_results.append(
                            {
                                "label": res["display_label"],
                                "artifacts": [art],
                                "strings": {
                                    "display_label": res["display_label"],
                                    "telethon": res["telethon"],
                                    "pyrogram": res["pyrogram"],
                                    "api_id": res["api_id"],
                                    "api_hash": res["api_hash"],
                                    "user_id": res["user_id"],
                                    "two_fa": None,
                                },
                            }
                        )
                    else:
                        s_path, j_path, label = await asyncio.wait_for(
                            convert_single_tdata_account(acc, idx, out_dir, user_id=uid),
                            timeout=22.0,
                        )
                        if session_pack == "zip":
                            pair_stem = os.path.splitext(os.path.basename(s_path))[0]
                            zip_path = os.path.join(out_dir, f"{pair_stem}_session.zip")
                            await asyncio.to_thread(build_session_pair_zip, [s_path, j_path], zip_path)
                            art_zip = register_webapp_artifact(
                                uid, zip_path, f"{pair_stem}_session.zip", "archive", work_dir=work_dir
                            )
                            batch_results.append({"label": label, "artifacts": [art_zip]})
                        else:
                            a1 = register_webapp_artifact(
                                uid, s_path, os.path.basename(s_path), "session", work_dir=work_dir
                            )
                            a2 = register_webapp_artifact(
                                uid, j_path, os.path.basename(j_path), "json", work_dir=work_dir
                            )
                            batch_results.append({"label": label, "artifacts": [a1, a2]})
                return batch_results

            results = await asyncio.wait_for(_run_tdata_batch(), timeout=48.0)
            logger.info(
                f"[CONV] tdata_run ok uid={uid} dir={direction} count={len(results)}"
            )

            _still, notice_text = record_user_conversion(uid, uname, count=len(results))
            return web.json_response(
                {
                    "direction": direction,
                    "results": results,
                    "access": serialize_access_summary(uid, uname),
                    "notice": re.sub(r"<[^>]+>", "", notice_text) if notice_text else None,
                }
            )
        except asyncio.TimeoutError:
            shutil.rmtree(work_dir, ignore_errors=True)
            return web.json_response(
                {"error": "Превышено время конвертации TData. Попробуйте выбрать меньше аккаунтов за раз."},
                status=504,
            )
        except Exception as e:
            logger.exception(f"Ошибка handle_convert_tdata_run (uid={uid}, dir={direction}): {e}")
            shutil.rmtree(work_dir, ignore_errors=True)
            return web.json_response({"error": f"Ошибка конвертации TData: {e}"}, status=400)

    async def handle_download_artifact(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        token = request.match_info.get("token", "")
        cleanup_expired_webapp_artifacts()

        entry = webapp_downloads.get(token)
        if not entry:
            return web.json_response({"error": "Файл не найден или срок ссылки истёк."}, status=404)
        if int(entry["user_id"]) != uid and uid != OWNER_ID:
            return web.json_response({"error": "Нет доступа к этому файлу."}, status=403)

        file_path = entry["file_path"]
        if not os.path.exists(file_path):
            return web.json_response({"error": "Файл на диске отсутствует."}, status=404)

        safe_dl_name = re.sub(r'["\\\r\n]', "_", str(entry["filename"] or "session.bin"))
        headers = {
            "Content-Disposition": f'attachment; filename="{safe_dl_name}"',
            "Cache-Control": "no-store, no-cache, must-revalidate",
            "X-Content-Type-Options": "nosniff",
        }
        try:
            fsize = os.path.getsize(file_path)
            if fsize <= 32 * 1024 * 1024:
                with open(file_path, "rb") as f:
                    raw_bytes = f.read()
                return web.Response(
                    body=raw_bytes,
                    content_type="application/octet-stream",
                    headers=headers,
                )
        except Exception:
            pass
        resp = web.FileResponse(path=file_path, headers=headers)
        resp.content_type = "application/octet-stream"
        return resp

    async def handle_download_zip(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        body = await read_json_body(request)
        raw_tokens = body.get("tokens")
        if not isinstance(raw_tokens, list) or not raw_tokens:
            return web.json_response({"error": "Не указаны файлы для упаковки в архив."}, status=400)

        cleanup_expired_webapp_artifacts()
        paths_to_pack: List[str] = []
        for tok in raw_tokens:
            entry = webapp_downloads.get(str(tok))
            if not entry or (int(entry["user_id"]) != uid and uid != OWNER_ID):
                continue
            fpath = entry["file_path"]
            if fpath and os.path.isfile(fpath):
                paths_to_pack.append(fpath)

        if not paths_to_pack:
            return web.json_response({"error": "Файлы не найдены или срок ссылок истёк."}, status=404)

        raw_zip_name = str(body.get("filename") or f"sessions_{int(time.time())}.zip").strip()
        safe_zip_name = re.sub(r"[^A-Za-z0-9_.\-+]", "_", raw_zip_name) or "sessions_pack.zip"
        if not safe_zip_name.lower().endswith(".zip"):
            safe_zip_name += ".zip"

        tmp_zip_dir = f"/tmp/wa_dlzip_{uid}_{int(time.time())}_{secrets.token_hex(4)}"
        os.makedirs(tmp_zip_dir, exist_ok=True)
        tmp_zip_path = os.path.join(tmp_zip_dir, safe_zip_name)
        try:
            build_session_pair_zip(paths_to_pack, tmp_zip_path)
            with open(tmp_zip_path, "rb") as f:
                zip_bytes = f.read()
            return web.Response(
                body=zip_bytes,
                content_type="application/octet-stream",
                headers={
                    "Content-Disposition": f'attachment; filename="{safe_zip_name}"',
                    "Cache-Control": "no-store, no-cache, must-revalidate",
                    "X-Content-Type-Options": "nosniff",
                },
            )
        finally:
            shutil.rmtree(tmp_zip_dir, ignore_errors=True)

    async def handle_send_to_chat(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        body = await read_json_body(request)
        tokens: List[str] = []
        if body.get("token"):
            tokens.append(str(body["token"]))
        if isinstance(body.get("tokens"), list):
            tokens.extend(str(t) for t in body["tokens"] if t)
        if not tokens:
            return web.json_response({"error": "Не указан файл для отправки."}, status=400)

        cleanup_expired_webapp_artifacts()
        valid_entries: List[Dict[str, Any]] = []
        for tok in tokens:
            entry = webapp_downloads.get(tok)
            if not entry or (int(entry["user_id"]) != uid and uid != OWNER_ID):
                continue
            if os.path.exists(entry["file_path"]):
                valid_entries.append(entry)

        if not valid_entries:
            return web.json_response({"error": "Не удалось отправить файлы (ссылки истекли)."}, status=404)

        # Отправляем анимированную GIF-карточку аккаунта перед файлами (если есть)
        card_gif_sent = False
        first_with_card = next(
            (e for e in valid_entries if e.get("badge_gif_path") or e.get("account_card")), None
        )
        if first_with_card:
            gif_path = first_with_card.get("badge_gif_path")
            card_obj = first_with_card.get("account_card")
            if (not gif_path or not os.path.exists(str(gif_path))) and isinstance(card_obj, dict):
                fallback_gif = os.path.join("/tmp", f"wa_card_{uid}_{int(time.time())}.gif")
                gif_path = await asyncio.to_thread(render_account_badge_gif, card_obj, fallback_gif)
                first_with_card["badge_gif_path"] = gif_path
            if gif_path and os.path.exists(str(gif_path)):
                label_name = html.escape(str((card_obj or {}).get("full_name") or first_with_card["filename"]))
                label_id = (card_obj or {}).get("user_id")
                cap = f"🪪 <b>{label_name}</b>" + (f" · <code>ID {label_id}</code>" if label_id else "")
                try:
                    await bot.send_animation(
                        chat_id=uid,
                        animation=FSInputFile(str(gif_path), filename="account_card.gif"),
                        caption=cap,
                    )
                    card_gif_sent = True
                except Exception as anim_err:
                    logger.warning(f"Failed to send badge GIF animation: {anim_err}")

        sent = 0
        for idx, entry in enumerate(valid_entries):
            if idx > 0 or card_gif_sent:
                await asyncio.sleep(0.15)
            await bot.send_document(
                chat_id=uid,
                document=FSInputFile(entry["file_path"], filename=entry["filename"]),
                caption=f"📦 Файл из Mini App: <code>{html.escape(entry['filename'])}</code>",
            )
            sent += 1

        if sent == 0:
            return web.json_response({"error": "Не удалось отправить файлы (ссылки истекли)."}, status=404)
        return web.json_response({"ok": True, "sent": sent})

    async def handle_proxy_list(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        schedule_proxy_geo_enrichment(user_id=uid, timeout_sec=3.5)
        return web.json_response({"proxy": serialize_proxy_summary(uid)})

    async def handle_proxy_set(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        body = await read_json_body(request)
        raw = str(body.get("raw") or "").strip()
        parsed_url, proxy_dict = parse_proxy_string(raw)
        if not parsed_url or not proxy_dict:
            return web.json_response(
                {"error": "Неверный формат прокси. Используйте socks5://user:pass@ip:port или ip:port:user:pass."},
                status=400,
            )

        user_proxies_db[str(uid)] = {
            "mode": "personal",
            "url": parsed_url,
            "enabled": True,
            "updated_at": time.time(),
        }
        save_proxies_db()
        ok, detail = await test_proxy_connection(proxy_dict)
        if ok:
            ext_ip = extract_tested_ip_from_detail(detail)
            if ext_ip:
                user_proxies_db[str(uid)]["external_ip"] = ext_ip
                cc = await lookup_ip_country_code(ext_ip)
                if cc:
                    user_proxies_db[str(uid)]["country_code"] = cc
                save_proxies_db()
        schedule_proxy_geo_enrichment(user_id=uid, timeout_sec=3.0)
        return web.json_response(
            {
                "proxy": serialize_proxy_summary(uid),
                "test": {"ok": ok, "detail": re.sub(r"<[^>]+>", "", detail)},
            }
        )

    async def handle_proxy_select_public(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        body = await read_json_body(request)
        pub_id = str(body.get("id") or "").strip()
        pub = find_public_proxy(pub_id)
        if not pub or not _coerce_proxy_enabled(pub.get("enabled", True), default=True):
            return web.json_response({"error": "Выбранный публичный прокси недоступен."}, status=404)

        norm_url, p_dict = parse_proxy_string(str(pub.get("url") or ""))
        if not norm_url or not p_dict:
            return web.json_response(
                {"error": "Некорректный формат адреса у выбранного публичного прокси."},
                status=400,
            )
        if norm_url != pub.get("url"):
            pub["url"] = norm_url
            save_public_proxies_db()

        canonical_id = str(pub["id"]).strip()
        prev = user_proxies_db.get(str(uid)) or {}
        entry: Dict[str, Any] = {
            "mode": "public",
            "public_id": canonical_id,
            "enabled": True,
            "updated_at": time.time(),
        }
        if isinstance(prev.get("url"), str):
            entry["url"] = prev["url"]
        if prev.get("country_code"):
            entry["country_code"] = prev["country_code"]
        if prev.get("external_ip"):
            entry["external_ip"] = prev["external_ip"]
        user_proxies_db[str(uid)] = entry
        save_proxies_db()

        test_res = {"ok": True, "detail": "Активирован"}
        ok, detail = await test_proxy_connection(p_dict, timeout=4.5)
        if ok:
            ext_ip = extract_tested_ip_from_detail(detail)
            if ext_ip:
                pub["external_ip"] = ext_ip
                cc = await lookup_ip_country_code(ext_ip)
                if cc:
                    pub["country_code"] = cc
                save_public_proxies_db()
        test_res = {"ok": ok, "detail": re.sub(r"<[^>]+>", "", detail)}
        schedule_proxy_geo_enrichment(user_id=uid, timeout_sec=3.0)
        return web.json_response({"proxy": serialize_proxy_summary(uid), "test": test_res})

    async def handle_proxy_toggle(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        rec = get_user_proxy_record(uid)
        if not rec or (not rec.get("url") and not rec.get("public_id")):
            return web.json_response({"error": "Прокси ещё не настроен."}, status=404)
        if str(rec.get("mode") or "") == "public":
            pub = find_public_proxy(rec.get("public_id"))
            if not pub or not pub.get("enabled", True):
                return web.json_response(
                    {"error": "Этот публичный прокси отключён или удалён администратором."},
                    status=400,
                )
        rec["enabled"] = not bool(rec.get("enabled", True))
        rec["updated_at"] = time.time()
        save_proxies_db()
        return web.json_response({"proxy": serialize_proxy_summary(uid)})

    async def handle_proxy_test(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        url, _pdict, mode, pub, _enabled = resolve_user_proxy_config(uid)
        if mode not in ("personal", "public") or not url:
            return web.json_response({"error": "Сначала добавьте или выберите прокси."}, status=404)
        if mode == "public" and pub and not pub.get("enabled", True):
            return web.json_response({"error": "Этот публичный прокси отключён администратором."}, status=400)
        _, p_dict = parse_proxy_string(url)
        if not p_dict:
            return web.json_response({"error": "Ошибка параметров прокси."}, status=400)
        ok, detail = await test_proxy_connection(p_dict)
        if ok:
            ext_ip = extract_tested_ip_from_detail(detail)
            if ext_ip:
                cc = await lookup_ip_country_code(ext_ip)
                if mode == "public" and pub:
                    pub["external_ip"] = ext_ip
                    if cc:
                        pub["country_code"] = cc
                    save_public_proxies_db()
                elif mode == "personal":
                    rec = get_user_proxy_record(uid)
                    if rec is not None:
                        rec["external_ip"] = ext_ip
                        if cc:
                            rec["country_code"] = cc
                        save_proxies_db()
        schedule_proxy_geo_enrichment(user_id=uid, timeout_sec=3.0)
        return web.json_response(
            {
                "ok": ok,
                "detail": re.sub(r"<[^>]+>", "", detail),
                "proxy": serialize_proxy_summary(uid),
            }
        )

    async def handle_proxy_delete(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=True)
        uid = int(user["id"])
        rec = get_user_proxy_record(uid)
        if rec and rec.get("mode") == "public" and rec.get("url"):
            rec["mode"] = "personal"
            rec.pop("public_id", None)
            rec["enabled"] = False
            rec["updated_at"] = time.time()
        else:
            user_proxies_db.pop(str(uid), None)
        save_proxies_db()
        return web.json_response({"proxy": serialize_proxy_summary(uid)})

    async def handle_support_ticket(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        ticket = find_open_ticket_by_user(uid)
        return web.json_response({"ticket": ticket})

    async def handle_support_send(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        uname = user.get("username")
        full_name = user.get("full_name") or "Пользователь"

        text_val = ""
        file_bytes: Optional[bytes] = None
        file_name: Optional[str] = None

        ctype = request.content_type or ""
        if ctype.startswith("multipart/"):
            reader = await request.multipart()
            async for part in reader:
                if part.name == "text":
                    text_val = (await part.text()).strip()
                elif part.name == "file" and part.filename:
                    file_name = os.path.basename(part.filename)
                    chunks = []
                    while True:
                        c = await part.read_chunk()
                        if not c:
                            break
                        chunks.append(c)
                    file_bytes = b"".join(chunks)
        else:
            body = await read_json_body(request)
            text_val = str(body.get("text") or "").strip()

        if not text_val and not file_bytes:
            return web.json_response({"error": "Введите сообщение или выберите файл."}, status=400)

        open_ticket = find_open_ticket_by_user(uid)
        is_new = open_ticket is None
        if open_ticket is None:
            open_ticket = create_support_ticket(uid, uname, full_name)
        else:
            if uname:
                open_ticket["username"] = uname.lstrip("@").lower()
            open_ticket["full_name"] = full_name

        t_id = int(open_ticket["ticket_id"])
        open_ticket["updated_at"] = time.time()
        hist_entry = text_val if not file_bytes else f"[Файл: {file_name}] {text_val}".strip()
        append_ticket_message(open_ticket, "user", hist_entry)

        uname_disp = f"@{html.escape(uname)}" if uname else "без username"
        access_summary = format_user_access_summary(uid, uname)
        hdr = (
            f"🆕 <b>Новый Тикет #{t_id} (Mini App)</b>\n"
            if is_new
            else f"💬 <b>Сообщение в Тикет #{t_id} (Mini App)</b>\n"
        ) + (
            f"👤 {html.escape(full_name)} ({uname_disp})\n"
            f"🆔 ID: <code>{uid}</code> | Доступ: <i>{html.escape(access_summary)}</i>"
        )

        try:
            if file_bytes and file_name:
                sent = await bot.send_document(
                    chat_id=OWNER_ID,
                    document=BufferedInputFile(file_bytes, filename=file_name),
                    caption=f"{hdr}\n\n{html.escape(text_val)}" if text_val else hdr,
                    reply_markup=get_owner_ticket_keyboard(t_id),
                )
            else:
                sent = await bot.send_message(
                    chat_id=OWNER_ID,
                    text=f"{hdr}\n\n📩 <b>Сообщение:</b>\n{html.escape(text_val)}",
                    reply_markup=get_owner_ticket_keyboard(t_id),
                )
            open_ticket.setdefault("owner_msg_ids", []).append(sent.message_id)
        except Exception as e:
            logger.warning(f"Не удалось переслать тикет #{t_id} владельцу: {e}")

        save_tickets_db()
        return web.json_response({"ticket": open_ticket})

    async def handle_support_close(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        body = await read_json_body(request)
        ticket = (
            find_ticket_by_id(int(body["ticket_id"]))
            if body.get("ticket_id")
            else find_open_ticket_by_user(uid)
        )
        if not ticket or (int(ticket["user_id"]) != uid and uid != OWNER_ID):
            return web.json_response({"error": "Тикет не найден."}, status=404)
        ticket["status"] = "closed"
        ticket["updated_at"] = time.time()
        save_tickets_db()
        return web.json_response({"ok": True})

    # --- ADMIN API (OWNER_ID ONLY) ---

    async def handle_admin_overview(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        now = time.time()
        licenses_out: List[Dict[str, Any]] = []
        for rec in licenses_db:
            sub_act = has_active_subscription(rec, now)
            q_act = has_active_quota(rec, now)
            c_unlim = has_clear_unlimited_record(rec, now)
            c_quota = get_clear_quota_for_record(rec)
            c_act = bool(c_unlim or c_quota > 0)
            a_unlim = has_autosetup_unlimited_record(rec, now)
            a_quota = get_autosetup_quota_for_record(rec)
            a_act = bool(a_unlim or a_quota > 0)
            exp = rec.get("expires_at")
            q_exp = rec.get("quota_expires_at")
            c_exp = rec.get("clear_expires_at")
            a_exp = rec.get("autosetup_expires_at")
            pk_unlim = has_passkey_unlimited_record(rec, now)
            pk_quota = get_passkey_quota_for_record(rec)
            pk_access = bool(pk_unlim or pk_quota > 0)
            pk_slots = get_passkey_slots_for_record(rec) if pk_unlim else pk_quota
            rec_uid = rec.get("user_id")
            pk_used = len(list_user_passkeys(int(rec_uid))) if isinstance(rec_uid, int) else 0
            licenses_out.append(
                {
                    "user_id": rec_uid,
                    "username": rec.get("username"),
                    "label": re.sub(r"<[^>]+>", "", format_target_label(rec)),
                    "is_active": bool(sub_act or q_act or c_act or a_act or pk_access),
                    "sub_active": sub_act,
                    "expires_at": exp,
                    "sub_remaining_seconds": max(0, int(exp - now)) if sub_act and exp else None,
                    "quota_active": q_act,
                    "quota_remaining": int(rec.get("quota_remaining") or 0),
                    "quota_expires_at": q_exp,
                    "quota_remaining_seconds": max(0, int(q_exp - now)) if q_act and q_exp else None,
                    "quota_burned": bool(rec.get("quota_burned", False)),
                    "ever_had_quota": bool(rec.get("ever_had_quota", False)),
                    "converted_count": int(rec.get("converted_count") or 0),
                    "clear_active": c_act,
                    "clear_unlimited": c_unlim,
                    "clear_expires_at": c_exp,
                    "clear_quota": c_quota,
                    "autosetup_active": a_act,
                    "autosetup_unlimited": a_unlim,
                    "autosetup_expires_at": a_exp,
                    "autosetup_quota": a_quota,
                    "passkey_access": pk_access,
                    "passkey_unlimited": pk_unlim,
                    "passkey_quota": pk_quota,
                    "passkey_eligible": bool((sub_act or q_act) and pk_access),
                    "passkey_slots": pk_slots,
                    "passkey_used": pk_used,
                }
            )

        all_tickets = list(reversed(tickets_db.get("tickets", [])))
        open_t = sum(1 for t in all_tickets if t.get("status") == "open")
        closed_t = len(all_tickets) - open_t
        all_reports = [
            {
                **r,
                "proxy_summary": (r.get("proxy_summary") or "").strip() or "Прямое подключение",
            }
            for r in reversed(error_reports_db.get("reports", []))
            if isinstance(r, dict)
        ]
        open_rep = sum(1 for r in all_reports if r.get("status") == "open")
        online = get_online_stats_snapshot()
        return web.json_response(
            {
                "stats": {
                    "total_licenses": len(licenses_db),
                    "active_licenses": sum(1 for r in licenses_out if r["is_active"]),
                    "total_conversions": sum(r["converted_count"] for r in licenses_out),
                    "open_tickets": open_t,
                    "closed_tickets": closed_t,
                    "proxies_count": len(user_proxies_db),
                    "public_proxies_count": len(get_active_public_proxies()),
                    "open_error_reports": open_rep,
                    "total_error_reports": len(all_reports),
                    "online_total": online["online_total"],
                    "online_bot": online["online_bot"],
                    "online_miniapp": online["online_miniapp"],
                    "online_creating_tdata": online["online_creating_tdata"],
                    "online_users": online["online_users"],
                },
                "licenses": licenses_out,
                "tickets": all_tickets,
                "error_reports": all_reports,
                "public_proxies": serialize_public_proxies_for_admin(),
                "announcements": serialize_all_announcements(),
                "recipients_count": len(get_broadcast_recipient_ids()),
                "ui_settings": serialize_ui_settings(),
                "stars_settings": serialize_stars_offer(),
                "stars_stats": get_stars_stats(),
                "stars_payments": list(reversed(stars_payments_db[-50:])),
                "activation_keys": serialize_activation_keys_for_admin(),
                "activation_keys_stats": get_activation_keys_stats(),
            }
        )

    async def handle_admin_stars_settings(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        current = serialize_stars_offer()
        enabled = bool(body["enabled"]) if "enabled" in body else current["enabled"]

        packages_out = [dict(p) for p in current.get("packages", [])]
        if "packages" in body:
            raw_pkgs = body.get("packages")
            if not isinstance(raw_pkgs, list):
                return web.json_response({"error": "Список пакетов Stars должен быть массивом."}, status=400)
            if len(raw_pkgs) > 20:
                return web.json_response({"error": "Максимум 20 пакетов Stars."}, status=400)
            cleaned_pkgs: List[Dict[str, Any]] = []
            seen_ids: set[str] = set()
            for idx, item in enumerate(raw_pkgs, start=1):
                if not isinstance(item, dict):
                    return web.json_response({"error": f"Некорректный пакет #{idx}."}, status=400)
                try:
                    p_price = int(item.get("stars_price"))
                    p_count = int(item.get("conversions_count"))
                except (TypeError, ValueError):
                    return web.json_response(
                        {"error": f"В пакете #{idx} цена и количество должны быть целыми числами."},
                        status=400,
                    )
                if p_price < 1 or p_price > 100000:
                    return web.json_response(
                        {"error": f"В пакете #{idx} цена должна быть от 1 до 100000 ⭐."},
                        status=400,
                    )
                if p_count < 1 or p_count > 100000:
                    return web.json_response(
                        {"error": f"В пакете #{idx} количество должно быть от 1 до 100000."},
                        status=400,
                    )
                raw_id = str(item.get("id") or "").strip()
                pkg_id = re.sub(r"[^a-zA-Z0-9_-]", "", raw_id)[:32] or f"pkg_{p_count}_{p_price}_{idx}"
                base_id = pkg_id
                suffix = 2
                while pkg_id in seen_ids:
                    pkg_id = f"{base_id[:28]}_{suffix}"
                    suffix += 1
                seen_ids.add(pkg_id)
                cleaned_pkgs.append(
                    {
                        "id": pkg_id,
                        "conversions_count": p_count,
                        "stars_price": p_price,
                        "label": str(item.get("label") or "").strip()[:32],
                        "enabled": bool(item.get("enabled", True)),
                    }
                )
            packages_out = cleaned_pkgs
        else:
            stars_price = current["stars_price"]
            if "stars_price" in body:
                try:
                    stars_price = int(body["stars_price"])
                except (TypeError, ValueError):
                    return web.json_response({"error": "Цена в звёздах должна быть целым числом."}, status=400)
                if stars_price < 1 or stars_price > 100000:
                    return web.json_response({"error": "Цена в звёздах должна быть от 1 до 100000."}, status=400)
            conversions_count = current["conversions_count"]
            if "conversions_count" in body:
                try:
                    conversions_count = int(body["conversions_count"])
                except (TypeError, ValueError):
                    return web.json_response({"error": "Количество конвертаций должно быть целым числом."}, status=400)
                if conversions_count < 1 or conversions_count > 100000:
                    return web.json_response({"error": "Количество конвертаций должно быть от 1 до 100000."}, status=400)
            if packages_out:
                packages_out[0]["stars_price"] = stars_price
                packages_out[0]["conversions_count"] = conversions_count
            else:
                packages_out = [
                    {
                        "id": f"pkg_{conversions_count}",
                        "conversions_count": conversions_count,
                        "stars_price": stars_price,
                        "label": "Базовый",
                        "enabled": True,
                    }
                ]

        primary = next((p for p in packages_out if p.get("enabled")), packages_out[0] if packages_out else None)
        next_cfg = normalize_stars_settings(
            {
                "enabled": enabled,
                "stars_price": primary["stars_price"] if primary else current["stars_price"],
                "conversions_count": primary["conversions_count"] if primary else current["conversions_count"],
                "packages": packages_out,
                "addons": current.get("addons"),
                "updated_at": time.time(),
            }
        )
        stars_settings_db.clear()
        stars_settings_db.update(next_cfg)
        save_stars_settings_db()
        return web.json_response(
            {
                "ok": True,
                "stars_settings": serialize_stars_offer(),
                "stars_stats": get_stars_stats(),
            }
        )

    async def handle_admin_addons_settings(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        raw_addons = body.get("addons")
        if not isinstance(raw_addons, dict):
            return web.json_response({"error": "Ожидается объект addons с настройками функций."}, status=400)
        current = serialize_stars_offer()
        merged_addons: Dict[str, Any] = dict(current.get("addons") or {})
        for key in ADDON_FEATURE_KEYS:
            if key not in raw_addons:
                continue
            item = raw_addons.get(key)
            if not isinstance(item, dict):
                return web.json_response({"error": f"Некорректный формат настроек для {key}."}, status=400)
            merged_addons[key] = normalize_addon_feature_config(key, item)

        next_cfg = normalize_stars_settings(
            {
                "enabled": current["enabled"],
                "stars_price": current["stars_price"],
                "conversions_count": current["conversions_count"],
                "packages": current.get("packages", []),
                "addons": merged_addons,
                "updated_at": time.time(),
            }
        )
        stars_settings_db.clear()
        stars_settings_db.update(next_cfg)
        save_stars_settings_db()
        return web.json_response(
            {
                "ok": True,
                "stars_settings": serialize_stars_offer(),
                "addons": serialize_stars_offer()["addons"],
            }
        )

    async def handle_admin_license_add(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        uid, uname = parse_target_str(str(body.get("target") or ""))
        dur = str(body.get("duration") or "").strip()
        if uid is None and uname is None:
            return web.json_response({"error": "Укажите корректный Telegram ID или @username."}, status=400)
        ok, msg = grant_subscription_to_target(uid, uname, dur)
        clean_msg = re.sub(r"<[^>]+>", "", msg)
        if not ok:
            return web.json_response({"error": clean_msg}, status=400)
        return web.json_response({"ok": True, "message": clean_msg})

    async def handle_admin_license_amount(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        uid, uname = parse_target_str(str(body.get("target") or ""))
        if uid is None and uname is None:
            return web.json_response({"error": "Укажите корректный Telegram ID или @username."}, status=400)
        try:
            amount_val = int(body.get("amount") or 0)
        except (TypeError, ValueError):
            amount_val = 0
        if amount_val <= 0:
            return web.json_response({"error": "Количество конвертаций должно быть больше нуля."}, status=400)
        dur = body.get("duration")
        dur_arg = str(dur).strip() if dur else None
        ok, msg = grant_quota_to_target(uid, uname, amount_val, dur_arg)
        clean_msg = re.sub(r"<[^>]+>", "", msg)
        if not ok:
            return web.json_response({"error": clean_msg}, status=400)
        return web.json_response({"ok": True, "message": clean_msg})

    async def handle_admin_license_clear(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        uid, uname = parse_target_str(str(body.get("target") or ""))
        action = str(body.get("action") or "add").strip().lower()
        if uid is None and uname is None:
            return web.json_response({"error": "Укажите корректный Telegram ID или @username."}, status=400)
        if action == "del":
            ok, msg = revoke_clear_license_from_target(uid, uname)
        else:
            dur = body.get("duration")
            dur_arg = str(dur).strip() if dur else None
            ok, msg = grant_clear_license_to_target(uid, uname, dur_arg)
        clean_msg = re.sub(r"<[^>]+>", "", msg)
        if not ok:
            return web.json_response({"error": clean_msg}, status=400)
        return web.json_response({"ok": True, "message": clean_msg})

    async def handle_admin_license_passkey(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        uid, uname = parse_target_str(str(body.get("target") or ""))
        action = str(body.get("action") or "add").strip().lower()
        if uid is None and uname is None:
            return web.json_response({"error": "Укажите корректный Telegram ID или @username."}, status=400)
        if action == "del":
            ok, msg = revoke_passkey_license_from_target(uid, uname)
        else:
            try:
                slots = int(body.get("slots") or 1)
            except (TypeError, ValueError):
                slots = 1
            if slots < 1 or slots > 1000:
                return web.json_response({"error": "Количество слотов Passkey должно быть от 1 до 1000."}, status=400)
            ok, msg = grant_passkey_license_to_target(uid, uname, slots=slots)
        clean_msg = re.sub(r"<[^>]+>", "", msg)
        if not ok:
            return web.json_response({"error": clean_msg}, status=400)
        return web.json_response({"ok": True, "message": clean_msg})

    # --- PASSKEYS USER API ---

    async def handle_passkeys_list(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        uname = user.get("username")
        pk_status = get_user_passkey_status(uid, uname)
        items = [serialize_passkey_item(r) for r in list_user_passkeys(uid)] if pk_status["eligible"] else []
        return web.json_response(
            {
                "passkeys": items,
                "status": pk_status,
                "access": serialize_access_summary(uid, uname),
            }
        )

    async def handle_passkeys_create_from_files(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        uname = user.get("username")
        pk_status = get_user_passkey_status(uid, uname)
        if not pk_status["eligible"]:
            return web.json_response({"error": pk_status["denial_reason"]}, status=403)
        if not pk_status["can_create"]:
            return web.json_response(
                {
                    "error": (
                        f"Достигнут лимит слотов ({pk_status['slots_used']} из {pk_status['slots_limit']}). "
                        "Для увеличения слотов обратитесь в службу поддержки."
                    )
                },
                status=400,
            )

        reader = await request.multipart()
        mode = "tdata"
        account_index = 0
        work_dir = f"/tmp/wa_pk_up_{uid}_{int(time.time())}_{secrets.token_hex(4)}"
        os.makedirs(work_dir, exist_ok=True)
        uploaded_paths: List[str] = []

        try:
            async for part in reader:
                if part.name == "mode":
                    val = (await part.text()).strip().lower()
                    if val in ("tdata", "session"):
                        mode = val
                elif part.name == "account_index":
                    try:
                        account_index = int((await part.text()).strip())
                    except ValueError:
                        account_index = 0
                elif part.name == "files" and part.filename:
                    fname = os.path.basename(part.filename)
                    dst = os.path.join(work_dir, fname)
                    with open(dst, "wb") as f:
                        while True:
                            chunk = await part.read_chunk()
                            if not chunk:
                                break
                            f.write(chunk)
                    uploaded_paths.append(dst)

            if not uploaded_paths:
                return web.json_response({"error": "Загрузите файлы TData (.zip) или .session + .json."}, status=400)

            created_item = await create_passkey_from_uploaded_files(
                uid,
                uname,
                mode,
                uploaded_paths,
                work_dir,
                account_index=account_index,
            )
            items = [serialize_passkey_item(r) for r in list_user_passkeys(uid)]
            return web.json_response(
                {
                    "ok": True,
                    "created": created_item,
                    "passkeys": items,
                    "status": get_user_passkey_status(uid, uname),
                    "access": serialize_access_summary(uid, uname),
                }
            )
        except Exception as e:
            return web.json_response({"error": str(e)}, status=400)
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)

    async def handle_passkeys_export(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        uname = user.get("username")
        touch_online_user(uid, uname, user.get("full_name"), surface="miniapp", action="создаёт TData / сессию", is_creating_tdata=True)
        body = await read_json_body(request)
        pk_id = str(body.get("id") or "").strip()
        fmt = str(body.get("format") or "tdata").strip().lower()
        if fmt not in ("tdata", "session"):
            fmt = "tdata"
        session_pack = "zip" if str(body.get("session_pack") or "separate").strip().lower() == "zip" else "separate"
        if not pk_id:
            return web.json_response({"error": "Укажите ID Ключа доступа."}, status=400)
        try:
            res = await export_artifacts_from_passkey(uid, uname, pk_id, fmt, session_pack=session_pack)
            items = [serialize_passkey_item(r) for r in list_user_passkeys(uid)]
            return web.json_response(
                {
                    "ok": True,
                    "artifacts": res["artifacts"],
                    "phone_label": res["phone_label"],
                    "format": res["format"],
                    "passkeys": items,
                    "status": get_user_passkey_status(uid, uname),
                    "access": serialize_access_summary(uid, uname),
                }
            )
        except Exception as e:
            return web.json_response({"error": str(e)}, status=400)

    async def handle_passkeys_delete(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        uname = user.get("username")
        body = await read_json_body(request)
        pk_id = str(body.get("id") or "").strip()
        if not pk_id or not delete_user_passkey(uid, pk_id):
            return web.json_response({"error": "Ключ доступа не найден."}, status=404)
        items = [serialize_passkey_item(r) for r in list_user_passkeys(uid)]
        return web.json_response(
            {
                "ok": True,
                "passkeys": items,
                "status": get_user_passkey_status(uid, uname),
                "access": serialize_access_summary(uid, uname),
            }
        )

    async def handle_admin_settings_rgb(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        rgb = body.get("clear_rgb")
        if not isinstance(rgb, list) or len(rgb) != 3:
            return web.json_response({"error": "Укажите массив [R, G, B] от 0 до 255."}, status=400)
        rgb_secondary = body.get("clear_rgb_secondary")
        if rgb_secondary is not None and (not isinstance(rgb_secondary, list) or len(rgb_secondary) != 3):
            return web.json_response({"error": "Укажите второй цвет [R, G, B] от 0 до 255."}, status=400)
        mode = str(body.get("clear_rgb_mode") or "gradient").strip().lower()
        if mode not in ("custom", "gradient", "rainbow"):
            mode = "gradient"
        ui_settings_db.update(
            normalize_ui_settings(
                {
                    "theme": CRIMSON_THEME_ID,
                    "clear_rgb": rgb,
                    "clear_rgb_secondary": (
                        rgb_secondary
                        if rgb_secondary is not None
                        else ui_settings_db.get("clear_rgb_secondary", list(DEFAULT_CLEAR_RGB_SECONDARY))
                    ),
                    "clear_rgb_mode": mode,
                    "updated_at": time.time(),
                }
            )
        )
        save_ui_settings_db()
        return web.json_response({"ok": True, "ui_settings": serialize_ui_settings()})

    async def handle_admin_license_delete(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        uid, uname = parse_target_str(str(body.get("target") or ""))
        rec = find_license_record(user_id=uid, username=uname)
        if not rec:
            return web.json_response({"error": "Лицензия не найдена."}, status=404)
        licenses_db.remove(rec)
        save_licenses_db()
        return web.json_response({"ok": True})

    async def handle_admin_license_update(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        uid, uname = parse_target_str(str(body.get("target") or ""))
        if uid is None and uname is None:
            return web.json_response({"error": "Укажите корректный Telegram ID или @username."}, status=400)

        now = time.time()
        rec = find_license_record(user_id=uid, username=uname)
        if not rec:
            rec = {
                "user_id": uid,
                "username": uname,
                "granted_at": now,
                "expires_at": None,
                "duration_label": "",
                "notified_expired": False,
                "quota_remaining": 0,
                "quota_expires_at": None,
                "quota_duration_label": "",
                "notified_quota_expired": False,
                "notified_quota_exhausted": False,
                "quota_burned": False,
                "ever_had_quota": False,
                "converted_count": 0,
                "clear_access": False,
                "clear_granted_at": None,
                "clear_expires_at": None,
                "passkey_access": False,
                "passkey_slots": 1,
                "passkey_granted_at": None,
            }
            licenses_db.append(rec)
        else:
            if uid is not None and rec.get("user_id") is None:
                rec["user_id"] = uid
            if uname is not None and not rec.get("username"):
                rec["username"] = uname

        # Subscription edit
        sub_action = str(body.get("sub_action") or "keep").strip().lower()
        if sub_action == "clear":
            rec["expires_at"] = None
            rec["duration_label"] = ""
            rec["notified_expired"] = False
        elif sub_action in ("add", "set"):
            sub_dur = str(body.get("sub_duration") or "").strip()
            if not sub_dur:
                return web.json_response({"error": "Укажите срок подписки (например 7d, 1m, 12h)."}, status=400)
            base_ts = rec["expires_at"] if (sub_action == "add" and has_active_subscription(rec, now)) else now
            new_exp, norm_lbl = parse_duration(sub_dur, base_ts=base_ts)
            if new_exp is None or norm_lbl is None:
                return web.json_response({"error": "Неверный формат срока подписки (например 7d, 1m, 12h)."}, status=400)
            rec["expires_at"] = new_exp
            rec["duration_label"] = norm_lbl
            rec["notified_expired"] = False

        # Quota edit
        quota_action = str(body.get("quota_action") or "keep").strip().lower()
        if quota_action == "clear":
            rec["quota_remaining"] = 0
            rec["quota_expires_at"] = None
            rec["quota_duration_label"] = ""
            rec["notified_quota_expired"] = False
            rec["notified_quota_exhausted"] = False
        elif quota_action in ("set", "add"):
            try:
                q_amt = int(body.get("quota_amount") if body.get("quota_amount") is not None else -1)
            except (TypeError, ValueError):
                q_amt = -1
            if q_amt < 0 or q_amt > 1000000:
                return web.json_response({"error": "Количество конвертаций должно быть от 0 до 1000000."}, status=400)
            if quota_action == "set":
                rec["quota_remaining"] = q_amt
            else:
                prev_q = int(rec.get("quota_remaining") or 0) if has_active_quota(rec, now) else 0
                rec["quota_remaining"] = min(1000000, prev_q + q_amt)
            if rec["quota_remaining"] > 0:
                rec["ever_had_quota"] = True
                rec["quota_burned"] = False
                rec["notified_quota_expired"] = False
                rec["notified_quota_exhausted"] = False

        q_dur_mode = str(body.get("quota_duration_mode") or "keep").strip().lower()
        if q_dur_mode == "clear":
            rec["quota_expires_at"] = None
            rec["quota_duration_label"] = ""
        elif q_dur_mode == "set":
            q_dur = str(body.get("quota_duration") or "").strip()
            if not q_dur:
                rec["quota_expires_at"] = None
                rec["quota_duration_label"] = ""
            else:
                new_q_exp, norm_q_lbl = parse_duration(q_dur, base_ts=now)
                if new_q_exp is None or norm_q_lbl is None:
                    return web.json_response({"error": "Неверный формат срока квоты (например 2h, 7d, 1m)."}, status=400)
                rec["quota_expires_at"] = new_q_exp
                rec["quota_duration_label"] = norm_q_lbl

        # Clear access edit (unlimited + quota)
        if body.get("clear_access") is not None:
            enable_clear = bool(body.get("clear_access"))
            rec["clear_access"] = enable_clear
            if enable_clear:
                rec["clear_granted_at"] = rec.get("clear_granted_at") or now
                c_dur_mode = str(body.get("clear_duration_mode") or "keep").strip().lower()
                if c_dur_mode == "clear":
                    rec["clear_expires_at"] = None
                elif c_dur_mode == "set":
                    c_dur = str(body.get("clear_duration") or "").strip()
                    if not c_dur:
                        rec["clear_expires_at"] = None
                    else:
                        new_c_exp, _ = parse_duration(c_dur, base_ts=now)
                        if new_c_exp is None:
                            return web.json_response({"error": "Неверный формат срока очистки (например 14d, 1m)."}, status=400)
                        rec["clear_expires_at"] = new_c_exp
            else:
                rec["clear_expires_at"] = None

        # Autosetup access edit (unlimited + quota)
        if body.get("autosetup_access") is not None:
            enable_auto = bool(body.get("autosetup_access"))
            rec["autosetup_access"] = enable_auto
            if enable_auto:
                rec["autosetup_granted_at"] = rec.get("autosetup_granted_at") or now
                a_dur_mode = str(body.get("autosetup_duration_mode") or "keep").strip().lower()
                if a_dur_mode == "clear":
                    rec["autosetup_expires_at"] = None
                elif a_dur_mode == "set":
                    a_dur = str(body.get("autosetup_duration") or "").strip()
                    if not a_dur:
                        rec["autosetup_expires_at"] = None
                    else:
                        new_a_exp, _ = parse_duration(a_dur, base_ts=now)
                        if new_a_exp is None:
                            return web.json_response({"error": "Неверный формат срока автонастройки (например 14d, 1m)."}, status=400)
                        rec["autosetup_expires_at"] = new_a_exp
            else:
                rec["autosetup_expires_at"] = None

        # Passkey access edit (unlimited + slots)
        if body.get("passkey_access") is not None:
            enable_pk = bool(body.get("passkey_access"))
            rec["passkey_access"] = enable_pk
            if enable_pk:
                rec["passkey_granted_at"] = rec.get("passkey_granted_at") or now
                try:
                    pk_slots = int(body.get("passkey_slots") if body.get("passkey_slots") is not None else (rec.get("passkey_slots") or 1))
                except (TypeError, ValueError):
                    pk_slots = 1
                if pk_slots < 1 or pk_slots > 1000:
                    return web.json_response({"error": "Количество слотов Passkey должно быть от 1 до 1000."}, status=400)
                rec["passkey_slots"] = pk_slots

        # Independent addon quotas edit (keep / add / sub / set / clear)
        for fk in ADDON_FEATURE_KEYS:
            act_val = str(body.get(f"{fk}_quota_action") or "keep").strip().lower()
            qf = f"{fk}_quota"
            if act_val == "clear":
                rec[qf] = 0
            elif act_val in ("add", "sub", "set"):
                try:
                    amt_val = int(body.get(f"{fk}_quota_amount") if body.get(f"{fk}_quota_amount") is not None else 0)
                except (TypeError, ValueError):
                    amt_val = 0
                if amt_val < 0 or amt_val > 100000:
                    return web.json_response({"error": f"Некорректное количество использований для {fk}."}, status=400)
                cur_q = max(0, int(rec.get(qf) or 0))
                if act_val == "set":
                    rec[qf] = amt_val
                elif act_val == "add":
                    rec[qf] = min(100000, cur_q + amt_val)
                else:
                    rec[qf] = max(0, cur_q - amt_val)

        save_licenses_db()
        target_label = re.sub(r"<[^>]+>", "", format_target_label(rec))
        return web.json_response({"ok": True, "message": f"Лицензия {target_label} обновлена."})

    async def handle_admin_license_clean(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        now = time.time()
        before = len(licenses_db)
        licenses_db[:] = [r for r in licenses_db if is_record_active(r, now)]
        removed = before - len(licenses_db)
        save_licenses_db()
        return web.json_response({"ok": True, "removed": removed})

    async def handle_admin_db_download(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        zip_path, _l_cnt, _t_cnt, _p_cnt = create_database_zip()
        try:
            with open(zip_path, "rb") as f:
                payload = f.read()
        finally:
            if zip_path and os.path.exists(zip_path):
                os.remove(zip_path)
        return web.Response(
            body=payload,
            content_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="bot_database_backup_{int(time.time())}.zip"'
            },
        )

    async def handle_admin_db_restore(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        reader = await request.multipart()
        tmp_zip = f"/tmp/wa_db_restore_{int(time.time())}.zip"
        got = False
        try:
            async for part in reader:
                if part.name == "file":
                    got = True
                    with open(tmp_zip, "wb") as f:
                        while True:
                            chunk = await part.read_chunk()
                            if not chunk:
                                break
                            f.write(chunk)
            if not got:
                return web.json_response({"error": "ZIP-файл не получен."}, status=400)
            l_cnt, active_cnt, expired_cnt = restore_database_from_zip(tmp_zip)
            t_cnt = len(tickets_db.get("tickets", []))
            p_cnt = len(user_proxies_db) + len(public_proxies_db)
            return web.json_response(
                {
                    "ok": True,
                    "licenses_count": l_cnt,
                    "active_licenses_count": active_cnt,
                    "expired_licenses_count": expired_cnt,
                    "tickets_count": t_cnt,
                    "proxies_count": p_cnt,
                    "ui_settings": serialize_ui_settings(),
                }
            )
        except Exception as e:
            return web.json_response({"error": f"Ошибка восстановления БД: {e}"}, status=400)
        finally:
            if os.path.exists(tmp_zip):
                os.remove(tmp_zip)

    async def handle_admin_ticket_reply(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        ticket_id = 0
        text_val = ""
        file_bytes: Optional[bytes] = None
        file_name: Optional[str] = None

        ctype = request.content_type or ""
        if ctype.startswith("multipart/"):
            reader = await request.multipart()
            async for part in reader:
                if part.name == "ticket_id":
                    try:
                        ticket_id = int((await part.text()).strip())
                    except ValueError:
                        ticket_id = 0
                elif part.name == "text":
                    text_val = (await part.text()).strip()
                elif part.name == "file" and part.filename:
                    file_name = os.path.basename(part.filename)
                    chunks = []
                    while True:
                        c = await part.read_chunk()
                        if not c:
                            break
                        chunks.append(c)
                    file_bytes = b"".join(chunks)
        else:
            body = await read_json_body(request)
            ticket_id = int(body.get("ticket_id") or 0)
            text_val = str(body.get("text") or "").strip()

        ticket = find_ticket_by_id(ticket_id)
        if not ticket:
            return web.json_response({"error": "Тикет не найден."}, status=404)
        if not text_val and not file_bytes:
            return web.json_response({"error": "Введите ответ или прикрепите файл."}, status=400)

        target_uid = int(ticket["user_id"])
        ticket["status"] = "open"
        ticket["updated_at"] = time.time()
        hist_text = text_val if not file_bytes else f"[Файл поддержки: {file_name}] {text_val}".strip()
        append_ticket_message(ticket, "admin", hist_text)
        save_tickets_db()

        try:
            if file_bytes and file_name:
                await bot.send_document(
                    chat_id=target_uid,
                    document=BufferedInputFile(file_bytes, filename=file_name),
                    caption=(
                        f"👨‍💻 <b>Ответ поддержки (Тикет #{ticket_id}):</b>\n\n{html.escape(text_val)}"
                        if text_val
                        else f"👨‍💻 <b>Ответ поддержки (Тикет #{ticket_id}):</b>"
                    ),
                    reply_markup=get_user_ticket_reply_keyboard(ticket_id),
                )
            else:
                await bot.send_message(
                    chat_id=target_uid,
                    text=(
                        f"👨‍💻 <b>Ответ поддержки (Тикет #{ticket_id}):</b>\n\n"
                        f"{html.escape(text_val)}"
                    ),
                    reply_markup=get_user_ticket_reply_keyboard(ticket_id),
                )
        except Exception as e:
            return web.json_response(
                {"error": f"Сообщение сохранено, но не доставлено в Telegram: {e}"}, status=502
            )

        return web.json_response({"ok": True, "ticket": ticket})

    async def handle_admin_ticket_close(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        ticket = find_ticket_by_id(int(body.get("ticket_id") or 0))
        if not ticket:
            return web.json_response({"error": "Тикет не найден."}, status=404)
        ticket["status"] = "closed"
        ticket["updated_at"] = time.time()
        save_tickets_db()
        return web.json_response({"ok": True})

    async def handle_admin_ticket_reopen(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        ticket = find_ticket_by_id(int(body.get("ticket_id") or 0))
        if not ticket:
            return web.json_response({"error": "Тикет не найден."}, status=404)
        ticket["status"] = "open"
        ticket["updated_at"] = time.time()
        save_tickets_db()
        return web.json_response({"ok": True})

    _js_brand_empty_re = re.compile(rb'(["\'`])\s*(?:Crimson|Obsidian)\s+Studio\s*\1')
    _js_brand_fallback_re = re.compile(rb'(["\'`])\s*Obsidian\s+Session\s+Studio\s*\1')
    _html_brand_re = re.compile(rb'(?:Crimson|Obsidian)(?:\s+Session)?\s+Studio', re.IGNORECASE)
    _html_asset_url_re = re.compile(rb'((?:src|href)=["\'])((?:\./|/)?assets/[^"\'?]+\.(?:js|mjs|css))(["\'])')
    _dist_patch_cache: Dict[str, Tuple[int, int, Optional[bytes]]] = {}
    _no_store_headers = {
        "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
        "Pragma": "no-cache",
        "Expires": "0",
    }

    def _get_patched_js_bytes(filepath: str) -> Optional[bytes]:
        try:
            st = os.stat(filepath)
        except OSError:
            return None
        cached = _dist_patch_cache.get(filepath)
        if cached and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
            return cached[2]
        try:
            with open(filepath, "rb") as fh:
                raw_bytes = fh.read()
        except OSError:
            return None
        patched: Optional[bytes] = None
        if b"Studio" in raw_bytes:
            updated = _js_brand_fallback_re.sub(rb'\1Session & Converter\1', raw_bytes)
            updated = _js_brand_empty_re.sub(rb'\1\1', updated)
            if updated != raw_bytes:
                patched = updated
        _dist_patch_cache[filepath] = (st.st_mtime_ns, st.st_size, patched)
        return patched

    async def handle_spa_fallback(request: web.Request) -> web.Response:
        if request.path.startswith("/api/"):
            return web.json_response({"error": "Маршрут API не найден."}, status=404)
        rel_path = request.path.lstrip("/")
        if rel_path and rel_path != "index.html" and os.path.isdir(WEBAPP_DIST_DIR):
            dist_real = os.path.realpath(WEBAPP_DIST_DIR)
            candidate = os.path.realpath(os.path.join(dist_real, rel_path))
            try:
                if (
                    os.path.commonpath([dist_real, candidate]) == dist_real
                    and os.path.isfile(candidate)
                ):
                    if candidate.endswith((".js", ".mjs")):
                        patched_js = _get_patched_js_bytes(candidate)
                        if patched_js is not None:
                            return web.Response(
                                body=patched_js,
                                content_type="application/javascript",
                                charset="utf-8",
                                headers=_no_store_headers,
                            )
                    return web.FileResponse(candidate)
            except ValueError:
                pass
            if rel_path.startswith("assets/"):
                return web.Response(text="Файл не найден.", status=404)
        index_path = os.path.join(WEBAPP_DIST_DIR, "index.html")
        if os.path.isfile(index_path):
            try:
                with open(index_path, "rb") as fh:
                    html_bytes = fh.read()
                html_bytes = _html_brand_re.sub(b"Session &amp; Converter", html_bytes)
                ver_bytes = get_webapp_build_version().encode("ascii", errors="ignore")
                if ver_bytes:
                    html_bytes = _html_asset_url_re.sub(
                        lambda m: m.group(1) + m.group(2) + b"?v=" + ver_bytes + m.group(3),
                        html_bytes,
                    )
                return web.Response(
                    body=html_bytes,
                    content_type="text/html",
                    charset="utf-8",
                    headers=_no_store_headers,
                )
            except OSError:
                return web.FileResponse(index_path, headers=_no_store_headers)
        return web.Response(
            text="Интерфейс Mini App не собран. Выполните npm run build.",
            status=404,
        )

    async def handle_admin_public_proxy_add(request: web.Request) -> web.Response:
        admin_user = await require_webapp_user(request, require_active=False, require_owner=True)
        admin_uid = int(admin_user["id"])
        body = await read_json_body(request)
        raw = str(body.get("raw") or "").strip()
        label = str(body.get("label") or "").strip() or None
        if not raw:
            return web.json_response({"error": "Укажите строку прокси."}, status=400)
        added, errors = add_public_proxies_from_text(raw, explicit_label=label)
        if not added:
            return web.json_response(
                {"error": "Неверный формат прокси. Используйте socks5://user:pass@ip:port или ip:port:user:pass."},
                status=400,
            )
        if len(added) <= 20:
            try:
                await asyncio.wait_for(enrich_proxies_country_metadata(timeout_sec=2.5), timeout=3.0)
            except asyncio.TimeoutError:
                schedule_proxy_geo_enrichment(timeout_sec=4.0)
        else:
            schedule_proxy_geo_enrichment(timeout_sec=5.0)
        return web.json_response(
            {
                "ok": True,
                "added_count": len(added),
                "skipped_count": len(errors),
                "public_proxies_count": len(get_active_public_proxies()),
                "public_proxies": serialize_public_proxies_for_admin(),
                "proxy": serialize_proxy_summary(admin_uid),
            }
        )

    async def handle_admin_public_proxy_toggle(request: web.Request) -> web.Response:
        admin_user = await require_webapp_user(request, require_active=False, require_owner=True)
        admin_uid = int(admin_user["id"])
        body = await read_json_body(request)
        pid = str(body.get("id") or "").strip()
        pub = find_public_proxy(pid)
        if not pub:
            return web.json_response({"error": "Публичный прокси не найден."}, status=404)
        pub["enabled"] = not _coerce_proxy_enabled(pub.get("enabled", True), default=True)
        save_public_proxies_db()
        return web.json_response(
            {
                "ok": True,
                "public_proxies_count": len(get_active_public_proxies()),
                "public_proxies": serialize_public_proxies_for_admin(),
                "proxy": serialize_proxy_summary(admin_uid),
            }
        )

    async def handle_admin_public_proxies_enable_all(request: web.Request) -> web.Response:
        admin_user = await require_webapp_user(request, require_active=False, require_owner=True)
        admin_uid = int(admin_user["id"])
        enabled_now = 0
        for pub in public_proxies_db:
            if not _coerce_proxy_enabled(pub.get("enabled", True), default=True):
                pub["enabled"] = True
                enabled_now += 1
        if enabled_now:
            save_public_proxies_db()
        return web.json_response(
            {
                "ok": True,
                "enabled_count": enabled_now,
                "public_proxies_count": len(get_active_public_proxies()),
                "public_proxies": serialize_public_proxies_for_admin(),
                "proxy": serialize_proxy_summary(admin_uid),
            }
        )

    async def handle_admin_public_proxy_test(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        pid = str(body.get("id") or "").strip()
        pub = find_public_proxy(pid)
        if not pub or not pub.get("url"):
            return web.json_response({"error": "Публичный прокси не найден."}, status=404)
        _, p_dict = parse_proxy_string(pub["url"])
        if not p_dict:
            return web.json_response({"error": "Некорректная конфигурация прокси."}, status=400)
        ok, detail = await test_proxy_connection(p_dict)
        clean_detail = re.sub(r"<[^>]+>", "", detail)
        pub["last_test_ok"] = ok
        pub["last_test_detail"] = clean_detail[:300]
        pub["last_tested_at"] = time.time()
        if ok:
            ext_ip = extract_tested_ip_from_detail(detail)
            if ext_ip:
                pub["external_ip"] = ext_ip
                cc = await lookup_ip_country_code(ext_ip)
                if cc:
                    pub["country_code"] = cc
        save_public_proxies_db()
        return web.json_response({"ok": ok, "detail": clean_detail})

    async def handle_admin_public_proxies_test_all(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        proxies_snapshot = list(public_proxies_db)
        sem = asyncio.Semaphore(12)
        results_map: Dict[str, Dict[str, Any]] = {}
        ips_to_geo: List[str] = []
        now_ts = time.time()

        async def _probe(pub: Dict[str, Any]) -> None:
            pid = str(pub.get("id") or "")
            raw_url = str(pub.get("url") or "")
            _, p_dict = parse_proxy_string(raw_url)
            if not p_dict:
                pub["last_test_ok"] = False
                pub["last_test_detail"] = "Некорректная конфигурация прокси."
                pub["last_tested_at"] = now_ts
                results_map[pid] = {"ok": False, "detail": pub["last_test_detail"]}
                return
            async with sem:
                ok, detail = await test_proxy_connection(p_dict, timeout=6.0)
            clean_detail = re.sub(r"<[^>]+>", "", detail)
            pub["last_test_ok"] = ok
            pub["last_test_detail"] = clean_detail[:300]
            pub["last_tested_at"] = now_ts
            results_map[pid] = {"ok": ok, "detail": clean_detail}
            if ok:
                ext_ip = extract_tested_ip_from_detail(detail)
                if ext_ip:
                    pub["external_ip"] = ext_ip
                    ips_to_geo.append(ext_ip)

        if proxies_snapshot:
            await asyncio.gather(*(_probe(p) for p in proxies_snapshot))
            if ips_to_geo:
                await batch_lookup_ips_geo(ips_to_geo, timeout_sec=2.5)
                for p in proxies_snapshot:
                    ext_ip = str(p.get("external_ip") or "").strip()
                    if ext_ip and ext_ip in ip_country_cache:
                        p["country_code"] = ip_country_cache[ext_ip]
            save_public_proxies_db()

        ok_count = sum(1 for r in results_map.values() if r.get("ok"))
        fail_count = len(results_map) - ok_count
        return web.json_response(
            {
                "ok": True,
                "summary": {
                    "total": len(results_map),
                    "ok_count": ok_count,
                    "fail_count": fail_count,
                },
                "results": results_map,
                "public_proxies": serialize_public_proxies_for_admin(),
            }
        )

    async def handle_auth_report_issue(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        uname = user.get("username")
        full_name = str(user.get("full_name") or "Пользователь")
        body = await read_json_body(request)

        sess = webapp_auth_sessions.get(uid)
        meta = webapp_auth_logs.get(uid) or {}
        req_phone = normalize_phone(str(body.get("phone") or "")) if body.get("phone") else None
        phone = str((sess or {}).get("phone") or meta.get("phone") or req_phone or "Не указан")
        comment = str(body.get("comment") or "").strip()[:1500]
        issue_type = str(body.get("issue_type") or "code_not_received").strip()[:40]
        logs = list((sess or {}).get("logs") or meta.get("logs") or [])
        if not logs:
            logs = [f"Логи консоли для {phone} не были зафиксированы перед отправкой."]

        code_type = str(body.get("code_type") or meta.get("code_type") or "").strip()[:80] or None
        proxy_summary = meta.get("proxy_summary")
        if not proxy_summary:
            p_url, _pdict, _pmode, pub_e, _en = resolve_user_proxy_config(uid)
            proxy_summary = (
                format_proxy_geo_display(p_url, pub_e or get_user_proxy_record(uid))["display_label"]
                if p_url
                else "Прямое подключение"
            )
        device_info = meta.get("device_info")
        if not device_info and sess and sess.get("api"):
            ap = sess["api"]
            device_info = f"{ap.device_model} / {ap.system_version} / {ap.app_version} ({ap.lang_code}/{ap.system_lang_code})"

        report = create_error_report(
            user_id=uid,
            username=uname,
            full_name=full_name,
            phone=phone,
            user_comment=comment,
            issue_type=issue_type,
            code_type=code_type,
            proxy_summary=proxy_summary,
            device_info=device_info,
            console_logs=logs,
        )
        try:
            uname_str = f"@{uname}" if uname else "без username"
            await bot.send_message(
                chat_id=OWNER_ID,
                text=(
                    f"🚨 <b>Новая ошибка входа #{report['id']} (Mini App)</b>\n"
                    f"👤 {html.escape(full_name)} ({html.escape(uname_str)}) · <code>{uid}</code>\n"
                    f"📱 Номер: <code>{html.escape(phone)}</code>\n"
                    f"🪵 Логов консоли: {len(report['console_logs'])} строк — смотрите в «Админ → Ошибки»."
                ),
            )
        except Exception as e:
            logger.warning(f"Не удалось уведомить владельца об ошибке #{report['id']}: {e}")

        return web.json_response({"ok": True, "report_id": report["id"]})

    async def handle_admin_error_report_status(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        try:
            rid = int(body.get("id") or 0)
        except (TypeError, ValueError):
            rid = 0
        new_status = str(body.get("status") or "resolved").strip().lower()
        if new_status not in ("open", "resolved"):
            new_status = "resolved"
        report = find_error_report_by_id(rid)
        if not report:
            return web.json_response({"error": "Запись об ошибке не найдена."}, status=404)
        report["status"] = new_status
        report["updated_at"] = time.time()
        save_error_reports_db()
        return web.json_response({"ok": True, "report": report})

    async def handle_admin_error_report_delete(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        reports = error_reports_db.setdefault("reports", [])
        if body.get("clear_resolved"):
            before = len(reports)
            error_reports_db["reports"] = [r for r in reports if r.get("status") != "resolved"]
            save_error_reports_db()
            return web.json_response({"ok": True, "deleted": before - len(error_reports_db["reports"])})
        try:
            rid = int(body.get("id") or 0)
        except (TypeError, ValueError):
            rid = 0
        report = find_error_report_by_id(rid)
        if not report:
            return web.json_response({"error": "Запись об ошибке не найдена."}, status=404)
        reports[:] = [r for r in reports if int(r.get("id", 0)) != rid]
        save_error_reports_db()
        return web.json_response({"ok": True})

    async def handle_admin_public_proxy_delete(request: web.Request) -> web.Response:
        admin_user = await require_webapp_user(request, require_active=False, require_owner=True)
        admin_uid = int(admin_user["id"])
        body = await read_json_body(request)
        pid = str(body.get("id") or "").strip()
        if not delete_public_proxy_by_id(pid):
            return web.json_response({"error": "Публичный прокси не найден."}, status=404)
        return web.json_response(
            {
                "ok": True,
                "public_proxies_count": len(get_active_public_proxies()),
                "public_proxies": serialize_public_proxies_for_admin(),
                "proxy": serialize_proxy_summary(admin_uid),
            }
        )

    async def handle_admin_public_proxies_delete_all(request: web.Request) -> web.Response:
        admin_user = await require_webapp_user(request, require_active=False, require_owner=True)
        admin_uid = int(admin_user["id"])
        deleted = delete_all_public_proxies()
        return web.json_response(
            {
                "ok": True,
                "deleted_count": deleted,
                "public_proxies_count": 0,
                "public_proxies": serialize_public_proxies_for_admin(),
                "proxy": serialize_proxy_summary(admin_uid),
            }
        )

    async def handle_admin_public_proxies_delete_invalid(request: web.Request) -> web.Response:
        admin_user = await require_webapp_user(request, require_active=False, require_owner=True)
        admin_uid = int(admin_user["id"])
        body = await read_json_body(request)
        extra_ids = body.get("ids") if isinstance(body.get("ids"), list) else None
        deleted = delete_invalid_public_proxies(extra_invalid_ids=extra_ids)
        return web.json_response(
            {
                "ok": True,
                "deleted_count": deleted,
                "public_proxies_count": len(get_active_public_proxies()),
                "public_proxies": serialize_public_proxies_for_admin(),
                "proxy": serialize_proxy_summary(admin_uid),
            }
        )

    async def handle_admin_announcement_create(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        title = str(body.get("title") or "").strip()
        ann_body = str(body.get("body") or "").strip()
        if not title and not ann_body:
            return web.json_response({"error": "Укажите заголовок или текст объявления."}, status=400)
        tone = str(body.get("tone") or "info").strip().lower()
        active = bool(body.get("active", True))
        should_broadcast = bool(body.get("broadcast", False))

        ann = create_announcement_record(
            title=title or "Объявление",
            body=ann_body,
            tone=tone,
            active=active,
        )
        broadcast_res: Optional[Dict[str, int]] = None
        if should_broadcast:
            total, sent_ok, sent_fail = await broadcast_announcement_to_users(bot, ann)
            broadcast_res = {"total": total, "sent_ok": sent_ok, "sent_fail": sent_fail}
        return web.json_response(
            {
                "ok": True,
                "announcement": ann,
                "announcements": serialize_all_announcements(),
                "broadcast": broadcast_res,
                "recipients_count": len(get_broadcast_recipient_ids()),
            }
        )

    async def handle_admin_announcement_toggle(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        aid = str(body.get("id") or "").strip()
        ann = find_announcement(aid)
        if not ann:
            return web.json_response({"error": "Объявление не найдено."}, status=404)
        ann["active"] = not bool(ann.get("active", True))
        ann["updated_at"] = time.time()
        save_announcements_db()
        return web.json_response({"ok": True, "announcements": serialize_all_announcements()})

    async def handle_admin_announcement_delete(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        aid = str(body.get("id") or "").strip()
        ann = find_announcement(aid)
        if not ann:
            return web.json_response({"error": "Объявление не найдено."}, status=404)
        announcements_db[:] = [a for a in announcements_db if str(a.get("id")) != aid]
        save_announcements_db()
        return web.json_response({"ok": True, "announcements": serialize_all_announcements()})

    async def handle_admin_announcement_broadcast(request: web.Request) -> web.Response:
        await require_webapp_user(request, require_active=False, require_owner=True)
        body = await read_json_body(request)
        aid = str(body.get("id") or "").strip()
        ann = find_announcement(aid)
        if not ann:
            return web.json_response({"error": "Объявление не найдено."}, status=404)
        total, sent_ok, sent_fail = await broadcast_announcement_to_users(bot, ann)
        return web.json_response(
            {
                "ok": True,
                "total": total,
                "sent_ok": sent_ok,
                "sent_fail": sent_fail,
                "announcements": serialize_all_announcements(),
                "recipients_count": len(get_broadcast_recipient_ids()),
            }
        )

    async def handle_webapp_ping(request: web.Request) -> web.Response:
        user = await require_webapp_user(request, require_active=False)
        uid = int(user["id"])
        uname = user.get("username")
        body = await read_json_body(request)
        creating_flag = bool(body.get("creating_tdata", False))
        tab = str(body.get("tab") or "").strip()
        action_label = "создаёт TData / сессию" if creating_flag else (
            f"в Mini App ({tab})" if tab else "в Mini App"
        )
        touch_online_user(
            uid,
            uname,
            user.get("full_name"),
            surface="miniapp",
            action=action_label,
            is_creating_tdata=creating_flag,
        )
        return web.json_response({"ok": True})

    app.router.add_get("/api/webapp/health", handle_health)
    app.router.add_get("/api/webapp/bootstrap", handle_bootstrap)
    app.router.add_post("/api/webapp/ping", handle_webapp_ping)
    app.router.add_get("/api/webapp/stats/leaderboard", handle_stats_leaderboard)
    app.router.add_post("/api/webapp/stats/visibility", handle_stats_visibility)
    app.router.add_post("/api/webapp/keys/redeem", handle_keys_redeem)
    app.router.add_post("/api/webapp/auth/send-code", handle_auth_send_code)
    app.router.add_post("/api/webapp/auth/resend-code", handle_auth_resend_code)
    app.router.add_post("/api/webapp/auth/switch-api", handle_auth_switch_api)
    app.router.add_post("/api/webapp/auth/sign-in", handle_auth_sign_in)
    app.router.add_post("/api/webapp/auth/report-issue", handle_auth_report_issue)
    app.router.add_get("/api/webapp/auth/clear-status", handle_auth_clear_status)
    app.router.add_post("/api/webapp/auth/qr/start", handle_auth_qr_start)
    app.router.add_get("/api/webapp/auth/qr/status", handle_auth_qr_status)
    app.router.add_post("/api/webapp/auth/cancel", handle_auth_cancel)
    app.router.add_post("/api/webapp/autosettings/save", handle_autosettings_save)
    app.router.add_post("/api/webapp/autosettings/passwords/save", handle_autosettings_password_save)
    app.router.add_post("/api/webapp/autosettings/passwords/delete", handle_autosettings_password_delete)
    app.router.add_post("/api/webapp/convert/session", handle_convert_session)
    app.router.add_post("/api/webapp/convert/tdata/inspect", handle_convert_tdata_inspect)
    app.router.add_post("/api/webapp/convert/tdata/run", handle_convert_tdata_run)
    app.router.add_get("/api/webapp/download/{token}", handle_download_artifact)
    app.router.add_post("/api/webapp/download-zip", handle_download_zip)
    app.router.add_post("/api/webapp/send-to-chat", handle_send_to_chat)
    app.router.add_get("/api/webapp/proxy/list", handle_proxy_list)
    app.router.add_post("/api/webapp/proxy/set", handle_proxy_set)
    app.router.add_post("/api/webapp/proxy/select-public", handle_proxy_select_public)
    app.router.add_post("/api/webapp/proxy/toggle", handle_proxy_toggle)
    app.router.add_post("/api/webapp/proxy/test", handle_proxy_test)
    app.router.add_post("/api/webapp/proxy/delete", handle_proxy_delete)
    app.router.add_get("/api/webapp/support/ticket", handle_support_ticket)
    app.router.add_post("/api/webapp/support/send", handle_support_send)
    app.router.add_post("/api/webapp/support/close", handle_support_close)
    app.router.add_post("/api/webapp/stars/create-invoice", handle_stars_create_invoice)
    app.router.add_post("/api/webapp/stars/create-addon-invoice", handle_stars_create_addon_invoice)
    app.router.add_get("/api/webapp/passkeys/list", handle_passkeys_list)
    app.router.add_post("/api/webapp/passkeys/create-from-files", handle_passkeys_create_from_files)
    app.router.add_post("/api/webapp/passkeys/export", handle_passkeys_export)
    app.router.add_post("/api/webapp/passkeys/delete", handle_passkeys_delete)
    app.router.add_get("/api/webapp/admin/overview", handle_admin_overview)
    app.router.add_get("/api/webapp/admin/keys", handle_admin_keys_list)
    app.router.add_post("/api/webapp/admin/keys/generate", handle_admin_keys_generate)
    app.router.add_post("/api/webapp/admin/keys/clear-invalid", handle_admin_keys_clear_invalid)
    app.router.add_post("/api/webapp/admin/keys/clear-all", handle_admin_keys_clear_all)
    app.router.add_post("/api/webapp/admin/keys/delete", handle_admin_keys_delete)
    app.router.add_post("/api/webapp/admin/license/add", handle_admin_license_add)
    app.router.add_post("/api/webapp/admin/license/amount", handle_admin_license_amount)
    app.router.add_post("/api/webapp/admin/license/clear", handle_admin_license_clear)
    app.router.add_post("/api/webapp/admin/license/passkey", handle_admin_license_passkey)
    app.router.add_post("/api/webapp/admin/license/update", handle_admin_license_update)
    app.router.add_post("/api/webapp/admin/license/delete", handle_admin_license_delete)
    app.router.add_post("/api/webapp/admin/license/clean", handle_admin_license_clean)
    app.router.add_post("/api/webapp/admin/settings/rgb", handle_admin_settings_rgb)
    app.router.add_post("/api/webapp/admin/stars/settings", handle_admin_stars_settings)
    app.router.add_post("/api/webapp/admin/addons/settings", handle_admin_addons_settings)
    app.router.add_get("/api/webapp/admin/db/download", handle_admin_db_download)
    app.router.add_post("/api/webapp/admin/db/restore", handle_admin_db_restore)
    app.router.add_post("/api/webapp/admin/tickets/reply", handle_admin_ticket_reply)
    app.router.add_post("/api/webapp/admin/tickets/close", handle_admin_ticket_close)
    app.router.add_post("/api/webapp/admin/tickets/reopen", handle_admin_ticket_reopen)
    app.router.add_post("/api/webapp/admin/error-reports/status", handle_admin_error_report_status)
    app.router.add_post("/api/webapp/admin/error-reports/delete", handle_admin_error_report_delete)
    app.router.add_post("/api/webapp/admin/public-proxies/add", handle_admin_public_proxy_add)
    app.router.add_post("/api/webapp/admin/public-proxies/toggle", handle_admin_public_proxy_toggle)
    app.router.add_post("/api/webapp/admin/public-proxies/enable-all", handle_admin_public_proxies_enable_all)
    app.router.add_post("/api/webapp/admin/public-proxies/test", handle_admin_public_proxy_test)
    app.router.add_post("/api/webapp/admin/public-proxies/test-all", handle_admin_public_proxies_test_all)
    app.router.add_post("/api/webapp/admin/public-proxies/delete", handle_admin_public_proxy_delete)
    app.router.add_post("/api/webapp/admin/public-proxies/delete-all", handle_admin_public_proxies_delete_all)
    app.router.add_post("/api/webapp/admin/public-proxies/delete-invalid", handle_admin_public_proxies_delete_invalid)
    app.router.add_post("/api/webapp/admin/announcements/create", handle_admin_announcement_create)
    app.router.add_post("/api/webapp/admin/announcements/toggle", handle_admin_announcement_toggle)
    app.router.add_post("/api/webapp/admin/announcements/delete", handle_admin_announcement_delete)
    app.router.add_post("/api/webapp/admin/announcements/broadcast", handle_admin_announcement_broadcast)

    # /assets/* отдаётся через handle_spa_fallback (path traversal + очистка старых меток в dist/*.js)
    app.router.add_get("/", handle_spa_fallback)
    app.router.add_get("/{tail:.*}", handle_spa_fallback)
    return app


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
                            text=append_stars_offer_hint(build_quota_expired_text(uid, rec, burned=burned)),
                            reply_markup=get_support_only_keyboard(),
                        )
                    except (TelegramForbiddenError, TelegramBadRequest) as e:
                        logger.info(f"Не удалось отправить уведомление о сгорании конвертаций {uid}: {e}")
                    except Exception as e:
                        logger.warning(f"Ошибка уведомления {uid} о сгорании конвертаций: {e}")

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
                            text=append_stars_offer_hint(build_expired_text(uid, rec)),
                            reply_markup=get_support_only_keyboard(),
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
    load_proxies_db()
    load_public_proxies_db()
    load_announcements_db()
    load_known_users_db()
    load_error_reports_db()
    load_user_autosettings_db()
    load_ui_settings_db()
    load_stars_settings_db()
    load_stars_payments_db()
    load_activation_keys_db()
    load_leaderboard_prefs_db()

    asyncio.create_task(enrich_proxies_country_metadata(timeout_sec=4.0))

    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()

    @dp.update.outer_middleware()
    async def _online_track_middleware(handler: Any, event: Any, data: Dict[str, Any]) -> Any:
        ev_user = data.get("event_from_user")
        if ev_user and getattr(ev_user, "id", None) and not getattr(ev_user, "is_bot", False):
            uname = getattr(ev_user, "username", None)
            fname = " ".join(
                p for p in (getattr(ev_user, "first_name", None), getattr(ev_user, "last_name", None)) if p
            ).strip()
            uid_int = int(ev_user.id)
            track_known_user(uid_int, uname, fname)
            touch_online_user(uid_int, uname, fname, surface="bot", action="использует бота")
        return await handler(event, data)

    dp.include_router(router)

    webapp = create_webapp_aiohttp_app(bot)
    web_runner = web.AppRunner(webapp)
    await web_runner.setup()
    web_site = web.TCPSite(web_runner, "0.0.0.0", PORT)
    await web_site.start()
    logger.info(f"Mini App сервер запущен на порту {PORT} (dist: {os.path.isdir(WEBAPP_DIST_DIR)})")

    webapp_url = get_webapp_url()
    if webapp_url:
        try:
            await bot.set_chat_menu_button(
                menu_button=MenuButtonWebApp(
                    text="Mini App",
                    web_app=WebAppInfo(url=webapp_url),
                )
            )
            logger.info(f"Установлена кнопка меню Mini App: {webapp_url}")
        except Exception as e:
            logger.warning(f"Не удалось обновить MenuButtonWebApp: {e}")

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
        await web_runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
