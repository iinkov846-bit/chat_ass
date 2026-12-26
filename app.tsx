import React, { useCallback, useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './app.css';
import {
  Activity,
  AlertTriangle,
  Archive,
  ArrowLeft,
  ArrowRightLeft,
  Bell,
  Bug,
  Check,
  CheckCircle2,
  CheckSquare,
  ChevronLeft,
  ChevronRight,
  Copy,
  Crown,
  Database,
  Download,
  Eraser,
  Eye,
  EyeOff,
  FileArchive,
  FileCode2,
  Fingerprint,
  FolderArchive,
  FolderOpen,
  Globe,
  Key,
  KeyRound,
  Loader2,
  Lock,
  Megaphone,
  Menu,
  MessageSquare,
  Palette,
  Paperclip,
  Pencil,
  Phone,
  Plus,
  Power,
  QrCode,
  RefreshCw,
  RotateCcw,
  Search,
  Send,
  Settings,
  Shield,
  ShieldAlert,
  ShieldBan,
  ShieldCheck,
  ShieldQuestion,
  Smartphone,
  Sparkles,
  Square,
  Star,
  Terminal,
  Trash2,
  Upload,
  Users,
  X,
  XCircle,
} from 'lucide-react';

// ============================================================================
// TYPES
// ============================================================================

type TabId = 'studio' | 'converter' | 'passkeys' | 'settings' | 'admin';
type OutputFormat = 'tdata' | 'session' | 'string' | 'both';
type SessionPackMode = 'separate' | 'zip';
type ApiProfile = 'desktop';
type ConverterDirection =
  | 'session_to_tdata'
  | 'tdata_to_session'
  | 'session_to_string'
  | 'tdata_to_string';

interface AccessSummary {
  status: 'owner' | 'active' | 'expired' | 'quota_expired' | 'quota_exhausted' | 'none';
  is_owner: boolean;
  mode: 'owner' | 'subscription' | 'quota' | 'none';
  expires_at: number | null;
  remaining_seconds: number | null;
  quota_remaining: number;
  quota_expires_at: number | null;
  quota_remaining_seconds: number | null;
  converted_count: number;
  denial_message: string;
  clear_access?: boolean;
  clear_unlimited?: boolean;
  clear_expires_at?: number | null;
  clear_quota?: number;
  autosetup_access?: boolean;
  autosetup_unlimited?: boolean;
  autosetup_expires_at?: number | null;
  autosetup_quota?: number;
  passkey_access?: boolean;
  passkey_unlimited?: boolean;
  passkey_expires_at?: number | null;
  passkey_quota?: number;
  passkey_eligible?: boolean;
  passkey_slots?: number;
  passkey_used?: number;
  passkey_slots_remaining?: number;
  passkey_denial_reason?: string;
}

interface PasskeyItem {
  id: string;
  creator_user_id: number;
  creator_username: string | null;
  name: string;
  tg_user_id: number | null;
  phone: string | null;
  username: string | null;
  first_name: string | null;
  last_name: string | null;
  source: string;
  created_at: number;
  last_used_at: number | null;
}

interface PasskeyStatusInfo {
  eligible: boolean;
  has_subscription: boolean;
  passkey_access: boolean;
  slots_limit: number;
  slots_used: number;
  slots_remaining: number;
  can_create: boolean;
  denial_reason: string;
}

type RgbMode = 'custom' | 'gradient' | 'rainbow';
type TwoFaActionMode = 'none' | 'set' | 'disable';

interface UiSettings {
  clear_rgb: [number, number, number];
  clear_rgb_secondary?: [number, number, number];
  clear_hex: string;
  clear_hex_secondary?: string;
  clear_rgb_mode: RgbMode;
  updated_at?: number | null;
}

interface Saved2faPassword {
  id: string;
  password: string;
  label: string;
  created_at: number;
  last_used_at: number;
}

interface UserAutosettings {
  two_fa_mode: TwoFaActionMode;
  two_fa_hint: string;
  privacy_nobody: boolean;
  selected_set_password_id?: string | null;
  selected_disable_password_id?: string | null;
  saved_2fa_passwords: Saved2faPassword[];
  updated_at?: number | null;
}

interface AutosetupPayload {
  two_fa_mode: TwoFaActionMode;
  two_fa_password: string;
  two_fa_hint: string;
  privacy_nobody: boolean;
}

interface AutosetupSummary {
  two_fa_action: TwoFaActionMode;
  two_fa_ok: boolean | null;
  two_fa_detail: string;
  privacy_enabled: boolean;
  privacy_ok: boolean | null;
  privacy_updated: number;
  privacy_total: number;
  privacy_detail: string;
}

interface ClearSummary {
  chats_deleted: number;
  chats_total: number;
  contacts_deleted: number;
  unblocked: number;
}

interface ClearJobStep {
  id: string;
  label: string;
  status: 'pending' | 'active' | 'done' | 'error';
  detail: string;
}

interface ClearJobState {
  job_id: string;
  user_id: number;
  is_qr: boolean;
  mode?: 'clear' | 'autosetup' | 'clear_and_autosetup';
  status: 'running' | 'done' | 'error';
  percent: number;
  current_step: string;
  steps: ClearJobStep[];
  summary: ClearSummary;
  autosetup_summary?: AutosetupSummary;
  clear_denied_message?: string | null;
  result?: AuthDonePayload | null;
  error?: string | null;
}

interface PublicProxyOption {
  id: string;
  label: string;
  masked_url: string;
  scheme: string | null;
  host: string | null;
  port: number | null;
  country_code?: string | null;
  country_name?: string | null;
  dial_code?: string | null;
  flag?: string | null;
  ip?: string | null;
  display_label?: string | null;
  selected: boolean;
}

interface ProxySummary {
  configured: boolean;
  enabled: boolean;
  mode: 'personal' | 'public' | 'none';
  public_id: string | null;
  public_label: string | null;
  masked_url: string;
  scheme: string | null;
  host: string | null;
  port: number | null;
  country_code?: string | null;
  country_name?: string | null;
  dial_code?: string | null;
  flag?: string | null;
  ip?: string | null;
  display_label?: string | null;
  public_proxies: PublicProxyOption[];
}

interface UserProfile {
  id: number;
  username: string | null;
  first_name: string;
  last_name: string;
  full_name: string;
}

type AnnouncementTone = 'info' | 'warning' | 'success';

interface AnnouncementItem {
  id: string;
  title: string;
  body: string;
  tone: AnnouncementTone;
  active: boolean;
  created_at: number;
  updated_at: number;
  last_sent_at?: number | null;
  last_sent_ok?: number;
  last_sent_fail?: number;
}

interface StarsPackage {
  id: string;
  conversions_count: number;
  stars_price: number;
  label?: string;
  enabled: boolean;
}

type AddonFeatureKey = 'clear' | 'passkey' | 'autosetup';

interface AddonPackageItem {
  id: string;
  uses_count: number;
  stars_price: number;
  label?: string;
  enabled: boolean;
}

interface AddonFeaturePricing {
  enabled: boolean;
  unlimited_enabled: boolean;
  unlimited_price: number;
  unit_enabled: boolean;
  unit_price: number;
  packages: AddonPackageItem[];
}

type AddonsPricingConfig = Record<AddonFeatureKey, AddonFeaturePricing>;

interface StarsOffer {
  enabled: boolean;
  stars_price: number;
  conversions_count: number;
  packages?: StarsPackage[];
  addons?: AddonsPricingConfig;
  updated_at?: number | null;
}

interface LeaderboardEntry {
  rank: number;
  name: string;
  is_hidden: boolean;
  is_me: boolean;
  conversions: number;
}

interface LeaderboardState {
  total_users: number;
  day_key: string;
  my_hidden: boolean;
  my_conversions_today: number;
  my_conversions_all_time?: number;
  top: LeaderboardEntry[];
  top_all_time?: LeaderboardEntry[];
  top_daily?: LeaderboardEntry[];
}

interface ActivationKeyItem {
  code: string;
  conversions: number;
  created_at: number;
  created_by: number;
  used: boolean;
  used_by_id: number | null;
  used_by_username: string | null;
  used_at: number | null;
}

interface ActivationKeysStats {
  total: number;
  valid: number;
  invalid: number;
}

interface StarsStats {
  payments_count: number;
  addon_payments_count?: number;
  total_stars: number;
  total_conversions: number;
}

interface StarsPaymentItem {
  charge_id: string;
  user_id: number;
  username?: string | null;
  stars_paid: number;
  conversions_granted: number;
  kind?: string;
  feature_key?: string | null;
  mode?: string | null;
  amount_granted?: number | null;
  payload?: string;
  created_at: number;
}

interface BootstrapResponse {
  user: UserProfile;
  access: AccessSummary;
  proxy: ProxySummary;
  ui_settings?: UiSettings;
  autosettings?: UserAutosettings;
  announcements?: AnnouncementItem[];
  admin_contact: string;
  open_ticket_id: number | null;
  stars_offer?: StarsOffer;
  leaderboard?: LeaderboardState;
}

interface GeneratedArtifact {
  token: string;
  filename: string;
  kind: 'tdata' | 'session' | 'json' | 'strings' | 'archive';
  size_bytes: number;
}

interface AuthStringsPayload {
  display_label: string;
  telethon: string;
  pyrogram: string | null;
  api_id: number | null;
  api_hash: string | null;
  user_id: number | null;
  two_fa: string | null;
}

interface AuthDonePayload {
  stage: 'done';
  phone_label: string;
  format: OutputFormat;
  artifacts: GeneratedArtifact[];
  strings: AuthStringsPayload | null;
  access: AccessSummary;
  notice: string | null;
  clear_summary?: ClearSummary | null;
  autosetup_summary?: AutosetupSummary | null;
  clear_denied_message?: string | null;
  passkey_created?: PasskeyItem | null;
  passkey_error?: string | null;
  account_card?: AccountCardInfo | null;
}

interface AccountCardInfo {
  full_name: string;
  first_name: string;
  username: string | null;
  user_id: number;
  phone_label: string;
  country_code?: string;
  country_flag?: string;
  avatar_url?: string | null;
  dc_id?: number | null;
  spamblock_status: 'clean' | 'temporary' | 'permanent' | 'unchecked';
  spamblock_label: string;
  spamblock_detail?: string;
  created_date_label: string;
  account_age_label: string;
  has_2fa: boolean;
  has_passkey: boolean;
  has_login_email: boolean;
  login_email_pattern?: string | null;
}

interface AuthStepResponse {
  stage: 'proxy_check' | 'proxy_missing' | 'code' | 'password' | 'cleaning' | 'done';
  phone?: string;
  profile?: ApiProfile;
  code_type?: string;
  delivery_note?: string | null;
  has_next_type?: boolean;
  is_sms?: boolean;
  hint?: string | null;
  country_code?: string;
  country_name?: string;
  country_genitive?: string;
  current_proxy_label?: string;
  auto_connected_vpn?: string | null;
  proxy?: ProxySummary;
  clear_job?: ClearJobState | null;
  result?: AuthDonePayload;
}

interface QrStatusResponse {
  state: 'idle' | 'waiting' | 'password' | 'cleaning' | 'done' | 'expired' | 'error';
  qr_image: string | null;
  attempt: number;
  max_attempts: number;
  hint?: string | null;
  error?: string | null;
  clear_job?: ClearJobState | null;
  result?: AuthDonePayload;
}

interface TdataAccountPreview {
  index: number;
  label: string;
  user_id: number | null;
}

interface TdataInspectResponse {
  stage?: 'need_passcode' | 'ready';
  job_id: string;
  accounts?: TdataAccountPreview[];
}

interface ConverterAccountResult {
  label: string;
  artifacts: GeneratedArtifact[];
  strings?: AuthStringsPayload | null;
}

interface ConverterRunResponse {
  direction: ConverterDirection;
  results: ConverterAccountResult[];
  access: AccessSummary;
  notice: string | null;
}

interface TicketMessage {
  sender: 'user' | 'admin';
  text: string;
  ts: number;
}

interface SupportTicket {
  ticket_id: number;
  user_id: number;
  username: string | null;
  full_name: string;
  status: 'open' | 'closed';
  created_at: number;
  updated_at: number;
  messages: TicketMessage[];
}

interface SupportTicketResponse {
  ticket: SupportTicket | null;
}

interface AdminLicenseItem {
  user_id: number | null;
  username: string | null;
  label: string;
  is_active: boolean;
  sub_active: boolean;
  expires_at: number | null;
  sub_remaining_seconds: number | null;
  quota_active: boolean;
  quota_remaining: number;
  quota_expires_at: number | null;
  quota_remaining_seconds: number | null;
  quota_burned: boolean;
  ever_had_quota: boolean;
  converted_count: number;
  clear_active?: boolean;
  clear_unlimited?: boolean;
  clear_expires_at?: number | null;
  clear_quota?: number;
  autosetup_active?: boolean;
  autosetup_unlimited?: boolean;
  autosetup_expires_at?: number | null;
  autosetup_quota?: number;
  passkey_access?: boolean;
  passkey_unlimited?: boolean;
  passkey_quota?: number;
  passkey_eligible?: boolean;
  passkey_slots?: number;
  passkey_used?: number;
}

interface AdminPublicProxyItem {
  id: string;
  label: string;
  enabled: boolean;
  masked_url: string;
  scheme: string | null;
  host: string | null;
  port: number | null;
  last_test_ok?: boolean | null;
  last_test_detail?: string | null;
  last_tested_at?: number | null;
  created_at?: number | null;
}

interface ErrorReportItem {
  id: number;
  user_id: number;
  username: string | null;
  full_name: string;
  phone: string;
  issue_type: string;
  code_type: string | null;
  proxy_summary: string;
  device_info: string | null;
  user_comment: string;
  console_logs: string[];
  status: 'open' | 'resolved';
  created_at: number;
  updated_at: number;
}

interface OnlineUserEntry {
  user_id: number;
  username?: string | null;
  full_name?: string;
  in_bot: boolean;
  in_miniapp: boolean;
  creating_tdata: boolean;
  action?: string;
  last_seen: number;
}

interface AdminOverviewResponse {
  stats: {
    total_licenses: number;
    active_licenses: number;
    total_conversions: number;
    open_tickets: number;
    closed_tickets: number;
    proxies_count: number;
    public_proxies_count?: number;
    open_error_reports?: number;
    total_error_reports?: number;
    online_total?: number;
    online_bot?: number;
    online_miniapp?: number;
    online_creating_tdata?: number;
    online_users?: OnlineUserEntry[];
  };
  licenses: AdminLicenseItem[];
  tickets: SupportTicket[];
  error_reports?: ErrorReportItem[];
  public_proxies?: AdminPublicProxyItem[];
  announcements?: AnnouncementItem[];
  recipients_count?: number;
  ui_settings?: UiSettings;
  stars_settings?: StarsOffer;
  stars_stats?: StarsStats;
  stars_payments?: StarsPaymentItem[];
  activation_keys?: ActivationKeyItem[];
  activation_keys_stats?: ActivationKeysStats;
}

function rgbToHex(rgb: [number, number, number]): string {
  const clamp = (v: number) => Math.max(0, Math.min(255, Math.round(v)));
  return (
    '#' +
    [clamp(rgb[0]), clamp(rgb[1]), clamp(rgb[2])]
      .map((n) => n.toString(16).padStart(2, '0'))
      .join('')
  );
}

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace('#', '').trim();
  if (/^[0-9a-fA-F]{6}$/.test(clean)) {
    return [
      Number.parseInt(clean.slice(0, 2), 16),
      Number.parseInt(clean.slice(2, 4), 16),
      Number.parseInt(clean.slice(4, 6), 16),
    ];
  }
  return [56, 189, 248];
}

// ============================================================================
// TELEGRAM WEBAPP & API CLIENT
// ============================================================================

interface TelegramWebAppHaptic {
  impactOccurred: (style: 'light' | 'medium' | 'heavy' | 'rigid' | 'soft') => void;
  notificationOccurred: (type: 'error' | 'success' | 'warning') => void;
  selectionChanged: () => void;
}

interface TelegramWebAppInstance {
  initData: string;
  initDataUnsafe?: {
    user?: {
      id: number;
      first_name?: string;
      last_name?: string;
      username?: string;
    };
  };
  ready: () => void;
  expand: () => void;
  setHeaderColor?: (color: string) => void;
  setBackgroundColor?: (color: string) => void;
  openInvoice?: (
    url: string,
    callback?: (status: 'paid' | 'cancelled' | 'failed' | 'pending') => void
  ) => void;
  openTelegramLink?: (url: string) => void;
  HapticFeedback?: TelegramWebAppHaptic;
}

declare global {
  interface Window {
    Telegram?: {
      WebApp?: TelegramWebAppInstance;
    };
  }
}

function getTelegramWebApp(): TelegramWebAppInstance | null {
  return window.Telegram?.WebApp ?? null;
}

function getInitData(): string {
  return getTelegramWebApp()?.initData?.trim() ?? '';
}

function isInsideTelegram(): boolean {
  return getInitData().length > 0;
}

function initTelegramChrome(): void {
  const tg = getTelegramWebApp();
  if (!tg) return;
  try {
    tg.ready();
    tg.expand();
    tg.setHeaderColor?.('#040102');
    tg.setBackgroundColor?.('#040102');
  } catch {
    // Ignore unsupported WebView methods
  }
}

function hapticImpact(style: 'light' | 'medium' | 'heavy' = 'light'): void {
  try {
    getTelegramWebApp()?.HapticFeedback?.impactOccurred(style);
  } catch {
    // Ignore outside Telegram
  }
}

function hapticNotify(type: 'success' | 'warning' | 'error'): void {
  try {
    getTelegramWebApp()?.HapticFeedback?.notificationOccurred(type);
  } catch {
    // Ignore outside Telegram
  }
}

class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

function buildAuthHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...(extra ?? {}) };
  const initData = getInitData();
  if (initData) {
    headers['X-Telegram-Init-Data'] = initData;
  }
  return headers;
}

async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = buildAuthHeaders(
    options.body && !(options.body instanceof FormData)
      ? { 'Content-Type': 'application/json' }
      : undefined
  );
  if (options.headers) {
    Object.assign(headers, options.headers as Record<string, string>);
  }

  const timeoutMs = 60000;
  const controller = options.signal ? null : new AbortController();
  const timeoutId = controller ? window.setTimeout(() => controller.abort(), timeoutMs) : null;

  let res: Response;
  try {
    res = await fetch(path, {
      ...options,
      headers,
      signal: options.signal ?? controller?.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiError(
        'Превышено время ожидания ответа сервера (60 сек). Попробуйте ещё раз.',
        504
      );
    }
    throw new ApiError('Не удалось установить соединение с сервером.', 0);
  } finally {
    if (timeoutId !== null) window.clearTimeout(timeoutId);
  }

  const text = await res.text();
  let parsed: Record<string, unknown> | null = null;
  if (text) {
    try {
      parsed = JSON.parse(text) as Record<string, unknown>;
    } catch {
      parsed = null;
    }
  }

  if (!res.ok) {
    const fallbackErr =
      res.status === 502 || res.status === 504
        ? `Сервер не успел завершить обработку (код ${res.status}). Попробуйте ещё раз.`
        : `Сервис временно недоступен (код ${res.status}).`;
    const errMsg =
      (parsed && typeof parsed.error === 'string' && parsed.error) || fallbackErr;
    throw new ApiError(errMsg, res.status);
  }

  return (parsed ?? {}) as T;
}

async function downloadAuthenticatedFile(path: string, fallbackFilename: string): Promise<void> {
  let res: Response;
  try {
    res = await fetch(path, { method: 'GET', headers: buildAuthHeaders() });
  } catch {
    throw new ApiError('Ошибка соединения при скачивании файла.', 0);
  }

  if (!res.ok) {
    let errText = `Не удалось скачать файл (код ${res.status}).`;
    try {
      const data = (await res.json()) as { error?: string };
      if (data.error) errText = data.error;
    } catch {
      // Ignore non-JSON error
    }
    throw new ApiError(errText, res.status);
  }

  const rawBlob = await res.blob();
  const blob = new Blob([rawBlob], { type: 'application/octet-stream' });
  const disposition = res.headers.get('Content-Disposition') ?? '';
  const match = /filename\*?=(?:UTF-8''|")?([^";\n]+)/i.exec(disposition);
  const filename = match?.[1] ? decodeURIComponent(match[1].replace(/"/g, '')) : fallbackFilename;

  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 4000);
}

async function downloadArtifactsZip(tokens: string[], fallbackFilename: string): Promise<void> {
  let res: Response;
  try {
    res = await fetch('/api/webapp/download-zip', {
      method: 'POST',
      headers: {
        ...buildAuthHeaders(),
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ tokens, filename: fallbackFilename }),
    });
  } catch {
    throw new ApiError('Ошибка соединения при скачивании архива.', 0);
  }

  if (!res.ok) {
    let errText = `Не удалось собрать архив (код ${res.status}).`;
    try {
      const data = (await res.json()) as { error?: string };
      if (data.error) errText = data.error;
    } catch {
      // Ignore non-JSON error
    }
    throw new ApiError(errText, res.status);
  }

  const rawBlob = await res.blob();
  const blob = new Blob([rawBlob], { type: 'application/octet-stream' });
  const disposition = res.headers.get('Content-Disposition') ?? '';
  const match = /filename\*?=(?:UTF-8''|")?([^";\n]+)/i.exec(disposition);
  const filename = match?.[1] ? decodeURIComponent(match[1].replace(/"/g, '')) : fallbackFilename;

  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 4000);
}

async function copyToClipboard(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    hapticImpact('light');
    return true;
  } catch {
    try {
      const textarea = document.createElement('textarea');
      textarea.value = text;
      textarea.style.position = 'fixed';
      textarea.style.opacity = '0';
      document.body.appendChild(textarea);
      textarea.focus();
      textarea.select();
      const ok = document.execCommand('copy');
      textarea.remove();
      if (ok) hapticImpact('light');
      return ok;
    } catch {
      return false;
    }
  }
}

function formatRemainingShort(seconds: number | null | undefined): string {
  if (seconds == null) return '—';
  if (seconds <= 0) return 'истекло';
  const total = Math.floor(seconds);
  const d = Math.floor(total / 86400);
  const h = Math.floor((total % 86400) / 3600);
  const m = Math.floor((total % 3600) / 60);
  const parts: string[] = [];
  if (d > 0) parts.push(`${d} дн.`);
  if (h > 0) parts.push(`${h} ч.`);
  if (m > 0 || parts.length === 0) parts.push(`${m} мин.`);
  return parts.join(' ');
}

function formatProxyShortLabel(
  item:
    | {
        display_label?: string | null;
        country_name?: string | null;
        flag?: string | null;
        dial_code?: string | null;
        ip?: string | null;
        host?: string | null;
        masked_url?: string | null;
      }
    | null
    | undefined
): string {
  if (!item) return 'Прямое подключение';
  if (item.display_label) return item.display_label;
  const ip = item.ip || item.host || '';
  const parts = [item.country_name, item.flag, item.dial_code].filter(Boolean);
  if (parts.length > 0 && ip) {
    return `${parts.join(' ')}  ▪  iP: ${ip}`;
  }
  if (parts.length > 0) return parts.join(' ');
  if (ip) return `🌐 iP: ${ip}`;
  return item.masked_url || 'Прокси';
}

function formatDateTimeRu(ts: number | null | undefined): string {
  if (!ts) return '—';
  const d = new Date(ts * 1000);
  return d.toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatRelativeSeen(ts: number | null | undefined): string {
  if (!ts) return '—';
  const diff = Math.max(0, Math.floor(Date.now() / 1000 - ts));
  if (diff < 10) return 'только что';
  if (diff < 60) return `${diff} сек. назад`;
  const m = Math.floor(diff / 60);
  if (m < 60) return `${m} мин. назад`;
  const h = Math.floor(m / 60);
  return `${h} ч. назад`;
}

function getNormalizedStarsPackages(offer: StarsOffer | null | undefined): StarsPackage[] {
  if (!offer) return [];
  if (Array.isArray(offer.packages) && offer.packages.length > 0) {
    return offer.packages;
  }
  return [
    {
      id: `pkg_${offer.conversions_count || 5}`,
      conversions_count: Math.max(1, Number(offer.conversions_count || 5)),
      stars_price: Math.max(1, Number(offer.stars_price || 7)),
      label: 'Базовый',
      enabled: true,
    },
  ];
}

function formatActivationKeyInput(raw: string): string {
  const clean = raw.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 15);
  const parts: string[] = [];
  for (let i = 0; i < clean.length; i += 5) {
    parts.push(clean.slice(i, i + 5));
  }
  return parts.join('-');
}

const DailyLeaderboardCard: React.FC<{
  leaderboard: LeaderboardState | null;
  busy?: boolean;
  onToggleVisibility: () => void;
  onRefresh: () => void;
}> = ({ leaderboard, busy = false, onToggleVisibility, onRefresh }) => {
  const [scope, setScope] = useState<'all_time' | 'daily'>('all_time');
  const totalUsers = leaderboard?.total_users ?? 0;
  const allTimeTop = leaderboard?.top_all_time ?? leaderboard?.top ?? [];
  const dailyTop = leaderboard?.top_daily ?? [];
  const top = scope === 'all_time' ? allTimeTop : dailyTop;
  const myHidden = Boolean(leaderboard?.my_hidden);
  const myToday = leaderboard?.my_conversions_today ?? 0;
  const myAllTime = leaderboard?.my_conversions_all_time ?? 0;
  const dayKey = leaderboard?.day_key ?? new Date().toISOString().slice(0, 10);

  return (
    <section className="liquid-glass rounded-2xl p-4 sm:p-5 space-y-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="h-9 w-9 rounded-[12px] crimson-orb-btn-active flex items-center justify-center shrink-0">
            <Crown className="h-4 w-4 text-amber-300" />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="font-display text-sm sm:text-base font-semibold text-white leading-tight">
                {scope === 'all_time' ? 'Топ-5 за всё время' : 'Топ-5 за день'}
              </h3>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-lg bg-white/[0.06] border border-white/10 text-[11px] font-mono text-rose-100/90 tabular-nums">
                <Users className="h-3 w-3 text-rose-300" />
                {totalUsers}
              </span>
            </div>
            <div className="text-[11px] text-slate-400 font-mono tabular-nums mt-0.5">
              {scope === 'all_time' ? (
                <>
                  Хранится в локальной базе
                  {myAllTime > 0 ? ` · Вы: ${myAllTime}` : ''}
                </>
              ) : (
                <>
                  Сбрасывается ежедневно · {dayKey}
                  {myToday > 0 ? ` · Вы: ${myToday}` : ''}
                </>
              )}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            disabled={busy}
            onClick={onToggleVisibility}
            className={`rounded-xl px-2.5 py-2 text-[11px] font-medium inline-flex items-center gap-1.5 min-h-[38px] whitespace-nowrap transition ${
              myHidden ? 'liquid-tile-active text-amber-200' : 'liquid-btn-ghost text-slate-200'
            }`}
            title={myHidden ? 'Показать ваше имя в топе' : 'Скрыть ваше имя в топе'}
          >
            {myHidden ? (
              <>
                <Eye className="h-3.5 w-3.5 text-amber-300" />
                <span>Показать имя</span>
              </>
            ) : (
              <>
                <EyeOff className="h-3.5 w-3.5 text-slate-300" />
                <span>Скрыть имя</span>
              </>
            )}
          </button>

          <button
            type="button"
            disabled={busy}
            onClick={onRefresh}
            aria-label="Обновить топ"
            className="liquid-btn-ghost rounded-xl p-2 min-h-[38px] min-w-[38px] inline-flex items-center justify-center"
          >
            <RefreshCw className={`h-3.5 w-3.5 text-slate-300 ${busy ? 'animate-spin text-rose-300' : ''}`} />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-1.5 p-1 rounded-xl bg-black/30 border border-white/10">
        <button
          type="button"
          onClick={() => {
            hapticImpact('light');
            setScope('all_time');
          }}
          className={`rounded-lg py-1.5 px-2.5 text-[11px] font-medium transition min-h-[34px] ${
            scope === 'all_time'
              ? 'liquid-tile-active text-white'
              : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          За всё время
        </button>
        <button
          type="button"
          onClick={() => {
            hapticImpact('light');
            setScope('daily');
          }}
          className={`rounded-lg py-1.5 px-2.5 text-[11px] font-medium transition min-h-[34px] ${
            scope === 'daily'
              ? 'liquid-tile-active text-white'
              : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          За день
        </button>
      </div>

      {top.length === 0 ? (
        <div className="liquid-tile rounded-xl px-3.5 py-4 text-center text-xs text-slate-400">
          {scope === 'all_time'
            ? 'Конвертаций пока не было — станьте первым лидером!'
            : 'Сегодня конвертаций пока не было — станьте первым лидером дня!'}
        </div>
      ) : (
        <div className="space-y-1.5">
          {top.map((entry) => {
            const isFirst = entry.rank === 1;
            return (
              <div
                key={`${entry.rank}-${entry.is_me ? 'me' : 'u'}-${entry.conversions}`}
                className={`rounded-xl px-3 py-2 flex items-center justify-between gap-2.5 transition ${
                  isFirst
                    ? 'leaderboard-rank-1'
                    : entry.is_me
                      ? 'liquid-tile-active'
                      : 'liquid-tile'
                }`}
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <div className="w-7 flex items-center justify-center shrink-0">
                    {isFirst ? (
                      <Crown
                        aria-label="Лидер #1"
                        className="h-5 w-5 text-amber-300 crown-leader-anim"
                      />
                    ) : (
                      <span className="font-mono text-xs font-semibold text-slate-400 tabular-nums">
                        #{entry.rank}
                      </span>
                    )}
                  </div>

                  <div className="min-w-0 flex items-center gap-1.5">
                    {isFirst ? (
                      <span className="font-mono text-[11px] font-bold text-amber-300 shrink-0">
                        #1
                      </span>
                    ) : null}
                    <span
                      className={`text-xs sm:text-sm truncate ${
                        entry.is_hidden
                          ? 'italic text-slate-400'
                          : isFirst
                            ? 'font-semibold text-amber-50'
                            : 'font-medium text-white'
                      }`}
                    >
                      {entry.name}
                    </span>
                    {entry.is_hidden ? (
                      <EyeOff className="h-3 w-3 text-slate-500 shrink-0" />
                    ) : null}
                    {entry.is_me ? (
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-rose-500/20 border border-rose-400/35 text-rose-200 shrink-0">
                        вы
                      </span>
                    ) : null}
                  </div>
                </div>

                <div
                  className={`font-mono text-xs font-semibold tabular-nums shrink-0 ${
                    isFirst ? 'text-amber-300' : 'text-rose-200'
                  }`}
                >
                  {entry.conversions} конв.
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
};

// ============================================================================
// ARTIFACT OUTPUTS
// ============================================================================


// ============================================================================
// HANGING ACCOUNT ID BADGE + 3-WAY DELIVERY PANEL
// ============================================================================

const AccountIdBadge: React.FC<{
  card: AccountCardInfo;
  onNotice?: (message: string) => void;
}> = ({ card, onNotice }) => {
  const [copiedKey, setCopiedKey] = useState<'id' | 'username' | null>(null);
  const [failedAvatarUrl, setFailedAvatarUrl] = useState<string | null>(null);

  const initials = (() => {
    const parts = (card.full_name || '').trim().split(/\s+/).filter(Boolean);
    if (parts.length >= 2) return `${parts[0][0] ?? ''}${parts[1][0] ?? ''}`.toUpperCase();
    return (card.first_name || card.full_name || 'TG').slice(0, 2).toUpperCase();
  })();

  const handleCopy = async (value: string, key: 'id' | 'username', label: string) => {
    const ok = await copyToClipboard(value);
    if (ok) {
      setCopiedKey(key);
      onNotice?.(`${label} скопирован`);
      window.setTimeout(() => setCopiedKey((prev) => (prev === key ? null : prev)), 1500);
    }
  };

  const spamMeta =
    card.spamblock_status === 'clean'
      ? { Icon: ShieldCheck, cls: 'bg-emerald-500/16 border border-emerald-400/35 text-emerald-200', iconCls: 'text-emerald-400' }
      : card.spamblock_status === 'temporary'
        ? { Icon: ShieldAlert, cls: 'bg-amber-500/16 border border-amber-400/35 text-amber-200', iconCls: 'text-amber-400' }
        : card.spamblock_status === 'permanent'
          ? { Icon: ShieldBan, cls: 'bg-rose-500/18 border border-rose-400/40 text-rose-200', iconCls: 'text-rose-400' }
          : { Icon: ShieldQuestion, cls: 'bg-white/[0.06] border border-white/15 text-zinc-300', iconCls: 'text-zinc-400' };

  const SpamIcon = spamMeta.Icon;
  const showPhoto = Boolean(card.avatar_url) && failedAvatarUrl !== card.avatar_url;

  const renderTile = (label: string, active: boolean, title: string) => (
    <div className="flex flex-col items-center gap-1 shrink-0" title={title}>
      <div className={`h-8 w-8 rounded-[10px] flex items-center justify-center ${active ? 'badge-status-ok' : 'badge-status-off'}`}>
        {active ? <Check className="h-4 w-4 stroke-[2.6]" /> : <X className="h-4 w-4 stroke-[2.6]" />}
      </div>
      <span className="text-[10px] font-medium text-rose-100/65 leading-none whitespace-nowrap">{label}</span>
    </div>
  );

  return (
    <div className="w-full flex flex-col items-center select-none pt-0 pb-1">
      <div className="badge-sway-assembly w-full max-w-[366px] flex flex-col items-center">
        <div className="flex flex-col items-center -mb-2.5 z-10 pointer-events-none">
          <div className="w-5 h-5 lanyard-strap rounded-t-sm" />
          <div className="w-9 h-2.5 rounded-full lanyard-clasp" />
        </div>
        <section aria-label="Карточка аккаунта" className="id-badge-card w-full rounded-[20px] overflow-hidden">
          <div className="id-badge-sheen absolute inset-0" aria-hidden="true" />
          <div className="relative flex justify-center pt-2.5 pb-1">
            <div className="w-12 h-2 rounded-full badge-slot" />
          </div>
          <div className="relative px-4 pt-2 pb-3.5 flex items-center gap-3.5">
            <div className="relative h-[82px] w-[82px] rounded-[16px] overflow-hidden shrink-0 border border-rose-300/25 bg-gradient-to-br from-[#3a0d17] via-[#1c060c] to-[#0a0204] flex items-center justify-center">
              {showPhoto ? (
                <img
                  src={card.avatar_url!}
                  alt={card.full_name}
                  onError={() => setFailedAvatarUrl(card.avatar_url ?? null)}
                  className="h-full w-full object-cover"
                />
              ) : (
                <span className="font-display text-2xl font-bold text-rose-50/90">{initials}</span>
              )}
            </div>
            <div className="min-w-0 flex-1 space-y-0.5">
              <div className="flex items-center justify-between gap-2 text-[11px]">
                <div className="flex items-center gap-1.5 min-w-0">
                  <span aria-hidden="true">{card.country_flag || '🌐'}</span>
                  <span className="font-mono font-semibold text-white/90 shrink-0">{card.country_code || 'TG'}</span>
                  {card.dc_id ? (
                    <>
                      <span className="text-white/25">·</span>
                      <span className="font-mono text-rose-100/55 shrink-0">DC{card.dc_id}</span>
                    </>
                  ) : null}
                </div>
                <button
                  type="button"
                  onClick={() => handleCopy(String(card.user_id), 'id', 'ID аккаунта')}
                  className="inline-flex items-center gap-1 font-mono text-[11px] text-rose-100/70 hover:text-white tabular-nums shrink-0"
                >
                  <span>ID {card.user_id}</span>
                  {copiedKey === 'id' ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-2.5 w-2.5 text-rose-200/45" />}
                </button>
              </div>
              <h2 className="font-display text-[17px] font-bold text-white leading-tight truncate pt-0.5">{card.full_name || 'Без имени'}</h2>
              <div className="flex items-center text-[11.5px] min-w-0">
                {card.username ? (
                  <button
                    type="button"
                    onClick={() => handleCopy(`@${card.username}`, 'username', 'Username')}
                    className="inline-flex items-center gap-1 font-mono text-rose-200/85 hover:text-white min-w-0 truncate"
                  >
                    <span className="truncate">@{card.username}</span>
                    {copiedKey === 'username' ? <Check className="h-3 w-3 text-emerald-400 shrink-0" /> : null}
                  </button>
                ) : (
                  <span className="text-rose-100/45 truncate">без username</span>
                )}
              </div>
              <div className="pt-1.5">
                <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold whitespace-nowrap ${spamMeta.cls}`} title={card.spamblock_detail}>
                  <SpamIcon className={`h-3 w-3 shrink-0 ${spamMeta.iconCls}`} />
                  {card.spamblock_label}
                </span>
              </div>
            </div>
          </div>
          <div className="relative mx-4 border-t border-white/[0.09]" />
          <div className="relative px-4 py-3 flex items-center justify-between gap-3">
            <div className="min-w-0">
              <div className="font-display text-[20px] font-bold text-white leading-none tabular-nums truncate">
                {card.account_age_label || '—'}
              </div>
              <div className="mt-1 text-[10.5px] font-medium text-rose-100/55 truncate">
                возраст аккаунта{card.created_date_label ? ` · ${card.created_date_label}` : ''}
              </div>
            </div>
            <div className="flex items-center gap-3 shrink-0">
              {renderTile('2FA', card.has_2fa, card.has_2fa ? '2FA установлен' : '2FA не установлен')}
              {renderTile('Почта', card.has_login_email, card.has_login_email ? `Привязана: ${card.login_email_pattern || 'есть'}` : 'Почта не привязана')}
            </div>
          </div>
        </section>
      </div>
    </div>
  );
};

const DoneDeliveryPanel: React.FC<{
  artifacts: GeneratedArtifact[];
  formatLabel: string;
  onReset: () => void;
  onNotice: (message: string) => void;
  onError: (message: string) => void;
}> = ({ artifacts, formatLabel, onReset, onNotice, onError }) => {
  const [activeIdx, setActiveIdx] = useState(0);
  const [busyMode, setBusyMode] = useState<'download' | 'chat' | 'both' | null>(null);
  const [doneMode, setDoneMode] = useState<'download' | 'chat' | 'both' | null>(null);
  const current = artifacts[activeIdx] ?? artifacts[0];

  const runDownload = async () => {
    if (artifacts.length === 1 && current) {
      await downloadAuthenticatedFile(`/api/webapp/download/${encodeURIComponent(current.token)}`, current.filename);
    } else if (artifacts.length > 1) {
      const base = (artifacts[0]?.filename || 'session').replace(/\.[^.]+$/, '');
      await downloadArtifactsZip(artifacts.map((a) => a.token), `${base}_pack.zip`);
    }
  };

  const runSendChat = async () => {
    await apiFetch<{ ok: boolean }>('/api/webapp/send-to-chat', {
      method: 'POST',
      body: JSON.stringify({ tokens: artifacts.map((a) => a.token) }),
    });
  };

  const handleAction = async (mode: 'download' | 'chat' | 'both') => {
    if (artifacts.length === 0 || busyMode) return;
    setBusyMode(mode);
    try {
      if (mode === 'download' || mode === 'both') await runDownload();
      if (mode === 'chat' || mode === 'both') await runSendChat();
      setDoneMode(mode);
      hapticNotify('success');
      onNotice(
        mode === 'both'
          ? 'Файл скачан и отправлен в чат с ботом.'
          : mode === 'download'
            ? 'Файл скачан в MiniApp.'
            : 'Файл отправлен в чат с ботом.'
      );
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось выполнить операцию.');
    } finally {
      setBusyMode(null);
    }
  };

  return (
    <section className="liquid-glass p-3.5 sm:p-4 flex flex-col justify-between gap-2.5">
      <div className="space-y-2">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-display text-sm font-bold text-white">Файл готов к получению</h3>
          <span className="text-[11px] font-mono text-rose-200/70">{formatLabel.toUpperCase()}</span>
        </div>
        {artifacts.length > 1 ? (
          <div className="flex items-center gap-1.5 overflow-x-auto">
            {artifacts.map((art, i) => (
              <button
                key={art.token}
                type="button"
                onClick={() => { setActiveIdx(i); setDoneMode(null); }}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold whitespace-nowrap shrink-0 min-h-[30px] ${
                  i === activeIdx ? 'liquid-tile-active text-white' : 'liquid-tile text-rose-100/70'
                }`}
              >
                {art.filename}
              </button>
            ))}
          </div>
        ) : null}
        {current ? (
          <div className="flex items-center gap-2.5 py-2 px-2.5 rounded-xl bg-black/40 border border-white/[0.08]">
            <div className="h-8 w-8 rounded-[9px] crimson-orb-btn-active flex items-center justify-center shrink-0">
              {current.kind === 'strings' ? <KeyRound className="h-4 w-4 text-white" /> : <FileArchive className="h-4 w-4 text-white" />}
            </div>
            <div className="min-w-0 flex-1">
              <div className="text-xs font-mono font-semibold text-white truncate">{current.filename}</div>
              <div className="text-[10.5px] text-rose-100/55">{artifacts.length > 1 ? `${artifacts.length} файла в пакете` : 'Готов к скачиванию'}</div>
            </div>
          </div>
        ) : null}
      </div>

      <div className="space-y-1.5">
        <button
          type="button"
          disabled={Boolean(busyMode)}
          onClick={() => handleAction('both')}
          className="w-full liquid-btn-primary rounded-xl px-3.5 py-2.5 text-xs sm:text-[13px] min-h-[42px] inline-flex items-center justify-center gap-2 whitespace-nowrap"
        >
          {busyMode === 'both' ? <Loader2 className="h-4 w-4 animate-spin" /> : doneMode === 'both' ? <Check className="h-4 w-4 text-emerald-200" /> : <Sparkles className="h-3.5 w-3.5" />}
          {doneMode === 'both' ? 'Скачано и отправлено' : 'Скачать и отправить в чат'}
        </button>
        <div className="grid grid-cols-2 gap-1.5">
          <button
            type="button"
            disabled={Boolean(busyMode)}
            onClick={() => handleAction('download')}
            className="liquid-btn-ghost rounded-xl px-2.5 py-2 text-[11.5px] font-semibold min-h-[38px] inline-flex items-center justify-center gap-1.5 whitespace-nowrap"
          >
            {busyMode === 'download' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : doneMode === 'download' ? <Check className="h-3.5 w-3.5 text-emerald-300" /> : <Download className="h-3.5 w-3.5" />}
            {doneMode === 'download' ? 'Скачано' : 'В MiniApp'}
          </button>
          <button
            type="button"
            disabled={Boolean(busyMode)}
            onClick={() => handleAction('chat')}
            className="liquid-btn-ghost rounded-xl px-2.5 py-2 text-[11.5px] font-semibold min-h-[38px] inline-flex items-center justify-center gap-1.5 whitespace-nowrap"
          >
            {busyMode === 'chat' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : doneMode === 'chat' ? <Check className="h-3.5 w-3.5 text-emerald-300" /> : <Send className="h-3.5 w-3.5" />}
            {doneMode === 'chat' ? 'Отправлено' : 'В чат бота'}
          </button>
        </div>
      </div>

      <div className="pt-1.5 border-t border-white/[0.08] flex items-center justify-between gap-2">
        <span className="text-[10.5px] text-rose-100/50">Готов к следующему файлу</span>
        <button
          type="button"
          onClick={onReset}
          className="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-200 hover:text-white min-h-[28px] px-1.5 -mr-1.5"
        >
          <RotateCcw className="h-3 w-3" />
          Создать ещё
        </button>
      </div>
    </section>
  );
};

const ArtifactOutputs: React.FC<{
  title: string;
  subtitle?: string;
  artifacts: GeneratedArtifact[];
  strings?: AuthStringsPayload | null;
  onNotice?: (message: string) => void;
  onError?: (message: string) => void;
}> = ({ title, subtitle, artifacts, strings, onNotice, onError }) => {
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [downloadingToken, setDownloadingToken] = useState<string | null>(null);
  const [downloadingZip, setDownloadingZip] = useState(false);
  const [sendingToken, setSendingToken] = useState<string | null>(null);
  const [sentTokens, setSentTokens] = useState<Record<string, boolean>>({});

  const handleCopy = async (key: string, value: string) => {
    const ok = await copyToClipboard(value);
    if (ok) {
      setCopiedKey(key);
      window.setTimeout(() => setCopiedKey((prev) => (prev === key ? null : prev)), 1800);
    } else {
      onError?.('Не удалось скопировать в буфер обмена.');
    }
  };

  const handleDownload = async (art: GeneratedArtifact) => {
    setDownloadingToken(art.token);
    try {
      await downloadAuthenticatedFile(`/api/webapp/download/${encodeURIComponent(art.token)}`, art.filename);
      hapticNotify('success');
      onNotice?.(`Файл ${art.filename} сохранён.`);
    } catch (err) {
      hapticNotify('error');
      onError?.(err instanceof Error ? err.message : 'Не удалось скачать файл.');
    } finally {
      setDownloadingToken(null);
    }
  };

  const handleDownloadZip = async () => {
    if (artifacts.length === 0) return;
    setDownloadingZip(true);
    try {
      const firstBase = artifacts[0]?.filename.replace(/\.[^.]+$/, '') || 'session';
      await downloadArtifactsZip(
        artifacts.map((a) => a.token),
        `${firstBase}_pack.zip`
      );
      hapticNotify('success');
      onNotice?.('Архив со всеми файлами скачан.');
    } catch (err) {
      hapticNotify('error');
      onError?.(err instanceof Error ? err.message : 'Не удалось скачать архив.');
    } finally {
      setDownloadingZip(false);
    }
  };

  const handleSendToChat = async (art: GeneratedArtifact) => {
    setSendingToken(art.token);
    try {
      await apiFetch<{ ok: boolean }>('/api/webapp/send-to-chat', {
        method: 'POST',
        body: JSON.stringify({ token: art.token }),
      });
      setSentTokens((prev) => ({ ...prev, [art.token]: true }));
      hapticNotify('success');
      onNotice?.(`Файл ${art.filename} отправлен в чат бота.`);
    } catch (err) {
      hapticNotify('error');
      onError?.(err instanceof Error ? err.message : 'Не удалось отправить файл в чат.');
    } finally {
      setSendingToken(null);
    }
  };

  const handleSendAllToChat = async () => {
    if (artifacts.length === 0) return;
    setSendingToken('__all__');
    try {
      await apiFetch<{ ok: boolean }>('/api/webapp/send-to-chat', {
        method: 'POST',
        body: JSON.stringify({ tokens: artifacts.map((a) => a.token) }),
      });
      const next: Record<string, boolean> = {};
      for (const a of artifacts) next[a.token] = true;
      setSentTokens((prev) => ({ ...prev, ...next }));
      hapticNotify('success');
      onNotice?.('Все файлы отправлены в чат с ботом.');
    } catch (err) {
      hapticNotify('error');
      onError?.(err instanceof Error ? err.message : 'Не удалось отправить файлы в чат.');
    } finally {
      setSendingToken(null);
    }
  };

  const renderIcon = (kind: GeneratedArtifact['kind']) => {
    if (kind === 'tdata' || kind === 'archive') {
      return <FileArchive className="h-4 w-4 text-sky-400 shrink-0" />;
    }
    if (kind === 'strings') {
      return <KeyRound className="h-4 w-4 text-sky-400 shrink-0" />;
    }
    return <FileCode2 className="h-4 w-4 text-slate-300 shrink-0" />;
  };

  const allSentToChat = artifacts.length > 0 && artifacts.every((a) => sentTokens[a.token]);

  return (
    <div className="liquid-glass rounded-2xl p-4 sm:p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.08] pb-3">
        <div>
          <h3 className="font-display text-base font-semibold text-white">{title}</h3>
          {subtitle ? <p className="text-xs text-slate-400 mt-0.5 font-mono">{subtitle}</p> : null}
        </div>
        {artifacts.length > 0 ? (
          <div className="flex flex-wrap items-center gap-2">
            {artifacts.length > 1 ? (
              <button
                type="button"
                onClick={handleDownloadZip}
                disabled={downloadingZip}
                className="liquid-btn-primary rounded-xl px-3.5 py-2 text-xs font-medium inline-flex items-center gap-2 min-h-[40px] whitespace-nowrap"
              >
                {downloadingZip ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <FileArchive className="h-3.5 w-3.5" />
                )}
                Скачать архивом (.zip)
              </button>
            ) : null}
            <button
              type="button"
              onClick={handleSendAllToChat}
              disabled={sendingToken !== null}
              className={`rounded-xl px-3.5 py-2 text-xs font-medium inline-flex items-center gap-2 min-h-[40px] whitespace-nowrap ${
                allSentToChat ? 'liquid-btn-ghost text-emerald-300' : 'liquid-tile-active text-white hover:opacity-95'
              }`}
            >
              {sendingToken === '__all__' ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : allSentToChat ? (
                <Check className="h-3.5 w-3.5 text-emerald-400" />
              ) : (
                <Send className="h-3.5 w-3.5 text-sky-400" />
              )}
              {allSentToChat
                ? artifacts.length > 1
                  ? 'Всё отправлено в чат'
                  : 'Отправлено в чат'
                : artifacts.length > 1
                  ? 'Отправить всё в чат'
                  : 'Отправить в чат'}
            </button>
          </div>
        ) : null}
      </div>

      {strings ? (
        <div className="space-y-3">
          <div className="liquid-tile rounded-xl p-3.5 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] uppercase tracking-[0.08em] text-slate-400 font-medium">
                Telethon StringSession
              </span>
              <button
                type="button"
                onClick={() => handleCopy('telethon', strings.telethon)}
                className="liquid-btn-ghost rounded-lg px-2.5 py-1.5 text-xs inline-flex items-center gap-1.5 whitespace-nowrap"
              >
                {copiedKey === 'telethon' ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-emerald-400" />
                    Скопировано
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5 text-slate-300" />
                    Копировать
                  </>
                )}
              </button>
            </div>
            <div className="font-mono text-xs text-slate-200 break-all bg-black/50 border border-white/[0.06] rounded-lg p-2.5 select-all">
              {strings.telethon}
            </div>
          </div>

          {strings.pyrogram ? (
            <div className="liquid-tile rounded-xl p-3.5 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[11px] uppercase tracking-[0.08em] text-slate-400 font-medium">
                  Pyrogram v2 StringSession
                </span>
                <button
                  type="button"
                  onClick={() => handleCopy('pyrogram', strings.pyrogram!)}
                  className="liquid-btn-ghost rounded-lg px-2.5 py-1.5 text-xs inline-flex items-center gap-1.5 whitespace-nowrap"
                >
                  {copiedKey === 'pyrogram' ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-emerald-400" />
                      Скопировано
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5 text-slate-300" />
                      Копировать
                    </>
                  )}
                </button>
              </div>
              <div className="font-mono text-xs text-slate-200 break-all bg-black/50 border border-white/[0.06] rounded-lg p-2.5 select-all">
                {strings.pyrogram}
              </div>
            </div>
          ) : null}

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 text-xs font-mono">
            {strings.api_id ? (
              <div className="liquid-tile rounded-xl px-3 py-2">
                <div className="text-[10px] uppercase tracking-[0.08em] text-slate-500">API ID</div>
                <div className="text-slate-200 mt-0.5 tabular-nums">{strings.api_id}</div>
              </div>
            ) : null}
            {strings.user_id ? (
              <div className="liquid-tile rounded-xl px-3 py-2">
                <div className="text-[10px] uppercase tracking-[0.08em] text-slate-500">User ID</div>
                <div className="text-slate-200 mt-0.5 tabular-nums">{strings.user_id}</div>
              </div>
            ) : null}
            {strings.two_fa ? (
              <button
                type="button"
                onClick={() => handleCopy('2fa', strings.two_fa!)}
                className="liquid-tile rounded-xl px-3 py-2 text-left"
              >
                <div className="text-[10px] uppercase tracking-[0.08em] text-slate-500 flex items-center justify-between">
                  <span>2FA</span>
                  {copiedKey === '2fa' ? (
                    <Check className="h-3 w-3 text-emerald-400" />
                  ) : (
                    <Copy className="h-3 w-3 text-slate-400" />
                  )}
                </div>
                <div className="text-slate-200 mt-0.5 truncate">{strings.two_fa}</div>
              </button>
            ) : null}
          </div>
        </div>
      ) : null}

      {artifacts.length > 0 ? (
        <div className="space-y-2">
          {artifacts.map((art) => (
            <div
              key={art.token}
              className="liquid-tile rounded-xl px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2.5"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                {renderIcon(art.kind)}
                <div className="min-w-0">
                  <div className="text-sm font-medium text-white font-mono truncate">{art.filename}</div>
                  <div className="text-xs text-slate-400 tabular-nums">{formatBytes(art.size_bytes)}</div>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => handleDownload(art)}
                  disabled={downloadingToken === art.token}
                  className="liquid-btn-primary rounded-xl px-3 py-2 text-xs inline-flex items-center gap-1.5 min-h-[40px] whitespace-nowrap"
                >
                  {downloadingToken === art.token ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Download className="h-3.5 w-3.5" />
                  )}
                  Скачать
                </button>
                <button
                  type="button"
                  onClick={() => handleSendToChat(art)}
                  disabled={sendingToken === art.token || sendingToken === '__all__'}
                  className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs inline-flex items-center gap-1.5 min-h-[40px] whitespace-nowrap"
                >
                  {sendingToken === art.token ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : sentTokens[art.token] ? (
                    <Check className="h-3.5 w-3.5 text-emerald-400" />
                  ) : (
                    <Send className="h-3.5 w-3.5 text-sky-400" />
                  )}
                  {sentTokens[art.token] ? 'В чате' : 'В чат'}
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
};

// ============================================================================
// TAB 1: SESSION STUDIO
// ============================================================================

const FORMAT_OPTIONS: {
  id: OutputFormat;
  title: string;
  desc: string;
  icon: React.ComponentType<{ className?: string }>;
}[] = [
  { id: 'tdata', title: 'TData Desktop', desc: 'ZIP-архив для Telegram Desktop', icon: FolderOpen },
  { id: 'session', title: '.session + .json', desc: 'Пара Telethon SQLite и метаданных', icon: FileCode2 },
  { id: 'string', title: 'StringSession', desc: 'Строки Telethon + Pyrogram v2', icon: KeyRound },
  { id: 'both', title: 'Все форматы', desc: 'Полный комплект в одном архиве', icon: Archive },
];

const SessionStudioTab: React.FC<{
  access: AccessSummary;
  uiSettings: UiSettings;
  autosettings: UserAutosettings;
  onAutosettingsUpdate: (next: UserAutosettings) => void;
  proxy: ProxySummary;
  onProxyUpdate: (proxy: ProxySummary) => void;
  onOpenProxyTab: () => void;
  onAccessUpdate: (access: AccessSummary, options?: { preserveView?: boolean }) => void;
  onCleaningStateChange: (job: ClearJobState | null) => void;
  starsOffer: StarsOffer;
  buyingAddonKey?: string | null;
  onBuyAddon: (featureKey: AddonFeatureKey, mode: 'unlimited' | 'unit' | 'pkg', packageId?: string) => void;
  leaderboard: LeaderboardState | null;
  leaderboardBusy?: boolean;
  onToggleLeaderboardVisibility: () => void;
  onRefreshLeaderboard: () => void;
  previewDemoSignal?: number;
  onNotice: (message: string) => void;
  onError: (message: string) => void;
}> = ({
  access,
  uiSettings,
  autosettings,
  onAutosettingsUpdate,
  proxy,
  onProxyUpdate,
  onOpenProxyTab,
  onAccessUpdate,
  onCleaningStateChange,
  starsOffer,
  buyingAddonKey = null,
  onBuyAddon,
  leaderboard,
  leaderboardBusy = false,
  onToggleLeaderboardVisibility,
  onRefreshLeaderboard,
  previewDemoSignal = 0,
  onNotice,
  onError,
}) => {
  const [format, setFormat] = useState<OutputFormat>('tdata');
  const [sessionPack, setSessionPack] = useState<SessionPackMode>('separate');
  const [loginMethod, setLoginMethod] = useState<'phone' | 'qr'>('phone');
  const [clearAccount, setClearAccount] = useState(false);
  const [autoPasskey, setAutoPasskey] = useState(false);
  const [openBuyAddon, setOpenBuyAddon] = useState<AddonFeatureKey | null>(null);
  const profile: ApiProfile = 'desktop';

  const [twoFaMode, setTwoFaMode] = useState<TwoFaActionMode>(autosettings.two_fa_mode ?? 'none');
  const [twoFaSetPassword, setTwoFaSetPassword] = useState('');
  const [twoFaDisablePassword, setTwoFaDisablePassword] = useState('');
  const [twoFaHint, setTwoFaHint] = useState(autosettings.two_fa_hint ?? '');
  const [privacyNobody, setPrivacyNobody] = useState(Boolean(autosettings.privacy_nobody));
  const [showSetPwd, setShowSetPwd] = useState(false);
  const [showDisablePwd, setShowDisablePwd] = useState(false);
  const [savingAutoPwd, setSavingAutoPwd] = useState(false);
  const [autosetupExpanded, setAutosetupExpanded] = useState(false);
  const [clearAnimKey, setClearAnimKey] = useState(0);
  const [passkeyAnimKey, setPasskeyAnimKey] = useState(0);
  const [autoAnimKey, setAutoAnimKey] = useState(0);
  const [modalRgbOverride, setModalRgbOverride] = useState<RgbMode | null>(null);
  const lastAutoSyncRef = useRef<number | null | undefined>(undefined);

  const [phone, setPhone] = useState('');
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');

  const [stage, setStage] = useState<
    'setup' | 'proxy_check' | 'proxy_missing' | 'proxy_risk_confirm' | 'code' | 'qr' | 'password' | 'cleaning' | 'done'
  >('setup');
  const [proxyCheckInfo, setProxyCheckInfo] = useState<{
    phone: string;
    countryCode: string;
    countryName: string;
    countryGenitive: string;
    currentProxyLabel: string;
  } | null>(null);
  const [codeInfo, setCodeInfo] = useState<{
    phone: string;
    profile: ApiProfile;
    codeType: string;
    deliveryNote: string | null;
    hasNextType: boolean;
    isSms: boolean;
  } | null>(null);
  const [passwordHint, setPasswordHint] = useState<string | null>(null);

  const [qrState, setQrState] = useState<QrStatusResponse | null>(null);
  const [clearJob, setClearJob] = useState<ClearJobState | null>(null);
  const [doneResult, setDoneResult] = useState<AuthDonePayload | null>(null);
  const [sendingFooterChat, setSendingFooterChat] = useState(false);
  const [sentFooterChat, setSentFooterChat] = useState(false);
  const [busy, setBusy] = useState(false);
  const [lastAttemptPhone, setLastAttemptPhone] = useState('');
  const [setupFailed, setSetupFailed] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);
  const [reportComment, setReportComment] = useState('');
  const [reportBusy, setReportBusy] = useState(false);
  const [reportSentId, setReportSentId] = useState<number | null>(null);

  const inTelegram = isInsideTelegram();
  const clearUnlimited = Boolean(access.is_owner || access.clear_unlimited);
  const clearQuota = Number(access.clear_quota ?? 0);
  const hasClearAccess = Boolean(access.is_owner || clearUnlimited || clearQuota > 0 || access.clear_access);
  const autosetupUnlimited = Boolean(access.is_owner || access.autosetup_unlimited);
  const autosetupQuota = Number(access.autosetup_quota ?? 0);
  const hasAutosetupAccess = Boolean(
    access.is_owner || autosetupUnlimited || autosetupQuota > 0 || access.autosetup_access
  );
  const passkeyUnlimited = Boolean(access.is_owner || access.passkey_unlimited);
  const passkeyQuota = Number(access.passkey_quota ?? 0);
  const hasPasskeyEligible = Boolean(access.is_owner || access.passkey_eligible || passkeyUnlimited || passkeyQuota > 0);
  const passkeySlotsLimit = access.is_owner ? 999 : Number(access.passkey_slots ?? 0);
  const passkeySlotsUsed = Number(access.passkey_used ?? 0);
  const passkeySlotsRemaining = access.is_owner
    ? 999
    : passkeyUnlimited
      ? Number(access.passkey_slots_remaining ?? Math.max(0, passkeySlotsLimit - passkeySlotsUsed))
      : passkeyQuota;
  const activeAutoPasskey = Boolean(autoPasskey && hasPasskeyEligible && passkeySlotsRemaining > 0);
  const addonsPricing = starsOffer.addons ?? DEFAULT_ADDONS_PRICING;
  const canBuyAddon = (key: AddonFeatureKey): boolean => {
    const cfg = addonsPricing[key];
    if (!cfg || !cfg.enabled) return false;
    return Boolean(
      cfg.unlimited_enabled ||
        cfg.unit_enabled ||
        (cfg.packages && cfg.packages.some((p) => p.enabled))
    );
  };
  const activeRgbMode: RgbMode = modalRgbOverride ?? uiSettings.clear_rgb_mode ?? 'custom';
  const isRainbow = activeRgbMode === 'rainbow';
  const isGradient = activeRgbMode === 'gradient';

  useEffect(() => {
    if (lastAutoSyncRef.current === autosettings.updated_at && lastAutoSyncRef.current !== undefined) {
      return;
    }
    lastAutoSyncRef.current = autosettings.updated_at ?? null;
    setTwoFaMode(autosettings.two_fa_mode ?? 'none');
    setTwoFaHint(autosettings.two_fa_hint ?? '');
    setPrivacyNobody(Boolean(autosettings.privacy_nobody));
    const savedList = autosettings.saved_2fa_passwords ?? [];
    if (autosettings.selected_set_password_id) {
      const foundSet = savedList.find((p) => p.id === autosettings.selected_set_password_id);
      if (foundSet) setTwoFaSetPassword(foundSet.password);
    }
    if (autosettings.selected_disable_password_id) {
      const foundDis = savedList.find((p) => p.id === autosettings.selected_disable_password_id);
      if (foundDis) setTwoFaDisablePassword(foundDis.password);
    }
  }, [autosettings]);

  const buildAutosetupPayload = useCallback((): AutosetupPayload => {
    if (!hasAutosetupAccess) {
      return {
        two_fa_mode: 'none',
        two_fa_password: '',
        two_fa_hint: '',
        privacy_nobody: false,
      };
    }
    const pwd =
      twoFaMode === 'set'
        ? twoFaSetPassword
        : twoFaMode === 'disable'
          ? twoFaDisablePassword
          : '';
    return {
      two_fa_mode: twoFaMode,
      two_fa_password: pwd,
      two_fa_hint: twoFaHint.trim(),
      privacy_nobody: privacyNobody,
    };
  }, [hasAutosetupAccess, twoFaMode, twoFaSetPassword, twoFaDisablePassword, twoFaHint, privacyNobody]);

  const persistAutosettingsPatch = useCallback(
    async (patch: Record<string, unknown>) => {
      if (!inTelegram || !hasAutosetupAccess) return;
      try {
        const res = await apiFetch<{ ok: boolean; autosettings: UserAutosettings }>(
          '/api/webapp/autosettings/save',
          {
            method: 'POST',
            body: JSON.stringify(patch),
          }
        );
        if (res.autosettings) {
          lastAutoSyncRef.current = res.autosettings.updated_at ?? null;
          onAutosettingsUpdate(res.autosettings);
        }
      } catch {
        // Ignore silent auto-save errors; user still submits with login request
      }
    },
    [inTelegram, hasAutosetupAccess, onAutosettingsUpdate]
  );

  const isAutosetupActive = hasAutosetupAccess && (twoFaMode !== 'none' || privacyNobody);

  const handleToggleClearAccount = () => {
    hapticImpact('light');
    if (!hasClearAccess) {
      if (canBuyAddon('clear')) {
        setOpenBuyAddon((prev) => (prev === 'clear' ? null : 'clear'));
      } else {
        onNotice('Доступ к очистке аккаунта сейчас выдаётся только администратором.');
      }
      return;
    }
    setClearAnimKey((k) => k + 1);
    setClearAccount((prev) => !prev);
  };

  const handleToggleAutoPasskey = () => {
    hapticImpact('light');
    if (!hasPasskeyEligible || passkeySlotsRemaining <= 0) {
      if (canBuyAddon('passkey')) {
        setOpenBuyAddon((prev) => (prev === 'passkey' ? null : 'passkey'));
      } else {
        onError(
          access.passkey_denial_reason ||
            'Доступ к Passkey не активирован или закончился лимит. Обратитесь к администратору.'
        );
      }
      return;
    }
    setPasskeyAnimKey((k) => k + 1);
    setAutoPasskey((prev) => !prev);
  };

  const handleToggleAutosetupMaster = () => {
    hapticImpact('light');
    if (!hasAutosetupAccess) {
      if (canBuyAddon('autosetup')) {
        setOpenBuyAddon((prev) => (prev === 'autosetup' ? null : 'autosetup'));
      } else {
        setAutosetupExpanded(true);
      }
      return;
    }
    setAutoAnimKey((k) => k + 1);
    if (isAutosetupActive) {
      setTwoFaMode('none');
      setPrivacyNobody(false);
      setAutosetupExpanded(false);
      void persistAutosettingsPatch({ two_fa_mode: 'none', privacy_nobody: false });
    } else {
      setPrivacyNobody(true);
      setAutosetupExpanded(true);
      void persistAutosettingsPatch({ privacy_nobody: true });
    }
  };

  const handleChangeTwoFaMode = (nextMode: TwoFaActionMode) => {
    if (!hasAutosetupAccess) return;
    hapticImpact('light');
    setAutoAnimKey((k) => k + 1);
    setTwoFaMode(nextMode);
    void persistAutosettingsPatch({ two_fa_mode: nextMode });
  };

  const handleTogglePrivacyNobody = () => {
    if (!hasAutosetupAccess) return;
    hapticImpact('light');
    setAutoAnimKey((k) => k + 1);
    setPrivacyNobody((prev) => {
      const next = !prev;
      void persistAutosettingsPatch({ privacy_nobody: next });
      return next;
    });
  };

  const handleSaveAutoPassword = async (targetMode: 'set' | 'disable') => {
    if (!hasAutosetupAccess) {
      onError('Автонастройка входа не активирована.');
      return;
    }
    const pwdVal = (targetMode === 'set' ? twoFaSetPassword : twoFaDisablePassword).trim();
    if (!pwdVal) {
      onError('Введите пароль 2FA, чтобы сохранить его в базу данных.');
      return;
    }
    if (!inTelegram) {
      const nextEntry: Saved2faPassword = {
        id: `prev-${Date.now()}`,
        password: pwdVal,
        label: twoFaHint.trim() || 'Превью',
        created_at: Date.now() / 1000,
        last_used_at: Date.now() / 1000,
      };
      onAutosettingsUpdate({
        ...autosettings,
        two_fa_mode: targetMode,
        saved_2fa_passwords: [
          nextEntry,
          ...autosettings.saved_2fa_passwords.filter((p) => p.password !== pwdVal),
        ],
        selected_set_password_id: targetMode === 'set' ? nextEntry.id : autosettings.selected_set_password_id,
        selected_disable_password_id:
          targetMode === 'disable' ? nextEntry.id : autosettings.selected_disable_password_id,
        updated_at: Date.now(),
      });
      onNotice('Пароль 2FA добавлен в предпросмотр.');
      return;
    }
    setSavingAutoPwd(true);
    try {
      const res = await apiFetch<{ ok: boolean; autosettings: UserAutosettings }>(
        '/api/webapp/autosettings/passwords/save',
        {
          method: 'POST',
          body: JSON.stringify({
            password: pwdVal,
            target_mode: targetMode,
          }),
        }
      );
      if (res.autosettings) {
        lastAutoSyncRef.current = res.autosettings.updated_at ?? null;
        onAutosettingsUpdate(res.autosettings);
      }
      hapticNotify('success');
      onNotice('Пароль 2FA сохранён в вашей базе данных.');
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось сохранить пароль 2FA.');
    } finally {
      setSavingAutoPwd(false);
    }
  };

  const handleSelectSavedPassword = (entry: Saved2faPassword, targetMode: 'set' | 'disable') => {
    if (!hasAutosetupAccess) return;
    hapticImpact('light');
    if (targetMode === 'set') {
      setTwoFaSetPassword(entry.password);
      void persistAutosettingsPatch({ two_fa_mode: 'set', selected_set_password_id: entry.id });
    } else {
      setTwoFaDisablePassword(entry.password);
      void persistAutosettingsPatch({ two_fa_mode: 'disable', selected_disable_password_id: entry.id });
    }
  };

  const handleDeleteSavedPassword = async (pwdId: string) => {
    if (!hasAutosetupAccess) return;
    if (!inTelegram) {
      onAutosettingsUpdate({
        ...autosettings,
        saved_2fa_passwords: autosettings.saved_2fa_passwords.filter((p) => p.id !== pwdId),
        updated_at: Date.now(),
      });
      return;
    }
    try {
      const res = await apiFetch<{ ok: boolean; autosettings: UserAutosettings }>(
        '/api/webapp/autosettings/passwords/delete',
        {
          method: 'POST',
          body: JSON.stringify({ id: pwdId }),
        }
      );
      if (res.autosettings) {
        lastAutoSyncRef.current = res.autosettings.updated_at ?? null;
        onAutosettingsUpdate(res.autosettings);
      }
      hapticImpact('light');
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Не удалось удалить пароль.');
    }
  };

  const completeDoneFlow = useCallback(
    (res: AuthDonePayload) => {
      setDoneResult(res);
      setSentFooterChat(false);
      onAccessUpdate(res.access, { preserveView: true });
      setClearJob(null);
      onCleaningStateChange(null);
      setStage('done');
      if (res.clear_denied_message) {
        hapticNotify('warning');
        onError(res.clear_denied_message);
      } else {
        hapticNotify('success');
      }
      if (res.notice) onNotice(res.notice);
    },
    [onAccessUpdate, onCleaningStateChange, onError, onNotice]
  );

  const handleConfirmJobModalOk = () => {
    hapticImpact('medium');
    if (clearJob?.status === 'done' && clearJob.result) {
      completeDoneFlow(clearJob.result);
      return;
    }
    setClearJob(null);
    onCleaningStateChange(null);
    setStage('setup');
  };

  useEffect(() => {
    return () => {
      onCleaningStateChange(null);
    };
  }, [onCleaningStateChange]);

  useEffect(() => {
    if (stage !== 'qr') return;
    let active = true;
    const poll = async () => {
      try {
        const res = await apiFetch<QrStatusResponse>('/api/webapp/auth/qr/status');
        if (!active) return;
        setQrState(res);

        if (res.state === 'password') {
          setPasswordHint(res.hint ?? null);
          setStage('password');
          hapticNotify('warning');
        } else if (res.state === 'cleaning' && res.clear_job) {
          setClearJob(res.clear_job);
          onCleaningStateChange(res.clear_job);
          setStage('cleaning');
        } else if (res.state === 'done' && res.result) {
          if (res.clear_job) {
            setClearJob(res.clear_job);
            onCleaningStateChange(res.clear_job);
            setStage('cleaning');
            hapticNotify('success');
          } else {
            completeDoneFlow(res.result);
          }
        } else if (res.state === 'error' && res.error) {
          onError(res.error);
        }
      } catch (err) {
        if (!active) return;
        onError(err instanceof Error ? err.message : 'Ошибка проверки QR-сессии.');
      }
    };

    const timer = window.setInterval(poll, 2000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [stage, completeDoneFlow, onCleaningStateChange, onError]);

  useEffect(() => {
    if (!inTelegram) return;
    if (stage !== 'cleaning') return;
    if (clearJob?.status === 'done' || clearJob?.status === 'error') return;
    let active = true;
    const pollClear = async () => {
      try {
        const job = await apiFetch<ClearJobState>('/api/webapp/auth/clear-status');
        if (!active) return;
        setClearJob(job);
        onCleaningStateChange(job);

        if (job.status === 'done') {
          hapticNotify('success');
        } else if (job.status === 'error') {
          hapticNotify('error');
          onError(job.error || 'Ошибка обработки аккаунта.');
        }
      } catch (err) {
        if (!active) return;
        setClearJob(null);
        onCleaningStateChange(null);
        setStage('setup');
        onError(err instanceof Error ? err.message : 'Не удалось получить статус обработки.');
      }
    };

    const timer = window.setInterval(pollClear, 550);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [inTelegram, stage, clearJob?.status, onCleaningStateChange, onError]);

  useEffect(() => {
    if (inTelegram || previewDemoSignal <= 0) return;
    const runningJob: ClearJobState = {
      job_id: 'preview-demo',
      user_id: 7965947895,
      is_qr: false,
      mode: 'clear_and_autosetup',
      status: 'running',
      percent: 58,
      current_step: 'Применение 2FA и приватности «Никто»',
      steps: [
        { id: 'chats', label: 'Очистка чатов и диалогов', status: 'done', detail: 'Удалено 18 из 18' },
        { id: 'contacts', label: 'Очистка контактов и ЧС', status: 'done', detail: '24 контакта · 3 ЧС' },
        { id: 'autosetup', label: 'Автонастройка 2FA и «Никто»', status: 'active', detail: 'Обновление 6/8 разделов' },
        { id: 'build', label: 'Сборка файлов аккаунта', status: 'pending', detail: '' },
      ],
      summary: { chats_deleted: 18, chats_total: 18, contacts_deleted: 24, unblocked: 3 },
      autosetup_summary: {
        two_fa_action: 'set',
        two_fa_ok: true,
        two_fa_detail: 'Установлен пароль 2FA (WorkPass2026)',
        privacy_enabled: true,
        privacy_ok: null,
        privacy_updated: 6,
        privacy_total: 8,
        privacy_detail: '6/8 разделов',
      },
    };
    setClearJob(runningJob);
    onCleaningStateChange(runningJob);
    setStage('cleaning');

    const t = window.setTimeout(() => {
      const doneJob: ClearJobState = {
        ...runningJob,
        status: 'done',
        percent: 100,
        current_step: 'Готово',
        steps: runningJob.steps.map((s) =>
          s.id === 'autosetup'
            ? { ...s, status: 'done', detail: '2FA задан · 8/8 «Никто»' }
            : s.id === 'build'
              ? { ...s, status: 'done', detail: 'TData + .session собраны' }
              : s
        ),
        autosetup_summary: {
          two_fa_action: 'set',
          two_fa_ok: true,
          two_fa_detail: 'Пароль 2FA успешно установлен',
          privacy_enabled: true,
          privacy_ok: true,
          privacy_updated: 8,
          privacy_total: 8,
          privacy_detail: 'Все 8 разделов скрыты («Никто»)',
        },
        result: null,
      };
      setClearJob(doneJob);
      onCleaningStateChange(doneJob);
    }, 1700);

    return () => window.clearTimeout(t);
  }, [inTelegram, previewDemoSignal, onCleaningStateChange]);

  const resetFlow = async (cancelServer = true) => {
    if (cancelServer && inTelegram) {
      try {
        await apiFetch('/api/webapp/auth/cancel', { method: 'POST' });
      } catch {
        // Ignore cleanup failures
      }
    }
    setStage('setup');
    setCode('');
    setPassword('');
    setCodeInfo(null);
    setProxyCheckInfo(null);
    setPasswordHint(null);
    setQrState(null);
    setClearJob(null);
    onCleaningStateChange(null);
    setDoneResult(null);
    setSentFooterChat(false);
    setSetupFailed(false);
    setReportOpen(false);
    setReportComment('');
    setReportSentId(null);
  };

  const handleSubmitErrorReport = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!inTelegram) {
      onError('Откройте Mini App через Telegram-бота, чтобы отправить отчёт.');
      return;
    }
    setReportBusy(true);
    try {
      const targetPhone = codeInfo?.phone || lastAttemptPhone || phone.trim();
      const res = await apiFetch<{ ok: boolean; report_id: number }>('/api/webapp/auth/report-issue', {
        method: 'POST',
        body: JSON.stringify({
          phone: targetPhone || undefined,
          comment: reportComment.trim(),
          code_type: codeInfo?.codeType || undefined,
          issue_type: stage === 'code' ? 'code_not_received' : 'send_code_failed',
        }),
      });
      setReportSentId(res.report_id);
      setReportOpen(false);
      setReportComment('');
      hapticNotify('success');
      onNotice(`Отчёт #${res.report_id} отправлен администратору вместе с логами консоли.`);
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось отправить сообщение об ошибке.');
    } finally {
      setReportBusy(false);
    }
  };

  const runStartPhone = async (proxyAction?: 'auto_country' | 'skip_check') => {
    if (!inTelegram) {
      onError('Откройте Mini App через Telegram-бота, чтобы выполнить авторизацию.');
      return;
    }
    const targetPhone = (proxyAction ? proxyCheckInfo?.phone || phone : phone).trim();
    if (!targetPhone) {
      onError('Введите номер телефона в международном формате.');
      return;
    }
    const autosetupPayload = buildAutosetupPayload();
    if (hasClearAccess && autosetupPayload.two_fa_mode === 'set' && !autosetupPayload.two_fa_password.trim()) {
      onError('Укажите пароль для установки 2FA в разделе «Автонастройка входа».');
      return;
    }

    setBusy(true);
    setSetupFailed(false);
    setReportSentId(null);
    setReportOpen(false);
    setLastAttemptPhone(targetPhone);
    try {
      const res = await apiFetch<AuthStepResponse>('/api/webapp/auth/send-code', {
        method: 'POST',
        body: JSON.stringify({
          phone: targetPhone,
          format,
          session_pack: sessionPack,
          profile,
          clear_account: clearAccount,
          auto_passkey: activeAutoPasskey,
          autosetup: autosetupPayload,
          supports_proxy_check: true,
          ...(proxyAction ? { proxy_action: proxyAction } : {}),
        }),
      });
      if (res.proxy) {
        onProxyUpdate(res.proxy);
      }

      if (res.stage === 'proxy_check') {
        setProxyCheckInfo({
          phone: res.phone ?? targetPhone,
          countryCode: res.country_code ?? '',
          countryName: res.country_name ?? 'страна номера',
          countryGenitive: res.country_genitive ?? res.country_name ?? 'страны номера',
          currentProxyLabel: res.current_proxy_label ?? 'Прямое подключение сервера',
        });
        setStage('proxy_check');
        hapticNotify('warning');
        return;
      }

      if (res.stage === 'proxy_missing') {
        setProxyCheckInfo({
          phone: res.phone ?? targetPhone,
          countryCode: res.country_code ?? '',
          countryName: res.country_name ?? 'страна номера',
          countryGenitive: res.country_genitive ?? res.country_name ?? 'страны номера',
          currentProxyLabel: res.current_proxy_label ?? 'Прямое подключение сервера',
        });
        setStage('proxy_missing');
        hapticNotify('warning');
        return;
      }

      if (res.stage === 'code') {
        hapticNotify('success');
        if (res.auto_connected_vpn) {
          onNotice(`Автоматически подключён ВПН: ${res.auto_connected_vpn}`);
        }
        setCodeInfo({
          phone: res.phone ?? targetPhone,
          profile: res.profile ?? profile,
          codeType: res.code_type || 'Сообщение в Telegram',
          deliveryNote: res.delivery_note ?? null,
          hasNextType: Boolean(res.has_next_type),
          isSms: Boolean(res.is_sms),
        });
        setStage('code');
      }
    } catch (err) {
      setSetupFailed(true);
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось отправить код.');
    } finally {
      setBusy(false);
    }
  };

  const handleStartPhone = async (e: React.FormEvent) => {
    e.preventDefault();
    await runStartPhone();
  };

  const handleResendSms = async () => {
    setBusy(true);
    try {
      const res = await apiFetch<AuthStepResponse>('/api/webapp/auth/resend-code', { method: 'POST' });
      setCodeInfo({
        phone: res.phone ?? codeInfo?.phone ?? phone,
        profile: res.profile ?? codeInfo?.profile ?? profile,
        codeType: res.code_type || 'SMS / повторный код',
        deliveryNote: res.delivery_note ?? null,
        hasNextType: Boolean(res.has_next_type),
        isSms: Boolean(res.is_sms),
      });
      hapticNotify('success');
      onNotice('Запрошен повторный способ доставки кода.');
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось запросить SMS.');
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitCode = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!code.trim()) {
      onError('Введите код подтверждения.');
      return;
    }

    setBusy(true);
    try {
      const res = await apiFetch<AuthStepResponse>('/api/webapp/auth/sign-in', {
        method: 'POST',
        body: JSON.stringify({
          code: code.trim(),
          session_pack: sessionPack,
          clear_account: clearAccount,
          auto_passkey: activeAutoPasskey,
          autosetup: buildAutosetupPayload(),
        }),
      });

      if (res.stage === 'password') {
        setPasswordHint(res.hint ?? null);
        setStage('password');
        hapticNotify('warning');
      } else if (res.stage === 'cleaning' && res.clear_job) {
        setClearJob(res.clear_job);
        onCleaningStateChange(res.clear_job);
        setStage('cleaning');
        hapticImpact('medium');
      } else if (res.stage === 'done' && res.result) {
        completeDoneFlow(res.result);
      }
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Ошибка проверки кода.');
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!password) {
      onError('Введите облачный пароль 2FA.');
      return;
    }

    setBusy(true);
    try {
      const res = await apiFetch<AuthStepResponse>('/api/webapp/auth/sign-in', {
        method: 'POST',
        body: JSON.stringify({
          password,
          session_pack: sessionPack,
          clear_account: clearAccount,
          auto_passkey: activeAutoPasskey,
          autosetup: buildAutosetupPayload(),
        }),
      });

      if (res.stage === 'cleaning' && res.clear_job) {
        setClearJob(res.clear_job);
        onCleaningStateChange(res.clear_job);
        setStage('cleaning');
        hapticImpact('medium');
      } else if (res.stage === 'done' && res.result) {
        completeDoneFlow(res.result);
      }
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Неверный облачный пароль.');
    } finally {
      setBusy(false);
    }
  };

  const handleStartQr = async () => {
    if (!inTelegram) {
      onError('Откройте Mini App через Telegram-бота, чтобы создать QR-сессию.');
      return;
    }
    const autosetupPayload = buildAutosetupPayload();
    if (hasClearAccess && autosetupPayload.two_fa_mode === 'set' && !autosetupPayload.two_fa_password.trim()) {
      onError('Укажите пароль для установки 2FA в разделе «Автонастройка входа».');
      return;
    }

    setBusy(true);
    try {
      const res = await apiFetch<QrStatusResponse>('/api/webapp/auth/qr/start', {
        method: 'POST',
        body: JSON.stringify({
          format,
          session_pack: sessionPack,
          clear_account: clearAccount,
          auto_passkey: activeAutoPasskey,
          autosetup: autosetupPayload,
        }),
      });
      setQrState(res);
      setStage('qr');
      hapticImpact('medium');
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось сгенерировать QR-код.');
    } finally {
      setBusy(false);
    }
  };

  const handleSendDoneToChat = async () => {
    if (!doneResult || doneResult.artifacts.length === 0) return;
    setSendingFooterChat(true);
    try {
      await apiFetch<{ ok: boolean }>('/api/webapp/send-to-chat', {
        method: 'POST',
        body: JSON.stringify({ tokens: doneResult.artifacts.map((a) => a.token) }),
      });
      setSentFooterChat(true);
      hapticNotify('success');
      onNotice(
        doneResult.artifacts.length > 1
          ? 'Все созданные файлы отправлены в чат с ботом.'
          : 'Файл аккаунта отправлен в чат с ботом.'
      );
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось отправить файлы в чат.');
    } finally {
      setSendingFooterChat(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-lg sm:text-xl font-semibold text-white tracking-tight">
          Генератор сессий
        </h2>

        <button
          type="button"
          onClick={onOpenProxyTab}
          className="text-xs font-mono text-slate-300 hover:text-white inline-flex items-center gap-1.5 max-w-full transition"
        >
          <Globe className={`h-3.5 w-3.5 shrink-0 ${proxy.configured && proxy.enabled ? 'text-sky-400' : 'text-slate-500'}`} />
          <span className="truncate">
            {proxy.configured && proxy.enabled
              ? formatProxyShortLabel(proxy)
              : 'Подключить прокси'}
          </span>
        </button>
      </div>

      {stage === 'setup' ? (
        <>
        <DailyLeaderboardCard
          leaderboard={leaderboard}
          busy={leaderboardBusy}
          onToggleVisibility={onToggleLeaderboardVisibility}
          onRefresh={onRefreshLeaderboard}
        />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-5 liquid-glass rounded-2xl p-4 sm:p-5 space-y-3">
            <div className="text-xs font-medium text-slate-300">
              Формат результата
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              {FORMAT_OPTIONS.map((opt) => {
                const Icon = opt.icon;
                const selected = format === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => {
                      hapticImpact('light');
                      setFormat(opt.id);
                    }}
                    className={`rounded-2xl p-3.5 text-left transition min-h-[78px] flex flex-col justify-between ${
                      selected ? 'liquid-tile-active' : 'liquid-tile'
                    }`}
                  >
                    <Icon className={`h-4 w-4 ${selected ? 'text-sky-400' : 'text-slate-400'}`} />
                    <div className="mt-2.5">
                      <div className="text-xs sm:text-sm font-semibold text-white leading-tight">{opt.title}</div>
                      <div className="text-[11px] text-slate-400 mt-0.5 leading-snug">{opt.desc}</div>
                    </div>
                  </button>
                );
              })}
            </div>

            {format === 'session' ? (
              <div className="pt-1 border-t border-white/[0.08] space-y-2">
                <div className="text-[11px] font-medium text-slate-300">
                  Как выдать .session + .json
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      hapticImpact('light');
                      setSessionPack('separate');
                    }}
                    className={`rounded-xl px-3 py-2 text-xs font-medium inline-flex items-center justify-center gap-1.5 min-h-[42px] transition ${
                      sessionPack === 'separate' ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                    }`}
                  >
                    <FileCode2 className="h-3.5 w-3.5 text-sky-400 shrink-0" />
                    Отдельными файлами
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      hapticImpact('light');
                      setSessionPack('zip');
                    }}
                    className={`rounded-xl px-3 py-2 text-xs font-medium inline-flex items-center justify-center gap-1.5 min-h-[42px] transition ${
                      sessionPack === 'zip' ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                    }`}
                  >
                    <FileArchive className="h-3.5 w-3.5 text-sky-400 shrink-0" />
                    Упаковать в .zip
                  </button>
                </div>
              </div>
            ) : null}
          </div>

          <div className="lg:col-span-7 liquid-glass rounded-2xl p-4 sm:p-5 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-medium text-slate-300">
                Авторизация аккаунта
              </span>
              <div className="inline-flex rounded-xl bg-black/50 p-1 border border-white/[0.08]">
                <button
                  type="button"
                  onClick={() => {
                    hapticImpact('light');
                    setLoginMethod('phone');
                  }}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium inline-flex items-center gap-1.5 whitespace-nowrap transition ${
                    loginMethod === 'phone'
                      ? 'bg-white/12 text-white shadow-inner'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <Phone className="h-3.5 w-3.5" />
                  Телефон
                </button>
                <button
                  type="button"
                  onClick={() => {
                    hapticImpact('light');
                    setLoginMethod('qr');
                  }}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium inline-flex items-center gap-1.5 whitespace-nowrap transition ${
                    loginMethod === 'qr'
                      ? 'bg-white/12 text-white shadow-inner'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <QrCode className="h-3.5 w-3.5" />
                  QR-код
                </button>
              </div>
            </div>

            {loginMethod === 'phone' ? (
              <form onSubmit={handleStartPhone} className="space-y-3">
                <input
                  id="studio-phone"
                  type="tel"
                  inputMode="tel"
                  aria-label="Номер телефона Telegram"
                  placeholder="+43 664 1234567 или +7 999 1234567"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  className="liquid-input w-full rounded-xl px-3.5 py-3 text-sm font-mono min-h-[46px]"
                />

                <button
                  type="submit"
                  disabled={busy}
                  className="liquid-btn-primary w-full rounded-xl py-3 px-4 text-sm inline-flex items-center justify-center gap-2 min-h-[46px] whitespace-nowrap"
                >
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Phone className="h-4 w-4" />}
                  Отправить код
                </button>

                {setupFailed && lastAttemptPhone ? (
                  <div className="space-y-2 pt-1">
                    {reportSentId !== null ? (
                      <div className="rounded-xl px-3.5 py-2.5 text-xs bg-emerald-500/12 border border-emerald-500/30 text-emerald-200 flex items-center gap-2">
                        <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
                        <span>Отчёт #{reportSentId} с логами консоли отправлен в раздел «Ошибки».</span>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setReportOpen((prev) => !prev)}
                        className="liquid-btn-ghost w-full rounded-xl py-2.5 px-3 text-xs text-rose-200 inline-flex items-center justify-center gap-2 min-h-[40px]"
                      >
                        <Bug className="h-3.5 w-3.5 text-rose-400" />
                        {reportOpen ? 'Скрыть форму отчёта' : 'Ошибка отправки? Сообщить о проблеме'}
                      </button>
                    )}

                    {reportOpen && reportSentId === null ? (
                      <div className="liquid-tile rounded-xl p-3 space-y-2.5">
                        <div className="text-[11px] text-slate-300 leading-snug">
                          Логи консоли для <span className="font-mono text-white">{lastAttemptPhone}</span> будут автоматически отправлены администратору.
                        </div>
                        <textarea
                          rows={2}
                          placeholder="Комментарий (необязательно): например, что именно произошло..."
                          value={reportComment}
                          onChange={(e) => setReportComment(e.target.value)}
                          className="liquid-input w-full rounded-xl px-3 py-2 text-xs"
                        />
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            disabled={reportBusy}
                            onClick={() => handleSubmitErrorReport()}
                            className="liquid-btn-primary flex-1 rounded-xl py-2 px-3 text-xs inline-flex items-center justify-center gap-1.5 min-h-[38px]"
                          >
                            {reportBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                            Отправить с логами
                          </button>
                          <button
                            type="button"
                            disabled={reportBusy}
                            onClick={() => setReportOpen(false)}
                            className="liquid-btn-ghost rounded-xl py-2 px-3 text-xs min-h-[38px]"
                          >
                            Отмена
                          </button>
                        </div>
                      </div>
                    ) : null}
                  </div>
                ) : null}
              </form>
            ) : (
              <div className="space-y-4">
                <div className="liquid-tile rounded-xl p-4 space-y-2 text-xs text-slate-300 leading-relaxed">
                  <div className="font-medium text-white">Быстрый вход без ввода номера</div>
                  <p>
                    Сгенерируйте QR-код, затем откройте на телефоне{' '}
                    <span className="text-slate-100">Настройки → Устройства → Подключить устройство</span> и
                    отсканируйте экран.
                  </p>
                </div>

                <button
                  type="button"
                  onClick={handleStartQr}
                  disabled={busy}
                  className="liquid-btn-primary w-full rounded-xl py-3 px-4 text-sm inline-flex items-center justify-center gap-2 min-h-[46px] whitespace-nowrap"
                >
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <QrCode className="h-4 w-4" />}
                  Показать QR-код
                </button>
              </div>
            )}

            <div className="space-y-2.5 border-t border-white/[0.08] pt-3.5">
              {(() => {
                const renderAddonBuyPanel = (featureKey: AddonFeatureKey, title: string) => {
                  const cfg = addonsPricing[featureKey];
                  if (!cfg || !cfg.enabled || openBuyAddon !== featureKey) return null;
                  const enabledPkgs = (cfg.packages ?? []).filter((p) => p.enabled);
                  const isBusy = buyingAddonKey === featureKey;
                  return (
                    <div className="rounded-2xl p-3 bg-black/55 border border-rose-500/25 space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[11px] font-semibold text-white inline-flex items-center gap-1.5">
                          <Star className="h-3.5 w-3.5 text-amber-300 fill-amber-300/30" />
                          Купить «{title}» за Stars
                        </span>
                        <button
                          type="button"
                          onClick={() => setOpenBuyAddon(null)}
                          className="text-slate-400 hover:text-white p-1"
                          aria-label="Закрыть варианты покупки"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                        {cfg.unlimited_enabled ? (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => onBuyAddon(featureKey, 'unlimited')}
                            className="liquid-btn-primary rounded-xl px-3 py-2 text-xs flex items-center justify-between gap-2 min-h-[40px]"
                          >
                            <span className="font-medium truncate">Безлимит (на лицензию)</span>
                            <span className="font-mono font-semibold text-amber-200 shrink-0 tabular-nums">
                              {cfg.unlimited_price} ⭐
                            </span>
                          </button>
                        ) : null}
                        {cfg.unit_enabled ? (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => onBuyAddon(featureKey, 'unit')}
                            className="liquid-tile rounded-xl px-3 py-2 text-xs flex items-center justify-between gap-2 min-h-[40px] hover:border-rose-400/50 transition"
                          >
                            <span className="font-medium text-white truncate">1 использование</span>
                            <span className="font-mono font-semibold text-amber-300 shrink-0 tabular-nums">
                              {cfg.unit_price} ⭐
                            </span>
                          </button>
                        ) : null}
                        {enabledPkgs.map((pkg) => (
                          <button
                            key={pkg.id}
                            type="button"
                            disabled={isBusy}
                            onClick={() => onBuyAddon(featureKey, 'pkg', pkg.id)}
                            className="liquid-tile rounded-xl px-3 py-2 text-xs flex items-center justify-between gap-2 min-h-[40px] hover:border-rose-400/50 transition"
                          >
                            <span className="font-medium text-white truncate">
                              {pkg.uses_count} шт.{pkg.label ? ` · ${pkg.label}` : ''}
                            </span>
                            <span className="font-mono font-semibold text-amber-300 shrink-0 tabular-nums">
                              {pkg.stars_price} ⭐
                            </span>
                          </button>
                        ))}
                      </div>
                    </div>
                  );
                };

                return (
                  <>
              {/* Очистить аккаунт + анимированный ластик + переключатель Выкл/Вкл */}
              <div
                onClick={handleToggleClearAccount}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    handleToggleClearAccount();
                  }
                }}
                className={`w-full rounded-2xl p-3 cursor-pointer flex items-center justify-between gap-3 transition select-none ${
                  clearAccount && hasClearAccess ? 'liquid-tile-active' : 'liquid-tile'
                }`}
              >
                <div className="flex items-center gap-3 min-w-0">
                  <div
                    className={`relative h-10 w-10 rounded-[13px] flex items-center justify-center shrink-0 overflow-hidden ${
                      clearAccount && hasClearAccess ? 'crimson-orb-btn-active' : 'crimson-orb-btn'
                    }`}
                  >
                    <div
                      key={`eraser-${clearAnimKey}`}
                      className={`relative flex items-center justify-center ${
                        clearAnimKey > 0 ? 'eraser-anim-active' : ''
                      }`}
                    >
                      <Eraser
                        className={`h-4 w-4 ${clearAccount && hasClearAccess ? 'text-white' : 'text-slate-300'}`}
                      />
                    </div>
                    {clearAnimKey > 0 ? (
                      <span
                        key={`sweep-${clearAnimKey}`}
                        aria-hidden="true"
                        className="eraser-sweep-line pointer-events-none absolute bottom-1.5 left-2 right-2 h-[2px] rounded-full bg-gradient-to-r from-rose-300 via-white to-rose-400"
                      />
                    ) : null}
                  </div>
                  <div className="min-w-0">
                    <div className="text-xs sm:text-sm font-semibold text-white">Очистить аккаунт</div>
                    <div className="text-[11px] text-slate-400 truncate">
                      {clearUnlimited
                        ? 'Удалит чаты, контакты и ЧС до сборки'
                        : clearQuota > 0
                          ? `Осталось использований: ${clearQuota} шт.`
                          : canBuyAddon('clear')
                            ? 'Нет доступа — можно купить за Stars'
                            : 'Выдаётся администратором'}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {!hasClearAccess && canBuyAddon('clear') ? (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        hapticImpact('light');
                        setOpenBuyAddon((prev) => (prev === 'clear' ? null : 'clear'));
                      }}
                      className="rounded-xl px-2.5 py-1.5 text-[11px] font-semibold bg-amber-500/20 border border-amber-400/40 text-amber-200 hover:bg-amber-500/30 inline-flex items-center gap-1 min-h-[32px] whitespace-nowrap"
                    >
                      <Star className="h-3 w-3 fill-amber-300/40" />
                      Купить
                    </button>
                  ) : (
                    <>
                      {!clearUnlimited && canBuyAddon('clear') ? (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            hapticImpact('light');
                            setOpenBuyAddon((prev) => (prev === 'clear' ? null : 'clear'));
                          }}
                          className="rounded-lg px-2 py-1 text-[10px] font-mono bg-amber-500/15 border border-amber-400/30 text-amber-200 hover:bg-amber-500/25"
                          title="Докупить использования"
                        >
                          +⭐
                        </button>
                      ) : null}
                      <span
                        className={`text-[11px] font-mono font-medium ${
                          clearAccount && hasClearAccess ? 'text-white' : 'text-slate-400'
                        }`}
                      >
                        {clearAccount && hasClearAccess ? 'Вкл' : 'Выкл'}
                      </span>
                      <button
                        type="button"
                        role="switch"
                        aria-checked={Boolean(clearAccount && hasClearAccess)}
                        aria-label="Очистить аккаунт"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleToggleClearAccount();
                        }}
                        className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full p-0.5 transition ${
                          clearAccount && hasClearAccess
                            ? 'toggle-switch-track-on'
                            : 'toggle-switch-track'
                        }`}
                      >
                        <span
                          className={`inline-block h-4 w-4 rounded-full bg-white shadow transition-transform duration-200 ${
                            clearAccount && hasClearAccess ? 'translate-x-5' : 'translate-x-0.5'
                          }`}
                        />
                      </button>
                    </>
                  )}
                </div>
              </div>
              {renderAddonBuyPanel('clear', 'Очистка аккаунта')}

              {/* Автоматически создать Ключ доступа (Passkey) при входе */}
              <div
                onClick={handleToggleAutoPasskey}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    handleToggleAutoPasskey();
                  }
                }}
                className={`w-full rounded-2xl p-3 cursor-pointer flex items-center justify-between gap-3 transition select-none ${
                  activeAutoPasskey ? 'liquid-tile-active' : 'liquid-tile'
                }`}
              >
                <div className="flex items-center gap-3 min-w-0">
                  <div
                    className={`relative h-10 w-10 rounded-[13px] flex items-center justify-center shrink-0 overflow-hidden ${
                      activeAutoPasskey ? 'crimson-orb-btn-active' : 'crimson-orb-btn'
                    }`}
                  >
                    <div
                      key={`passkey-${passkeyAnimKey}`}
                      className={`relative flex items-center justify-center ${
                        passkeyAnimKey > 0 ? 'passkey-anim-active' : ''
                      }`}
                    >
                      <Fingerprint
                        className={`h-4 w-4 ${activeAutoPasskey ? 'text-white' : 'text-slate-300'}`}
                      />
                    </div>
                  </div>
                  <div className="min-w-0">
                    <div className="text-xs sm:text-sm font-semibold text-white">
                      Создать Passkey при входе
                    </div>
                    <div className="text-[11px] text-slate-400 truncate">
                      {!hasPasskeyEligible || passkeySlotsRemaining <= 0
                        ? canBuyAddon('passkey')
                          ? 'Нет доступа — можно купить за Stars'
                          : passkeySlotsRemaining <= 0 && hasPasskeyEligible
                            ? `Лимит исчерпан (${passkeySlotsUsed}/${passkeySlotsLimit})`
                            : 'Выдаётся администратором'
                        : access.is_owner
                          ? 'Автоматически создаст Ключ доступа'
                          : passkeyUnlimited
                            ? `Свободно слотов: ${passkeySlotsRemaining} из ${passkeySlotsLimit}`
                            : `Осталось использований: ${passkeyQuota} шт.`}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {(!hasPasskeyEligible || passkeySlotsRemaining <= 0) && canBuyAddon('passkey') ? (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        hapticImpact('light');
                        setOpenBuyAddon((prev) => (prev === 'passkey' ? null : 'passkey'));
                      }}
                      className="rounded-xl px-2.5 py-1.5 text-[11px] font-semibold bg-amber-500/20 border border-amber-400/40 text-amber-200 hover:bg-amber-500/30 inline-flex items-center gap-1 min-h-[32px] whitespace-nowrap"
                    >
                      <Star className="h-3 w-3 fill-amber-300/40" />
                      {hasPasskeyEligible ? 'Докупить' : 'Купить'}
                    </button>
                  ) : (
                    <>
                      {!passkeyUnlimited && canBuyAddon('passkey') ? (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            hapticImpact('light');
                            setOpenBuyAddon((prev) => (prev === 'passkey' ? null : 'passkey'));
                          }}
                          className="rounded-lg px-2 py-1 text-[10px] font-mono bg-amber-500/15 border border-amber-400/30 text-amber-200 hover:bg-amber-500/25"
                          title="Докупить использования"
                        >
                          +⭐
                        </button>
                      ) : null}
                      <span
                        className={`text-[11px] font-mono font-medium ${
                          activeAutoPasskey ? 'text-white' : 'text-slate-400'
                        }`}
                      >
                        {activeAutoPasskey ? 'Вкл' : 'Выкл'}
                      </span>
                      <button
                        type="button"
                        role="switch"
                        aria-checked={activeAutoPasskey}
                        aria-label="Создать Passkey при входе"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleToggleAutoPasskey();
                        }}
                        className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full p-0.5 transition ${
                          activeAutoPasskey ? 'toggle-switch-track-on' : 'toggle-switch-track'
                        }`}
                      >
                        <span
                          className={`inline-block h-4 w-4 rounded-full bg-white shadow transition-transform duration-200 ${
                            activeAutoPasskey ? 'translate-x-5' : 'translate-x-0.5'
                          }`}
                        />
                      </button>
                    </>
                  )}
                </div>
              </div>
              {renderAddonBuyPanel('passkey', 'Создание Passkey')}

              {activeAutoPasskey ? (
                <div className="rounded-xl px-3.5 py-2.5 text-[11px] sm:text-xs bg-amber-500/10 border border-amber-500/30 text-amber-100/95 flex items-start gap-2 leading-relaxed">
                  <AlertTriangle className="h-3.5 w-3.5 text-amber-400 shrink-0 mt-0.5" />
                  <span>
                    Для создания Passkey возраст самой сессии в Telegram должен быть{' '}
                    <span className="font-semibold text-white">больше 24+ часов</span>. Новый вход по номеру или QR
                    Telegram считает свежей сессией и отклоняет регистрацию ключа — для создания Passkey загружайте
                    отлежавшиеся <span className="font-mono text-white">TData</span> или{' '}
                    <span className="font-mono text-white">.session + .json</span> во вкладке «Ключи».
                  </span>
                </div>
              ) : null}

              {/* Автонастройка 2FA и приватности + анимированный щит + переключатель Выкл/Вкл */}
              <div
                className={`rounded-2xl transition ${
                  isAutosetupActive ? 'liquid-tile-active' : 'liquid-tile'
                }`}
              >
                <div
                  onClick={() => {
                    hapticImpact('light');
                    if (!hasAutosetupAccess && canBuyAddon('autosetup')) {
                      setOpenBuyAddon((prev) => (prev === 'autosetup' ? null : 'autosetup'));
                    } else {
                      setAutosetupExpanded((prev) => !prev);
                    }
                  }}
                  role="button"
                  tabIndex={0}
                  aria-expanded={autosetupExpanded}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      hapticImpact('light');
                      if (!hasAutosetupAccess && canBuyAddon('autosetup')) {
                        setOpenBuyAddon((prev) => (prev === 'autosetup' ? null : 'autosetup'));
                      } else {
                        setAutosetupExpanded((prev) => !prev);
                      }
                    }
                  }}
                  className="w-full p-3 cursor-pointer flex items-center justify-between gap-3 select-none"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div
                      className={`relative h-10 w-10 rounded-[13px] flex items-center justify-center shrink-0 overflow-hidden ${
                        isAutosetupActive ? 'crimson-orb-btn-active' : 'crimson-orb-btn'
                      }`}
                    >
                      <div
                        key={`shield-${autoAnimKey}`}
                        className={`relative flex items-center justify-center ${
                          autoAnimKey > 0 ? 'shield-anim-active' : ''
                        }`}
                      >
                        <ShieldCheck
                          className={`h-4 w-4 ${isAutosetupActive ? 'text-white' : 'text-slate-300'}`}
                        />
                      </div>
                      {autoAnimKey > 0 ? (
                        <span
                          key={`sheen-${autoAnimKey}`}
                          aria-hidden="true"
                          className="shield-sweep-sheen pointer-events-none absolute inset-y-0 w-4 bg-gradient-to-r from-transparent via-white/45 to-transparent"
                        />
                      ) : null}
                    </div>
                    <div className="min-w-0">
                      <div className="text-xs sm:text-sm font-semibold text-white">Автонастройка</div>
                      <div className="text-[11px] text-slate-400 truncate">
                        {!hasAutosetupAccess
                          ? canBuyAddon('autosetup')
                            ? 'Нет доступа — можно купить за Stars'
                            : 'Выдаётся администратором'
                          : !isAutosetupActive
                            ? autosetupUnlimited
                              ? '2FA и приватность без изменений'
                              : `Осталось использований: ${autosetupQuota} шт.`
                            : [
                                twoFaMode === 'set' ? 'Установить 2FA' : twoFaMode === 'disable' ? 'Отключить 2FA' : '',
                                privacyNobody ? 'Приватность: Никто' : '',
                                !autosetupUnlimited ? `${autosetupQuota} шт.` : '',
                              ]
                                .filter(Boolean)
                                .join(' · ')}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {!hasAutosetupAccess && canBuyAddon('autosetup') ? (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          hapticImpact('light');
                          setOpenBuyAddon((prev) => (prev === 'autosetup' ? null : 'autosetup'));
                        }}
                        className="rounded-xl px-2.5 py-1.5 text-[11px] font-semibold bg-amber-500/20 border border-amber-400/40 text-amber-200 hover:bg-amber-500/30 inline-flex items-center gap-1 min-h-[32px] whitespace-nowrap"
                      >
                        <Star className="h-3 w-3 fill-amber-300/40" />
                        Купить
                      </button>
                    ) : (
                      <>
                        {!autosetupUnlimited && canBuyAddon('autosetup') ? (
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              hapticImpact('light');
                              setOpenBuyAddon((prev) => (prev === 'autosetup' ? null : 'autosetup'));
                            }}
                            className="rounded-lg px-2 py-1 text-[10px] font-mono bg-amber-500/15 border border-amber-400/30 text-amber-200 hover:bg-amber-500/25"
                            title="Докупить использования"
                          >
                            +⭐
                          </button>
                        ) : null}
                        <span
                          className={`text-[11px] font-mono font-medium ${
                            isAutosetupActive ? 'text-white' : 'text-slate-400'
                          }`}
                        >
                          {isAutosetupActive ? 'Вкл' : 'Выкл'}
                        </span>
                        <button
                          type="button"
                          role="switch"
                          aria-checked={isAutosetupActive}
                          aria-label="Автонастройка входа"
                          onClick={(e) => {
                            e.stopPropagation();
                            handleToggleAutosetupMaster();
                          }}
                          className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full p-0.5 transition ${
                            isAutosetupActive
                              ? 'toggle-switch-track-on'
                              : 'toggle-switch-track'
                          }`}
                        >
                          <span
                            className={`inline-block h-4 w-4 rounded-full bg-white shadow transition-transform duration-200 ${
                              isAutosetupActive ? 'translate-x-5' : 'translate-x-0.5'
                            }`}
                          />
                        </button>
                        <ChevronRight
                          className={`h-4 w-4 text-slate-400 shrink-0 transition-transform duration-150 ${
                            autosetupExpanded ? 'rotate-90 text-sky-400' : ''
                          }`}
                        />
                      </>
                    )}
                  </div>
                </div>

                {autosetupExpanded ? (
                  <div className="px-3 pb-3 pt-2 border-t border-white/[0.08] space-y-3">
                    {!hasAutosetupAccess ? (
                      <div className="rounded-xl px-3.5 py-2.5 text-xs bg-amber-500/10 border border-amber-500/25 text-amber-200 flex items-center gap-2">
                        <Lock className="h-4 w-4 text-amber-300 shrink-0" />
                        <span>Требуется доступ к автонастройке.</span>
                      </div>
                    ) : (
                      <>
                        <div className="grid grid-cols-3 gap-1.5 bg-black/45 p-1 rounded-xl border border-white/[0.08]">
                          {(
                            [
                              { id: 'none', label: 'Не менять' },
                              { id: 'set', label: 'Установить 2FA' },
                              { id: 'disable', label: 'Отключить 2FA' },
                            ] as const
                          ).map((opt) => (
                            <button
                              key={opt.id}
                              type="button"
                              onClick={() => handleChangeTwoFaMode(opt.id)}
                              className={`rounded-lg py-2 px-2 text-[11px] sm:text-xs font-medium transition text-center ${
                                twoFaMode === opt.id
                                  ? 'bg-white/14 text-white shadow-inner border border-white/15'
                                  : 'text-slate-400 hover:text-slate-200'
                              }`}
                            >
                              {opt.label}
                            </button>
                          ))}
                        </div>

                        {twoFaMode === 'set' ? (
                          <div className="space-y-2.5">
                            <div className="flex items-center gap-2">
                              <div className="relative flex-1">
                                <input
                                  type={showSetPwd ? 'text' : 'password'}
                                  placeholder="Новый пароль 2FA..."
                                  value={twoFaSetPassword}
                                  onChange={(e) => setTwoFaSetPassword(e.target.value)}
                                  className="liquid-input w-full rounded-xl pl-3 pr-9 py-2.5 text-xs font-mono min-h-[40px]"
                                />
                                <button
                                  type="button"
                                  onClick={() => setShowSetPwd((p) => !p)}
                                  aria-label="Показать или скрыть пароль"
                                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white"
                                >
                                  {showSetPwd ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                                </button>
                              </div>
                              <button
                                type="button"
                                disabled={savingAutoPwd || !twoFaSetPassword.trim()}
                                onClick={() => handleSaveAutoPassword('set')}
                                className="liquid-btn-ghost rounded-xl px-3 py-2 text-[11px] whitespace-nowrap min-h-[40px]"
                              >
                                {savingAutoPwd ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Сохранить'}
                              </button>
                            </div>
                            <input
                              type="text"
                              placeholder="Подсказка (необязательно)"
                              value={twoFaHint}
                              onChange={(e) => setTwoFaHint(e.target.value)}
                              onBlur={() => void persistAutosettingsPatch({ two_fa_hint: twoFaHint.trim() })}
                              className="liquid-input w-full rounded-xl px-3 py-2 text-xs min-h-[38px]"
                            />
                            {autosettings.saved_2fa_passwords.length > 0 ? (
                              <div className="flex flex-wrap gap-1.5">
                                {autosettings.saved_2fa_passwords.map((entry) => {
                                  const active = twoFaSetPassword === entry.password;
                                  return (
                                    <div
                                      key={entry.id}
                                      className={`inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-mono ${
                                        active
                                          ? 'bg-sky-500/20 border-sky-400/50 text-white'
                                          : 'bg-white/[0.04] border-white/10 text-slate-300'
                                      }`}
                                    >
                                      <button
                                        type="button"
                                        onClick={() => handleSelectSavedPassword(entry, 'set')}
                                        className="hover:text-white inline-flex items-center gap-1"
                                      >
                                        <KeyRound className="h-3 w-3 text-sky-400" />
                                        <span>{entry.password}</span>
                                      </button>
                                      <button
                                        type="button"
                                        onClick={() => void handleDeleteSavedPassword(entry.id)}
                                        aria-label="Удалить сохранённый пароль"
                                        className="text-slate-400 hover:text-rose-400 ml-0.5"
                                      >
                                        <X className="h-3 w-3" />
                                      </button>
                                    </div>
                                  );
                                })}
                              </div>
                            ) : null}
                          </div>
                        ) : null}

                        {twoFaMode === 'disable' ? (
                          <div className="space-y-2.5">
                            <div className="flex items-center gap-2">
                              <div className="relative flex-1">
                                <input
                                  type={showDisablePwd ? 'text' : 'password'}
                                  placeholder="Пароль для отключения 2FA..."
                                  value={twoFaDisablePassword}
                                  onChange={(e) => setTwoFaDisablePassword(e.target.value)}
                                  className="liquid-input w-full rounded-xl pl-3 pr-9 py-2.5 text-xs font-mono min-h-[40px]"
                                />
                                <button
                                  type="button"
                                  onClick={() => setShowDisablePwd((p) => !p)}
                                  aria-label="Показать или скрыть пароль"
                                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white"
                                >
                                  {showDisablePwd ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                                </button>
                              </div>
                              <button
                                type="button"
                                disabled={savingAutoPwd || !twoFaDisablePassword.trim()}
                                onClick={() => handleSaveAutoPassword('disable')}
                                className="liquid-btn-ghost rounded-xl px-3 py-2 text-[11px] whitespace-nowrap min-h-[40px]"
                              >
                                {savingAutoPwd ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Сохранить'}
                              </button>
                            </div>
                            {autosettings.saved_2fa_passwords.length > 0 ? (
                              <div className="flex flex-wrap gap-1.5">
                                {autosettings.saved_2fa_passwords.map((entry) => {
                                  const active = twoFaDisablePassword === entry.password;
                                  return (
                                    <div
                                      key={entry.id}
                                      className={`inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-mono ${
                                        active
                                          ? 'bg-emerald-500/20 border-emerald-400/50 text-white'
                                          : 'bg-white/[0.04] border-white/10 text-slate-300'
                                      }`}
                                    >
                                      <button
                                        type="button"
                                        onClick={() => handleSelectSavedPassword(entry, 'disable')}
                                        className="hover:text-white inline-flex items-center gap-1"
                                      >
                                        <Lock className="h-3 w-3 text-emerald-400" />
                                        <span>{entry.password}</span>
                                      </button>
                                      <button
                                        type="button"
                                        onClick={() => void handleDeleteSavedPassword(entry.id)}
                                        aria-label="Удалить сохранённый пароль"
                                        className="text-slate-400 hover:text-rose-400 ml-0.5"
                                      >
                                        <X className="h-3 w-3" />
                                      </button>
                                    </div>
                                  );
                                })}
                              </div>
                            ) : null}
                          </div>
                        ) : null}

                        <button
                          type="button"
                          onClick={handleTogglePrivacyNobody}
                          className="w-full py-2 px-1 text-left flex items-center gap-2.5 transition hover:opacity-95"
                        >
                          {privacyNobody ? (
                            <CheckSquare className="h-4 w-4 text-sky-400 shrink-0" />
                          ) : (
                            <Square className="h-4 w-4 text-slate-500 shrink-0" />
                          )}
                          <span className="text-xs font-medium text-white">
                            Вся конфиденциальность на «Никто»
                          </span>
                        </button>
                      </>
                    )}
                  </div>
                ) : null}
              </div>
              {renderAddonBuyPanel('autosetup', 'Автонастройка')}
                  </>
                );
              })()}
            </div>

            {!(proxy.configured && proxy.enabled) ? (
              <button
                type="button"
                onClick={onOpenProxyTab}
                className="w-full text-left text-xs text-amber-300/90 hover:text-amber-200 inline-flex items-center gap-2 pt-1 transition"
              >
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                <span>Прокси отключён — подключить во вкладке «Прокси»</span>
              </button>
            ) : null}

            <div className="liquid-tile rounded-xl px-3.5 py-2.5 text-[11px] text-slate-400 space-y-1 leading-relaxed">
              <div className="text-slate-300 font-medium flex items-center gap-1.5">
                <ShieldCheck className="h-3.5 w-3.5 text-sky-400 shrink-0" />
                <span>Защита от заморозки аккаунта</span>
              </div>
              <div>• Используйте прокси страны номера и не запрашивайте код чаще 1 раза в минуту.</div>
              <div>• На прогретых аккаунтах безопаснее входить по QR-коду с заранее включённой 2FA.</div>
            </div>
          </div>
        </div>
        </>
      ) : null}

      {(stage === 'proxy_check' || stage === 'proxy_missing' || stage === 'proxy_risk_confirm') &&
      proxyCheckInfo ? (
        <div className="liquid-glass rounded-2xl p-4 sm:p-6 max-w-xl mx-auto space-y-4">
          <div className="flex items-center justify-between gap-3 border-b border-white/[0.08] pb-3">
            <div>
              <h3 className="font-display text-base font-semibold text-white flex items-center gap-2">
                <AlertTriangle
                  className={`h-4 w-4 ${stage === 'proxy_check' ? 'text-amber-400' : 'text-rose-400'}`}
                />
                {stage === 'proxy_check'
                  ? `Проверка ВПН: ${proxyCheckInfo.countryName}`
                  : stage === 'proxy_missing'
                    ? `ВПН (${proxyCheckInfo.countryName}) не найден`
                    : 'Предупреждение о риске блокировки'}
              </h3>
              <p className="text-xs text-slate-400 font-mono mt-0.5">
                {proxyCheckInfo.phone} · Текущий маршрут: {proxyCheckInfo.currentProxyLabel}
              </p>
            </div>
            <button
              type="button"
              onClick={() => resetFlow(false)}
              className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs inline-flex items-center gap-1.5 min-h-[40px] whitespace-nowrap"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Назад
            </button>
          </div>

          {stage === 'proxy_check' ? (
            <>
              <div className="rounded-xl px-3.5 py-3 text-xs bg-amber-500/10 border border-amber-500/30 text-amber-100 leading-relaxed space-y-1.5">
                <p>
                  Определена страна номера: <span className="font-semibold text-white">{proxyCheckInfo.countryName}</span>.
                  Вход с IP другой страны или без прокси может привести к{' '}
                  <span className="font-semibold text-white">заморозке или блокировке аккаунта Telegram</span>.
                </p>
                <p className="text-amber-200/80">
                  Если на сервисе или у вас есть ВПН/прокси страны {proxyCheckInfo.countryGenitive}, система
                  подберёт и подключит его автоматически.
                </p>
              </div>

              <div className="space-y-2.5">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => runStartPhone('auto_country')}
                  className="liquid-btn-primary w-full rounded-xl py-3 px-4 text-xs sm:text-sm inline-flex items-center justify-center gap-2 min-h-[46px]"
                >
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Globe className="h-4 w-4" />}
                  Есть ВПН — подобрать и подключить ({proxyCheckInfo.countryName})
                </button>

                <button
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    hapticImpact('medium');
                    setStage('proxy_risk_confirm');
                  }}
                  className="liquid-btn-ghost w-full rounded-xl py-3 px-4 text-xs sm:text-sm text-amber-200 inline-flex items-center justify-center gap-2 min-h-[44px]"
                >
                  <AlertTriangle className="h-4 w-4 text-amber-400" />
                  Нет ВПН этой страны
                </button>
              </div>
            </>
          ) : (
            <>
              <div className="rounded-xl px-3.5 py-3 text-xs bg-rose-500/12 border border-rose-500/35 text-rose-100 leading-relaxed space-y-1.5">
                <p className="font-semibold text-white">
                  {stage === 'proxy_missing'
                    ? `В пуле и сохранённых прокси нет ВПН страны ${proxyCheckInfo.countryName}.`
                    : `Вход без ВПН страны ${proxyCheckInfo.countryName}.`}
                </p>
                <p>
                  Авторизация с IP другой страны или общего сервера часто воспринимается системой защиты Telegram
                  как взлом и может привести к <span className="font-semibold text-white">блокировке или заморозке аккаунта</span>.
                </p>
              </div>

              <div className="space-y-2.5">
                <button
                  type="button"
                  disabled={busy}
                  onClick={onOpenProxyTab}
                  className="liquid-btn-primary w-full rounded-xl py-3 px-4 text-xs sm:text-sm inline-flex items-center justify-center gap-2 min-h-[46px]"
                >
                  <Globe className="h-4 w-4" />
                  Выбрать публ. или свой прокси во вкладке «Прокси»
                </button>

                <button
                  type="button"
                  disabled={busy}
                  onClick={() => runStartPhone('skip_check')}
                  className="liquid-btn-ghost w-full rounded-xl py-3 px-4 text-xs text-rose-200 inline-flex items-center justify-center gap-2 min-h-[44px]"
                >
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <AlertTriangle className="h-4 w-4 text-rose-400" />}
                  Понимаю риск — всё равно отправить код
                </button>
              </div>
            </>
          )}
        </div>
      ) : null}

      {stage === 'code' && codeInfo ? (
        <div className="liquid-glass rounded-2xl p-4 sm:p-6 max-w-xl mx-auto space-y-4">
          <div className="flex items-center justify-between gap-3 border-b border-white/[0.08] pb-3">
            <div>
              <h3 className="font-display text-base font-semibold text-white">Код подтверждения</h3>
              <p className="text-xs text-slate-400 font-mono mt-0.5">
                {codeInfo.phone} · {codeInfo.codeType} · API: {codeInfo.profile}
              </p>
            </div>
            <button
              type="button"
              onClick={() => resetFlow(true)}
              className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs inline-flex items-center gap-1.5 min-h-[40px] whitespace-nowrap"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Назад
            </button>
          </div>

          {codeInfo.deliveryNote ? (
            <div className="liquid-tile rounded-xl px-3.5 py-2.5 text-xs text-slate-300 leading-relaxed flex items-start gap-2.5">
              <AlertTriangle className="h-4 w-4 text-sky-400 shrink-0 mt-0.5" />
              <span>{codeInfo.deliveryNote}</span>
            </div>
          ) : null}

          <form onSubmit={handleSubmitCode} className="space-y-3">
            <input
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              placeholder="Введите 5-значный код (можно 12-345)"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              className="liquid-input w-full rounded-xl px-4 py-3 text-base font-mono tracking-[0.14em] text-center min-h-[48px]"
            />
            <button
              type="submit"
              disabled={busy}
              className="liquid-btn-primary w-full rounded-xl py-3 px-4 text-sm inline-flex items-center justify-center gap-2 min-h-[46px]"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
              Подтвердить код
            </button>
          </form>

          <div className="pt-2 border-t border-white/[0.08] space-y-2.5">
            {codeInfo.hasNextType ? (
              <button
                type="button"
                onClick={handleResendSms}
                disabled={busy}
                className="liquid-btn-ghost w-full rounded-xl py-2.5 px-3 text-xs inline-flex items-center justify-center gap-2 min-h-[42px]"
              >
                <RefreshCw className="h-3.5 w-3.5 text-sky-400" />
                {codeInfo.isSms ? 'Отправить код повторно' : 'Не приходит код — запросить по SMS'}
              </button>
            ) : null}

            <button
              type="button"
              onClick={handleStartQr}
              disabled={busy}
              className="liquid-btn-ghost w-full rounded-xl py-2.5 px-3 text-xs inline-flex items-center justify-center gap-2 min-h-[42px]"
            >
              <QrCode className="h-3.5 w-3.5 text-sky-400" />
              {codeInfo.hasNextType || codeInfo.isSms
                ? 'Войти по QR-коду (без SMS)'
                : 'Войти по QR-коду (без кода 777000 и SMS)'}
            </button>

            {reportSentId !== null ? (
              <div className="rounded-xl px-3.5 py-2.5 text-xs bg-emerald-500/12 border border-emerald-500/30 text-emerald-200 flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
                <span>
                  Отчёт #{reportSentId} отправлен администратору вместе с консольными логами по номеру{' '}
                  <span className="font-mono">{codeInfo.phone}</span>.
                </span>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setReportOpen((prev) => !prev)}
                disabled={busy || reportBusy}
                className="liquid-btn-ghost w-full rounded-xl py-2.5 px-3 text-xs text-amber-200 inline-flex items-center justify-center gap-2 min-h-[42px]"
              >
                <Bug className="h-3.5 w-3.5 text-amber-400" />
                {reportOpen ? 'Скрыть форму проблемы' : 'Не приходит код? Сообщить о проблеме'}
              </button>
            )}

            {reportOpen && reportSentId === null ? (
              <form onSubmit={handleSubmitErrorReport} className="liquid-tile rounded-xl p-3.5 space-y-2.5">
                <div className="text-[11px] text-slate-300 leading-relaxed">
                  Отчёт сразу попадёт в админ-панель («Ошибки и проблемы») с вашим профилем, номером{' '}
                  <span className="font-mono text-white">{codeInfo.phone}</span> и реальными логами консоли этой попытки.
                </div>
                <textarea
                  rows={2}
                  placeholder="Дополнительный комментарий (необязательно)..."
                  value={reportComment}
                  onChange={(e) => setReportComment(e.target.value)}
                  className="liquid-input w-full rounded-xl px-3 py-2 text-xs"
                />
                <div className="flex items-center gap-2">
                  <button
                    type="submit"
                    disabled={reportBusy}
                    className="liquid-btn-primary flex-1 rounded-xl py-2 px-3 text-xs inline-flex items-center justify-center gap-1.5 min-h-[40px]"
                  >
                    {reportBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                    Отправить отчёт с логами
                  </button>
                  <button
                    type="button"
                    disabled={reportBusy}
                    onClick={() => setReportOpen(false)}
                    className="liquid-btn-ghost rounded-xl py-2 px-3 text-xs min-h-[40px]"
                  >
                    Отмена
                  </button>
                </div>
              </form>
            ) : null}
          </div>
        </div>
      ) : null}

      {stage === 'qr' ? (
        <div className="liquid-glass rounded-2xl p-4 sm:p-6 max-w-md mx-auto space-y-4 text-center">
          <div className="flex items-center justify-between border-b border-white/[0.08] pb-3 text-left">
            <div>
              <h3 className="font-display text-base font-semibold text-white">Сканируйте QR-код</h3>
              <p className="text-xs text-slate-400 font-mono mt-0.5 tabular-nums">
                Попытка {qrState?.attempt ?? 1} из {qrState?.max_attempts ?? 5}
              </p>
            </div>
            <button
              type="button"
              onClick={() => resetFlow(true)}
              className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs inline-flex items-center gap-1.5 min-h-[40px]"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Отмена
            </button>
          </div>

          <div className="mx-auto w-60 h-60 rounded-2xl bg-white p-3 flex items-center justify-center shadow-2xl">
            {qrState?.qr_image ? (
              <img src={qrState.qr_image} alt="QR-код для входа в Telegram" className="w-full h-full object-contain" />
            ) : (
              <Loader2 className="h-8 w-8 animate-spin text-slate-800" />
            )}
          </div>

          <p className="text-xs text-slate-300 leading-relaxed">
            Откройте Telegram на телефоне → Настройки → Устройства → Подключить устройство и наведите камеру.
          </p>

          <button
            type="button"
            onClick={handleStartQr}
            disabled={busy}
            className="liquid-btn-ghost w-full rounded-xl py-2.5 px-4 text-xs inline-flex items-center justify-center gap-2 min-h-[42px]"
          >
            {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RotateCcw className="h-3.5 w-3.5" />}
            Обновить QR-код
          </button>
        </div>
      ) : null}

      {stage === 'password' ? (
        <div className="liquid-glass rounded-2xl p-4 sm:p-6 max-w-md mx-auto space-y-4">
          <div className="flex items-center justify-between border-b border-white/[0.08] pb-3">
            <div>
              <h3 className="font-display text-base font-semibold text-white flex items-center gap-2">
                <Lock className="h-4 w-4 text-sky-400" />
                Облачный пароль 2FA
              </h3>
              {passwordHint ? <p className="text-xs text-slate-400 mt-0.5">Подсказка: {passwordHint}</p> : null}
            </div>
            <button
              type="button"
              onClick={() => resetFlow(true)}
              className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs inline-flex items-center gap-1.5 min-h-[40px]"
            >
              Отмена
            </button>
          </div>

          <form onSubmit={handleSubmitPassword} className="space-y-3">
            <input
              type="password"
              placeholder="Введите пароль 2FA"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="liquid-input w-full rounded-xl px-4 py-3 text-sm min-h-[46px]"
            />
            <button
              type="submit"
              disabled={busy}
              className="liquid-btn-primary w-full rounded-xl py-3 px-4 text-sm inline-flex items-center justify-center gap-2 min-h-[46px]"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
              Завершить вход и собрать файлы
            </button>
          </form>
        </div>
      ) : null}

      {stage === 'cleaning' && clearJob ? (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-md">
          <div
            className={`absolute inset-0 pointer-events-none ${
              isRainbow
                ? 'rgb-shimmer-backdrop rgb-shimmer-rainbow'
                : isGradient
                  ? 'rgb-shimmer-gradient'
                  : 'rgb-shimmer-backdrop'
            }`}
          />
          <div
            role="dialog"
            aria-modal="true"
            className={`relative z-10 w-full max-w-lg max-h-[90vh] overflow-y-auto liquid-glass rounded-3xl p-5 sm:p-6 space-y-5 rgb-modal-card ${
              isRainbow
                ? 'rgb-modal-card-rainbow'
                : isGradient
                  ? 'rgb-modal-card-gradient'
                  : ''
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-[10px] font-mono uppercase tracking-[0.1em] text-slate-300 px-2.5 py-1 rounded-lg bg-white/[0.06] border border-white/10">
                {clearJob.status === 'done'
                  ? 'Задание завершено'
                  : clearJob.status === 'error'
                    ? 'Завершено с ошибкой'
                    : clearJob.mode === 'clear_and_autosetup'
                      ? 'Очистка + Автонастройка'
                      : clearJob.mode === 'autosetup'
                        ? 'Автонастройка аккаунта'
                        : 'Очистка аккаунта'}
              </span>

              <div className="inline-flex items-center gap-1 rounded-lg bg-black/50 p-1 border border-white/10">
                {(
                  [
                    { id: 'custom', label: '1 цвет' },
                    { id: 'gradient', label: '2 RGB' },
                    { id: 'rainbow', label: 'Спектр' },
                  ] as const
                ).map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setModalRgbOverride(m.id)}
                    className={`rounded-md px-2 py-0.5 text-[10px] font-mono transition ${
                      activeRgbMode === m.id ? 'bg-white/20 text-white' : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {m.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex items-center justify-between gap-4">
              <div className="flex items-center gap-4 min-w-0">
                <div
                  className={`h-16 w-16 rounded-2xl rgb-shimmer-orb flex flex-col items-center justify-center shrink-0 ${
                    isRainbow
                      ? 'rgb-shimmer-orb-rainbow'
                      : isGradient
                        ? 'rgb-shimmer-orb-gradient'
                        : ''
                  }`}
                >
                  {clearJob.status === 'done' ? (
                    <CheckCircle2 className="h-7 w-7 text-emerald-300 drop-shadow" />
                  ) : clearJob.status === 'error' ? (
                    <XCircle className="h-7 w-7 text-rose-300 drop-shadow" />
                  ) : clearJob.mode === 'autosetup' ? (
                    <ShieldCheck className="h-6 w-6 text-white drop-shadow" />
                  ) : (
                    <Eraser className="h-6 w-6 text-white drop-shadow" />
                  )}
                  <span className="font-mono text-[11px] font-bold text-white tabular-nums mt-0.5">
                    {clearJob.percent}%
                  </span>
                </div>
                <div className="min-w-0">
                  <h3 className="font-display text-base sm:text-lg font-semibold text-white">
                    {clearJob.status === 'done'
                      ? 'Все задачи выполнены'
                      : clearJob.status === 'error'
                        ? 'Ошибка выполнения'
                        : clearJob.mode === 'clear_and_autosetup'
                          ? 'Очистка и автонастройка'
                          : clearJob.mode === 'autosetup'
                            ? 'Автонастройка входа'
                            : 'Очистка аккаунта'}
                  </h3>
                  <p className="text-xs text-slate-300 mt-0.5 leading-relaxed">
                    {clearJob.status === 'done'
                      ? 'Аккаунт подготовлен и файлы успешно собраны. Нажмите «Ок», чтобы перейти к получению.'
                      : clearJob.status === 'error'
                        ? clearJob.error || 'Не удалось завершить обработку аккаунта.'
                        : clearJob.mode === 'clear_and_autosetup'
                          ? 'Сначала очищаются чаты и контакты, затем применяются 2FA и конфиденциальность, после чего создаются файлы.'
                          : clearJob.mode === 'autosetup'
                            ? 'Применяются выбранные параметры 2FA и конфиденциальности «Никто» перед сборкой файлов.'
                            : 'Удаляются все чаты, контакты и чёрный список строго до создания файлов.'}
                  </p>
                </div>
              </div>
              <div className="text-right shrink-0">
                <div className="font-display text-2xl font-bold text-white font-mono tabular-nums">
                  {clearJob.percent}%
                </div>
                <div className="text-[10px] uppercase tracking-[0.08em] text-slate-400">Готовность</div>
              </div>
            </div>

            <div className="h-2.5 w-full rounded-full bg-black/60 border border-white/[0.1] overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-500 ${
                  isRainbow
                    ? 'rgb-shimmer-bar-rainbow'
                    : isGradient
                      ? 'rgb-shimmer-bar-gradient'
                      : 'rgb-shimmer-bar'
                }`}
                style={{ width: `${Math.max(4, Math.min(100, clearJob.percent))}%` }}
              />
            </div>

            {clearJob.mode !== 'autosetup' ? (
              <div className="grid grid-cols-3 gap-2 text-center font-mono">
                <div className="liquid-tile rounded-xl p-2.5">
                  <div className="text-[10px] uppercase tracking-[0.08em] text-slate-400">Чаты</div>
                  <div className="text-sm font-semibold text-white tabular-nums mt-0.5">
                    {clearJob.summary.chats_deleted}/{clearJob.summary.chats_total}
                  </div>
                </div>
                <div className="liquid-tile rounded-xl p-2.5">
                  <div className="text-[10px] uppercase tracking-[0.08em] text-slate-400">Контакты</div>
                  <div className="text-sm font-semibold text-white tabular-nums mt-0.5">
                    {clearJob.summary.contacts_deleted}
                  </div>
                </div>
                <div className="liquid-tile rounded-xl p-2.5">
                  <div className="text-[10px] uppercase tracking-[0.08em] text-slate-400">ЧС</div>
                  <div className="text-sm font-semibold text-white tabular-nums mt-0.5">
                    {clearJob.summary.unblocked}
                  </div>
                </div>
              </div>
            ) : null}

            {clearJob.autosetup_summary &&
            (clearJob.autosetup_summary.two_fa_action !== 'none' || clearJob.autosetup_summary.privacy_enabled) ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                {clearJob.autosetup_summary.two_fa_action !== 'none' ? (
                  <div className="liquid-tile rounded-xl p-2.5 space-y-0.5">
                    <div className="text-[10px] font-mono uppercase tracking-[0.08em] text-slate-400">
                      Облачный пароль 2FA
                    </div>
                    <div
                      className={`font-medium ${
                        clearJob.autosetup_summary.two_fa_ok === true
                          ? 'text-emerald-300'
                          : clearJob.autosetup_summary.two_fa_ok === false
                            ? 'text-amber-300'
                            : 'text-white'
                      }`}
                    >
                      {clearJob.autosetup_summary.two_fa_detail ||
                        (clearJob.autosetup_summary.two_fa_action === 'set'
                          ? 'Установка 2FA...'
                          : 'Отключение 2FA...')}
                    </div>
                  </div>
                ) : null}
                {clearJob.autosetup_summary.privacy_enabled ? (
                  <div className="liquid-tile rounded-xl p-2.5 space-y-0.5">
                    <div className="text-[10px] font-mono uppercase tracking-[0.08em] text-slate-400">
                      Приватность «Никто»
                    </div>
                    <div
                      className={`font-medium font-mono ${
                        clearJob.autosetup_summary.privacy_ok === true ? 'text-emerald-300' : 'text-white'
                      }`}
                    >
                      {clearJob.autosetup_summary.privacy_detail ||
                        `${clearJob.autosetup_summary.privacy_updated}/${clearJob.autosetup_summary.privacy_total || '...'} разделов`}
                    </div>
                  </div>
                ) : null}
              </div>
            ) : null}

            <div className="space-y-2">
              {clearJob.steps.map((st) => {
                const isDone = st.status === 'done';
                const isActive = st.status === 'active';
                const isErr = st.status === 'error';
                return (
                  <div
                    key={st.id}
                    className={`rounded-xl px-3.5 py-2.5 flex items-start justify-between gap-3 ${
                      isActive ? 'liquid-tile-active' : 'liquid-tile'
                    }`}
                  >
                    <div className="flex items-start gap-2.5 min-w-0">
                      {isDone ? (
                        <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
                      ) : isErr ? (
                        <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
                      ) : isActive ? (
                        <Loader2 className="h-4 w-4 text-sky-400 animate-spin shrink-0 mt-0.5" />
                      ) : (
                        <div className="h-4 w-4 rounded-full border border-white/25 shrink-0 mt-0.5" />
                      )}
                      <div className="min-w-0">
                        <div
                          className={`text-xs font-medium ${
                            isDone ? 'text-emerald-200' : isErr ? 'text-amber-200' : 'text-white'
                          }`}
                        >
                          {st.label}
                        </div>
                        {st.detail ? (
                          <div className="text-[11px] font-mono text-slate-400 mt-0.5 break-words">{st.detail}</div>
                        ) : null}
                      </div>
                    </div>
                    <span className="text-[10px] font-mono uppercase tracking-[0.08em] text-slate-400 shrink-0">
                      {isDone ? 'Готово' : isErr ? 'Заметка' : isActive ? 'В процессе' : 'Ожидание'}
                    </span>
                  </div>
                );
              })}
            </div>

            {clearJob.status === 'done' || clearJob.status === 'error' ? (
              <div className="pt-1">
                <button
                  type="button"
                  onClick={handleConfirmJobModalOk}
                  className="liquid-btn-primary w-full rounded-xl py-3 px-4 text-sm font-semibold inline-flex items-center justify-center gap-2 min-h-[48px]"
                >
                  <Check className="h-4 w-4" />
                  Ок
                </button>
              </div>
            ) : null}
          </div>
        </div>
      ) : null}

      {stage === 'done' && doneResult ? (
        <div className="space-y-4">
          {doneResult.clear_denied_message ? (
            <div className="rounded-2xl px-4 py-3 text-xs sm:text-sm bg-amber-500/12 border border-amber-500/35 text-amber-100 flex items-start gap-2.5 leading-relaxed">
              <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
              <span>{doneResult.clear_denied_message}</span>
            </div>
          ) : null}

          {doneResult.clear_summary ? (
            <div className="rounded-2xl px-4 py-3 text-xs sm:text-sm bg-emerald-500/12 border border-emerald-500/35 text-emerald-100 flex items-start gap-2.5 leading-relaxed">
              <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
              <span>
                Аккаунт очищен перед созданием файлов: удалено чатов{' '}
                <span className="font-mono font-semibold text-white">{doneResult.clear_summary.chats_deleted}</span>,
                контактов{' '}
                <span className="font-mono font-semibold text-white">{doneResult.clear_summary.contacts_deleted}</span>,
                разблокировано{' '}
                <span className="font-mono font-semibold text-white">{doneResult.clear_summary.unblocked}</span>.
              </span>
            </div>
          ) : null}

          {doneResult.autosetup_summary &&
          (doneResult.autosetup_summary.two_fa_action !== 'none' || doneResult.autosetup_summary.privacy_enabled) ? (
            <div className="rounded-2xl px-4 py-3 text-xs sm:text-sm bg-sky-500/12 border border-sky-500/35 text-sky-100 flex items-start gap-2.5 leading-relaxed">
              <ShieldCheck className="h-4 w-4 text-sky-400 shrink-0 mt-0.5" />
              <div className="space-y-0.5">
                {doneResult.autosetup_summary.two_fa_detail ? (
                  <div>{doneResult.autosetup_summary.two_fa_detail}</div>
                ) : null}
                {doneResult.autosetup_summary.privacy_detail ? (
                  <div>{doneResult.autosetup_summary.privacy_detail}</div>
                ) : null}
              </div>
            </div>
          ) : null}

          {doneResult.passkey_created ? (
            <div className="rounded-2xl px-4 py-3 text-xs sm:text-sm bg-emerald-500/12 border border-emerald-500/35 text-emerald-100 flex items-start gap-2.5 leading-relaxed">
              <Fingerprint className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
              <div>
                Ключ доступа (Passkey) создан и привязан к вашему ID{' '}
                <span className="font-mono font-semibold text-white">
                  {doneResult.passkey_created.creator_user_id}
                </span>
                . Управлять ключами и собирать по ним TData / .session можно во вкладке «Ключи».
              </div>
            </div>
          ) : null}

          {doneResult.passkey_error ? (
            <div className="rounded-2xl px-4 py-3 text-xs sm:text-sm bg-amber-500/12 border border-amber-500/35 text-amber-100 flex items-start gap-2.5 leading-relaxed">
              <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
              <div>
                <div className="font-medium text-amber-200">Ключ доступа (Passkey) не создан</div>
                <div className="mt-0.5">{doneResult.passkey_error}</div>
              </div>
            </div>
          ) : null}

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-3.5 items-center">
            {doneResult.account_card ? (
              <div className="lg:col-span-6 min-w-0">
                <AccountIdBadge card={doneResult.account_card} onNotice={onNotice} />
              </div>
            ) : null}
            <div className={doneResult.account_card ? 'lg:col-span-6 min-w-0' : 'lg:col-span-12 min-w-0'}>
              <DoneDeliveryPanel
                artifacts={doneResult.artifacts}
                formatLabel={doneResult.format}
                onReset={() => resetFlow(false)}
                onNotice={onNotice}
                onError={onError}
              />
            </div>
          </div>

          {doneResult.strings ? (
            <ArtifactOutputs
              title={`Строки сессии: ${doneResult.phone_label}`}
              subtitle="Быстрое копирование"
              artifacts={[]}
              strings={doneResult.strings}
              onNotice={onNotice}
              onError={onError}
            />
          ) : null}
        </div>
      ) : null}
    </div>
  );
};

// ============================================================================
// TAB: PASSKEYS (КЛЮЧИ ДОСТУПА)
// ============================================================================

const PREVIEW_INITIAL_PASSKEYS: PasskeyItem[] = [
  {
    id: 'pk_demo84f1a09c2e11',
    creator_user_id: 7965947895,
    creator_username: 'bl4ckrose',
    name: 'Obsidian Studio',
    tg_user_id: 7041192831,
    phone: '+436649918273',
    username: 'demo_passkey',
    first_name: 'Obsidian',
    last_name: 'Passkey',
    source: 'tdata',
    created_at: Date.now() / 1000 - 3600 * 5,
    last_used_at: Date.now() / 1000 - 1800,
  },
];

const PasskeysTab: React.FC<{
  access: AccessSummary;
  userId: number | null;
  onAccessUpdate: (access: AccessSummary, options?: { preserveView?: boolean }) => void;
  onOpenSupportTab: () => void;
  onNotice: (message: string) => void;
  onError: (message: string) => void;
}> = ({ access, userId, onAccessUpdate, onOpenSupportTab, onNotice, onError }) => {
  const inTelegram = isInsideTelegram();
  const [passkeys, setPasskeys] = useState<PasskeyItem[]>(() =>
    inTelegram ? [] : PREVIEW_INITIAL_PASSKEYS
  );
  const [status, setStatus] = useState<PasskeyStatusInfo | null>(() =>
    inTelegram
      ? null
      : {
          eligible: Boolean(access.is_owner || access.passkey_eligible),
          has_subscription: Boolean(access.is_owner || access.mode === 'subscription'),
          passkey_access: Boolean(access.is_owner || access.passkey_access),
          slots_limit: access.is_owner ? 999 : Number(access.passkey_slots ?? 1),
          slots_used: PREVIEW_INITIAL_PASSKEYS.length,
          slots_remaining: access.is_owner
            ? 999 - PREVIEW_INITIAL_PASSKEYS.length
            : Math.max(0, Number(access.passkey_slots ?? 1) - PREVIEW_INITIAL_PASSKEYS.length),
          can_create: true,
          denial_reason: access.passkey_denial_reason ?? '',
        }
  );
  const [loading, setLoading] = useState(false);

  const [uploadMode, setUploadMode] = useState<'tdata' | 'session'>('tdata');
  const [sessionPack, setSessionPack] = useState<SessionPackMode>('separate');
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [accountIndex, setAccountIndex] = useState('0');
  const [creating, setCreating] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [exportResult, setExportResult] = useState<{
    passkeyId: string;
    phoneLabel: string;
    format: 'tdata' | 'session';
    artifacts: GeneratedArtifact[];
  } | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const effectiveStatus: PasskeyStatusInfo = status ?? {
    eligible: Boolean(access.is_owner || access.passkey_eligible),
    has_subscription: Boolean(access.is_owner || access.mode === 'subscription'),
    passkey_access: Boolean(access.is_owner || access.passkey_access),
    slots_limit: access.is_owner ? 999 : Number(access.passkey_slots ?? 0),
    slots_used: passkeys.length,
    slots_remaining: access.is_owner
      ? Math.max(0, 999 - passkeys.length)
      : Number(access.passkey_slots_remaining ?? Math.max(0, Number(access.passkey_slots ?? 0) - passkeys.length)),
    can_create: Boolean(access.is_owner || access.passkey_eligible) && passkeys.length < Number(access.passkey_slots ?? 1),
    denial_reason: access.passkey_denial_reason ?? '',
  };

  const loadPasskeys = useCallback(async () => {
    if (!inTelegram) return;
    setLoading(true);
    try {
      const res = await apiFetch<{
        passkeys: PasskeyItem[];
        status: PasskeyStatusInfo;
        access?: AccessSummary;
      }>('/api/webapp/passkeys/list');
      setPasskeys(res.passkeys ?? []);
      if (res.status) setStatus(res.status);
      if (res.access) onAccessUpdate(res.access);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Не удалось загрузить Ключи доступа.');
    } finally {
      setLoading(false);
    }
  }, [inTelegram, onAccessUpdate, onError]);

  useEffect(() => {
    void loadPasskeys();
  }, [loadPasskeys]);

  const handleFilesPick = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setSelectedFiles(Array.from(files));
  };

  const handleCreatePasskeyFromFiles = async () => {
    if (!effectiveStatus.eligible) {
      onError(
        effectiveStatus.denial_reason ||
          'Доступ к Ключам доступа (Passkey) не открыт. Нужна подписка на время и разрешение в Админ-панели.'
      );
      return;
    }
    if (!effectiveStatus.can_create) {
      onError(
        `Достигнут лимит слотов (${effectiveStatus.slots_used} из ${effectiveStatus.slots_limit}). Удалите один из ключей или обратитесь в поддержку для расширения слотов.`
      );
      return;
    }
    if (selectedFiles.length === 0) {
      onError(
        uploadMode === 'tdata'
          ? 'Выберите .zip архив с папкой TData.'
          : 'Выберите .session (и при наличии .json) или архив.'
      );
      return;
    }

    if (!inTelegram) {
      hapticNotify('success');
      const created: PasskeyItem = {
        id: `pk_prev_${Date.now().toString(16).slice(-8)}`,
        creator_user_id: userId ?? 7965947895,
        creator_username: 'preview',
        name: 'Obsidian Studio',
        tg_user_id: 7190024812,
        phone: '+491529910442',
        username: 'preview_acc',
        first_name: 'Preview',
        last_name: null,
        source: uploadMode,
        created_at: Date.now() / 1000,
        last_used_at: null,
      };
      setPasskeys((prev) => [created, ...prev]);
      setSelectedFiles([]);
      if (fileInputRef.current) fileInputRef.current.value = '';
      onNotice('Preview: Ключ доступа создан и привязан к вашему ID.');
      return;
    }

    setCreating(true);
    try {
      const form = new FormData();
      form.append('mode', uploadMode);
      const parsedIdx = Number.parseInt(accountIndex, 10);
      form.append('account_index', String(Number.isFinite(parsedIdx) && parsedIdx >= 0 ? parsedIdx : 0));
      for (const f of selectedFiles) {
        form.append('files', f, f.name);
      }
      const res = await apiFetch<{
        ok: boolean;
        created: PasskeyItem;
        passkeys: PasskeyItem[];
        status: PasskeyStatusInfo;
        access?: AccessSummary;
      }>('/api/webapp/passkeys/create-from-files', {
        method: 'POST',
        body: form,
      });
      setPasskeys(res.passkeys ?? []);
      if (res.status) setStatus(res.status);
      if (res.access) onAccessUpdate(res.access);
      setSelectedFiles([]);
      if (fileInputRef.current) fileInputRef.current.value = '';
      hapticNotify('success');
      onNotice('Ключ доступа (Passkey) успешно создан и сохранён в вашей папке!');
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось создать Ключ доступа.');
    } finally {
      setCreating(false);
    }
  };

  const handleExportFromPasskey = async (item: PasskeyItem, fmt: 'tdata' | 'session') => {
    if (!inTelegram) {
      hapticNotify('success');
      onNotice(
        `Preview: по Ключу доступа ${item.phone || item.id} будет собран формат ${
          fmt === 'tdata' ? 'TData (.zip)' : '.session + .json'
        }.`
      );
      return;
    }

    setBusyId(`${item.id}:${fmt}`);
    try {
      const res = await apiFetch<{
        ok: boolean;
        artifacts: GeneratedArtifact[];
        phone_label: string;
        format: 'tdata' | 'session';
        passkeys?: PasskeyItem[];
        status?: PasskeyStatusInfo;
        access?: AccessSummary;
      }>('/api/webapp/passkeys/export', {
        method: 'POST',
        body: JSON.stringify({ id: item.id, format: fmt, session_pack: sessionPack }),
      });
      if (res.passkeys) setPasskeys(res.passkeys);
      if (res.status) setStatus(res.status);
      if (res.access) onAccessUpdate(res.access);
      setExportResult({
        passkeyId: item.id,
        phoneLabel: res.phone_label || item.phone || item.id,
        format: res.format || fmt,
        artifacts: res.artifacts ?? [],
      });
      hapticNotify('success');
      onNotice(
        `Сборка ${fmt === 'tdata' ? 'TData' : '.session + .json'} по Ключу доступа готова!`
      );
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось войти по Ключу доступа.');
    } finally {
      setBusyId(null);
    }
  };

  const handleDeletePasskey = async (pkId: string) => {
    if (!inTelegram) {
      hapticImpact('medium');
      setPasskeys((prev) => prev.filter((p) => p.id !== pkId));
      setConfirmDeleteId(null);
      if (exportResult?.passkeyId === pkId) setExportResult(null);
      onNotice('Preview: Ключ доступа удалён.');
      return;
    }

    setBusyId(`${pkId}:del`);
    try {
      const res = await apiFetch<{
        ok: boolean;
        passkeys: PasskeyItem[];
        status?: PasskeyStatusInfo;
        access?: AccessSummary;
      }>('/api/webapp/passkeys/delete', {
        method: 'POST',
        body: JSON.stringify({ id: pkId }),
      });
      setPasskeys(res.passkeys ?? []);
      if (res.status) setStatus(res.status);
      if (res.access) onAccessUpdate(res.access);
      setConfirmDeleteId(null);
      if (exportResult?.passkeyId === pkId) setExportResult(null);
      hapticImpact('medium');
      onNotice('Ключ доступа удалён из локального хранилища.');
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось удалить Ключ доступа.');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-display text-lg sm:text-xl font-semibold text-white tracking-tight flex items-center gap-2">
            <Fingerprint className="h-5 w-5 text-rose-400" />
            Ключи доступа (Passkey)
          </h2>
          <p className="text-xs sm:text-sm text-slate-400 mt-0.5 max-w-2xl leading-relaxed">
            Вход в аккаунт Telegram по криптоключу без ожидания SMS и кодов из других сессий, привязывается к
            вашему ID и позволяет собирать TData или .session + .json прямо в боте.
          </p>
        </div>

        {inTelegram ? (
          <button
            type="button"
            onClick={loadPasskeys}
            disabled={loading}
            className="liquid-btn-ghost rounded-xl px-3.5 py-2 text-xs inline-flex items-center gap-1.5 min-h-[40px]"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Обновить
          </button>
        ) : null}
      </div>

      {/* Сводка слотов + доброжелательный блок про расширение лимита */}
      <div className="liquid-glass rounded-2xl p-4 sm:p-5 space-y-3.5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1">
            <div className="text-xs font-medium text-slate-300">
              Слоты Ключей доступа · Создатель{' '}
              <span className="font-mono text-white">{userId ?? '—'}</span>
            </div>
            <div className="text-xs font-mono tabular-nums text-slate-400">
              {effectiveStatus.eligible ? (
                <>
                  Использовано{' '}
                  <span className="text-white font-semibold">{effectiveStatus.slots_used}</span> из{' '}
                  <span className="text-white font-semibold">{effectiveStatus.slots_limit}</span> · Доступно:{' '}
                  <span className="text-emerald-300 font-semibold">{effectiveStatus.slots_remaining}</span>
                </>
              ) : (
                <span className="text-rose-300">Функция не активирована для вашего профиля</span>
              )}
            </div>
          </div>

          <button
            type="button"
            onClick={onOpenSupportTab}
            className="liquid-btn-ghost rounded-xl px-3.5 py-2 text-xs text-rose-200 inline-flex items-center gap-1.5 min-h-[40px] whitespace-nowrap"
          >
            <MessageSquare className="h-3.5 w-3.5 text-rose-400" />
            Написать в поддержку
          </button>
        </div>

        <div className="rounded-xl px-3.5 py-2.5 text-xs bg-white/[0.04] border border-white/[0.08] text-slate-300 leading-relaxed">
          По умолчанию вместе с доступом к Passkey предоставляется <span className="text-white font-medium">1 слот</span> для
          создания и хранения Ключа доступа. Если вам потребуется больше слотов — пожалуйста, напишите в{' '}
          <button
            type="button"
            onClick={onOpenSupportTab}
            className="text-rose-300 hover:text-white underline underline-offset-2 font-medium"
          >
            поддержку
          </button>
          , и мы поможем подобрать и подключить дополнительный объём.
        </div>

        {!effectiveStatus.eligible ? (
          <div className="rounded-xl px-3.5 py-3 text-xs sm:text-sm bg-rose-500/12 border border-rose-500/35 text-rose-100 flex items-start gap-2.5 leading-relaxed">
            <Lock className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
            <div>
              {effectiveStatus.denial_reason ||
                'Создание и управление Ключами доступа доступно только при активной лицензии на время (не на количество конвертаций) и отдельном доступе, выданном владельцем.'}
            </div>
          </div>
        ) : null}
      </div>

      {effectiveStatus.eligible ? (
        <>
          {/* Информация про 24+ часа и форма создания из TData / .session + .json */}
          <div className="liquid-glass rounded-2xl p-4 sm:p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-sm font-semibold text-white">Создать Ключ доступа из готовой сессии</div>

              <div className="inline-flex rounded-xl bg-black/50 p-1 border border-white/[0.08]">
                <button
                  type="button"
                  onClick={() => {
                    hapticImpact('light');
                    setUploadMode('tdata');
                    setSelectedFiles([]);
                    if (fileInputRef.current) fileInputRef.current.value = '';
                  }}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium inline-flex items-center gap-1.5 transition ${
                    uploadMode === 'tdata'
                      ? 'bg-white/12 text-white shadow-inner'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <FolderArchive className="h-3.5 w-3.5" />
                  TData (.zip)
                </button>
                <button
                  type="button"
                  onClick={() => {
                    hapticImpact('light');
                    setUploadMode('session');
                    setSelectedFiles([]);
                    if (fileInputRef.current) fileInputRef.current.value = '';
                  }}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium inline-flex items-center gap-1.5 transition ${
                    uploadMode === 'session'
                      ? 'bg-white/12 text-white shadow-inner'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <FileCode2 className="h-3.5 w-3.5" />
                  .session + .json
                </button>
              </div>
            </div>

            <div className="rounded-xl px-3.5 py-2.5 text-xs bg-amber-500/10 border border-amber-500/30 text-amber-100/95 flex items-start gap-2.5 leading-relaxed">
              <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
              <span>
                <span className="font-semibold text-white">Правило Telegram (24+ часов):</span> для регистрации Passkey
                сама сессия внутри <span className="font-mono text-white">TData (.zip)</span> или{' '}
                <span className="font-mono text-white">.session + .json</span> должна быть авторизована больше{' '}
                <span className="font-semibold text-white">24 часов назад</span>. Если только что войти в аккаунт и
                сразу загрузить его TData — Telegram всё равно отклонит регистрацию до истечения 24 часов.
              </span>
            </div>

            <input
              ref={fileInputRef}
              type="file"
              multiple={uploadMode === 'session'}
              accept={uploadMode === 'tdata' ? '.zip' : '.session,.json,.zip'}
              onChange={(e) => handleFilesPick(e.target.files)}
              className="hidden"
            />

            <div className="flex flex-col sm:flex-row gap-2.5">
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="liquid-tile rounded-xl px-4 py-3 text-xs sm:text-sm text-slate-200 flex-1 flex items-center justify-center gap-2 min-h-[46px]"
              >
                <Upload className="h-4 w-4 text-rose-400 shrink-0" />
                <span className="truncate">
                  {selectedFiles.length > 0
                    ? selectedFiles.map((f) => f.name).join(', ')
                    : uploadMode === 'tdata'
                      ? 'Выбрать .zip архив с TData'
                      : 'Выбрать .session и .json (или .zip)'}
                </span>
              </button>

              {uploadMode === 'tdata' ? (
                <input
                  type="number"
                  min={0}
                  max={50}
                  value={accountIndex}
                  onChange={(e) => setAccountIndex(e.target.value)}
                  aria-label="Индекс аккаунта в TData"
                  title="Индекс аккаунта в TData (по умолчанию 0)"
                  placeholder="Индекс: 0"
                  className="liquid-input sm:w-28 rounded-xl px-3 py-2.5 text-xs font-mono text-center min-h-[46px]"
                />
              ) : null}

              <button
                type="button"
                disabled={creating || !effectiveStatus.can_create}
                onClick={handleCreatePasskeyFromFiles}
                className="liquid-btn-primary rounded-xl px-5 py-3 text-xs sm:text-sm font-semibold inline-flex items-center justify-center gap-2 min-h-[46px] whitespace-nowrap"
              >
                {creating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Fingerprint className="h-4 w-4" />}
                {creating ? 'Создание...' : 'Создать Passkey'}
              </button>
            </div>
          </div>

          {exportResult ? (
            <div className="space-y-2.5">
              <ArtifactOutputs
                title={`Собрано по Passkey: ${exportResult.phoneLabel}`}
                subtitle={`Формат: ${exportResult.format === 'tdata' ? 'TData (.zip)' : '.session + .json'}`}
                artifacts={exportResult.artifacts}
                strings={null}
                onNotice={onNotice}
                onError={onError}
              />
              <button
                type="button"
                onClick={() => setExportResult(null)}
                className="liquid-btn-ghost rounded-xl px-3.5 py-2 text-xs inline-flex items-center gap-1.5 min-h-[38px]"
              >
                <X className="h-3.5 w-3.5" />
                Скрыть файлы сборки
              </button>
            </div>
          ) : null}

          {/* Список сохранённых Ключей доступа */}
          <div className="liquid-glass rounded-2xl p-4 sm:p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-sm font-semibold text-white">
                Мои Ключи доступа ({passkeys.length})
              </div>

              <div className="inline-flex items-center gap-1 rounded-xl bg-black/50 p-1 border border-white/[0.08]">
                <span className="text-[11px] text-slate-400 px-2 hidden sm:inline">.session + .json:</span>
                <button
                  type="button"
                  onClick={() => {
                    hapticImpact('light');
                    setSessionPack('separate');
                  }}
                  className={`rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
                    sessionPack === 'separate'
                      ? 'bg-white/12 text-white shadow-inner'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  Отдельными файлами
                </button>
                <button
                  type="button"
                  onClick={() => {
                    hapticImpact('light');
                    setSessionPack('zip');
                  }}
                  className={`rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
                    sessionPack === 'zip'
                      ? 'bg-white/12 text-white shadow-inner'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  В .zip архиве
                </button>
              </div>
            </div>

            {passkeys.length === 0 ? (
              <div className="liquid-tile rounded-xl p-6 text-center text-xs sm:text-sm text-slate-400">
                У вас пока нет сохранённых Ключей доступа. Загрузите TData / .session + .json выше или включите
                автосоздание во вкладке «Сессия».
              </div>
            ) : (
              <div className="space-y-2.5">
                {passkeys.map((item) => {
                  const accountTitle =
                    item.phone ||
                    (item.username ? `@${item.username}` : null) ||
                    (item.tg_user_id ? `ID ${item.tg_user_id}` : item.name);
                  const isBusyTdata = busyId === `${item.id}:tdata`;
                  const isBusySession = busyId === `${item.id}:session`;
                  const isBusyDel = busyId === `${item.id}:del`;
                  const confirmingDel = confirmDeleteId === item.id;

                  return (
                    <div
                      key={item.id}
                      className="liquid-tile rounded-2xl p-3.5 sm:p-4 flex flex-col md:flex-row md:items-center justify-between gap-3"
                    >
                      <div className="min-w-0 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <Fingerprint className="h-4 w-4 text-rose-400 shrink-0" />
                          <span className="text-sm font-semibold text-white font-mono truncate">
                            {accountTitle}
                          </span>
                          {item.username && item.phone ? (
                            <span className="text-xs font-mono text-slate-300">@{item.username}</span>
                          ) : null}
                          <span className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-white/[0.06] text-slate-300">
                            {item.source === 'tdata' ? 'TData' : item.source === 'login' ? 'Вход' : '.session'}
                          </span>
                        </div>

                        <div className="text-[11px] text-slate-400 font-mono tabular-nums flex flex-wrap gap-x-3 gap-y-0.5">
                          <span>Создатель ID: {item.creator_user_id}</span>
                          {item.tg_user_id ? <span>TG ID: {item.tg_user_id}</span> : null}
                          <span>Создан: {formatDateTimeRu(item.created_at)}</span>
                          {item.last_used_at ? <span>Вход: {formatDateTimeRu(item.last_used_at)}</span> : null}
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-2 shrink-0">
                        <button
                          type="button"
                          disabled={busyId !== null}
                          onClick={() => handleExportFromPasskey(item, 'tdata')}
                          className="liquid-btn-primary rounded-xl px-3 py-2 text-xs inline-flex items-center gap-1.5 min-h-[40px] whitespace-nowrap"
                        >
                          {isBusyTdata ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <FolderArchive className="h-3.5 w-3.5" />
                          )}
                          Создать TData
                        </button>

                        <button
                          type="button"
                          disabled={busyId !== null}
                          onClick={() => handleExportFromPasskey(item, 'session')}
                          className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs inline-flex items-center gap-1.5 min-h-[40px] whitespace-nowrap"
                        >
                          {isBusySession ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <FileCode2 className="h-3.5 w-3.5 text-sky-400" />
                          )}
                          .session + .json
                        </button>

                        {confirmingDel ? (
                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              disabled={busyId !== null}
                              onClick={() => handleDeletePasskey(item.id)}
                              className="rounded-xl px-3 py-2 text-xs font-medium bg-rose-500/25 border border-rose-400/50 text-rose-100 hover:bg-rose-500/35 min-h-[40px]"
                            >
                              {isBusyDel ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Подтвердить'}
                            </button>
                            <button
                              type="button"
                              disabled={busyId !== null}
                              onClick={() => setConfirmDeleteId(null)}
                              className="liquid-btn-ghost rounded-xl px-2.5 py-2 text-xs min-h-[40px]"
                            >
                              Отмена
                            </button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            disabled={busyId !== null}
                            onClick={() => setConfirmDeleteId(item.id)}
                            className="liquid-btn-ghost rounded-xl p-2 text-rose-300 min-h-[40px] min-w-[40px] inline-flex items-center justify-center"
                            aria-label="Удалить Ключ доступа"
                            title="Удалить Ключ доступа"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </>
      ) : null}
    </div>
  );
};

// ============================================================================
// TAB 2: CONVERTER
// ============================================================================

const DIRECTIONS: {
  id: ConverterDirection;
  title: string;
  desc: string;
  mode: 'session' | 'tdata';
  icon: React.ComponentType<{ className?: string }>;
}[] = [
  { id: 'session_to_tdata', title: '.session + .json → TData', desc: 'Сборка архива Telegram Desktop', mode: 'session', icon: FolderArchive },
  { id: 'tdata_to_session', title: 'TData (.zip) → .session + .json', desc: 'Выгрузка аккаунтов с выбором нужных', mode: 'tdata', icon: FileCode2 },
  { id: 'session_to_string', title: '.session + .json → StringSession', desc: 'Telethon и Pyrogram v2 из файла', mode: 'session', icon: KeyRound },
  { id: 'tdata_to_string', title: 'TData (.zip) → StringSession', desc: 'Telethon и Pyrogram v2 из TData', mode: 'tdata', icon: ArrowRightLeft },
];

const TDATA_CACHE_DIRS = new Set([
  'user_data',
  'user_data#2',
  'user_data#3',
  'user_data#4',
  'user_data#5',
  'user_data#6',
  'emoji',
  'dumps',
  'temp',
  'webview',
  'tdummy',
  'cache',
  'media_cache',
  'dictionaries',
  'logs',
  'tupdates',
  'updates',
  'tdownloads',
  'downloads',
  'wallpapers',
  'themes',
]);

const TDATA_MAX_AUTH_ENTRY_BYTES = 5 * 1024 * 1024;

function isTdataCacheDir(name: string): boolean {
  const low = name.toLowerCase();
  return (
    TDATA_CACHE_DIRS.has(low) ||
    low.startsWith('user_data') ||
    low.startsWith('media_cache') ||
    low.startsWith('cache')
  );
}

interface ParsedZipCdEntry {
  name: string;
  nameBytes: Uint8Array<ArrayBuffer>;
  parts: string[];
  isDir: boolean;
  versionMadeBy: number;
  versionNeeded: number;
  flags: number;
  method: number;
  modTime: number;
  modDate: number;
  crc32: number;
  compSize: number;
  uncompSize: number;
  internalAttr: number;
  externalAttr: number;
  localOffset: number;
}

function findTdataPrefixInEntries(entries: ParsedZipCdEntry[]): string[] | null {
  const tdataPrefixes: string[][] = [];
  const keyPrefixes: string[][] = [];

  for (const e of entries) {
    if (e.parts.length === 0 || e.parts.includes('..')) continue;
    if (e.parts.slice(0, -1).some(isTdataCacheDir)) continue;
    for (let i = 0; i < e.parts.length; i += 1) {
      if (e.parts[i].toLowerCase() === 'tdata' && (i < e.parts.length - 1 || e.isDir)) {
        tdataPrefixes.push(e.parts.slice(0, i + 1));
        break;
      }
    }
    const last = e.parts[e.parts.length - 1].toLowerCase();
    if (!e.isDir && last.startsWith('key_data')) {
      keyPrefixes.push(e.parts.slice(0, -1));
    }
  }

  if (tdataPrefixes.length > 0) {
    tdataPrefixes.sort((a, b) => a.length - b.length);
    return tdataPrefixes[0];
  }
  if (keyPrefixes.length > 0) {
    keyPrefixes.sort((a, b) => a.length - b.length);
    return keyPrefixes[0];
  }
  return null;
}

function isNeededTdataZipEntry(entry: ParsedZipCdEntry, prefix: string[] | null): boolean {
  let rel: string[];
  if (prefix !== null) {
    if (prefix.length > 0) {
      if (entry.parts.length < prefix.length) return false;
      for (let i = 0; i < prefix.length; i += 1) {
        if (entry.parts[i] !== prefix[i]) return false;
      }
      rel = entry.parts.slice(prefix.length);
    } else {
      rel = entry.parts;
    }
  } else {
    rel = entry.parts;
  }

  if (rel.length === 0) return entry.isDir;
  if (rel.some(isTdataCacheDir)) return false;

  if (entry.isDir) return true;

  const fileName = rel[rel.length - 1].toLowerCase();
  if (fileName === 'log.txt') return false;

  return entry.uncompSize <= TDATA_MAX_AUTH_ENTRY_BYTES;
}

/**
 * Читает только Central Directory в конце .zip (не загружая весь архив в RAM)
 * и собирает лёгкий .zip только с файлами авторизации TData без user_data/кэша.
 * Пользователю не нужно ничего удалять вручную.
 */
async function stripTdataZipInBrowser(file: File): Promise<File> {
  try {
    if (file.size < 22) return file;
    const tailLen = Math.min(file.size, 65557);
    const tailBuf = await file.slice(file.size - tailLen, file.size).arrayBuffer();
    const tailView = new DataView(tailBuf);

    let eocdPos = -1;
    for (let i = tailLen - 22; i >= 0; i -= 1) {
      if (tailView.getUint32(i, true) === 0x06054b50) {
        const commentLen = tailView.getUint16(i + 20, true);
        if (i + 22 + commentLen === tailLen) {
          eocdPos = i;
          break;
        }
      }
    }
    if (eocdPos < 0) return file;

    const totalEntries = tailView.getUint16(eocdPos + 10, true);
    const cdSize = tailView.getUint32(eocdPos + 12, true);
    const cdOffset = tailView.getUint32(eocdPos + 16, true);
    // Пропускаем ZIP64 — сервер сам аккуратно отфильтрует такой архив.
    if (totalEntries === 0xffff || cdSize === 0xffffffff || cdOffset === 0xffffffff) {
      return file;
    }
    if (cdOffset + cdSize > file.size || cdSize === 0) return file;

    const cdBuf = await file.slice(cdOffset, cdOffset + cdSize).arrayBuffer();
    const cdView = new DataView(cdBuf);
    const cdBytes = new Uint8Array(cdBuf);
    const utf8 = new TextDecoder('utf-8', { fatal: false });
    const entries: ParsedZipCdEntry[] = [];

    let ptr = 0;
    while (ptr + 46 <= cdBytes.length) {
      if (cdView.getUint32(ptr, true) !== 0x02014b50) break;
      const versionMadeBy = cdView.getUint16(ptr + 4, true);
      const versionNeeded = cdView.getUint16(ptr + 6, true);
      const flags = cdView.getUint16(ptr + 8, true);
      const method = cdView.getUint16(ptr + 10, true);
      const modTime = cdView.getUint16(ptr + 12, true);
      const modDate = cdView.getUint16(ptr + 14, true);
      const crc32 = cdView.getUint32(ptr + 16, true);
      const compSize = cdView.getUint32(ptr + 20, true);
      const uncompSize = cdView.getUint32(ptr + 24, true);
      const nameLen = cdView.getUint16(ptr + 28, true);
      const extraLen = cdView.getUint16(ptr + 30, true);
      const commentLen = cdView.getUint16(ptr + 32, true);
      const internalAttr = cdView.getUint16(ptr + 36, true);
      const externalAttr = cdView.getUint32(ptr + 38, true);
      const localOffset = cdView.getUint32(ptr + 42, true);

      if (
        (flags & 0x01) !== 0 ||
        compSize === 0xffffffff ||
        uncompSize === 0xffffffff ||
        localOffset === 0xffffffff
      ) {
        return file;
      }

      const nameStart = ptr + 46;
      const nameEnd = nameStart + nameLen;
      if (nameEnd > cdBytes.length) return file;
      const nameBytes = cdBytes.slice(nameStart, nameEnd);
      const rawName = utf8.decode(nameBytes).replace(/\\/g, '/');
      const isDir = rawName.endsWith('/');
      const parts = rawName.split('/').filter(Boolean);

      if (!rawName.startsWith('__MACOSX/') && parts.length > 0 && !parts.includes('..')) {
        entries.push({
          name: rawName,
          nameBytes,
          parts,
          isDir,
          versionMadeBy,
          versionNeeded,
          flags,
          method,
          modTime,
          modDate,
          crc32,
          compSize,
          uncompSize,
          internalAttr,
          externalAttr,
          localOffset,
        });
      }

      ptr = nameEnd + extraLen + commentLen;
    }

    const prefix = findTdataPrefixInEntries(entries);
    const kept = entries.filter((e) => isNeededTdataZipEntry(e, prefix));
    const hasKeyData = kept.some((e) => {
      if (e.isDir) return false;
      const base = e.parts[e.parts.length - 1]?.toLowerCase() ?? '';
      return base.startsWith('key_data');
    });
    if (!hasKeyData) return file;

    // Если архив уже маленький и ничего не отфильтровано — отправляем как есть.
    if (kept.length === entries.length && file.size < 2 * 1024 * 1024) {
      return file;
    }

    const blobParts: BlobPart[] = [];
    const outCdParts: Uint8Array<ArrayBuffer>[] = [];
    let newOffset = 0;

    for (const e of kept) {
      if (e.localOffset + 30 > file.size) return file;
      const lhBuf = await file.slice(e.localOffset, e.localOffset + 30).arrayBuffer();
      const lhView = new DataView(lhBuf);
      if (lhView.getUint32(0, true) !== 0x04034b50) return file;
      const lfNameLen = lhView.getUint16(26, true);
      const lfExtraLen = lhView.getUint16(28, true);
      const dataStart = e.localOffset + 30 + lfNameLen + lfExtraLen;
      if (dataStart + e.compSize > file.size) return file;

      // Сбрасываем бит data descriptor (0x08), т.к. размеры и CRC32 известны из Central Directory.
      const cleanFlags = e.flags & ~0x0008;

      const outLh = new ArrayBuffer(30);
      const outLhView = new DataView(outLh);
      outLhView.setUint32(0, 0x04034b50, true);
      outLhView.setUint16(4, e.versionNeeded, true);
      outLhView.setUint16(6, cleanFlags, true);
      outLhView.setUint16(8, e.method, true);
      outLhView.setUint16(10, e.modTime, true);
      outLhView.setUint16(12, e.modDate, true);
      outLhView.setUint32(14, e.crc32, true);
      outLhView.setUint32(18, e.compSize, true);
      outLhView.setUint32(22, e.uncompSize, true);
      outLhView.setUint16(26, e.nameBytes.length, true);
      outLhView.setUint16(28, 0, true);

      blobParts.push(new Uint8Array(outLh), e.nameBytes);
      if (e.compSize > 0) {
        blobParts.push(file.slice(dataStart, dataStart + e.compSize));
      }

      const outCd = new Uint8Array(46 + e.nameBytes.length);
      const outCdView = new DataView(outCd.buffer);
      outCdView.setUint32(0, 0x02014b50, true);
      outCdView.setUint16(4, e.versionMadeBy, true);
      outCdView.setUint16(6, e.versionNeeded, true);
      outCdView.setUint16(8, cleanFlags, true);
      outCdView.setUint16(10, e.method, true);
      outCdView.setUint16(12, e.modTime, true);
      outCdView.setUint16(14, e.modDate, true);
      outCdView.setUint32(16, e.crc32, true);
      outCdView.setUint32(20, e.compSize, true);
      outCdView.setUint32(24, e.uncompSize, true);
      outCdView.setUint16(28, e.nameBytes.length, true);
      outCdView.setUint16(30, 0, true);
      outCdView.setUint16(32, 0, true);
      outCdView.setUint16(34, 0, true);
      outCdView.setUint16(36, e.internalAttr, true);
      outCdView.setUint32(38, e.externalAttr, true);
      outCdView.setUint32(42, newOffset, true);
      outCd.set(e.nameBytes, 46);
      outCdParts.push(outCd);

      newOffset += 30 + e.nameBytes.length + e.compSize;
    }

    let outCdSize = 0;
    for (const part of outCdParts) {
      blobParts.push(part);
      outCdSize += part.length;
    }

    const eocd = new ArrayBuffer(22);
    const eocdView = new DataView(eocd);
    eocdView.setUint32(0, 0x06054b50, true);
    eocdView.setUint16(4, 0, true);
    eocdView.setUint16(6, 0, true);
    eocdView.setUint16(8, kept.length, true);
    eocdView.setUint16(10, kept.length, true);
    eocdView.setUint32(12, outCdSize, true);
    eocdView.setUint32(16, newOffset, true);
    eocdView.setUint16(20, 0, true);
    blobParts.push(new Uint8Array(eocd));

    const cleanBlob = new Blob(blobParts, { type: 'application/zip' });
    return new File([cleanBlob], file.name || 'tdata.zip', { type: 'application/zip' });
  } catch {
    return file;
  }
}

const ConverterTab: React.FC<{
  onAccessUpdate: (access: AccessSummary, options?: { preserveView?: boolean }) => void;
  onNotice: (message: string) => void;
  onError: (message: string) => void;
}> = ({ onAccessUpdate, onNotice, onError }) => {
  const [direction, setDirection] = useState<ConverterDirection>('session_to_tdata');
  const [sessionPack, setSessionPack] = useState<SessionPackMode>('separate');
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [allowNoJson, setAllowNoJson] = useState(false);
  const [tdataPasscode, setTdataPasscode] = useState('');
  const [needPasscodeJobId, setNeedPasscodeJobId] = useState<string | null>(null);
  const [passcodeUnlockValue, setPasscodeUnlockValue] = useState('');
  const [showUnlockPasscode, setShowUnlockPasscode] = useState(false);

  const [tdataJobId, setTdataJobId] = useState<string | null>(null);
  const [tdataAccounts, setTdataAccounts] = useState<TdataAccountPreview[]>([]);
  const [selectedIndices, setSelectedIndices] = useState<number[]>([]);

  const [results, setResults] = useState<ConverterAccountResult[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [zipAllBusy, setZipAllBusy] = useState(false);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const inTelegram = isInsideTelegram();

  const currentDir = DIRECTIONS.find((d) => d.id === direction) ?? DIRECTIONS[0];

  const clearJob = () => {
    setSelectedFiles([]);
    setTdataPasscode('');
    setNeedPasscodeJobId(null);
    setPasscodeUnlockValue('');
    setShowUnlockPasscode(false);
    setTdataJobId(null);
    setTdataAccounts([]);
    setSelectedIndices([]);
    setResults(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleSelectDirection = (next: ConverterDirection) => {
    hapticImpact('light');
    setDirection(next);
    clearJob();
  };

  const handleFilesPick = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setSelectedFiles(Array.from(files));
    setNeedPasscodeJobId(null);
    setPasscodeUnlockValue('');
    setTdataJobId(null);
    setTdataAccounts([]);
    setSelectedIndices([]);
    setResults(null);
  };

  const MAX_JSON_UPLOAD_BYTES = 20 * 1024 * 1024;

  const fileToBase64 = async (file: File): Promise<string> => {
    const buf = await file.arrayBuffer();
    const bytes = new Uint8Array(buf);
    const chunkSize = 0x8000;
    let binary = '';
    for (let i = 0; i < bytes.length; i += chunkSize) {
      binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
    }
    return btoa(binary);
  };

  const handleConvertSession = async () => {
    if (!inTelegram) {
      onError('Откройте Mini App через Telegram-бота, чтобы запускать конвертацию.');
      return;
    }
    if (selectedFiles.length === 0) {
      onError('Выберите файл .session (и при наличии .json) или .zip архив.');
      return;
    }

    setBusy(true);
    try {
      const totalBytes = selectedFiles.reduce((sum, f) => sum + f.size, 0);
      let res: ConverterRunResponse;
      if (totalBytes <= MAX_JSON_UPLOAD_BYTES) {
        const filesPayload = await Promise.all(
          selectedFiles.map(async (f) => ({
            name: f.name,
            data_b64: await fileToBase64(f),
          }))
        );
        res = await apiFetch<ConverterRunResponse>('/api/webapp/convert/session', {
          method: 'POST',
          body: JSON.stringify({
            direction,
            allow_no_json: allowNoJson,
            files: filesPayload,
          }),
        });
      } else {
        const form = new FormData();
        form.append('direction', direction);
        form.append('allow_no_json', allowNoJson ? '1' : '0');
        for (const f of selectedFiles) {
          form.append('files', f, f.name);
        }
        res = await apiFetch<ConverterRunResponse>('/api/webapp/convert/session', {
          method: 'POST',
          body: form,
        });
      }

      setResults(res.results);
      onAccessUpdate(res.access, { preserveView: true });
      hapticNotify('success');
      if (res.notice) onNotice(res.notice);
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Ошибка конвертации .session.');
    } finally {
      setBusy(false);
    }
  };

  const handleInspectOrRunTdata = async () => {
    if (!inTelegram) {
      onError('Откройте Mini App через Telegram-бота, чтобы запускать конвертацию.');
      return;
    }
    if (selectedFiles.length === 0) {
      onError('Выберите .zip архив с папкой tdata.');
      return;
    }

    setBusy(true);
    try {
      const uploadFile = await stripTdataZipInBrowser(selectedFiles[0]);
      let inspected: TdataInspectResponse;
      if (uploadFile.size <= MAX_JSON_UPLOAD_BYTES) {
        const data_b64 = await fileToBase64(uploadFile);
        const payload: { filename: string; data_b64: string; passcode?: string } = {
          filename: uploadFile.name,
          data_b64,
        };
        if (tdataPasscode.length > 0) {
          payload.passcode = tdataPasscode;
        }
        inspected = await apiFetch<TdataInspectResponse>('/api/webapp/convert/tdata/inspect', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
      } else {
        const form = new FormData();
        form.append('file', uploadFile, uploadFile.name);
        if (tdataPasscode.length > 0) {
          form.append('passcode', tdataPasscode);
        }
        inspected = await apiFetch<TdataInspectResponse>('/api/webapp/convert/tdata/inspect', {
          method: 'POST',
          body: form,
        });
      }

      if (inspected.stage === 'need_passcode' && inspected.job_id) {
        setNeedPasscodeJobId(inspected.job_id);
        setPasscodeUnlockValue('');
        setShowUnlockPasscode(false);
        hapticImpact('medium');
        return;
      }

      const accounts = inspected.accounts ?? [];
      if (accounts.length === 1) {
        const runRes = await apiFetch<ConverterRunResponse>('/api/webapp/convert/tdata/run', {
          method: 'POST',
          body: JSON.stringify({
            job_id: inspected.job_id,
            direction,
            session_pack: sessionPack,
            indices: [accounts[0].index],
          }),
        });
        setResults(runRes.results);
        onAccessUpdate(runRes.access, { preserveView: true });
        hapticNotify('success');
        if (runRes.notice) onNotice(runRes.notice);
      } else {
        setTdataJobId(inspected.job_id);
        setTdataAccounts(accounts);
        setSelectedIndices(accounts.map((a) => a.index));
        hapticImpact('medium');
      }
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось разобрать архив TData.');
    } finally {
      setBusy(false);
    }
  };

  const handleUnlockTdataPasscode = async () => {
    if (!needPasscodeJobId) return;
    const trimmed = passcodeUnlockValue.trim();
    if (!trimmed) {
      onError('Введите локальный код-пароль от TData.');
      return;
    }

    setBusy(true);
    try {
      const inspected = await apiFetch<TdataInspectResponse>('/api/webapp/convert/tdata/inspect', {
        method: 'POST',
        body: JSON.stringify({
          job_id: needPasscodeJobId,
          passcode: trimmed,
        }),
      });

      if (inspected.stage === 'need_passcode' && inspected.job_id) {
        setNeedPasscodeJobId(inspected.job_id);
        hapticNotify('warning');
        onError('Введите локальный код-пароль от TData.');
        return;
      }

      const accounts = inspected.accounts ?? [];
      setNeedPasscodeJobId(null);
      setPasscodeUnlockValue('');
      setShowUnlockPasscode(false);

      if (accounts.length === 1) {
        const runRes = await apiFetch<ConverterRunResponse>('/api/webapp/convert/tdata/run', {
          method: 'POST',
          body: JSON.stringify({
            job_id: inspected.job_id,
            direction,
            session_pack: sessionPack,
            indices: [accounts[0].index],
          }),
        });
        setResults(runRes.results);
        onAccessUpdate(runRes.access, { preserveView: true });
        hapticNotify('success');
        if (runRes.notice) onNotice(runRes.notice);
      } else {
        setTdataJobId(inspected.job_id);
        setTdataAccounts(accounts);
        setSelectedIndices(accounts.map((a) => a.index));
        hapticImpact('medium');
      }
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Неверный локальный код-пароль от TData.');
    } finally {
      setBusy(false);
    }
  };

  const handleRunSelectedTdata = async (indicesToRun: number[]) => {
    if (!tdataJobId || indicesToRun.length === 0) {
      onError('Выберите хотя бы один аккаунт для конвертации.');
      return;
    }

    setBusy(true);
    try {
      const res = await apiFetch<ConverterRunResponse>('/api/webapp/convert/tdata/run', {
        method: 'POST',
        body: JSON.stringify({
          job_id: tdataJobId,
          direction,
          session_pack: sessionPack,
          indices: indicesToRun,
        }),
      });
      setResults(res.results);
      onAccessUpdate(res.access, { preserveView: true });
      hapticNotify('success');
      if (res.notice) onNotice(res.notice);
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Ошибка конвертации TData.');
    } finally {
      setBusy(false);
    }
  };

  const toggleIndex = (idx: number) => {
    setSelectedIndices((prev) =>
      prev.includes(idx) ? prev.filter((item) => item !== idx) : [...prev, idx]
    );
  };

  return (
    <div className="space-y-4">
      <div>
        <h2 className="font-display text-lg sm:text-xl font-semibold text-white tracking-tight">
          Конвертер форматов
        </h2>
        <p className="text-xs sm:text-sm text-slate-400">
          Преобразование между TData, .session + .json и StringSession с выбором аккаунтов
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        {DIRECTIONS.map((item) => {
          const Icon = item.icon;
          const active = item.id === direction;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => handleSelectDirection(item.id)}
              className={`rounded-2xl p-3.5 text-left transition min-h-[82px] flex flex-col justify-between ${
                active ? 'liquid-tile-active' : 'liquid-tile'
              }`}
            >
              <Icon className={`h-4 w-4 ${active ? 'text-sky-400' : 'text-slate-400'}`} />
              <div className="mt-2">
                <div className="text-sm font-semibold text-white">{item.title}</div>
                <div className="text-xs text-slate-400 mt-0.5 leading-snug">{item.desc}</div>
              </div>
            </button>
          );
        })}
      </div>

      {results ? (
        <div className="space-y-4">
          {results.map((item, idx) => (
            <ArtifactOutputs
              key={`${item.label}-${idx}`}
              title={`Аккаунт: ${item.label}`}
              subtitle={currentDir.title}
              artifacts={item.artifacts}
              strings={item.strings ?? null}
              onNotice={onNotice}
              onError={onError}
            />
          ))}
          <div className="flex flex-wrap items-center gap-2.5">
            {results.flatMap((r) => r.artifacts).length > 1 ? (
              <button
                type="button"
                disabled={zipAllBusy}
                onClick={async () => {
                  const allTokens = results.flatMap((r) => r.artifacts.map((a) => a.token));
                  setZipAllBusy(true);
                  try {
                    await downloadArtifactsZip(allTokens, `converted_${results.length}_accounts.zip`);
                    hapticNotify('success');
                    onNotice('Общий архив со всеми файлами скачан.');
                  } catch (err) {
                    hapticNotify('error');
                    onError(err instanceof Error ? err.message : 'Не удалось скачать общий архив.');
                  } finally {
                    setZipAllBusy(false);
                  }
                }}
                className="liquid-btn-primary rounded-xl px-4 py-2.5 text-sm inline-flex items-center gap-2 min-h-[44px]"
              >
                {zipAllBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileArchive className="h-4 w-4" />}
                Скачать все файлы архивом (.zip)
              </button>
            ) : null}
            <button
              type="button"
              onClick={clearJob}
              className="liquid-btn-ghost rounded-xl px-4 py-2.5 text-sm inline-flex items-center gap-2 min-h-[44px]"
            >
              <RotateCcw className="h-4 w-4" />
              Новая конвертация
            </button>
          </div>
        </div>
      ) : tdataAccounts.length > 1 && tdataJobId ? (
        <div className="liquid-glass rounded-2xl p-4 sm:p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.08] pb-3">
            <div>
              <h3 className="font-display text-base font-semibold text-white">
                Найдено аккаунтов: {tdataAccounts.length}
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Отметьте нужные аккаунты из архива для конвертации
              </p>
            </div>
            <button
              type="button"
              onClick={clearJob}
              className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs min-h-[40px]"
            >
              Сбросить
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {tdataAccounts.map((acc) => {
              const checked = selectedIndices.includes(acc.index);
              return (
                <button
                  key={acc.index}
                  type="button"
                  onClick={() => toggleIndex(acc.index)}
                  className={`rounded-xl px-3.5 py-3 text-left flex items-center gap-3 min-h-[48px] ${
                    checked ? 'liquid-tile-active' : 'liquid-tile'
                  }`}
                >
                  {checked ? (
                    <CheckSquare className="h-4 w-4 text-sky-400 shrink-0" />
                  ) : (
                    <Square className="h-4 w-4 text-slate-500 shrink-0" />
                  )}
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-white truncate">{acc.label}</div>
                    {acc.user_id ? (
                      <div className="text-xs text-slate-400 font-mono tabular-nums">ID: {acc.user_id}</div>
                    ) : null}
                  </div>
                </button>
              );
            })}
          </div>

          {direction === 'tdata_to_session' ? (
            <div className="space-y-2 pt-1 border-t border-white/[0.08]">
              <div className="text-xs font-medium text-slate-300">Формат выдачи .session + .json</div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => {
                    hapticImpact('light');
                    setSessionPack('separate');
                  }}
                  className={`rounded-xl px-3.5 py-2.5 text-xs font-medium inline-flex items-center justify-center gap-2 min-h-[42px] transition ${
                    sessionPack === 'separate' ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                  }`}
                >
                  <FileCode2 className="h-3.5 w-3.5 text-sky-400" />
                  Отдельными файлами (.session + .json)
                </button>
                <button
                  type="button"
                  onClick={() => {
                    hapticImpact('light');
                    setSessionPack('zip');
                  }}
                  className={`rounded-xl px-3.5 py-2.5 text-xs font-medium inline-flex items-center justify-center gap-2 min-h-[42px] transition ${
                    sessionPack === 'zip' ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                  }`}
                >
                  <FileArchive className="h-3.5 w-3.5 text-sky-400" />
                  Упаковать в .zip архив
                </button>
              </div>
            </div>
          ) : null}

          <div className="flex flex-wrap items-center gap-2.5 pt-1">
            <button
              type="button"
              disabled={busy || selectedIndices.length === 0}
              onClick={() => handleRunSelectedTdata(selectedIndices)}
              className="liquid-btn-primary rounded-xl px-4 py-3 text-sm inline-flex items-center gap-2 min-h-[46px]"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRightLeft className="h-4 w-4" />}
              Конвертировать выбранные ({selectedIndices.length})
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => handleRunSelectedTdata(tdataAccounts.map((a) => a.index))}
              className="liquid-btn-ghost rounded-xl px-4 py-3 text-sm min-h-[46px]"
            >
              Выбрать и конвертировать все
            </button>
          </div>
        </div>
      ) : needPasscodeJobId ? (
        <div className="liquid-glass rounded-2xl p-4 sm:p-5 space-y-4">
          <div className="flex items-start justify-between gap-3 border-b border-white/[0.08] pb-3">
            <div className="flex items-start gap-3">
              <div className="h-10 w-10 rounded-xl bg-amber-500/15 border border-amber-400/25 flex items-center justify-center shrink-0">
                <Lock className="h-5 w-5 text-amber-300" />
              </div>
              <div>
                <h3 className="font-display text-base font-semibold text-white">
                  Требуется локальный код-пароль TData
                </h3>
                <p className="text-xs text-slate-400 mt-0.5 leading-relaxed">
                  Архив уже загружен и сохранён. Введите локальный пароль от Telegram Desktop, чтобы расшифровать и продолжить без повторной загрузки.
                </p>
              </div>
            </div>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="tdata-unlock-passcode" className="text-xs font-medium text-slate-300">
              Локальный код-пароль
            </label>
            <div className="relative">
              <input
                id="tdata-unlock-passcode"
                type={showUnlockPasscode ? 'text' : 'password'}
                value={passcodeUnlockValue}
                autoFocus
                onChange={(e) => setPasscodeUnlockValue(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !busy && passcodeUnlockValue.trim()) {
                    e.preventDefault();
                    handleUnlockTdataPasscode();
                  }
                }}
                placeholder="Введите пароль TData"
                className="w-full rounded-xl bg-slate-950/60 border border-white/10 px-3.5 py-3 pr-11 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:border-sky-400/60 transition min-h-[46px]"
              />
              <button
                type="button"
                onClick={() => setShowUnlockPasscode((v) => !v)}
                className="absolute right-2 top-1/2 -translate-y-1/2 p-2 text-slate-400 hover:text-white transition"
                aria-label={showUnlockPasscode ? 'Скрыть пароль' : 'Показать пароль'}
              >
                {showUnlockPasscode ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 pt-1">
            <button
              type="button"
              disabled={busy || !passcodeUnlockValue.trim()}
              onClick={handleUnlockTdataPasscode}
              className="liquid-btn-primary rounded-xl px-4 py-3 text-sm inline-flex items-center gap-2 min-h-[46px]"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <KeyRound className="h-4 w-4" />}
              Расшифровать и продолжить
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={clearJob}
              className="liquid-btn-ghost rounded-xl px-4 py-3 text-sm min-h-[46px]"
            >
              Отмена
            </button>
          </div>
        </div>
      ) : (
        <div className="liquid-glass rounded-2xl p-4 sm:p-5 space-y-4">
          <input
            ref={fileInputRef}
            type="file"
            multiple={currentDir.mode === 'session'}
            accept={currentDir.mode === 'session' ? '.session,.json,.zip' : '.zip'}
            onChange={(e) => handleFilesPick(e.target.files)}
            className="hidden"
            id="converter-file-input"
          />

          <label
            htmlFor="converter-file-input"
            className="liquid-tile rounded-2xl border-dashed border-white/20 p-6 flex flex-col items-center justify-center text-center cursor-pointer min-h-[156px]"
          >
            <Upload className="h-7 w-7 text-sky-400 mb-2.5" />
            <div className="text-sm font-medium text-white">
              {currentDir.mode === 'session'
                ? 'Загрузите .session и .json (или .zip архив)'
                : 'Загрузите .zip архив с папкой tdata'}
            </div>
            <div className="text-xs text-slate-400 mt-1">
              {currentDir.mode === 'session'
                ? 'Поддерживается выбор нескольких файлов сразу или пакета внутри .zip'
                : 'Архив будет проверен на наличие аккаунтов перед запуском'}
            </div>
          </label>

          {selectedFiles.length > 0 ? (
            <div className="space-y-2">
              {selectedFiles.map((f) => (
                <div
                  key={`${f.name}-${f.size}`}
                  className="liquid-tile rounded-xl px-3.5 py-2.5 flex items-center justify-between text-xs font-mono"
                >
                  <span className="text-slate-200 truncate">{f.name}</span>
                  <span className="text-slate-400 tabular-nums shrink-0 ml-3">{formatBytes(f.size)}</span>
                </div>
              ))}
            </div>
          ) : null}

          {currentDir.mode === 'session' ? (
            <button
              type="button"
              onClick={() => setAllowNoJson((v) => !v)}
              className="liquid-tile rounded-xl px-3.5 py-2.5 w-full sm:w-auto inline-flex items-center gap-2.5 text-xs text-slate-200 min-h-[42px]"
            >
              {allowNoJson ? (
                <CheckSquare className="h-4 w-4 text-sky-400" />
              ) : (
                <Square className="h-4 w-4 text-slate-500" />
              )}
              Конвертировать без файла .json (стандартные параметры Desktop API)
            </button>
          ) : (
            <div className="space-y-3">
              <div className="space-y-1.5">
                <label
                  htmlFor="converter-tdata-passcode"
                  className="text-xs font-medium text-slate-300 flex items-center gap-1.5"
                >
                  <KeyRound className="h-3.5 w-3.5 text-sky-400" />
                  Локальный пароль TData (если установлен)
                </label>
                <input
                  id="converter-tdata-passcode"
                  type="password"
                  value={tdataPasscode}
                  onChange={(e) => setTdataPasscode(e.target.value)}
                  placeholder="Оставьте пустым, если пароля нет"
                  autoComplete="off"
                  className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 outline-none"
                />
              </div>

              {direction === 'tdata_to_session' ? (
                <div className="space-y-2">
                  <div className="text-xs font-medium text-slate-300">Как выдать .session + .json</div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        hapticImpact('light');
                        setSessionPack('separate');
                      }}
                      className={`rounded-xl px-3.5 py-2.5 text-xs font-medium inline-flex items-center justify-center gap-2 min-h-[42px] transition ${
                        sessionPack === 'separate' ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                      }`}
                    >
                      <FileCode2 className="h-3.5 w-3.5 text-sky-400" />
                      Отдельными файлами (.session + .json)
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        hapticImpact('light');
                        setSessionPack('zip');
                      }}
                      className={`rounded-xl px-3.5 py-2.5 text-xs font-medium inline-flex items-center justify-center gap-2 min-h-[42px] transition ${
                        sessionPack === 'zip' ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                      }`}
                    >
                      <FileArchive className="h-3.5 w-3.5 text-sky-400" />
                      Упаковать в .zip архив
                    </button>
                  </div>
                </div>
              ) : null}
            </div>
          )}

          <div className="pt-1">
            <button
              type="button"
              disabled={busy || selectedFiles.length === 0}
              onClick={currentDir.mode === 'session' ? handleConvertSession : handleInspectOrRunTdata}
              className="liquid-btn-primary w-full sm:w-auto rounded-xl px-5 py-3 text-sm inline-flex items-center justify-center gap-2 min-h-[46px] whitespace-nowrap"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRightLeft className="h-4 w-4" />}
              {currentDir.mode === 'session' ? 'Запустить конвертацию' : 'Проверить и конвертировать'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
};

// ============================================================================
// TAB 3: SETTINGS & SUPPORT
// ============================================================================

const SettingsSupportTab: React.FC<{
  proxy: ProxySummary;
  allowProxySection?: boolean;
  adminContact: string;
  onProxyUpdate: (proxy: ProxySummary) => void;
  onNotice: (message: string) => void;
  onError: (message: string) => void;
}> = ({ proxy, allowProxySection = true, adminContact, onProxyUpdate, onNotice, onError }) => {
  const [proxyInput, setProxyInput] = useState('');
  const [proxyBusy, setProxyBusy] = useState(false);
  const [testResult, setTestResult] = useState<{ ok: boolean; detail: string } | null>(null);
  const [pubProxySearch, setPubProxySearch] = useState('');
  const [pubProxyPage, setPubProxyPage] = useState(0);
  const [pubRefreshBusy, setPubRefreshBusy] = useState(false);

  const [ticket, setTicket] = useState<SupportTicket | null>(null);
  const [ticketLoading, setTicketLoading] = useState(false);
  const [messageText, setMessageText] = useState('');
  const [attachment, setAttachment] = useState<File | null>(null);
  const [supportBusy, setSupportBusy] = useState(false);

  const fileRef = useRef<HTMLInputElement | null>(null);
  const inTelegram = isInsideTelegram();

  const handleRefreshPublicProxies = useCallback(
    async (silent = false) => {
      if (!inTelegram) {
        if (!silent) onNotice('Список публичных прокси актуален (превью).');
        return;
      }
      setPubRefreshBusy(true);
      try {
        let nextProxy: ProxySummary | null = null;
        try {
          const res = await apiFetch<{ proxy: ProxySummary }>('/api/webapp/proxy/list');
          if (res?.proxy) nextProxy = res.proxy;
        } catch {
          const boot = await apiFetch<BootstrapResponse>('/api/webapp/bootstrap');
          if (boot?.proxy) nextProxy = boot.proxy;
        }
        if (nextProxy) {
          onProxyUpdate(nextProxy);
          if (!silent) {
            hapticImpact('light');
            onNotice(`Список обновлён: доступно публ. прокси — ${(nextProxy.public_proxies ?? []).length}.`);
          }
        }
      } catch (err) {
        if (!silent) {
          hapticNotify('error');
          onError(err instanceof Error ? err.message : 'Не удалось обновить список публичных прокси.');
        }
      } finally {
        setPubRefreshBusy(false);
      }
    },
    [inTelegram, onError, onNotice, onProxyUpdate]
  );

  useEffect(() => {
    if (!allowProxySection || !inTelegram) return;
    void handleRefreshPublicProxies(true);
  }, [allowProxySection, inTelegram, handleRefreshPublicProxies]);

  const loadTicket = useCallback(async () => {
    if (!inTelegram) return;
    setTicketLoading(true);
    try {
      const res = await apiFetch<SupportTicketResponse>('/api/webapp/support/ticket');
      setTicket(res.ticket);
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Не удалось загрузить тикет.');
    } finally {
      setTicketLoading(false);
    }
  }, [inTelegram, onError]);

  useEffect(() => {
    void loadTicket();
  }, [loadTicket]);

  const handleSaveProxy = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inTelegram) {
      onError('Откройте Mini App через Telegram-бота, чтобы сохранить прокси.');
      return;
    }
    if (!proxyInput.trim()) {
      onError('Укажите строку прокси.');
      return;
    }

    setProxyBusy(true);
    setTestResult(null);
    try {
      const res = await apiFetch<{ proxy: ProxySummary; test: { ok: boolean; detail: string } }>(
        '/api/webapp/proxy/set',
        { method: 'POST', body: JSON.stringify({ raw: proxyInput.trim() }) }
      );
      onProxyUpdate(res.proxy);
      setTestResult(res.test);
      setProxyInput('');
      hapticNotify(res.test.ok ? 'success' : 'warning');
      onNotice(res.test.ok ? 'Прокси сохранён и проверен.' : 'Прокси сохранён, но тест не прошёл.');
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Неверный формат прокси.');
    } finally {
      setProxyBusy(false);
    }
  };

  const handleToggleProxy = async () => {
    if (!inTelegram) {
      const nextEnabled = !proxy.enabled;
      onProxyUpdate({ ...proxy, enabled: nextEnabled });
      onNotice(nextEnabled ? 'Прокси включён (предпросмотр).' : 'Прокси поставлен на паузу (предпросмотр).');
      return;
    }
    setProxyBusy(true);
    try {
      const res = await apiFetch<{ proxy: ProxySummary }>('/api/webapp/proxy/toggle', { method: 'POST' });
      onProxyUpdate(res.proxy);
      hapticImpact('light');
      onNotice(
        res.proxy.mode === 'public'
          ? res.proxy.enabled
            ? 'Публичный прокси включён.'
            : 'Публичный прокси поставлен на паузу.'
          : res.proxy.enabled
            ? 'Персональный прокси включён.'
            : 'Персональный прокси поставлен на паузу.'
      );
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось переключить прокси.');
    } finally {
      setProxyBusy(false);
    }
  };

  const handleTestProxy = async () => {
    if (!inTelegram) {
      setTestResult({ ok: true, detail: `Соединение активно · ${formatProxyShortLabel(proxy)} · 142 ms` });
      return;
    }
    setProxyBusy(true);
    setTestResult(null);
    try {
      const res = await apiFetch<{ ok: boolean; detail: string; proxy?: ProxySummary }>(
        '/api/webapp/proxy/test',
        { method: 'POST' }
      );
      if (res.proxy) {
        onProxyUpdate(res.proxy);
      }
      setTestResult(res);
      hapticNotify(res.ok ? 'success' : 'error');
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось проверить прокси.');
    } finally {
      setProxyBusy(false);
    }
  };

  const handleDeleteProxy = async () => {
    if (!inTelegram) {
      onProxyUpdate({
        ...proxy,
        configured: false,
        enabled: false,
        mode: 'none',
        public_id: null,
        public_label: null,
        display_label: null,
        public_proxies: proxy.public_proxies.map((p) => ({ ...p, selected: false })),
      });
      return;
    }
    setProxyBusy(true);
    setTestResult(null);
    try {
      const res = await apiFetch<{ proxy: ProxySummary }>('/api/webapp/proxy/delete', { method: 'POST' });
      onProxyUpdate(res.proxy);
      hapticImpact('medium');
      onNotice(
        proxy.mode === 'public' ? 'Публичный прокси отключён.' : 'Персональный прокси удалён.'
      );
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось удалить прокси.');
    } finally {
      setProxyBusy(false);
    }
  };

  const handleSelectPublicProxy = async (pubId: string) => {
    if (!inTelegram) {
      const picked = proxy.public_proxies.find((p) => p.id === pubId);
      if (!picked) return;
      onProxyUpdate({
        ...proxy,
        configured: true,
        enabled: true,
        mode: 'public',
        public_id: picked.id,
        public_label: picked.label,
        masked_url: picked.masked_url,
        country_code: picked.country_code,
        country_name: picked.country_name,
        dial_code: picked.dial_code,
        flag: picked.flag,
        ip: picked.ip,
        host: picked.host,
        display_label: picked.display_label,
        public_proxies: proxy.public_proxies.map((p) => ({ ...p, selected: p.id === pubId })),
      });
      setTestResult({ ok: true, detail: `Подключён прокси ${formatProxyShortLabel(picked)}` });
      return;
    }
    setProxyBusy(true);
    setTestResult(null);
    try {
      const res = await apiFetch<{ proxy: ProxySummary; test: { ok: boolean; detail: string } }>(
        '/api/webapp/proxy/select-public',
        { method: 'POST', body: JSON.stringify({ id: pubId }) }
      );
      onProxyUpdate(res.proxy);
      setTestResult(res.test);
      hapticNotify(res.test.ok ? 'success' : 'warning');
      onNotice(
        res.test.ok
          ? `Выбран прокси: ${formatProxyShortLabel(res.proxy)}`
          : 'Публичный прокси выбран, но проверка IP завершилась с предупреждением.'
      );
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось выбрать публичный прокси.');
    } finally {
      setProxyBusy(false);
    }
  };

  const handleSendSupport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inTelegram) {
      onError('Откройте Mini App через Telegram-бота, чтобы написать в поддержку.');
      return;
    }
    if (!messageText.trim() && !attachment) {
      onError('Введите сообщение или прикрепите файл.');
      return;
    }

    setSupportBusy(true);
    try {
      const form = new FormData();
      form.append('text', messageText.trim());
      if (attachment) form.append('file', attachment, attachment.name);

      const res = await apiFetch<SupportTicketResponse>('/api/webapp/support/send', {
        method: 'POST',
        body: form,
      });
      setTicket(res.ticket);
      setMessageText('');
      setAttachment(null);
      if (fileRef.current) fileRef.current.value = '';
      hapticNotify('success');
      onNotice('Сообщение отправлено администратору.');
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось отправить обращение.');
    } finally {
      setSupportBusy(false);
    }
  };

  const handleCloseTicket = async () => {
    if (!ticket) return;
    setSupportBusy(true);
    try {
      await apiFetch('/api/webapp/support/close', {
        method: 'POST',
        body: JSON.stringify({ ticket_id: ticket.ticket_id }),
      });
      setTicket(null);
      hapticImpact('medium');
      onNotice(`Тикет #${ticket.ticket_id} закрыт.`);
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось закрыть тикет.');
    } finally {
      setSupportBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h2 className="font-display text-lg sm:text-xl font-semibold text-white tracking-tight">
          Прокси и поддержка
        </h2>
        <p className="text-xs sm:text-sm text-slate-400">
          Персональный сетевой маршрут для авторизаций и прямой диалог с поддержкой
        </p>
      </div>

      <div className={`grid grid-cols-1 ${allowProxySection ? 'lg:grid-cols-12' : ''} gap-4`}>
        {allowProxySection ? (
          <div className="lg:col-span-5 liquid-glass rounded-2xl p-4 sm:p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-white/[0.08] pb-3">
              <div className="flex items-center gap-2">
                <Globe className="h-4 w-4 text-sky-400" />
                <h3 className="font-display text-base font-semibold text-white">Сетевой прокси</h3>
              </div>
              <span className="font-mono text-xs text-slate-400">
                {proxy.configured ? (proxy.enabled ? 'Включён' : 'Пауза') : 'Не задан'}
              </span>
            </div>

            {proxy.configured ? (
              <div className="liquid-tile rounded-xl p-3.5 space-y-3">
                <div className="space-y-1">
                  <div className="text-[11px] uppercase tracking-[0.08em] text-slate-500">
                    {proxy.mode === 'public' ? 'Публичный прокси' : 'Персональный прокси'}
                  </div>
                  <div className="text-xs font-medium text-slate-100 break-all">
                    {formatProxyShortLabel(proxy)}
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-2">
                  <button
                    type="button"
                    disabled={proxyBusy}
                    onClick={handleToggleProxy}
                    className="liquid-btn-ghost rounded-xl py-2 px-2 text-xs inline-flex items-center justify-center gap-1.5 min-h-[40px] whitespace-nowrap"
                  >
                    <Power className={`h-3.5 w-3.5 ${proxy.enabled ? 'text-emerald-400' : 'text-amber-400'}`} />
                    {proxy.enabled ? 'Пауза' : 'Вкл.'}
                  </button>
                  <button
                    type="button"
                    disabled={proxyBusy}
                    onClick={handleTestProxy}
                    className="liquid-btn-ghost rounded-xl py-2 px-2 text-xs inline-flex items-center justify-center gap-1.5 min-h-[40px] whitespace-nowrap"
                  >
                    {proxyBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Activity className="h-3.5 w-3.5 text-sky-400" />}
                    Тест IP
                  </button>
                  <button
                    type="button"
                    disabled={proxyBusy}
                    onClick={handleDeleteProxy}
                    className="liquid-btn-ghost rounded-xl py-2 px-2 text-xs inline-flex items-center justify-center gap-1.5 text-rose-300 min-h-[40px] whitespace-nowrap"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    {proxy.mode === 'public' ? 'Сброс' : 'Удалить'}
                  </button>
                </div>
              </div>
            ) : null}

            {testResult ? (
              <div
                className={`rounded-xl px-3.5 py-2.5 text-xs border flex items-start gap-2 ${
                  testResult.ok
                    ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200'
                    : 'bg-rose-500/10 border-rose-500/30 text-rose-200'
                }`}
              >
                {testResult.ok ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5 text-emerald-400" />
                ) : (
                  <XCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-400" />
                )}
                <span className="font-mono break-all">{testResult.detail}</span>
              </div>
            ) : null}

            {(() => {
              const allPubs = proxy.public_proxies ?? [];
              const q = pubProxySearch.trim().toLowerCase();
              const filteredPubs = q
                ? allPubs.filter((pub) => {
                    const haystack = [
                      formatProxyShortLabel(pub),
                      pub.label,
                      pub.masked_url,
                      pub.country_name || '',
                      pub.country_code || '',
                      pub.dial_code || '',
                      pub.ip || '',
                    ]
                      .join(' ')
                      .toLowerCase();
                    return haystack.includes(q);
                  })
                : allPubs;
              const pageSize = 20;
              const totalPages = Math.max(1, Math.ceil(filteredPubs.length / pageSize));
              const safePage = Math.max(0, Math.min(pubProxyPage, totalPages - 1));
              const pageItems = filteredPubs.slice(safePage * pageSize, (safePage + 1) * pageSize);

              return (
                <div className="space-y-2 border-t border-white/[0.08] pt-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="text-xs font-medium text-slate-200 truncate">Публ. прокси от админа</span>
                      <span className="text-[11px] font-mono text-slate-400 tabular-nums shrink-0">
                        {filteredPubs.length === allPubs.length
                          ? `${allPubs.length} шт.`
                          : `${filteredPubs.length} из ${allPubs.length}`}
                      </span>
                    </div>
                    <button
                      type="button"
                      disabled={pubRefreshBusy || proxyBusy}
                      onClick={() => void handleRefreshPublicProxies(false)}
                      className="liquid-btn-ghost rounded-lg px-2.5 py-1 text-[11px] inline-flex items-center gap-1.5 min-h-[30px] shrink-0"
                    >
                      <RefreshCw className={`h-3 w-3 ${pubRefreshBusy ? 'animate-spin' : ''}`} />
                      Обновить
                    </button>
                  </div>

                  {allPubs.length === 0 ? (
                    <div className="rounded-xl border border-white/[0.08] bg-white/[0.02] px-3 py-4 text-center text-xs text-slate-400 leading-relaxed">
                      Активных публичных прокси пока нет. Если администратор только что загрузил список, нажмите «Обновить» или добавьте свой прокси ниже.
                    </div>
                  ) : (
                    <>
                      {allPubs.length > 8 ? (
                        <div className="relative">
                          <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                          <input
                            type="text"
                            placeholder="Поиск по стране, коду или IP..."
                            value={pubProxySearch}
                            onChange={(e) => {
                              setPubProxySearch(e.target.value);
                              setPubProxyPage(0);
                            }}
                            className="liquid-input w-full rounded-xl pl-8 pr-3 py-2 text-xs min-h-[38px]"
                          />
                        </div>
                      ) : null}

                      <div className="space-y-1.5 max-h-[280px] overflow-y-auto pr-0.5">
                        {pageItems.length === 0 ? (
                          <div className="py-4 text-center text-xs text-slate-500">По запросу прокси не найдены</div>
                        ) : (
                          pageItems.map((pub) => (
                            <button
                              key={pub.id}
                              type="button"
                              disabled={proxyBusy}
                              onClick={() => handleSelectPublicProxy(pub.id)}
                              className={`w-full rounded-xl px-3 py-2.5 text-left transition flex items-center justify-between gap-2 min-h-[44px] ${
                                pub.selected ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-200'
                              }`}
                            >
                              <div className="min-w-0">
                                <div className="text-xs font-medium truncate">{formatProxyShortLabel(pub)}</div>
                              </div>
                              <span
                                className={`text-[11px] font-mono shrink-0 px-2 py-0.5 rounded-md ${
                                  pub.selected
                                    ? 'bg-sky-400/20 text-sky-200'
                                    : 'bg-white/[0.06] text-slate-300'
                                }`}
                              >
                                {pub.selected ? 'Выбран' : 'Выбрать'}
                              </span>
                            </button>
                          ))
                        )}
                      </div>

                      {totalPages > 1 ? (
                        <div className="flex items-center justify-between gap-2 pt-1">
                          <button
                            type="button"
                            disabled={safePage === 0}
                            onClick={() => setPubProxyPage(Math.max(0, safePage - 1))}
                            className="liquid-btn-ghost rounded-lg px-2.5 py-1.5 text-[11px] inline-flex items-center gap-1 disabled:opacity-40 min-h-[32px]"
                          >
                            <ChevronLeft className="h-3.5 w-3.5" />
                            Назад
                          </button>
                          <span className="text-[11px] font-mono text-slate-400 tabular-nums">
                            Стр. {safePage + 1} / {totalPages}
                          </span>
                          <button
                            type="button"
                            disabled={safePage + 1 >= totalPages}
                            onClick={() => setPubProxyPage(Math.min(totalPages - 1, safePage + 1))}
                            className="liquid-btn-ghost rounded-lg px-2.5 py-1.5 text-[11px] inline-flex items-center gap-1 disabled:opacity-40 min-h-[32px]"
                          >
                            Вперёд
                            <ChevronRight className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      ) : null}
                    </>
                  )}
                </div>
              );
            })()}

            <form onSubmit={handleSaveProxy} className="space-y-3 border-t border-white/[0.08] pt-3">
              <div className="space-y-1.5">
                <label className="block text-xs text-slate-300 font-medium" htmlFor="proxy-raw-input">
                  {proxy.mode === 'personal' ? 'Заменить персональный прокси' : 'Свой персональный прокси'}
                </label>
                <input
                  id="proxy-raw-input"
                  type="text"
                  placeholder="socks5://user:pass@ip:port или ip:port:user:pass"
                  value={proxyInput}
                  onChange={(e) => setProxyInput(e.target.value)}
                  className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-xs font-mono min-h-[44px]"
                />
                <p className="text-[11px] text-slate-500 leading-relaxed">
                  Поддержка SOCKS5, SOCKS4 и HTTP. Форматы: <span className="font-mono">socks5://user:pass@host:port</span>{' '}
                  или <span className="font-mono">host:port:user:pass</span>.
                </p>
              </div>
              <button
                type="submit"
                disabled={proxyBusy || !proxyInput.trim()}
                className="liquid-btn-primary w-full rounded-xl py-2.5 px-4 text-xs inline-flex items-center justify-center gap-2 min-h-[44px]"
              >
                {proxyBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Globe className="h-3.5 w-3.5" />}
                Сохранить и проверить IP
              </button>
            </form>
          </div>
        ) : null}

        <div
          className={`${
            allowProxySection ? 'lg:col-span-7' : ''
          } liquid-glass rounded-2xl p-4 sm:p-5 flex flex-col justify-between space-y-4`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.08] pb-3">
            <div>
              <div className="flex items-center gap-2">
                <MessageSquare className="h-4 w-4 text-sky-400" />
                <h3 className="font-display text-base font-semibold text-white">
                  {ticket ? `Тикет #${ticket.ticket_id}` : 'Обращение в поддержку'}
                </h3>
              </div>
              <p className="text-xs text-slate-400 mt-0.5 font-mono">Контакт: {adminContact}</p>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={loadTicket}
                disabled={ticketLoading}
                className="liquid-btn-ghost rounded-xl p-2 text-xs min-h-[40px] min-w-[40px] inline-flex items-center justify-center"
                aria-label="Обновить переписку"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${ticketLoading ? 'animate-spin' : ''}`} />
              </button>
              {ticket ? (
                <button
                  type="button"
                  onClick={handleCloseTicket}
                  disabled={supportBusy}
                  className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs text-rose-300 min-h-[40px] whitespace-nowrap"
                >
                  Закрыть тикет
                </button>
              ) : null}
            </div>
          </div>

          <div className="space-y-2.5 max-h-[300px] overflow-y-auto pr-1">
            {ticket && ticket.messages.length > 0 ? (
              ticket.messages.map((msg, idx) => {
                const isAdmin = msg.sender === 'admin';
                return (
                  <div
                    key={`${msg.ts}-${idx}`}
                    className={`rounded-xl px-3.5 py-2.5 text-sm ${
                      isAdmin ? 'liquid-tile-active ml-0 mr-6' : 'liquid-tile ml-6 mr-0'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="text-[11px] uppercase tracking-[0.08em] font-medium text-slate-400">
                        {isAdmin ? 'Поддержка' : 'Вы'}
                      </span>
                      <span className="text-[11px] font-mono text-slate-500 tabular-nums">
                        {formatDateTimeRu(msg.ts)}
                      </span>
                    </div>
                    <div className="text-slate-100 whitespace-pre-wrap break-words text-xs sm:text-sm">
                      {msg.text}
                    </div>
                  </div>
                );
              })
            ) : (
              <div className="liquid-tile rounded-xl p-4 text-xs text-slate-400 text-center">
                Опишите ваш вопрос или проблему ниже — сообщение сразу поступит администратору.
              </div>
            )}
          </div>

          <form onSubmit={handleSendSupport} className="space-y-2.5 pt-2 border-t border-white/[0.08]">
            <textarea
              rows={3}
              placeholder="Напишите сообщение в поддержку..."
              value={messageText}
              onChange={(e) => setMessageText(e.target.value)}
              className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-sm resize-none"
            />
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <input
                  ref={fileRef}
                  type="file"
                  id="support-file-input"
                  className="hidden"
                  onChange={(e) => setAttachment(e.target.files?.[0] ?? null)}
                />
                <label
                  htmlFor="support-file-input"
                  className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs inline-flex items-center gap-1.5 cursor-pointer min-h-[42px] whitespace-nowrap"
                >
                  <Paperclip className="h-3.5 w-3.5 text-slate-300" />
                  {attachment ? attachment.name : 'Прикрепить файл'}
                </label>
                {attachment ? (
                  <button
                    type="button"
                    onClick={() => {
                      setAttachment(null);
                      if (fileRef.current) fileRef.current.value = '';
                    }}
                    className="text-xs text-slate-400 hover:text-white px-2"
                  >
                    Сбросить
                  </button>
                ) : null}
              </div>

              <button
                type="submit"
                disabled={supportBusy || (!messageText.trim() && !attachment)}
                className="liquid-btn-primary rounded-xl px-4 py-2.5 text-xs inline-flex items-center gap-1.5 min-h-[42px] whitespace-nowrap"
              >
                {supportBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                Отправить
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};

// ============================================================================
// TAB 4: ADMIN PANEL (OWNER_ID ONLY)
// ============================================================================

type AdminSection =
  | 'licenses'
  | 'keys'
  | 'online'
  | 'stars'
  | 'addons'
  | 'tickets'
  | 'proxies'
  | 'errors'
  | 'announcements'
  | 'design'
  | 'database';

interface LicenseEditTarget {
  target: string;
  label: string;
  user_id: number | null;
  username: string | null;
  current: AdminLicenseItem | null;
}

const RGB_PRESETS: { label: string; rgb: [number, number, number]; rgb2: [number, number, number] }[] = [
  { label: 'Неон Cyan → Фиолет', rgb: [56, 189, 248], rgb2: [168, 85, 247] },
  { label: 'Фиолет → Роза', rgb: [168, 85, 247], rgb2: [244, 63, 94] },
  { label: 'Изумруд → Циан', rgb: [16, 185, 129], rgb2: [56, 189, 248] },
  { label: 'Рубин → Янтарь', rgb: [244, 63, 94], rgb2: [245, 158, 11] },
  { label: 'Арктика', rgb: [125, 211, 252], rgb2: [99, 102, 241] },
];

const AdminTab: React.FC<{
  uiSettings: UiSettings;
  onUiSettingsUpdate: (settings: UiSettings) => void;
  onStarsOfferUpdate?: (offer: StarsOffer) => void;
  onAnnouncementsRefresh: () => Promise<void> | void;
  onNotice: (message: string) => void;
  onError: (message: string) => void;
}> = ({
  uiSettings,
  onUiSettingsUpdate,
  onStarsOfferUpdate,
  onAnnouncementsRefresh,
  onNotice,
  onError,
}) => {
  const [section, setSection] = useState<AdminSection>('licenses');
  const [overview, setOverview] = useState<AdminOverviewResponse | null>(null);
  const [loading, setLoading] = useState(false);

  const [searchQuery, setSearchQuery] = useState('');
  const [subTarget, setSubTarget] = useState('');
  const [subDuration, setSubDuration] = useState('1m');
  const [quotaTarget, setQuotaTarget] = useState('');
  const [quotaAmount, setQuotaAmount] = useState('5');
  const [quotaDuration, setQuotaDuration] = useState('');
  const [clearTarget, setClearTarget] = useState('');
  const [clearDuration, setClearDuration] = useState('');
  const [passkeyTarget, setPasskeyTarget] = useState('');
  const [passkeySlots, setPasskeySlots] = useState('1');
  const [licenseBusy, setLicenseBusy] = useState(false);
  const [editingLicense, setEditingLicense] = useState<LicenseEditTarget | null>(null);
  const [editSubAction, setEditSubAction] = useState<'keep' | 'add' | 'set' | 'clear'>('keep');
  const [editSubDuration, setEditSubDuration] = useState('1m');
  const [editQuotaAction, setEditQuotaAction] = useState<'keep' | 'set' | 'add' | 'clear'>('keep');
  const [editQuotaAmount, setEditQuotaAmount] = useState('0');
  const [editQuotaDurMode, setEditQuotaDurMode] = useState<'keep' | 'clear' | 'set'>('keep');
  const [editQuotaDuration, setEditQuotaDuration] = useState('');
  const [editClearAccess, setEditClearAccess] = useState(false);
  const [editClearDurMode, setEditClearDurMode] = useState<'keep' | 'clear' | 'set'>('keep');
  const [editClearDuration, setEditClearDuration] = useState('');
  const [editClearQuotaAction, setEditClearQuotaAction] = useState<'keep' | 'add' | 'sub' | 'set' | 'clear'>('keep');
  const [editClearQuotaAmount, setEditClearQuotaAmount] = useState('0');

  const [editAutoAccess, setEditAutoAccess] = useState(false);
  const [editAutoDurMode, setEditAutoDurMode] = useState<'keep' | 'clear' | 'set'>('keep');
  const [editAutoDuration, setEditAutoDuration] = useState('');
  const [editAutoQuotaAction, setEditAutoQuotaAction] = useState<'keep' | 'add' | 'sub' | 'set' | 'clear'>('keep');
  const [editAutoQuotaAmount, setEditAutoQuotaAmount] = useState('0');

  const [editPasskeyAccess, setEditPasskeyAccess] = useState(false);
  const [editPasskeySlots, setEditPasskeySlots] = useState('1');
  const [editPasskeyQuotaAction, setEditPasskeyQuotaAction] = useState<'keep' | 'add' | 'sub' | 'set' | 'clear'>('keep');
  const [editPasskeyQuotaAmount, setEditPasskeyQuotaAmount] = useState('0');
  const [editConfirmDelete, setEditConfirmDelete] = useState(false);

  const [starsEnabledDraft, setStarsEnabledDraft] = useState(true);
  const [starsPackagesDraft, setStarsPackagesDraft] = useState<StarsPackage[]>([
    { id: 'pkg_5', conversions_count: 5, stars_price: 7, label: 'Старт', enabled: true },
    { id: 'pkg_10', conversions_count: 10, stars_price: 12, label: 'Популярный', enabled: true },
    { id: 'pkg_15', conversions_count: 15, stars_price: 15, label: 'Выгодный', enabled: true },
  ]);
  const [starsBusy, setStarsBusy] = useState(false);
  const starsDraftDirtyRef = useRef(false);
  const [addonsDraft, setAddonsDraft] = useState<AddonsPricingConfig>(() => cloneDefaultAddonsPricing());
  const [addonsBusy, setAddonsBusy] = useState(false);
  const addonsDraftDirtyRef = useRef(false);
  const [keyGenConversions, setKeyGenConversions] = useState('1');
  const [keyGenCount, setKeyGenCount] = useState('20');
  const [keyFilter, setKeyFilter] = useState<'all' | 'valid' | 'invalid'>('all');
  const [keyBusy, setKeyBusy] = useState(false);
  const [lastGeneratedKeys, setLastGeneratedKeys] = useState<ActivationKeyItem[]>([]);
  const [confirmClearAllKeys, setConfirmClearAllKeys] = useState(false);
  const [copiedKeyCode, setCopiedKeyCode] = useState<string | null>(null);
  const uiSettingsRef = useRef(uiSettings);
  uiSettingsRef.current = uiSettings;

  const [rgbDraft, setRgbDraft] = useState<[number, number, number]>(uiSettings.clear_rgb);
  const [rgbSecondaryDraft, setRgbSecondaryDraft] = useState<[number, number, number]>(
    uiSettings.clear_rgb_secondary ?? [153, 27, 27]
  );
  const [rgbModeDraft, setRgbModeDraft] = useState<RgbMode>(uiSettings.clear_rgb_mode);
  const [rgbBusy, setRgbBusy] = useState(false);

  const [ticketFilter, setTicketFilter] = useState<'open' | 'closed'>('open');
  const [selectedTicketId, setSelectedTicketId] = useState<number | null>(null);
  const [replyText, setReplyText] = useState('');
  const [replyFile, setReplyFile] = useState<File | null>(null);
  const [ticketBusy, setTicketBusy] = useState(false);
  const replyFileRef = useRef<HTMLInputElement | null>(null);

  const [pubProxyLabel, setPubProxyLabel] = useState('');
  const [pubProxyRaw, setPubProxyRaw] = useState('');
  const [pubProxySearch, setPubProxySearch] = useState('');
  const [pubProxyPage, setPubProxyPage] = useState(0);
  const [confirmClearAllProxies, setConfirmClearAllProxies] = useState(false);
  const [pubProxyBusy, setPubProxyBusy] = useState(false);
  const [pubProxyBulkBusy, setPubProxyBulkBusy] = useState(false);
  const [pubProxyTestMap, setPubProxyTestMap] = useState<Record<string, { ok: boolean; detail: string }>>({});
  const [pubProxyBulkSummary, setPubProxyBulkSummary] = useState<{
    total: number;
    ok_count: number;
    fail_count: number;
  } | null>(null);

  const [errorFilter, setErrorFilter] = useState<'open' | 'resolved' | 'all'>('open');
  const [errorSearch, setErrorSearch] = useState('');
  const [errorBusy, setErrorBusy] = useState(false);
  const [copiedReportId, setCopiedReportId] = useState<number | null>(null);

  const [annTitle, setAnnTitle] = useState('');
  const [annBody, setAnnBody] = useState('');
  const [annTone, setAnnTone] = useState<AnnouncementTone>('info');
  const [annActive, setAnnActive] = useState(true);
  const [annBusy, setAnnBusy] = useState(false);
  const [annConfirmDelId, setAnnConfirmDelId] = useState<string | null>(null);

  const [dbZipFile, setDbZipFile] = useState<File | null>(null);
  const [dbBusy, setDbBusy] = useState(false);
  const dbInputRef = useRef<HTMLInputElement | null>(null);

  const inTelegram = isInsideTelegram();

  const loadOverview = useCallback(async () => {
    if (!inTelegram) {
      setOverview({
        stats: {
          total_licenses: 14,
          active_licenses: 9,
          total_conversions: 128,
          open_tickets: 1,
          closed_tickets: 7,
          proxies_count: 6,
          public_proxies_count: 3,
          open_error_reports: 1,
          total_error_reports: 2,
          online_total: 3,
          online_bot: 1,
          online_miniapp: 2,
          online_creating_tdata: 1,
          online_users: [
            {
              user_id: 7965947895,
              username: 'bl4ckrose',
              full_name: 'bl4ckrose',
              in_bot: false,
              in_miniapp: true,
              creating_tdata: false,
              action: 'в Mini App (admin)',
              last_seen: Date.now() / 1000,
            },
            {
              user_id: 518290441,
              username: 'session_ops',
              full_name: 'Session Ops',
              in_bot: true,
              in_miniapp: true,
              creating_tdata: true,
              action: 'создаёт TData / сессию',
              last_seen: Date.now() / 1000 - 12,
            },
            {
              user_id: 941120554,
              username: null,
              full_name: 'Client 941',
              in_bot: true,
              in_miniapp: false,
              creating_tdata: false,
              action: 'использует бота',
              last_seen: Date.now() / 1000 - 35,
            },
          ],
        },
        licenses: [
          {
            user_id: 7965947895,
            username: 'bl4ckrose',
            label: 'bl4ckrose',
            is_active: true,
            sub_active: true,
            expires_at: Date.now() / 1000 + 86400 * 19,
            sub_remaining_seconds: 86400 * 19,
            quota_active: false,
            quota_remaining: 0,
            quota_expires_at: null,
            quota_remaining_seconds: null,
            quota_burned: false,
            ever_had_quota: false,
            converted_count: 14,
            clear_active: true,
            clear_unlimited: true,
            clear_expires_at: null,
            clear_quota: 0,
            autosetup_active: true,
            autosetup_unlimited: true,
            autosetup_expires_at: null,
            autosetup_quota: 0,
            passkey_access: true,
            passkey_unlimited: true,
            passkey_quota: 0,
            passkey_eligible: true,
            passkey_slots: 3,
            passkey_used: 1,
          },
          {
            user_id: 518290441,
            username: 'session_ops',
            label: '@session_ops',
            is_active: true,
            sub_active: false,
            expires_at: null,
            sub_remaining_seconds: null,
            quota_active: true,
            quota_remaining: 8,
            quota_expires_at: null,
            quota_remaining_seconds: null,
            quota_burned: false,
            ever_had_quota: true,
            converted_count: 12,
            clear_active: true,
            clear_unlimited: false,
            clear_expires_at: null,
            clear_quota: 3,
            autosetup_active: false,
            autosetup_unlimited: false,
            autosetup_expires_at: null,
            autosetup_quota: 0,
            passkey_access: false,
            passkey_unlimited: false,
            passkey_quota: 0,
            passkey_eligible: false,
            passkey_slots: 0,
            passkey_used: 0,
          },
        ],
        tickets: [
          {
            ticket_id: 12,
            user_id: 518290441,
            username: 'session_ops',
            full_name: 'Session Ops',
            status: 'open',
            created_at: Date.now() / 1000 - 1800,
            updated_at: Date.now() / 1000 - 600,
            messages: [
              { sender: 'user', text: 'Нужен резидентский прокси под +91.', ts: Date.now() / 1000 - 600 },
            ],
          },
        ],
        error_reports: [
          {
            id: 2,
            user_id: 7965947895,
            username: 'bl4ckrose',
            full_name: 'bl4ckrose',
            phone: '+919002460994',
            issue_type: 'code_not_received',
            code_type: 'SentCodeTypeApp',
            proxy_summary: 'Индия 🇮🇳 +91 ▪ iP: 13.143.127.152',
            device_info: 'Dell XPS 15 9530 / Windows 11 / 5.16.4 x64 (en/en-IN)',
            user_comment: 'Демонстрационный тикет ошибки в предпросмотре.',
            console_logs: [
              'Pre-auth DC align -> nearest DC 5 (from DC 2)',
              'send_code_request +919002460994 [desktop]: type=SentCodeTypeApp',
            ],
            status: 'open',
            created_at: Date.now() / 1000 - 420,
            updated_at: Date.now() / 1000 - 420,
          },
        ],
        public_proxies: [
          {
            id: 'pub-us-1',
            label: 'USA Residential',
            enabled: true,
            masked_url: 'socks5://208.70.8.182:1080',
            scheme: 'socks5',
            host: '208.70.8.182',
            port: 1080,
            last_test_ok: true,
            last_test_detail: 'USA 🇺🇸 +1 · 118 ms',
          },
        ],
        announcements: [],
        recipients_count: 24,
        ui_settings: uiSettingsRef.current,
        stars_settings: {
          enabled: true,
          stars_price: 7,
          conversions_count: 5,
          packages: [
            { id: 'pkg_5', conversions_count: 5, stars_price: 7, label: 'Старт', enabled: true },
            { id: 'pkg_10', conversions_count: 10, stars_price: 12, label: 'Популярный', enabled: true },
            { id: 'pkg_15', conversions_count: 15, stars_price: 15, label: 'Выгодный', enabled: true },
          ],
          addons: cloneDefaultAddonsPricing(),
          updated_at: Date.now() / 1000,
        },
        stars_stats: {
          payments_count: 3,
          total_stars: 34,
          total_conversions: 30,
        },
        stars_payments: [
          {
            charge_id: 'demo_chg_9918',
            user_id: 518290441,
            username: 'session_ops',
            stars_paid: 15,
            conversions_granted: 15,
            created_at: Date.now() / 1000 - 3600,
          },
          {
            charge_id: 'demo_chg_8842',
            user_id: 941120554,
            username: null,
            stars_paid: 12,
            conversions_granted: 10,
            created_at: Date.now() / 1000 - 18400,
          },
          {
            charge_id: 'demo_chg_7710',
            user_id: 302914887,
            username: 'alpha_dev',
            stars_paid: 7,
            conversions_granted: 5,
            created_at: Date.now() / 1000 - 42100,
          },
        ],
        activation_keys: [
          {
            code: 'UFDOF-SADTD-DFUSG',
            conversions: 1,
            created_at: Date.now() / 1000 - 600,
            created_by: 7965947895,
            used: false,
            used_by_id: null,
            used_by_username: null,
            used_at: null,
          },
          {
            code: 'KLMNP-QRSTU-VWXYZ',
            conversions: 5,
            created_at: Date.now() / 1000 - 1200,
            created_by: 7965947895,
            used: false,
            used_by_id: null,
            used_by_username: null,
            used_at: null,
          },
          {
            code: 'ABCDE-FGHIJ-KLMNO',
            conversions: 1,
            created_at: Date.now() / 1000 - 7200,
            created_by: 7965947895,
            used: true,
            used_by_id: 518290441,
            used_by_username: 'session_ops',
            used_at: Date.now() / 1000 - 3000,
          },
          {
            code: 'ZXCVB-NMASD-FGHJK',
            conversions: 3,
            created_at: Date.now() / 1000 - 14400,
            created_by: 7965947895,
            used: true,
            used_by_id: 941120554,
            used_by_username: null,
            used_at: Date.now() / 1000 - 9000,
          },
        ],
        activation_keys_stats: { total: 4, valid: 2, invalid: 2 },
      });
      return;
    }
    setLoading(true);
    try {
      const data = await apiFetch<AdminOverviewResponse>('/api/webapp/admin/overview');
      setOverview(data);
      if (data.public_proxies) {
        setPubProxyTestMap((prev) => {
          const next = { ...prev };
          for (const pub of data.public_proxies ?? []) {
            if (typeof pub.last_test_ok === 'boolean' && pub.last_test_detail) {
              next[pub.id] = { ok: pub.last_test_ok, detail: pub.last_test_detail };
            }
          }
          return next;
        });
      }
      if (data.ui_settings) {
        onUiSettingsUpdate(data.ui_settings);
        setRgbDraft(data.ui_settings.clear_rgb);
        setRgbSecondaryDraft(data.ui_settings.clear_rgb_secondary ?? [153, 27, 27]);
        setRgbModeDraft(data.ui_settings.clear_rgb_mode);
      }
      if (data.stars_settings) {
        onStarsOfferUpdate?.(data.stars_settings);
        if (!starsDraftDirtyRef.current) {
          setStarsEnabledDraft(Boolean(data.stars_settings.enabled));
          setStarsPackagesDraft(getNormalizedStarsPackages(data.stars_settings));
        }
        if (!addonsDraftDirtyRef.current && data.stars_settings.addons) {
          setAddonsDraft(normalizeAddonsPricing(data.stars_settings.addons));
        }
      }
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Не удалось загрузить админ-панель.');
    } finally {
      setLoading(false);
    }
  }, [inTelegram, onError, onStarsOfferUpdate, onUiSettingsUpdate]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    if (!inTelegram) return;
    let active = true;
    const pollStats = async () => {
      try {
        const data = await apiFetch<AdminOverviewResponse>('/api/webapp/admin/overview');
        if (!active) return;
        setOverview((prev) => (prev ? { ...prev, stats: data.stats, licenses: data.licenses } : data));
      } catch {
        // Ignore silent live-refresh errors
      }
    };
    const timer = window.setInterval(() => {
      void pollStats();
    }, 15000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [inTelegram]);

  const handleGrantSubscription = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!subTarget.trim() || !subDuration.trim()) {
      onError('Укажите ID/@username и срок подписки.');
      return;
    }
    setLicenseBusy(true);
    try {
      const res = await apiFetch<{ message: string }>('/api/webapp/admin/license/add', {
        method: 'POST',
        body: JSON.stringify({ target: subTarget.trim(), duration: subDuration.trim() }),
      });
      hapticNotify('success');
      onNotice(res.message);
      setSubTarget('');
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Ошибка выдачи подписки.');
    } finally {
      setLicenseBusy(false);
    }
  };

  const handleGrantQuota = async (e: React.FormEvent) => {
    e.preventDefault();
    const count = Number.parseInt(quotaAmount, 10);
    if (!quotaTarget.trim() || !Number.isFinite(count) || count <= 0) {
      onError('Укажите ID/@username и положительное количество конвертаций.');
      return;
    }
    setLicenseBusy(true);
    try {
      const res = await apiFetch<{ message: string }>('/api/webapp/admin/license/amount', {
        method: 'POST',
        body: JSON.stringify({
          target: quotaTarget.trim(),
          amount: count,
          duration: quotaDuration.trim() || null,
        }),
      });
      hapticNotify('success');
      onNotice(res.message);
      setQuotaTarget('');
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Ошибка выдачи квоты.');
    } finally {
      setLicenseBusy(false);
    }
  };

  const openLicenseEditor = (item: AdminLicenseItem | OnlineUserEntry) => {
    hapticImpact('light');
    const isFullLic = 'sub_active' in item;
    const foundLic = isFullLic
      ? item
      : (overview?.licenses ?? []).find(
          (l) =>
            (item.user_id != null && l.user_id === item.user_id) ||
            (item.username && l.username && l.username.toLowerCase() === item.username.toLowerCase())
        ) ?? null;
    const target =
      item.user_id != null
        ? String(item.user_id)
        : item.username
          ? `@${item.username}`
          : '';
    const label = isFullLic
      ? item.label
      : item.username
        ? `@${item.username}`
        : item.full_name || `ID ${item.user_id}`;

    setEditingLicense({
      target,
      label,
      user_id: item.user_id ?? null,
      username: item.username ?? null,
      current: foundLic,
    });
    setEditSubAction('keep');
    setEditSubDuration('1m');
    setEditQuotaAction('keep');
    setEditQuotaAmount(String(foundLic?.quota_remaining ?? 0));
    setEditQuotaDurMode('keep');
    setEditQuotaDuration('');
    setEditClearAccess(Boolean(foundLic?.clear_unlimited));
    setEditClearDurMode('keep');
    setEditClearDuration('');
    setEditClearQuotaAction('keep');
    setEditClearQuotaAmount('0');
    setEditAutoAccess(Boolean(foundLic?.autosetup_unlimited));
    setEditAutoDurMode('keep');
    setEditAutoDuration('');
    setEditAutoQuotaAction('keep');
    setEditAutoQuotaAmount('0');
    setEditPasskeyAccess(Boolean(foundLic?.passkey_unlimited));
    setEditPasskeySlots(String(Math.max(1, foundLic?.passkey_slots ?? 1)));
    setEditPasskeyQuotaAction('keep');
    setEditPasskeyQuotaAmount('0');
    setEditConfirmDelete(false);
  };

  const handleSaveLicenseEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingLicense || !editingLicense.target) return;

    const cleanQuotaAmount = Math.max(0, Number.parseInt(editQuotaAmount || '0', 10) || 0);
    const cleanPkSlots = Math.max(1, Math.min(1000, Number.parseInt(editPasskeySlots || '1', 10) || 1));

    if (!inTelegram) {
      setOverview((prev) => {
        if (!prev) return prev;
        const nowSec = Date.now() / 1000;
        const exists = prev.licenses.some(
          (l) =>
            (editingLicense.user_id != null && l.user_id === editingLicense.user_id) ||
            (editingLicense.username &&
              l.username &&
              l.username.toLowerCase() === editingLicense.username.toLowerCase())
        );
        const buildUpdated = (base: AdminLicenseItem): AdminLicenseItem => {
          let nextSubActive = base.sub_active;
          let nextExp = base.expires_at;
          let nextSubRem = base.sub_remaining_seconds;
          if (editSubAction === 'clear') {
            nextSubActive = false;
            nextExp = null;
            nextSubRem = null;
          } else if (editSubAction === 'add' || editSubAction === 'set') {
            const addSec = 86400 * (editSubDuration.includes('7d') ? 7 : editSubDuration.includes('14d') ? 14 : editSubDuration.includes('3m') ? 90 : editSubDuration.includes('1d') ? 1 : 30);
            nextExp = editSubAction === 'add' && base.expires_at && base.expires_at > nowSec ? base.expires_at + addSec : nowSec + addSec;
            nextSubActive = true;
            nextSubRem = Math.max(0, Math.round(nextExp - nowSec));
          }

          let nextQuotaRem = base.quota_remaining;
          if (editQuotaAction === 'clear') nextQuotaRem = 0;
          else if (editQuotaAction === 'set') nextQuotaRem = cleanQuotaAmount;
          else if (editQuotaAction === 'add') nextQuotaRem = base.quota_remaining + cleanQuotaAmount;

          const nextQuotaExp =
            editQuotaAction === 'clear' || editQuotaDurMode === 'clear'
              ? null
              : editQuotaDurMode === 'set' && editQuotaDuration.trim()
                ? nowSec + 86400 * 7
                : base.quota_expires_at;

          const nextClearExp = !editClearAccess
            ? null
            : editClearDurMode === 'clear'
              ? null
              : editClearDurMode === 'set' && editClearDuration.trim()
                ? nowSec + 86400 * 30
                : base.clear_expires_at ?? null;

          const applyQuotaDelta = (
            cur: number,
            action: 'keep' | 'add' | 'sub' | 'set' | 'clear',
            rawAmt: string
          ) => {
            const val = Math.max(0, Number.parseInt(rawAmt || '0', 10) || 0);
            if (action === 'clear') return 0;
            if (action === 'set') return val;
            if (action === 'add') return cur + val;
            if (action === 'sub') return Math.max(0, cur - val);
            return cur;
          };
          const nextClearQ = applyQuotaDelta(base.clear_quota ?? 0, editClearQuotaAction, editClearQuotaAmount);
          const nextAutoQ = applyQuotaDelta(base.autosetup_quota ?? 0, editAutoQuotaAction, editAutoQuotaAmount);
          const nextPkQ = applyQuotaDelta(base.passkey_quota ?? 0, editPasskeyQuotaAction, editPasskeyQuotaAmount);

          const nextAutoExp = !editAutoAccess
            ? null
            : editAutoDurMode === 'clear'
              ? null
              : editAutoDurMode === 'set' && editAutoDuration.trim()
                ? nowSec + 86400 * 30
                : base.autosetup_expires_at ?? null;

          return {
            ...base,
            is_active: Boolean(
              nextSubActive ||
                nextQuotaRem > 0 ||
                editClearAccess ||
                nextClearQ > 0 ||
                editAutoAccess ||
                nextAutoQ > 0 ||
                editPasskeyAccess ||
                nextPkQ > 0
            ),
            sub_active: nextSubActive,
            expires_at: nextExp,
            sub_remaining_seconds: nextSubRem,
            quota_active: nextQuotaRem > 0,
            quota_remaining: nextQuotaRem,
            quota_expires_at: nextQuotaExp,
            quota_remaining_seconds: nextQuotaExp ? Math.max(0, Math.round(nextQuotaExp - nowSec)) : null,
            ever_had_quota: base.ever_had_quota || nextQuotaRem > 0,
            clear_active: editClearAccess || nextClearQ > 0,
            clear_unlimited: editClearAccess,
            clear_expires_at: nextClearExp,
            clear_quota: nextClearQ,
            autosetup_active: editAutoAccess || nextAutoQ > 0,
            autosetup_unlimited: editAutoAccess,
            autosetup_expires_at: nextAutoExp,
            autosetup_quota: nextAutoQ,
            passkey_access: editPasskeyAccess || nextPkQ > 0,
            passkey_unlimited: editPasskeyAccess,
            passkey_quota: nextPkQ,
            passkey_eligible: Boolean((nextSubActive || nextQuotaRem > 0) && (editPasskeyAccess || nextPkQ > 0)),
            passkey_slots: editPasskeyAccess ? cleanPkSlots : nextPkQ,
          };
        };

        let nextLicenses: AdminLicenseItem[];
        if (exists) {
          nextLicenses = prev.licenses.map((l) => {
            const match =
              (editingLicense.user_id != null && l.user_id === editingLicense.user_id) ||
              (editingLicense.username &&
                l.username &&
                l.username.toLowerCase() === editingLicense.username.toLowerCase());
            return match ? buildUpdated(l) : l;
          });
        } else {
          const fresh: AdminLicenseItem = {
            user_id: editingLicense.user_id,
            username: editingLicense.username,
            label: editingLicense.label,
            is_active: false,
            sub_active: false,
            expires_at: null,
            sub_remaining_seconds: null,
            quota_active: false,
            quota_remaining: 0,
            quota_expires_at: null,
            quota_remaining_seconds: null,
            quota_burned: false,
            ever_had_quota: false,
            converted_count: 0,
            clear_active: false,
            clear_unlimited: false,
            clear_expires_at: null,
            clear_quota: 0,
            autosetup_active: false,
            autosetup_unlimited: false,
            autosetup_expires_at: null,
            autosetup_quota: 0,
            passkey_access: false,
            passkey_unlimited: false,
            passkey_quota: 0,
            passkey_eligible: false,
            passkey_slots: 0,
            passkey_used: 0,
          };
          nextLicenses = [buildUpdated(fresh), ...prev.licenses];
        }
        return {
          ...prev,
          licenses: nextLicenses,
          stats: {
            ...prev.stats,
            total_licenses: nextLicenses.length,
            active_licenses: nextLicenses.filter((x) => x.is_active).length,
          },
        };
      });
      hapticNotify('success');
      onNotice(`Preview: лицензия ${editingLicense.label} обновлена.`);
      setEditingLicense(null);
      return;
    }

    setLicenseBusy(true);
    try {
      const res = await apiFetch<{ ok: boolean; message: string }>('/api/webapp/admin/license/update', {
        method: 'POST',
        body: JSON.stringify({
          target: editingLicense.target,
          sub_action: editSubAction,
          sub_duration: editSubDuration.trim(),
          quota_action: editQuotaAction,
          quota_amount: cleanQuotaAmount,
          quota_duration_mode: editQuotaDurMode,
          quota_duration: editQuotaDuration.trim(),
          clear_access: editClearAccess,
          clear_duration_mode: editClearDurMode,
          clear_duration: editClearDuration.trim(),
          clear_quota_action: editClearQuotaAction,
          clear_quota_amount: Math.max(0, Number.parseInt(editClearQuotaAmount || '0', 10) || 0),
          autosetup_access: editAutoAccess,
          autosetup_duration_mode: editAutoDurMode,
          autosetup_duration: editAutoDuration.trim(),
          autosetup_quota_action: editAutoQuotaAction,
          autosetup_quota_amount: Math.max(0, Number.parseInt(editAutoQuotaAmount || '0', 10) || 0),
          passkey_access: editPasskeyAccess,
          passkey_slots: cleanPkSlots,
          passkey_quota_action: editPasskeyQuotaAction,
          passkey_quota_amount: Math.max(0, Number.parseInt(editPasskeyQuotaAmount || '0', 10) || 0),
        }),
      });
      hapticNotify('success');
      onNotice(res.message || `Лицензия ${editingLicense.label} обновлена.`);
      setEditingLicense(null);
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось сохранить изменения лицензии.');
    } finally {
      setLicenseBusy(false);
    }
  };

  const handleDeleteLicense = async (item: AdminLicenseItem) => {
    const target = item.user_id != null ? String(item.user_id) : item.username ? `@${item.username}` : '';
    if (!target) return;
    setLicenseBusy(true);
    try {
      await apiFetch('/api/webapp/admin/license/delete', {
        method: 'POST',
        body: JSON.stringify({ target }),
      });
      hapticImpact('medium');
      onNotice(`Лицензия ${item.label} удалена.`);
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось удалить лицензию.');
    } finally {
      setLicenseBusy(false);
    }
  };

  const handleClearLicenseAction = async (targetStr: string, action: 'add' | 'del', duration?: string | null) => {
    if (!targetStr.trim()) {
      onError('Укажите ID или @username.');
      return;
    }
    setLicenseBusy(true);
    try {
      const res = await apiFetch<{ message: string }>('/api/webapp/admin/license/clear', {
        method: 'POST',
        body: JSON.stringify({
          target: targetStr.trim(),
          action,
          duration: duration?.trim() || null,
        }),
      });
      hapticNotify('success');
      onNotice(res.message);
      if (targetStr === clearTarget) setClearTarget('');
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Ошибка обновления лицензии очистки.');
    } finally {
      setLicenseBusy(false);
    }
  };

  const handlePasskeyLicenseAction = async (targetStr: string, action: 'add' | 'del', slots = 1) => {
    if (!targetStr.trim()) {
      onError('Укажите ID или @username.');
      return;
    }
    const cleanSlots = Math.max(1, Math.min(1000, Number.isFinite(slots) ? Math.trunc(slots) : 1));
    if (!inTelegram) {
      hapticNotify('success');
      setOverview((prev) =>
        prev
          ? {
              ...prev,
              licenses: prev.licenses.map((lic) => {
                const licId = lic.user_id != null ? String(lic.user_id) : '';
                const licUser = lic.username ? `@${lic.username}` : '';
                if (targetStr.trim() === licId || targetStr.trim().toLowerCase() === licUser.toLowerCase()) {
                  return {
                    ...lic,
                    passkey_access: action === 'add',
                    passkey_eligible: action === 'add' && lic.sub_active,
                    passkey_slots: action === 'add' ? cleanSlots : 0,
                  };
                }
                return lic;
              }),
            }
          : prev
      );
      onNotice(
        action === 'add'
          ? `Preview: доступ к Passkey выдан (${cleanSlots} сл.) для ${targetStr.trim()}.`
          : `Preview: доступ к Passkey снят у ${targetStr.trim()}.`
      );
      return;
    }
    setLicenseBusy(true);
    try {
      const res = await apiFetch<{ message: string }>('/api/webapp/admin/license/passkey', {
        method: 'POST',
        body: JSON.stringify({
          target: targetStr.trim(),
          action,
          slots: cleanSlots,
        }),
      });
      hapticNotify('success');
      onNotice(res.message);
      if (targetStr === passkeyTarget) setPasskeyTarget('');
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Ошибка обновления доступа Passkey.');
    } finally {
      setLicenseBusy(false);
    }
  };

  const handleSaveRgbSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setRgbBusy(true);
    try {
      const res = await apiFetch<{ ok: boolean; ui_settings: UiSettings }>('/api/webapp/admin/settings/rgb', {
        method: 'POST',
        body: JSON.stringify({
          clear_rgb: rgbDraft,
          clear_rgb_secondary: rgbSecondaryDraft,
          clear_rgb_mode: rgbModeDraft,
        }),
      });
      onUiSettingsUpdate(res.ui_settings);
      setRgbDraft(res.ui_settings.clear_rgb);
      setRgbSecondaryDraft(res.ui_settings.clear_rgb_secondary ?? rgbSecondaryDraft);
      setRgbModeDraft(res.ui_settings.clear_rgb_mode);
      hapticNotify('success');
      onNotice('RGB-оформление окна очистки и автонастройки сохранено в локальной базе.');
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось сохранить RGB-настройки.');
    } finally {
      setRgbBusy(false);
    }
  };

  const handleCleanExpired = async () => {
    setLicenseBusy(true);
    try {
      const res = await apiFetch<{ removed: number }>('/api/webapp/admin/license/clean', { method: 'POST' });
      hapticNotify('success');
      onNotice(`Удалено неактивных записей: ${res.removed}.`);
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось очистить список.');
    } finally {
      setLicenseBusy(false);
    }
  };

  const applyKeysState = (keys: ActivationKeyItem[], stats?: ActivationKeysStats) => {
    const computedStats = stats ?? {
      total: keys.length,
      valid: keys.filter((k) => !k.used).length,
      invalid: keys.filter((k) => k.used).length,
    };
    setOverview((prev) =>
      prev
        ? {
            ...prev,
            activation_keys: keys,
            activation_keys_stats: computedStats,
          }
        : prev
    );
  };

  const makePreviewKeyCode = (existing: Set<string>): string => {
    const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
    for (let attempt = 0; attempt < 200; attempt += 1) {
      const segs = [0, 1, 2].map(() =>
        Array.from({ length: 5 }, () => chars[Math.floor(Math.random() * chars.length)]).join('')
      );
      const code = segs.join('-');
      if (!existing.has(code)) return code;
    }
    return `KEY${Date.now().toString().slice(-2)}-ABCDE-FGHIJ`;
  };

  const handleGenerateKeys = async (e: React.FormEvent) => {
    e.preventDefault();
    const convs = Math.trunc(Number(keyGenConversions));
    const count = Math.trunc(Number(keyGenCount));
    if (!Number.isFinite(convs) || convs < 1 || convs > 100000) {
      onError('Укажите количество конвертаций на ключ (от 1 до 100000).');
      return;
    }
    if (!Number.isFinite(count) || count < 1 || count > 500) {
      onError('Укажите количество ключей для генерации (от 1 до 500).');
      return;
    }

    if (!inTelegram) {
      const existingList = overview?.activation_keys ?? [];
      const existingCodes = new Set(existingList.map((k) => k.code));
      const nowSec = Date.now() / 1000;
      const created: ActivationKeyItem[] = [];
      for (let i = 0; i < count; i += 1) {
        const code = makePreviewKeyCode(existingCodes);
        existingCodes.add(code);
        created.push({
          code,
          conversions: convs,
          created_at: nowSec,
          created_by: 7965947895,
          used: false,
          used_by_id: null,
          used_by_username: null,
          used_at: null,
        });
      }
      applyKeysState([...created, ...existingList]);
      setLastGeneratedKeys(created);
      hapticNotify('success');
      onNotice(`Preview: создано ключей — ${created.length} (по ${convs} конв.).`);
      return;
    }

    setKeyBusy(true);
    try {
      const res = await apiFetch<{
        ok: boolean;
        created: ActivationKeyItem[];
        keys: ActivationKeyItem[];
        stats: ActivationKeysStats;
        message?: string;
      }>('/api/webapp/admin/keys/generate', {
        method: 'POST',
        body: JSON.stringify({ conversions: convs, count }),
      });
      applyKeysState(res.keys, res.stats);
      setLastGeneratedKeys(res.created ?? []);
      hapticNotify('success');
      onNotice(res.message ?? `Создано ключей: ${res.created?.length ?? count}.`);
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось сгенерировать ключи.');
    } finally {
      setKeyBusy(false);
    }
  };

  const handleClearInvalidKeys = async () => {
    if (!inTelegram) {
      const cur = overview?.activation_keys ?? [];
      const next = cur.filter((k) => !k.used);
      const removed = cur.length - next.length;
      applyKeysState(next);
      setLastGeneratedKeys((prev) => prev.filter((k) => next.some((n) => n.code === k.code)));
      hapticNotify('success');
      onNotice(`Preview: удалено невалидных ключей — ${removed}.`);
      return;
    }
    setKeyBusy(true);
    try {
      const res = await apiFetch<{
        ok: boolean;
        removed: number;
        keys: ActivationKeyItem[];
        stats: ActivationKeysStats;
        message?: string;
      }>('/api/webapp/admin/keys/clear-invalid', { method: 'POST' });
      applyKeysState(res.keys, res.stats);
      hapticNotify('success');
      onNotice(res.message ?? `Удалено невалидных ключей: ${res.removed}.`);
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось очистить невалидные ключи.');
    } finally {
      setKeyBusy(false);
    }
  };

  const handleClearAllKeys = async () => {
    if (!inTelegram) {
      const removed = (overview?.activation_keys ?? []).length;
      applyKeysState([]);
      setLastGeneratedKeys([]);
      setConfirmClearAllKeys(false);
      hapticNotify('success');
      onNotice(`Preview: удалены все ключи (${removed} шт.).`);
      return;
    }
    setKeyBusy(true);
    try {
      const res = await apiFetch<{
        ok: boolean;
        removed: number;
        keys: ActivationKeyItem[];
        stats: ActivationKeysStats;
        message?: string;
      }>('/api/webapp/admin/keys/clear-all', { method: 'POST' });
      applyKeysState(res.keys, res.stats);
      setLastGeneratedKeys([]);
      setConfirmClearAllKeys(false);
      hapticNotify('success');
      onNotice(res.message ?? `Очищены все ключи (${res.removed} шт.).`);
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось очистить все ключи.');
    } finally {
      setKeyBusy(false);
    }
  };

  const handleDeleteSingleKey = async (code: string) => {
    if (!inTelegram) {
      const cur = overview?.activation_keys ?? [];
      applyKeysState(cur.filter((k) => k.code !== code));
      setLastGeneratedKeys((prev) => prev.filter((k) => k.code !== code));
      hapticImpact('light');
      onNotice(`Preview: ключ ${code} удалён.`);
      return;
    }
    setKeyBusy(true);
    try {
      const res = await apiFetch<{
        ok: boolean;
        keys: ActivationKeyItem[];
        stats: ActivationKeysStats;
      }>('/api/webapp/admin/keys/delete', {
        method: 'POST',
        body: JSON.stringify({ code }),
      });
      applyKeysState(res.keys, res.stats);
      setLastGeneratedKeys((prev) => prev.filter((k) => k.code !== code));
      hapticImpact('light');
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось удалить ключ.');
    } finally {
      setKeyBusy(false);
    }
  };

  const handleCopyKeyText = async (text: string, marker: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKeyCode(marker);
      hapticImpact('light');
      onNotice(marker === '__batch__' ? 'Скопированы все созданные ключи.' : `Ключ ${text} скопирован.`);
      window.setTimeout(() => setCopiedKeyCode((cur) => (cur === marker ? null : cur)), 1600);
    } catch {
      onError('Не удалось скопировать в буфер обмена.');
    }
  };

  const filteredLicenses = (overview?.licenses ?? []).filter((rec) => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return true;
    return (
      rec.label.toLowerCase().includes(q) ||
      String(rec.user_id ?? '').includes(q) ||
      (rec.username ?? '').toLowerCase().includes(q)
    );
  });

  const filteredTickets: SupportTicket[] = (overview?.tickets ?? []).filter(
    (t) => t.status === ticketFilter
  );

  const activeTicket: SupportTicket | null =
    (overview?.tickets ?? []).find((t) => t.ticket_id === selectedTicketId) ??
    filteredTickets[0] ??
    null;

  const handleReplyTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeTicket) return;
    if (!replyText.trim() && !replyFile) {
      onError('Введите текст ответа или выберите файл.');
      return;
    }

    setTicketBusy(true);
    try {
      const form = new FormData();
      form.append('ticket_id', String(activeTicket.ticket_id));
      form.append('text', replyText.trim());
      if (replyFile) form.append('file', replyFile, replyFile.name);

      await apiFetch('/api/webapp/admin/tickets/reply', { method: 'POST', body: form });
      setReplyText('');
      setReplyFile(null);
      if (replyFileRef.current) replyFileRef.current.value = '';
      hapticNotify('success');
      onNotice(`Ответ по Тикету #${activeTicket.ticket_id} отправлен.`);
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось отправить ответ.');
    } finally {
      setTicketBusy(false);
    }
  };

  const handleToggleTicketStatus = async (ticket: SupportTicket) => {
    setTicketBusy(true);
    const endpoint =
      ticket.status === 'open' ? '/api/webapp/admin/tickets/close' : '/api/webapp/admin/tickets/reopen';
    try {
      await apiFetch(endpoint, { method: 'POST', body: JSON.stringify({ ticket_id: ticket.ticket_id }) });
      hapticImpact('medium');
      onNotice(
        ticket.status === 'open'
          ? `Тикет #${ticket.ticket_id} закрыт.`
          : `Тикет #${ticket.ticket_id} открыт повторно.`
      );
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось обновить статус тикета.');
    } finally {
      setTicketBusy(false);
    }
  };

  const handleDownloadDb = async () => {
    setDbBusy(true);
    try {
      await downloadAuthenticatedFile('/api/webapp/admin/db/download', 'bot_database_backup.zip');
      hapticNotify('success');
      onNotice('Резервная копия базы данных скачана.');
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось скачать базу.');
    } finally {
      setDbBusy(false);
    }
  };

  const handleRestoreDb = async () => {
    if (!dbZipFile) {
      onError('Выберите .zip архив базы данных.');
      return;
    }
    setDbBusy(true);
    try {
      const form = new FormData();
      form.append('file', dbZipFile, dbZipFile.name);
      const res = await apiFetch<{
        licenses_count: number;
        tickets_count: number;
        proxies_count: number;
      }>('/api/webapp/admin/db/restore', { method: 'POST', body: form });
      setDbZipFile(null);
      if (dbInputRef.current) dbInputRef.current.value = '';
      hapticNotify('success');
      onNotice(
        `База восстановлена: лицензий ${res.licenses_count}, тикетов ${res.tickets_count}, прокси ${res.proxies_count}.`
      );
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Ошибка восстановления базы.');
    } finally {
      setDbBusy(false);
    }
  };

  const handleAddPublicProxy = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pubProxyRaw.trim()) {
      onError('Укажите хотя бы один прокси.');
      return;
    }
    setPubProxyBusy(true);
    try {
      const res = await apiFetch<{
        added_count: number;
        skipped_count: number;
        public_proxies: AdminPublicProxyItem[];
      }>('/api/webapp/admin/public-proxies/add', {
        method: 'POST',
        body: JSON.stringify({
          label: pubProxyLabel.trim() || undefined,
          raw: pubProxyRaw.trim(),
        }),
      });
      setPubProxyLabel('');
      setPubProxyRaw('');
      setPubProxyBulkSummary(null);
      hapticNotify('success');
      onNotice(
        res.skipped_count > 0
          ? `Добавлено прокси: ${res.added_count}, пропущено строк: ${res.skipped_count}.`
          : `Добавлено публичных прокси: ${res.added_count}.`
      );
      await Promise.all([loadOverview(), onAnnouncementsRefresh()]);
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось добавить публичный прокси.');
    } finally {
      setPubProxyBusy(false);
    }
  };

  const handleTogglePublicProxy = async (pub: AdminPublicProxyItem) => {
    setPubProxyBusy(true);
    try {
      await apiFetch('/api/webapp/admin/public-proxies/toggle', {
        method: 'POST',
        body: JSON.stringify({ id: pub.id }),
      });
      hapticImpact('light');
      onNotice(pub.enabled ? `Прокси "${pub.label}" отключён.` : `Прокси "${pub.label}" включён.`);
      await Promise.all([loadOverview(), onAnnouncementsRefresh()]);
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось переключить прокси.');
    } finally {
      setPubProxyBusy(false);
    }
  };

  const handleEnableAllPublicProxies = async () => {
    setPubProxyBusy(true);
    try {
      const res = await apiFetch<{ enabled_count: number; public_proxies_count: number }>(
        '/api/webapp/admin/public-proxies/enable-all',
        { method: 'POST' }
      );
      hapticNotify('success');
      onNotice(
        res.enabled_count > 0
          ? `Включено прокси: ${res.enabled_count}. Всего активно: ${res.public_proxies_count}.`
          : `Все публичные прокси уже включены (${res.public_proxies_count}).`
      );
      await Promise.all([loadOverview(), onAnnouncementsRefresh()]);
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось включить все публичные прокси.');
    } finally {
      setPubProxyBusy(false);
    }
  };

  const handleTestPublicProxy = async (pub: AdminPublicProxyItem) => {
    setPubProxyBusy(true);
    try {
      const res = await apiFetch<{ ok: boolean; detail: string }>('/api/webapp/admin/public-proxies/test', {
        method: 'POST',
        body: JSON.stringify({ id: pub.id }),
      });
      setPubProxyTestMap((prev) => ({
        ...prev,
        [pub.id]: { ok: res.ok, detail: res.detail },
      }));
      hapticNotify(res.ok ? 'success' : 'error');
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось проверить прокси.');
    } finally {
      setPubProxyBusy(false);
    }
  };

  const handleTestAllPublicProxies = async () => {
    setPubProxyBulkBusy(true);
    setPubProxyBulkSummary(null);
    try {
      const res = await apiFetch<{
        ok: boolean;
        summary: { total: number; ok_count: number; fail_count: number };
        results: Record<string, { ok: boolean; detail: string }>;
        public_proxies?: AdminPublicProxyItem[];
      }>('/api/webapp/admin/public-proxies/test-all', {
        method: 'POST',
      });
      setPubProxyBulkSummary(res.summary);
      setPubProxyTestMap((prev) => ({ ...prev, ...res.results }));
      hapticNotify(res.summary.ok_count > 0 ? 'success' : 'warning');
      onNotice(
        `Проверка завершена: работает ${res.summary.ok_count} из ${res.summary.total} (ошибок: ${res.summary.fail_count}).`
      );
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось проверить все прокси.');
    } finally {
      setPubProxyBulkBusy(false);
    }
  };

  const handleDeletePublicProxy = async (pub: AdminPublicProxyItem) => {
    setPubProxyBusy(true);
    try {
      await apiFetch('/api/webapp/admin/public-proxies/delete', {
        method: 'POST',
        body: JSON.stringify({ id: pub.id }),
      });
      setPubProxyTestMap((prev) => {
        const next = { ...prev };
        delete next[pub.id];
        return next;
      });
      hapticImpact('medium');
      onNotice(`Публичный прокси "${pub.label}" удалён.`);
      await Promise.all([loadOverview(), onAnnouncementsRefresh()]);
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось удалить публичный прокси.');
    } finally {
      setPubProxyBusy(false);
    }
  };

  const handleDeleteInvalidPublicProxies = async () => {
    const allPubs = overview?.public_proxies ?? [];
    const invalidIds = allPubs
      .filter((p) => pubProxyTestMap[p.id]?.ok === false || p.last_test_ok === false)
      .map((p) => p.id);
    if (invalidIds.length === 0) {
      onNotice('Нет невалидных прокси. Сначала нажмите «Проверить все».');
      return;
    }
    setPubProxyBusy(true);
    try {
      const res = await apiFetch<{ deleted_count: number }>('/api/webapp/admin/public-proxies/delete-invalid', {
        method: 'POST',
        body: JSON.stringify({ ids: invalidIds }),
      });
      setPubProxyTestMap((prev) => {
        const next = { ...prev };
        for (const id of invalidIds) delete next[id];
        return next;
      });
      setPubProxyBulkSummary((prev) =>
        prev
          ? {
              total: Math.max(0, prev.total - res.deleted_count),
              ok_count: prev.ok_count,
              fail_count: Math.max(0, prev.fail_count - res.deleted_count),
            }
          : null
      );
      setPubProxyPage(0);
      hapticNotify('success');
      onNotice(
        res.deleted_count > 0
          ? `Удалено невалидных прокси: ${res.deleted_count}.`
          : 'Невалидные прокси не найдены.'
      );
      await Promise.all([loadOverview(), onAnnouncementsRefresh()]);
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось удалить невалидные прокси.');
    } finally {
      setPubProxyBusy(false);
    }
  };

  const handleDeleteAllPublicProxies = async () => {
    setPubProxyBusy(true);
    try {
      const res = await apiFetch<{ deleted_count: number }>('/api/webapp/admin/public-proxies/delete-all', {
        method: 'POST',
      });
      setConfirmClearAllProxies(false);
      setPubProxyTestMap({});
      setPubProxyBulkSummary(null);
      setPubProxyPage(0);
      hapticNotify('success');
      onNotice(`Удалено всех публичных прокси: ${res.deleted_count}.`);
      await Promise.all([loadOverview(), onAnnouncementsRefresh()]);
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось удалить все прокси.');
    } finally {
      setPubProxyBusy(false);
    }
  };

  const handleSetErrorReportStatus = async (reportId: number, status: 'open' | 'resolved') => {
    setErrorBusy(true);
    try {
      await apiFetch('/api/webapp/admin/error-reports/status', {
        method: 'POST',
        body: JSON.stringify({ id: reportId, status }),
      });
      hapticImpact('light');
      onNotice(status === 'resolved' ? `Ошибка #${reportId} отмечена как решённая.` : `Ошибка #${reportId} переоткрыта.`);
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось обновить статус ошибки.');
    } finally {
      setErrorBusy(false);
    }
  };

  const handleDeleteErrorReport = async (reportId?: number, clearResolved = false) => {
    setErrorBusy(true);
    try {
      await apiFetch('/api/webapp/admin/error-reports/delete', {
        method: 'POST',
        body: JSON.stringify(clearResolved ? { clear_resolved: true } : { id: reportId }),
      });
      hapticImpact('medium');
      onNotice(clearResolved ? 'Решённые ошибки удалены.' : `Запись об ошибке #${reportId} удалена.`);
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось удалить запись об ошибке.');
    } finally {
      setErrorBusy(false);
    }
  };

  const handleCopyReportLogs = async (rep: ErrorReportItem) => {
    try {
      const payload = [
        `# Report #${rep.id} | ${rep.full_name}${rep.username ? ` (@${rep.username})` : ''} [${rep.user_id}]`,
        `Phone: ${rep.phone} | CodeType: ${rep.code_type || '-'} | Proxy: ${rep.proxy_summary}`,
        rep.device_info ? `Device: ${rep.device_info}` : '',
        rep.user_comment ? `Comment: ${rep.user_comment}` : '',
        '--- CONSOLE LOGS ---',
        ...rep.console_logs,
      ]
        .filter(Boolean)
        .join('\n');
      await navigator.clipboard.writeText(payload);
      setCopiedReportId(rep.id);
      hapticImpact('light');
      window.setTimeout(() => setCopiedReportId((prev) => (prev === rep.id ? null : prev)), 1800);
    } catch {
      onError('Не удалось скопировать логи в буфер обмена.');
    }
  };

  const handleCreateAnnouncement = async (broadcastToDm: boolean) => {
    if (!annTitle.trim() && !annBody.trim()) {
      onError('Укажите заголовок или текст объявления.');
      return;
    }
    setAnnBusy(true);
    try {
      const res = await apiFetch<{
        ok: boolean;
        broadcast?: { total: number; sent_ok: number; sent_fail: number } | null;
      }>('/api/webapp/admin/announcements/create', {
        method: 'POST',
        body: JSON.stringify({
          title: annTitle.trim() || 'Объявление',
          body: annBody.trim(),
          tone: annTone,
          active: annActive,
          broadcast: broadcastToDm,
        }),
      });
      setAnnTitle('');
      setAnnBody('');
      hapticNotify('success');
      if (res.broadcast) {
        onNotice(
          `Объявление опубликовано и отправлено в ЛС: доставлено ${res.broadcast.sent_ok} из ${res.broadcast.total}.`
        );
      } else {
        onNotice('Объявление сохранено.');
      }
      await loadOverview();
      await onAnnouncementsRefresh();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось создать объявление.');
    } finally {
      setAnnBusy(false);
    }
  };

  const handleToggleAnnouncement = async (ann: AnnouncementItem) => {
    setAnnBusy(true);
    try {
      await apiFetch('/api/webapp/admin/announcements/toggle', {
        method: 'POST',
        body: JSON.stringify({ id: ann.id }),
      });
      hapticImpact('light');
      onNotice(ann.active ? `Объявление "${ann.title}" скрыто из Mini App.` : `Объявление "${ann.title}" включено в Mini App.`);
      await loadOverview();
      await onAnnouncementsRefresh();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось обновить статус объявления.');
    } finally {
      setAnnBusy(false);
    }
  };

  const handleBroadcastAnnouncement = async (ann: AnnouncementItem) => {
    setAnnBusy(true);
    try {
      const res = await apiFetch<{ total: number; sent_ok: number; sent_fail: number }>(
        '/api/webapp/admin/announcements/broadcast',
        {
          method: 'POST',
          body: JSON.stringify({ id: ann.id }),
        }
      );
      hapticNotify('success');
      onNotice(`Рассылка завершена: доставлено ${res.sent_ok} из ${res.total} (не доставлено: ${res.sent_fail}).`);
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Ошибка при отправке объявления пользователям.');
    } finally {
      setAnnBusy(false);
    }
  };

  const handleDeleteAnnouncement = async (ann: AnnouncementItem) => {
    setAnnBusy(true);
    try {
      await apiFetch('/api/webapp/admin/announcements/delete', {
        method: 'POST',
        body: JSON.stringify({ id: ann.id }),
      });
      setAnnConfirmDelId(null);
      hapticImpact('medium');
      onNotice(`Объявление "${ann.title}" удалено.`);
      await loadOverview();
      await onAnnouncementsRefresh();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось удалить объявление.');
    } finally {
      setAnnBusy(false);
    }
  };

  const handleAddStarsPackage = () => {
    hapticImpact('light');
    if (starsPackagesDraft.length >= 20) {
      onError('Можно добавить максимум 20 пакетов Stars.');
      return;
    }
    starsDraftDirtyRef.current = true;
    const last = starsPackagesDraft[starsPackagesDraft.length - 1];
    const nextCount = last ? last.conversions_count + 5 : 5;
    const nextPrice = last ? last.stars_price + 5 : 7;
    setStarsPackagesDraft((prev) => [
      ...prev,
      {
        id: `pkg_${Date.now().toString(36)}`,
        conversions_count: nextCount,
        stars_price: nextPrice,
        label: '',
        enabled: true,
      },
    ]);
  };

  const handleUpdateStarsPackageField = (
    pkgId: string,
    patch: Partial<StarsPackage>
  ) => {
    starsDraftDirtyRef.current = true;
    setStarsPackagesDraft((prev) =>
      prev.map((pkg) => (pkg.id === pkgId ? { ...pkg, ...patch } : pkg))
    );
  };

  const handleRemoveStarsPackage = (pkgId: string) => {
    hapticImpact('light');
    starsDraftDirtyRef.current = true;
    setStarsPackagesDraft((prev) => prev.filter((pkg) => pkg.id !== pkgId));
  };

  const handleSaveStarsSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleanedPkgs: StarsPackage[] = [];
    for (let i = 0; i < starsPackagesDraft.length; i += 1) {
      const p = starsPackagesDraft[i];
      const count = Math.trunc(Number(p.conversions_count));
      const price = Math.trunc(Number(p.stars_price));
      if (!Number.isFinite(count) || count < 1 || count > 100000) {
        onError(`Пакет #${i + 1}: количество конвертаций должно быть от 1 до 100000.`);
        return;
      }
      if (!Number.isFinite(price) || price < 1 || price > 100000) {
        onError(`Пакет #${i + 1}: цена в звёздах должна быть от 1 до 100000.`);
        return;
      }
      cleanedPkgs.push({
        id: p.id || `pkg_${count}_${price}_${i + 1}`,
        conversions_count: count,
        stars_price: price,
        label: (p.label ?? '').trim().slice(0, 32),
        enabled: Boolean(p.enabled),
      });
    }
    const primary = cleanedPkgs.find((p) => p.enabled) ?? cleanedPkgs[0];

      if (!inTelegram) {
        const nextOffer: StarsOffer = {
          enabled: starsEnabledDraft,
          stars_price: primary?.stars_price ?? 7,
          conversions_count: primary?.conversions_count ?? 5,
          packages: cleanedPkgs,
          addons: addonsDraft,
          updated_at: Date.now() / 1000,
        };
        setOverview((prev) => (prev ? { ...prev, stars_settings: nextOffer } : prev));
        setStarsPackagesDraft(cleanedPkgs);
        starsDraftDirtyRef.current = false;
        onStarsOfferUpdate?.(nextOffer);
        hapticNotify('success');
        onNotice(
          `Preview: сохранено пакетов Stars: ${cleanedPkgs.length} (${starsEnabledDraft ? 'приём включён' : 'выключен'}).`
        );
        return;
      }

      setStarsBusy(true);
      try {
        const res = await apiFetch<{
          ok: boolean;
          stars_settings: StarsOffer;
          stars_stats?: StarsStats;
        }>('/api/webapp/admin/stars/settings', {
          method: 'POST',
          body: JSON.stringify({
            enabled: starsEnabledDraft,
            packages: cleanedPkgs,
          }),
        });
        starsDraftDirtyRef.current = false;
        onStarsOfferUpdate?.(res.stars_settings);
        setStarsEnabledDraft(Boolean(res.stars_settings.enabled));
        setStarsPackagesDraft(getNormalizedStarsPackages(res.stars_settings));
        hapticNotify('success');
        onNotice(
          `Настройки Stars сохранены (${getNormalizedStarsPackages(res.stars_settings).length} пакетов).`
        );
        await loadOverview();
      } catch (err) {
        hapticNotify('error');
        onError(err instanceof Error ? err.message : 'Не удалось сохранить настройки Stars.');
      } finally {
        setStarsBusy(false);
      }
    };

  const handleUpdateAddonField = (
    key: AddonFeatureKey,
    patch: Partial<AddonFeaturePricing>
  ) => {
    addonsDraftDirtyRef.current = true;
    setAddonsDraft((prev) => ({
      ...prev,
      [key]: { ...prev[key], ...patch },
    }));
  };

  const handleAddAddonPackage = (key: AddonFeatureKey) => {
    addonsDraftDirtyRef.current = true;
    setAddonsDraft((prev) => {
      if (prev[key].packages.length >= 20) {
        onError('Можно добавить максимум 20 пакетов на функцию.');
        return prev;
      }
      const nextIdx = prev[key].packages.length + 1;
      return {
        ...prev,
        [key]: {
          ...prev[key],
          packages: [
            ...prev[key].packages,
            {
              id: `${key}_pkg_${Date.now().toString(36)}_${nextIdx}`,
              uses_count: 5,
              stars_price: 30,
              label: '',
              enabled: true,
            },
          ],
        },
      };
    });
  };

  const handleUpdateAddonPackage = (
    key: AddonFeatureKey,
    pkgId: string,
    patch: Partial<AddonPackageItem>
  ) => {
    addonsDraftDirtyRef.current = true;
    setAddonsDraft((prev) => ({
      ...prev,
      [key]: {
        ...prev[key],
        packages: prev[key].packages.map((p) => (p.id === pkgId ? { ...p, ...patch } : p)),
      },
    }));
  };

  const handleRemoveAddonPackage = (key: AddonFeatureKey, pkgId: string) => {
    addonsDraftDirtyRef.current = true;
    setAddonsDraft((prev) => ({
      ...prev,
      [key]: {
        ...prev[key],
        packages: prev[key].packages.filter((p) => p.id !== pkgId),
      },
    }));
  };

  const handleSaveAddonsSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = normalizeAddonsPricing(addonsDraft);
    if (!inTelegram) {
      addonsDraftDirtyRef.current = false;
      setAddonsDraft(cleaned);
      setOverview((prev) =>
        prev && prev.stars_settings
          ? { ...prev, stars_settings: { ...prev.stars_settings, addons: cleaned } }
          : prev
      );
      if (overview?.stars_settings) {
        onStarsOfferUpdate?.({ ...overview.stars_settings, addons: cleaned });
      }
      hapticNotify('success');
      onNotice('Preview: прайс дополнительных функций сохранён.');
      return;
    }

    setAddonsBusy(true);
    try {
      const res = await apiFetch<{
        ok: boolean;
        stars_settings: StarsOffer;
        addons: AddonsPricingConfig;
      }>('/api/webapp/admin/addons/settings', {
        method: 'POST',
        body: JSON.stringify({ addons: cleaned }),
      });
      addonsDraftDirtyRef.current = false;
      const savedAddons = normalizeAddonsPricing(res.addons ?? res.stars_settings.addons);
      setAddonsDraft(savedAddons);
      onStarsOfferUpdate?.(res.stars_settings);
      hapticNotify('success');
      onNotice('Прайс и статусы дополнительных функций сохранены.');
      await loadOverview();
    } catch (err) {
      hapticNotify('error');
      onError(err instanceof Error ? err.message : 'Не удалось сохранить прайс доп. функций.');
    } finally {
      setAddonsBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-display text-lg sm:text-xl font-semibold text-white tracking-tight flex items-center gap-2">
            <Shield className="h-5 w-5 text-sky-400" />
            Панель владельца
          </h2>
          <p className="text-xs sm:text-sm text-slate-400">
            Управление лицензиями, оплатой Stars, тикетами поддержки и резервными копиями БД
          </p>
        </div>

        <button
          type="button"
          onClick={() => {
            starsDraftDirtyRef.current = false;
            void loadOverview();
          }}
          disabled={loading}
          className="liquid-btn-ghost rounded-xl px-3.5 py-2 text-xs inline-flex items-center gap-1.5 min-h-[42px]"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Обновить
        </button>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
        <button
          type="button"
          onClick={() => {
            hapticImpact('light');
            setSection('online');
          }}
          className={`liquid-glass rounded-2xl p-3.5 text-left col-span-2 sm:col-span-1 transition ${
            section === 'online'
              ? 'border-emerald-400/60 ring-1 ring-emerald-400/30'
              : 'hover:border-emerald-400/35'
          }`}
        >
          <div className="text-[11px] uppercase tracking-[0.08em] text-slate-400 flex items-center justify-between gap-1.5">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
              Онлайн сейчас
            </span>
            <Activity className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
          </div>
          <div className="font-display text-xl font-semibold text-emerald-300 mt-1 tabular-nums">
            {overview?.stats.online_total ?? 0}
          </div>
          <div className="text-[11px] text-slate-400 font-mono tabular-nums mt-0.5 leading-snug">
            Бот: {overview?.stats.online_bot ?? 0} · App: {overview?.stats.online_miniapp ?? 0} · TData:{' '}
            {overview?.stats.online_creating_tdata ?? 0}
          </div>
        </button>
        <div className="liquid-glass rounded-2xl p-3.5">
          <div className="text-[11px] uppercase tracking-[0.08em] text-slate-400">Лицензий</div>
          <div className="font-display text-xl font-semibold text-white mt-1 tabular-nums">
            {overview?.stats.total_licenses ?? 0}
          </div>
          <div className="text-xs text-slate-500 font-mono tabular-nums mt-0.5">
            Активных: {overview?.stats.active_licenses ?? 0}
          </div>
        </div>
        <div className="liquid-glass rounded-2xl p-3.5">
          <div className="text-[11px] uppercase tracking-[0.08em] text-slate-400">Конвертаций</div>
          <div className="font-display text-xl font-semibold text-white mt-1 tabular-nums">
            {overview?.stats.total_conversions ?? 0}
          </div>
          <div className="text-xs text-slate-500 font-mono mt-0.5">За всё время</div>
        </div>
        <div className="liquid-glass rounded-2xl p-3.5">
          <div className="text-[11px] uppercase tracking-[0.08em] text-slate-400">Открыто тикетов</div>
          <div className="font-display text-xl font-semibold text-sky-400 mt-1 tabular-nums">
            {overview?.stats.open_tickets ?? 0}
          </div>
          <div className="text-xs text-slate-500 font-mono tabular-nums mt-0.5">
            Закрыто: {overview?.stats.closed_tickets ?? 0}
          </div>
        </div>
        <div className="liquid-glass rounded-2xl p-3.5">
          <div className="text-[11px] uppercase tracking-[0.08em] text-slate-400">Публ. прокси</div>
          <div className="font-display text-xl font-semibold text-white mt-1 tabular-nums">
            {overview?.stats.public_proxies_count ?? (overview?.public_proxies?.filter((p) => p.enabled).length ?? 0)}
          </div>
          <div className="text-xs text-slate-500 font-mono mt-0.5 tabular-nums">
            Личных: {overview?.stats.proxies_count ?? 0}
          </div>
        </div>
      </div>

      {/* Онлайн-пользователи вынесены в отдельную вкладку «Онлайн» */}

      <div className="liquid-glass rounded-2xl p-1.5 grid grid-cols-3 sm:grid-cols-4 lg:grid-cols-6 gap-1.5">
        {(
          [
            { id: 'licenses', label: 'Доступ', icon: KeyRound },
            { id: 'keys', label: 'Ключи', icon: Key },
            { id: 'online', label: 'Онлайн', icon: Activity },
            { id: 'stars', label: 'Stars ⭐', icon: Star },
            { id: 'addons', label: 'Прайс', icon: Sparkles },
            { id: 'tickets', label: 'Тикеты', icon: MessageSquare },
            { id: 'proxies', label: 'Прокси', icon: Globe },
            { id: 'errors', label: 'Ошибки', icon: Bug },
            { id: 'announcements', label: 'Объявл.', icon: Megaphone },
            { id: 'design', label: 'RGB-фон', icon: Palette },
            { id: 'database', label: 'БД', icon: Database },
          ] as const
        ).map((s) => {
          const Icon = s.icon;
          const active = section === s.id;
          const openErrorsCount = s.id === 'errors' ? overview?.stats.open_error_reports ?? 0 : 0;
          const onlineCount = s.id === 'online' ? overview?.stats.online_total ?? 0 : 0;
          return (
            <button
              key={s.id}
              type="button"
              onClick={() => {
                hapticImpact('light');
                setSection(s.id);
              }}
              className={`relative rounded-xl py-2 px-1 text-[10px] sm:text-xs font-medium flex flex-col sm:flex-row items-center justify-center gap-1 min-h-[44px] whitespace-nowrap ${
                active ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
              }`}
            >
              <Icon className={`h-3.5 w-3.5 shrink-0 ${s.id === 'online' ? 'text-emerald-400' : ''}`} />
              <span>{s.label}</span>
              {onlineCount > 0 ? (
                <span className="px-1.5 py-0.2 rounded bg-emerald-500/20 border border-emerald-400/40 text-emerald-200 font-mono text-[9px] tabular-nums">
                  {onlineCount}
                </span>
              ) : null}
              {openErrorsCount > 0 ? (
                <span className="px-1.5 py-0.2 rounded bg-rose-500/25 border border-rose-500/40 text-rose-200 font-mono text-[9px] tabular-nums">
                  {openErrorsCount}
                </span>
              ) : null}
            </button>
          );
        })}
      </div>

      {section === 'licenses' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-5 space-y-4">
            <form onSubmit={handleGrantSubscription} className="liquid-glass rounded-2xl p-4 space-y-3">
              <div className="text-sm font-semibold text-white flex items-center gap-2">
                <Plus className="h-4 w-4 text-sky-400" />
                Выдать или продлить подписку
              </div>
              <input
                type="text"
                placeholder="ID или @username"
                value={subTarget}
                onChange={(e) => setSubTarget(e.target.value)}
                className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-xs font-mono min-h-[42px]"
              />
              <div className="grid grid-cols-4 gap-1.5">
                {['7d', '14d', '1m', '3m'].map((d) => (
                  <button
                    key={d}
                    type="button"
                    onClick={() => setSubDuration(d)}
                    className={`rounded-lg py-1.5 text-xs font-mono ${
                      subDuration === d ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                    }`}
                  >
                    {d}
                  </button>
                ))}
              </div>
              <input
                type="text"
                placeholder="Свой срок: 12h, 14d, 1m, 1y"
                value={subDuration}
                onChange={(e) => setSubDuration(e.target.value)}
                className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-xs font-mono min-h-[42px]"
              />
              <button
                type="submit"
                disabled={licenseBusy}
                className="liquid-btn-primary w-full rounded-xl py-2.5 text-xs min-h-[42px]"
              >
                Выдать безлимит
              </button>
            </form>

            <form onSubmit={handleGrantQuota} className="liquid-glass rounded-2xl p-4 space-y-3">
              <div className="text-sm font-semibold text-white flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-sky-400" />
                Выдать лимит конвертаций
              </div>
              <input
                type="text"
                placeholder="ID или @username"
                value={quotaTarget}
                onChange={(e) => setQuotaTarget(e.target.value)}
                className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-xs font-mono min-h-[42px]"
              />
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="number"
                  min={1}
                  placeholder="Кол-во (шт.)"
                  value={quotaAmount}
                  onChange={(e) => setQuotaAmount(e.target.value)}
                  className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-xs font-mono min-h-[42px]"
                />
                <input
                  type="text"
                  placeholder="Срок (напр. 2h) или пусто"
                  value={quotaDuration}
                  onChange={(e) => setQuotaDuration(e.target.value)}
                  className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-xs font-mono min-h-[42px]"
                />
              </div>
              <button
                type="submit"
                disabled={licenseBusy}
                className="liquid-btn-ghost w-full rounded-xl py-2.5 text-xs min-h-[42px]"
              >
                Начислить конвертации
              </button>
            </form>

            <div className="liquid-glass rounded-2xl p-4 space-y-3">
              <div className="text-sm font-semibold text-white flex items-center gap-2">
                <Eraser className="h-4 w-4 text-sky-400" />
                Доп. подписка: Очистка и автонастройка
              </div>
              <p className="text-[11px] text-slate-400 leading-relaxed">
                Открывает очистку аккаунта и автонастройку входа (2FA и конфиденциальность). Эквивалентно командам бота{' '}
                <span className="font-mono text-slate-200">/license clear add ID</span> и{' '}
                <span className="font-mono text-slate-200">/license clear del ID</span>.
              </p>
              <input
                type="text"
                placeholder="ID или @username"
                value={clearTarget}
                onChange={(e) => setClearTarget(e.target.value)}
                className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-xs font-mono min-h-[42px]"
              />
              <input
                type="text"
                placeholder="Срок (например 1m) или пусто = бессрочно"
                value={clearDuration}
                onChange={(e) => setClearDuration(e.target.value)}
                className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-xs font-mono min-h-[42px]"
              />
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  disabled={licenseBusy}
                  onClick={() => handleClearLicenseAction(clearTarget, 'add', clearDuration)}
                  className="liquid-btn-primary rounded-xl py-2.5 text-xs min-h-[42px]"
                >
                  Выдать очистку
                </button>
                <button
                  type="button"
                  disabled={licenseBusy}
                  onClick={() => handleClearLicenseAction(clearTarget, 'del')}
                  className="liquid-btn-ghost rounded-xl py-2.5 text-xs text-rose-300 min-h-[42px]"
                >
                  Снять очистку
                </button>
              </div>
            </div>

            <div className="liquid-glass rounded-2xl p-4 space-y-3">
              <div className="text-sm font-semibold text-white flex items-center gap-2">
                <Fingerprint className="h-4 w-4 text-rose-400" />
                Доступ: Ключи доступа (Passkey)
              </div>
              <p className="text-[11px] text-slate-400 leading-relaxed">
                Открывает создание и хранение Passkey для пользователей с подпиской на время (по умолчанию 1 слот).
                Команды: <span className="font-mono text-slate-200">/license passkey add ID [слоты]</span> и{' '}
                <span className="font-mono text-slate-200">/license passkey del ID</span>.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                <input
                  type="text"
                  placeholder="ID или @username"
                  value={passkeyTarget}
                  onChange={(e) => setPasskeyTarget(e.target.value)}
                  className="liquid-input sm:col-span-2 rounded-xl px-3.5 py-2.5 text-xs font-mono min-h-[42px]"
                />
                <input
                  type="number"
                  min={1}
                  max={1000}
                  placeholder="Слоты (1)"
                  value={passkeySlots}
                  onChange={(e) => setPasskeySlots(e.target.value)}
                  aria-label="Количество слотов Passkey"
                  className="liquid-input rounded-xl px-3 py-2.5 text-xs font-mono text-center min-h-[42px]"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  disabled={licenseBusy}
                  onClick={() =>
                    handlePasskeyLicenseAction(
                      passkeyTarget,
                      'add',
                      Number.parseInt(passkeySlots, 10) || 1
                    )
                  }
                  className="liquid-btn-primary rounded-xl py-2.5 text-xs min-h-[42px]"
                >
                  Выдать / обновить
                </button>
                <button
                  type="button"
                  disabled={licenseBusy}
                  onClick={() => handlePasskeyLicenseAction(passkeyTarget, 'del')}
                  className="liquid-btn-ghost rounded-xl py-2.5 text-xs text-rose-300 min-h-[42px]"
                >
                  Снять Passkey
                </button>
              </div>
            </div>
          </div>

          <div className="lg:col-span-7 liquid-glass rounded-2xl p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="relative flex-1 min-w-[180px]">
                <Search className="h-3.5 w-3.5 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  placeholder="Поиск по ID или @username..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="liquid-input w-full rounded-xl pl-8 pr-3 py-2 text-xs min-h-[40px]"
                />
              </div>
              <button
                type="button"
                disabled={licenseBusy}
                onClick={handleCleanExpired}
                className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs text-amber-300 min-h-[40px] whitespace-nowrap"
              >
                Очистить истекшие
              </button>
            </div>

            <div className="space-y-2 max-h-[540px] overflow-y-auto pr-1">
              {filteredLicenses.length === 0 ? (
                <div className="liquid-tile rounded-xl p-6 text-center text-xs text-slate-400">
                  Список лицензий пуст.
                </div>
              ) : (
                filteredLicenses.map((item, idx) => {
                  const targetStr =
                    item.user_id != null ? String(item.user_id) : item.username ? `@${item.username}` : '';
                  return (
                    <div
                      key={`${item.user_id ?? item.username ?? idx}`}
                      className="liquid-tile rounded-xl p-3 flex items-center justify-between gap-3"
                    >
                      <div className="min-w-0 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className={`text-xs font-mono ${item.is_active ? 'text-emerald-400' : 'text-rose-400'}`}>
                            {item.is_active ? 'АКТИВНА' : 'ИСТЕКЛА'}
                          </span>
                          <span className="text-sm font-medium text-white font-mono truncate">{item.label}</span>
                          {item.clear_active ? (
                            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-sky-500/20 text-sky-300 border border-sky-400/30">
                              ОЧИСТКА{item.clear_unlimited ? ' ∞' : ` ${item.clear_quota ?? 0}`}
                            </span>
                          ) : null}
                          {item.autosetup_active ? (
                            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-400/30">
                              АВТО{item.autosetup_unlimited ? ' ∞' : ` ${item.autosetup_quota ?? 0}`}
                            </span>
                          ) : null}
                          {item.passkey_access ? (
                            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-200 border border-rose-400/30 tabular-nums">
                              PASSKEY {item.passkey_unlimited ? `${item.passkey_used ?? 0}/${item.passkey_slots ?? 1}` : `${item.passkey_quota ?? 0} шт.`}
                            </span>
                          ) : null}
                        </div>
                        <div className="text-xs text-slate-400 font-mono tabular-nums flex flex-wrap gap-x-3 gap-y-0.5">
                          {item.sub_active ? (
                            <span>Подписка: {formatRemainingShort(item.sub_remaining_seconds)}</span>
                          ) : null}
                          {item.quota_active ? (
                            <span>
                              Квота: {item.quota_remaining} шт.
                              {item.quota_remaining_seconds != null
                                ? ` (${formatRemainingShort(item.quota_remaining_seconds)})`
                                : ' (бессрочно)'}
                            </span>
                          ) : null}
                          {item.clear_active ? (
                            <span>
                              Очистка: {item.clear_expires_at ? formatDateTimeRu(item.clear_expires_at) : 'бессрочно'}
                            </span>
                          ) : null}
                          <span>Конвертаций: {item.converted_count}</span>
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center justify-end gap-1.5 shrink-0">
                        {targetStr ? (
                          <>
                            <button
                              type="button"
                              disabled={licenseBusy}
                              onClick={() =>
                                handleClearLicenseAction(targetStr, item.clear_active ? 'del' : 'add')
                              }
                              className={`liquid-btn-ghost rounded-xl px-2.5 py-2 text-[11px] font-mono inline-flex items-center gap-1 min-h-[40px] ${
                                item.clear_active ? 'text-sky-300' : 'text-slate-300'
                              }`}
                              title={item.clear_active ? 'Снять очистку' : 'Выдать очистку'}
                            >
                              <Eraser className="h-3.5 w-3.5" />
                              {item.clear_active ? '−' : '+'}
                            </button>

                            {item.passkey_access ? (
                              <>
                                <button
                                  type="button"
                                  disabled={licenseBusy || (item.passkey_slots ?? 1) <= 1}
                                  onClick={() =>
                                    handlePasskeyLicenseAction(
                                      targetStr,
                                      'add',
                                      Math.max(1, (item.passkey_slots ?? 1) - 1)
                                    )
                                  }
                                  className="liquid-btn-ghost rounded-xl px-2 py-2 text-[11px] font-mono text-rose-200 min-h-[40px]"
                                  title="Уменьшить слоты Passkey на 1"
                                >
                                  −1
                                </button>
                                <button
                                  type="button"
                                  disabled={licenseBusy}
                                  onClick={() =>
                                    handlePasskeyLicenseAction(targetStr, 'add', (item.passkey_slots ?? 1) + 1)
                                  }
                                  className="liquid-btn-ghost rounded-xl px-2.5 py-2 text-[11px] font-mono text-emerald-300 inline-flex items-center gap-1 min-h-[40px]"
                                  title="Добавить +1 слот Passkey"
                                >
                                  <Fingerprint className="h-3.5 w-3.5" />
                                  +1
                                </button>
                                <button
                                  type="button"
                                  disabled={licenseBusy}
                                  onClick={() => handlePasskeyLicenseAction(targetStr, 'del')}
                                  className="liquid-btn-ghost rounded-xl px-2 py-2 text-[11px] font-mono text-rose-300 min-h-[40px]"
                                  title="Снять доступ Passkey"
                                >
                                  ×
                                </button>
                              </>
                            ) : (
                              <button
                                type="button"
                                disabled={licenseBusy}
                                onClick={() => handlePasskeyLicenseAction(targetStr, 'add', 1)}
                                className="liquid-btn-ghost rounded-xl px-2.5 py-2 text-[11px] font-mono text-slate-300 inline-flex items-center gap-1 min-h-[40px]"
                                title="Выдать доступ Passkey (1 слот)"
                              >
                                <Fingerprint className="h-3.5 w-3.5" />
                                +
                              </button>
                            )}
                          </>
                        ) : null}

                        {targetStr ? (
                          <button
                            type="button"
                            disabled={licenseBusy}
                            onClick={() => openLicenseEditor(item)}
                            className="liquid-btn-primary rounded-xl px-2.5 py-2 text-[11px] font-medium inline-flex items-center gap-1 min-h-[40px] whitespace-nowrap"
                            title={`Редактировать лицензию ${item.label}`}
                          >
                            <Pencil className="h-3.5 w-3.5" />
                            <span>Изменить</span>
                          </button>
                        ) : null}

                        <button
                          type="button"
                          disabled={licenseBusy}
                          onClick={() => handleDeleteLicense(item)}
                          className="liquid-btn-ghost rounded-xl p-2 text-rose-300 shrink-0 min-h-[40px] min-w-[40px] inline-flex items-center justify-center"
                          aria-label={`Удалить ${item.label}`}
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </div>
      ) : null}

      {section === 'online' ? (
        <div className="space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            <div className="liquid-glass rounded-2xl p-3.5">
              <div className="text-[11px] uppercase tracking-[0.08em] text-slate-400">Всего онлайн</div>
              <div className="font-display text-xl font-semibold text-emerald-300 mt-1 tabular-nums">
                {overview?.stats.online_total ?? 0}
              </div>
            </div>
            <div className="liquid-glass rounded-2xl p-3.5">
              <div className="text-[11px] uppercase tracking-[0.08em] text-slate-400">В Mini App</div>
              <div className="font-display text-xl font-semibold text-white mt-1 tabular-nums">
                {overview?.stats.online_miniapp ?? 0}
              </div>
            </div>
            <div className="liquid-glass rounded-2xl p-3.5">
              <div className="text-[11px] uppercase tracking-[0.08em] text-slate-400">В боте</div>
              <div className="font-display text-xl font-semibold text-sky-300 mt-1 tabular-nums">
                {overview?.stats.online_bot ?? 0}
              </div>
            </div>
            <div className="liquid-glass rounded-2xl p-3.5">
              <div className="text-[11px] uppercase tracking-[0.08em] text-slate-400">Создают TData</div>
              <div className="font-display text-xl font-semibold text-rose-300 mt-1 tabular-nums">
                {overview?.stats.online_creating_tdata ?? 0}
              </div>
            </div>
          </div>

          <div className="liquid-glass rounded-2xl p-4 sm:p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full bg-emerald-400 animate-pulse" />
                <h3 className="font-display text-base font-semibold text-white">
                  Сейчас онлайн ({overview?.stats.online_users?.length ?? 0})
                </h3>
              </div>
              <button
                type="button"
                disabled={loading}
                onClick={() => void loadOverview()}
                className="liquid-btn-ghost rounded-xl px-3 py-1.5 text-xs inline-flex items-center gap-1.5 min-h-[38px]"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
                Обновить список
              </button>
            </div>

            {(overview?.stats.online_users?.length ?? 0) === 0 ? (
              <div className="liquid-tile rounded-xl p-6 text-center text-xs text-slate-400">
                Сейчас нет активных пользователей онлайн.
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                {(overview?.stats.online_users ?? []).map((u) => (
                  <div
                    key={u.user_id}
                    className="liquid-tile rounded-xl p-3.5 flex items-center justify-between gap-3"
                  >
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="h-2 w-2 rounded-full bg-emerald-400 shrink-0" />
                        <span className="text-sm font-semibold text-white truncate">
                          {u.username ? `@${u.username}` : u.full_name || `ID ${u.user_id}`}
                        </span>
                        <span className="text-[11px] font-mono text-slate-400 tabular-nums">
                          #{u.user_id}
                        </span>
                      </div>
                      <div className="text-xs text-slate-300 truncate">
                        {u.action || 'онлайн'} ·{' '}
                        <span className="font-mono text-[11px] text-slate-400">
                          {formatRelativeSeen(u.last_seen)}
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center gap-1 font-mono text-[10px]">
                        {u.creating_tdata ? (
                          <span className="px-1.5 py-0.5 rounded bg-rose-500/20 border border-rose-400/35 text-rose-200">
                            TData
                          </span>
                        ) : null}
                        {u.in_miniapp ? (
                          <span className="px-1.5 py-0.5 rounded bg-emerald-500/20 border border-emerald-400/35 text-emerald-200">
                            Mini App
                          </span>
                        ) : null}
                        {u.in_bot ? (
                          <span className="px-1.5 py-0.5 rounded bg-sky-500/20 border border-sky-400/35 text-sky-200">
                            Бот
                          </span>
                        ) : null}
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => openLicenseEditor(u)}
                      className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs font-medium inline-flex items-center gap-1.5 min-h-[40px] shrink-0 whitespace-nowrap"
                    >
                      <Pencil className="h-3.5 w-3.5 text-rose-300" />
                      Лицензия
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : null}

      {section === 'tickets' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-5 liquid-glass rounded-2xl p-4 space-y-3">
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setTicketFilter('open')}
                className={`rounded-xl py-2 text-xs font-medium min-h-[40px] ${
                  ticketFilter === 'open' ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                }`}
              >
                Открытые ({overview?.stats.open_tickets ?? 0})
              </button>
              <button
                type="button"
                onClick={() => setTicketFilter('closed')}
                className={`rounded-xl py-2 text-xs font-medium min-h-[40px] ${
                  ticketFilter === 'closed' ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                }`}
              >
                Закрытые ({overview?.stats.closed_tickets ?? 0})
              </button>
            </div>

            <div className="space-y-2 max-h-[380px] overflow-y-auto pr-1">
              {filteredTickets.length === 0 ? (
                <div className="liquid-tile rounded-xl p-6 text-center text-xs text-slate-400">
                  В этой категории тикетов нет.
                </div>
              ) : (
                filteredTickets.map((t) => {
                  const selected = activeTicket?.ticket_id === t.ticket_id;
                  return (
                    <button
                      key={t.ticket_id}
                      type="button"
                      onClick={() => setSelectedTicketId(t.ticket_id)}
                      className={`w-full rounded-xl p-3 text-left space-y-1 ${
                        selected ? 'liquid-tile-active' : 'liquid-tile'
                      }`}
                    >
                      <div className="flex items-center justify-between text-xs font-mono">
                        <span className="text-white font-semibold">Тикет #{t.ticket_id}</span>
                        <span className="text-slate-400 tabular-nums">{formatDateTimeRu(t.updated_at)}</span>
                      </div>
                      <div className="text-xs text-slate-300 truncate">
                        {t.full_name} {t.username ? `(@${t.username})` : ''} · ID {t.user_id}
                      </div>
                    </button>
                  );
                })
              )}
            </div>
          </div>

          <div className="lg:col-span-7 liquid-glass rounded-2xl p-4 space-y-3">
            {activeTicket ? (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.08] pb-3">
                  <div>
                    <div className="text-sm font-semibold text-white">
                      Тикет #{activeTicket.ticket_id} · {activeTicket.full_name}
                    </div>
                    <div className="text-xs text-slate-400 font-mono">
                      ID {activeTicket.user_id} {activeTicket.username ? `· @${activeTicket.username}` : ''}
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={ticketBusy}
                    onClick={() => handleToggleTicketStatus(activeTicket)}
                    className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs min-h-[40px]"
                  >
                    {activeTicket.status === 'open' ? 'Закрыть тикет' : 'Открыть снова'}
                  </button>
                </div>

                <div className="space-y-2 max-h-[260px] overflow-y-auto pr-1">
                  {activeTicket.messages.map((m, idx) => (
                    <div
                      key={`${m.ts}-${idx}`}
                      className={`rounded-xl px-3.5 py-2.5 text-xs ${
                        m.sender === 'admin' ? 'liquid-tile-active ml-6 mr-0' : 'liquid-tile ml-0 mr-6'
                      }`}
                    >
                      <div className="flex items-center justify-between text-[10px] uppercase tracking-[0.08em] text-slate-400 mb-1">
                        <span>{m.sender === 'admin' ? 'Админ' : 'Пользователь'}</span>
                        <span className="font-mono tabular-nums">{formatDateTimeRu(m.ts)}</span>
                      </div>
                      <div className="text-slate-100 whitespace-pre-wrap break-words">{m.text}</div>
                    </div>
                  ))}
                </div>

                <form onSubmit={handleReplyTicket} className="space-y-2.5 pt-2 border-t border-white/[0.08]">
                  <textarea
                    rows={3}
                    placeholder="Введите ответ пользователю..."
                    value={replyText}
                    onChange={(e) => setReplyText(e.target.value)}
                    className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-sm resize-none"
                  />
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <input
                      ref={replyFileRef}
                      type="file"
                      id="admin-reply-file"
                      className="hidden"
                      onChange={(e) => setReplyFile(e.target.files?.[0] ?? null)}
                    />
                    <label
                      htmlFor="admin-reply-file"
                      className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs inline-flex items-center gap-1.5 cursor-pointer min-h-[40px]"
                    >
                      <Paperclip className="h-3.5 w-3.5" />
                      {replyFile ? replyFile.name : 'Файл'}
                    </label>
                    <button
                      type="submit"
                      disabled={ticketBusy || (!replyText.trim() && !replyFile)}
                      className="liquid-btn-primary rounded-xl px-4 py-2 text-xs inline-flex items-center gap-1.5 min-h-[40px]"
                    >
                      {ticketBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                      Отправить ответ
                    </button>
                  </div>
                </form>
              </>
            ) : (
              <div className="text-xs text-slate-400 py-12 text-center">
                Выберите тикет слева, чтобы просмотреть переписку и ответить пользователю.
              </div>
            )}
          </div>
        </div>
      ) : null}

      {section === 'proxies' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <form onSubmit={handleAddPublicProxy} className="lg:col-span-5 liquid-glass rounded-2xl p-4 sm:p-5 space-y-3">
            <div className="flex items-center gap-2">
              <Plus className="h-4 w-4 text-sky-400" />
              <h3 className="font-display text-base font-semibold text-white">Добавить публичный прокси</h3>
            </div>
            <p className="text-xs text-slate-400 leading-relaxed">
              Доступно всем пользователям с активной лицензией. Логин и пароль скрыты от клиентов — они видят только
              метку и адрес <span className="font-mono text-slate-300">host:port</span>.
            </p>
            <div className="space-y-1.5">
              <label className="block text-xs text-slate-300 font-medium" htmlFor="admin-pub-proxy-label">
                Название (опционально)
              </label>
              <input
                id="admin-pub-proxy-label"
                type="text"
                placeholder="Например: NL #1 или Germany Mobile"
                value={pubProxyLabel}
                onChange={(e) => setPubProxyLabel(e.target.value)}
                className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-xs min-h-[42px]"
              />
            </div>
            <div className="space-y-1.5">
              <label className="block text-xs text-slate-300 font-medium" htmlFor="admin-pub-proxy-raw">
                Список прокси (один или несколько построчно)
              </label>
              <textarea
                id="admin-pub-proxy-raw"
                rows={4}
                placeholder={'socks5://user:pass@ip:port\nDE #1 | ip:port:user:pass'}
                value={pubProxyRaw}
                onChange={(e) => setPubProxyRaw(e.target.value)}
                className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-xs font-mono"
              />
              <p className="text-[11px] text-slate-500 leading-relaxed">
                Форматы: <span className="font-mono">socks5://user:pass@ip:port</span>,{' '}
                <span className="font-mono">ip:port:user:pass</span> или{' '}
                <span className="font-mono">Метка | прокси</span>.
              </p>
            </div>
            <button
              type="submit"
              disabled={pubProxyBusy || !pubProxyRaw.trim()}
              className="liquid-btn-primary w-full rounded-xl py-2.5 px-4 text-xs inline-flex items-center justify-center gap-2 min-h-[44px]"
            >
              {pubProxyBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Globe className="h-3.5 w-3.5" />}
              Добавить для лицензий
            </button>
          </form>

          <div className="lg:col-span-7 liquid-glass rounded-2xl p-4 sm:p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.08] pb-3">
              <div>
                <h3 className="font-display text-base font-semibold text-white">
                  Пул публичных прокси ({(overview?.public_proxies ?? []).length})
                </h3>
                <span className="text-xs font-mono text-slate-400">
                  Активно: {overview?.stats.public_proxies_count ?? 0}
                </span>
              </div>

              {(overview?.public_proxies ?? []).length > 0 ? (
                <div className="flex flex-wrap items-center gap-1.5">
                  {(overview?.public_proxies ?? []).some((p) => !p.enabled) ? (
                    <button
                      type="button"
                      disabled={pubProxyBusy || pubProxyBulkBusy}
                      onClick={handleEnableAllPublicProxies}
                      className="liquid-btn-ghost rounded-xl px-3 py-1.5 text-xs text-emerald-300 border border-emerald-500/35 inline-flex items-center gap-1.5 min-h-[36px]"
                    >
                      <Power className="h-3.5 w-3.5" />
                      Включить все
                    </button>
                  ) : null}

                  <button
                    type="button"
                    disabled={pubProxyBusy || pubProxyBulkBusy}
                    onClick={handleTestAllPublicProxies}
                    className="liquid-btn-primary rounded-xl px-3 py-1.5 text-xs inline-flex items-center gap-1.5 min-h-[36px]"
                  >
                    {pubProxyBulkBusy ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Activity className="h-3.5 w-3.5" />
                    )}
                    Проверить все
                  </button>

                  {(() => {
                    const invalidCount = (overview?.public_proxies ?? []).filter(
                      (p) => pubProxyTestMap[p.id]?.ok === false || p.last_test_ok === false
                    ).length;
                    return (
                      <button
                        type="button"
                        disabled={pubProxyBusy || pubProxyBulkBusy || invalidCount === 0}
                        onClick={handleDeleteInvalidPublicProxies}
                        className="liquid-btn-ghost rounded-xl px-3 py-1.5 text-xs text-amber-200 border border-amber-500/35 inline-flex items-center gap-1.5 min-h-[36px] disabled:opacity-45 disabled:cursor-not-allowed"
                        title="Удалить невалидные и нерабочие прокси"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Удалить невалидные{invalidCount > 0 ? ` (${invalidCount})` : ''}
                      </button>
                    );
                  })()}

                  {confirmClearAllProxies ? (
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={pubProxyBusy || pubProxyBulkBusy}
                        onClick={handleDeleteAllPublicProxies}
                        className="rounded-xl px-3 py-1.5 text-xs font-medium bg-rose-500/20 border border-rose-500/45 text-rose-200 hover:bg-rose-500/30 min-h-[36px]"
                      >
                        Подтвердить удаление ({(overview?.public_proxies ?? []).length})
                      </button>
                      <button
                        type="button"
                        disabled={pubProxyBusy || pubProxyBulkBusy}
                        onClick={() => setConfirmClearAllProxies(false)}
                        className="liquid-btn-ghost rounded-xl px-2.5 py-1.5 text-xs min-h-[36px]"
                      >
                        Отмена
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      disabled={pubProxyBusy || pubProxyBulkBusy}
                      onClick={() => setConfirmClearAllProxies(true)}
                      className="liquid-btn-ghost rounded-xl px-3 py-1.5 text-xs text-rose-300 inline-flex items-center gap-1.5 min-h-[36px]"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Удалить все
                    </button>
                  )}
                </div>
              ) : null}
            </div>

            {pubProxyBulkSummary ? (
              <div className="rounded-xl px-3.5 py-2 text-xs font-mono bg-sky-500/10 border border-sky-500/30 text-sky-100 flex flex-wrap items-center gap-x-4 gap-y-1">
                <span>Проверено: {pubProxyBulkSummary.total}</span>
                <span className="text-emerald-300">Работают: {pubProxyBulkSummary.ok_count}</span>
                <span className="text-rose-300">Ошибка: {pubProxyBulkSummary.fail_count}</span>
              </div>
            ) : null}

            {(overview?.public_proxies ?? []).length > 8 ? (
              <div className="relative">
                <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  placeholder="Поиск по метке или адресу..."
                  value={pubProxySearch}
                  onChange={(e) => {
                    setPubProxySearch(e.target.value);
                    setPubProxyPage(0);
                  }}
                  className="liquid-input w-full rounded-xl pl-8 pr-3 py-2 text-xs min-h-[38px]"
                />
              </div>
            ) : null}

            {(overview?.public_proxies ?? []).length === 0 ? (
              <div className="py-10 text-center text-xs text-slate-500">
                Публичных прокси пока нет. Добавьте хотя бы один слева — он сразу появится у лицензионных пользователей.
              </div>
            ) : (() => {
              const allAdminPubs = overview?.public_proxies ?? [];
              const pq = pubProxySearch.trim().toLowerCase();
              const filteredAdminPubs = pq
                ? allAdminPubs.filter(
                    (pub) =>
                      pub.label.toLowerCase().includes(pq) || pub.masked_url.toLowerCase().includes(pq)
                  )
                : allAdminPubs;
              const pageSize = 20;
              const totalPages = Math.max(1, Math.ceil(filteredAdminPubs.length / pageSize));
              const safePage = Math.max(0, Math.min(pubProxyPage, totalPages - 1));
              const pageItems = filteredAdminPubs.slice(safePage * pageSize, (safePage + 1) * pageSize);

              return (
                <div className="space-y-2.5">
                  <div className="space-y-2 max-h-[460px] overflow-y-auto pr-0.5">
                    {pageItems.length === 0 ? (
                      <div className="py-8 text-center text-xs text-slate-500">Ничего не найдено</div>
                    ) : (
                      pageItems.map((pub) => {
                        const testRes =
                          pubProxyTestMap[pub.id] ??
                          (typeof pub.last_test_ok === 'boolean' && pub.last_test_detail
                            ? { ok: pub.last_test_ok, detail: pub.last_test_detail }
                            : null);
                        return (
                          <div key={pub.id} className="liquid-tile rounded-xl p-3 space-y-2.5">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="min-w-0">
                                <div className="flex items-center gap-2">
                                  <span
                                    className={`h-2 w-2 rounded-full shrink-0 ${
                                      pub.enabled ? 'bg-emerald-400' : 'bg-slate-500'
                                    }`}
                                  />
                                  <span className="text-xs font-semibold text-white truncate">{pub.label}</span>
                                  <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-white/[0.06] text-slate-300">
                                    {pub.enabled ? 'Вкл' : 'Пауза'}
                                  </span>
                                </div>
                                <div className="font-mono text-[11px] text-slate-400 mt-0.5 break-all">
                                  {pub.masked_url}
                                </div>
                              </div>

                              <div className="flex items-center gap-1.5">
                                <button
                                  type="button"
                                  disabled={pubProxyBusy || pubProxyBulkBusy}
                                  onClick={() => handleTestPublicProxy(pub)}
                                  className="liquid-btn-ghost rounded-lg px-2.5 py-1.5 text-[11px] inline-flex items-center gap-1 min-h-[34px]"
                                >
                                  <Activity className="h-3 w-3 text-sky-400" />
                                  Тест
                                </button>
                                <button
                                  type="button"
                                  disabled={pubProxyBusy || pubProxyBulkBusy}
                                  onClick={() => handleTogglePublicProxy(pub)}
                                  className="liquid-btn-ghost rounded-lg px-2.5 py-1.5 text-[11px] inline-flex items-center gap-1 min-h-[34px]"
                                >
                                  <Power className={`h-3 w-3 ${pub.enabled ? 'text-emerald-400' : 'text-amber-400'}`} />
                                  {pub.enabled ? 'Пауза' : 'Вкл.'}
                                </button>
                                <button
                                  type="button"
                                  disabled={pubProxyBusy || pubProxyBulkBusy}
                                  onClick={() => handleDeletePublicProxy(pub)}
                                  className="liquid-btn-ghost rounded-lg px-2.5 py-1.5 text-[11px] text-rose-300 inline-flex items-center gap-1 min-h-[34px]"
                                >
                                  <Trash2 className="h-3 w-3" />
                                </button>
                              </div>
                            </div>

                            {testRes ? (
                              <div
                                className={`rounded-lg px-2.5 py-1.5 text-[11px] font-mono border ${
                                  testRes.ok
                                    ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200'
                                    : 'bg-rose-500/10 border-rose-500/30 text-rose-200'
                                }`}
                              >
                                {testRes.detail}
                              </div>
                            ) : null}
                          </div>
                        );
                      })
                    )}
                  </div>

                  {totalPages > 1 ? (
                    <div className="flex items-center justify-between gap-2 pt-1 border-t border-white/[0.06]">
                      <button
                        type="button"
                        disabled={safePage === 0}
                        onClick={() => setPubProxyPage(Math.max(0, safePage - 1))}
                        className="liquid-btn-ghost rounded-lg px-3 py-1.5 text-xs inline-flex items-center gap-1 disabled:opacity-40 min-h-[36px]"
                      >
                        <ChevronLeft className="h-3.5 w-3.5" />
                        Назад
                      </button>
                      <span className="text-xs font-mono text-slate-400 tabular-nums">
                        Стр. {safePage + 1} / {totalPages}
                      </span>
                      <button
                        type="button"
                        disabled={safePage + 1 >= totalPages}
                        onClick={() => setPubProxyPage(Math.min(totalPages - 1, safePage + 1))}
                        className="liquid-btn-ghost rounded-lg px-3 py-1.5 text-xs inline-flex items-center gap-1 disabled:opacity-40 min-h-[36px]"
                      >
                        Вперёд
                        <ChevronRight className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ) : null}
                </div>
              );
            })()}
          </div>
        </div>
      ) : null}

      {section === 'announcements' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-5 liquid-glass rounded-2xl p-4 sm:p-5 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Megaphone className="h-4 w-4 text-sky-400" />
                <h3 className="font-display text-base font-semibold text-white">Новое объявление</h3>
              </div>
              <span className="text-[11px] font-mono text-slate-400 tabular-nums">
                В базе ЛС: {overview?.recipients_count ?? 0} чел.
              </span>
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs text-slate-300 font-medium" htmlFor="admin-ann-title">
                Заголовок
              </label>
              <input
                id="admin-ann-title"
                type="text"
                placeholder="Например: Добавлены новые прокси или обновление бота"
                value={annTitle}
                onChange={(e) => setAnnTitle(e.target.value)}
                className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-xs min-h-[42px]"
              />
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs text-slate-300 font-medium" htmlFor="admin-ann-body">
                Текст объявления
              </label>
              <textarea
                id="admin-ann-body"
                rows={4}
                placeholder="Опишите новость, обновление или важное предупреждение для пользователей..."
                value={annBody}
                onChange={(e) => setAnnBody(e.target.value)}
                className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-xs resize-y"
              />
            </div>

            <div className="grid grid-cols-3 gap-1.5">
              {(
                [
                  { id: 'info', label: 'Инфо' },
                  { id: 'warning', label: 'Важно' },
                  { id: 'success', label: 'Новинка' },
                ] as const
              ).map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setAnnTone(t.id)}
                  className={`rounded-xl py-2 px-2 text-xs font-medium min-h-[38px] ${
                    annTone === t.id ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => setAnnActive((v) => !v)}
              className="w-full liquid-tile rounded-xl px-3.5 py-2.5 text-xs flex items-center justify-between gap-2 min-h-[42px]"
            >
              <span className="text-slate-200">Показывать баннер в Mini App</span>
              <span
                className={`font-mono px-2 py-0.5 rounded ${
                  annActive ? 'bg-emerald-500/20 text-emerald-300' : 'bg-white/[0.06] text-slate-400'
                }`}
              >
                {annActive ? 'Да' : 'Нет'}
              </span>
            </button>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
              <button
                type="button"
                disabled={annBusy || (!annTitle.trim() && !annBody.trim())}
                onClick={() => handleCreateAnnouncement(false)}
                className="liquid-btn-ghost rounded-xl py-2.5 px-3 text-xs inline-flex items-center justify-center gap-1.5 min-h-[44px]"
              >
                {annBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Bell className="h-3.5 w-3.5 text-sky-400" />}
                Опубликовать
              </button>
              <button
                type="button"
                disabled={annBusy || (!annTitle.trim() && !annBody.trim())}
                onClick={() => handleCreateAnnouncement(true)}
                className="liquid-btn-primary rounded-xl py-2.5 px-3 text-xs inline-flex items-center justify-center gap-1.5 min-h-[44px]"
              >
                {annBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                И разослать в ЛС
              </button>
            </div>
          </div>

          <div className="lg:col-span-7 liquid-glass rounded-2xl p-4 sm:p-5 space-y-3">
            <div className="flex items-center justify-between border-b border-white/[0.08] pb-3">
              <h3 className="font-display text-base font-semibold text-white">
                Список объявлений ({(overview?.announcements ?? []).length})
              </h3>
              <span className="text-xs font-mono text-slate-400">
                Активных: {(overview?.announcements ?? []).filter((a) => a.active).length}
              </span>
            </div>

            {(overview?.announcements ?? []).length === 0 ? (
              <div className="py-10 text-center text-xs text-slate-500">
                Объявлений пока нет. Создайте первое объявление слева — пользователи увидят его вверху Mini App или получат в личные сообщения.
              </div>
            ) : (
              <div className="space-y-2.5 max-h-[500px] overflow-y-auto pr-0.5">
                {(overview?.announcements ?? []).map((ann) => (
                  <div key={ann.id} className="liquid-tile rounded-xl p-3.5 space-y-2.5">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span
                            className={`h-2 w-2 rounded-full shrink-0 ${
                              ann.active ? 'bg-emerald-400' : 'bg-slate-500'
                            }`}
                          />
                          <span className="text-xs sm:text-sm font-semibold text-white">{ann.title}</span>
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-white/[0.06] text-slate-300">
                            {ann.active ? 'Показ в Mini App' : 'Скрыто'}
                          </span>
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-white/[0.06] text-slate-400">
                            {ann.tone === 'warning' ? 'Важно' : ann.tone === 'success' ? 'Новинка' : 'Инфо'}
                          </span>
                        </div>
                        {ann.body ? (
                          <p className="text-xs text-slate-300 whitespace-pre-wrap break-words leading-relaxed">
                            {ann.body}
                          </p>
                        ) : null}
                        <div className="text-[11px] font-mono text-slate-500 flex flex-wrap items-center gap-x-3 gap-y-1">
                          <span>Создано: {formatDateTimeRu(ann.created_at)}</span>
                          {ann.last_sent_at ? (
                            <span className="text-sky-300/90">
                              Рассылка: {ann.last_sent_ok ?? 0} доставлено / {ann.last_sent_fail ?? 0} ошибок (
                              {formatDateTimeRu(ann.last_sent_at)})
                            </span>
                          ) : null}
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-white/[0.06]">
                      <button
                        type="button"
                        disabled={annBusy}
                        onClick={() => handleBroadcastAnnouncement(ann)}
                        className="liquid-btn-primary rounded-lg px-3 py-1.5 text-[11px] inline-flex items-center gap-1.5 min-h-[34px]"
                      >
                        <Send className="h-3 w-3" />
                        Отправить всем в личку
                      </button>
                      <button
                        type="button"
                        disabled={annBusy}
                        onClick={() => handleToggleAnnouncement(ann)}
                        className="liquid-btn-ghost rounded-lg px-2.5 py-1.5 text-[11px] inline-flex items-center gap-1 min-h-[34px]"
                      >
                        {ann.active ? (
                          <>
                            <EyeOff className="h-3 w-3 text-amber-300" />
                            Скрыть в Mini App
                          </>
                        ) : (
                          <>
                            <Eye className="h-3 w-3 text-emerald-400" />
                            Показать в Mini App
                          </>
                        )}
                      </button>

                      {annConfirmDelId === ann.id ? (
                        <div className="flex items-center gap-1 ml-auto">
                          <button
                            type="button"
                            disabled={annBusy}
                            onClick={() => handleDeleteAnnouncement(ann)}
                            className="rounded-lg px-2.5 py-1.5 text-[11px] bg-rose-500/20 border border-rose-500/40 text-rose-200 min-h-[34px]"
                          >
                            Точно удалить
                          </button>
                          <button
                            type="button"
                            disabled={annBusy}
                            onClick={() => setAnnConfirmDelId(null)}
                            className="liquid-btn-ghost rounded-lg px-2 py-1.5 text-[11px] min-h-[34px]"
                          >
                            Отмена
                          </button>
                        </div>
                      ) : (
                        <button
                          type="button"
                          disabled={annBusy}
                          onClick={() => setAnnConfirmDelId(ann.id)}
                          className="liquid-btn-ghost rounded-lg px-2.5 py-1.5 text-[11px] text-rose-300 inline-flex items-center gap-1 ml-auto min-h-[34px]"
                        >
                          <Trash2 className="h-3 w-3" />
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : null}

      {section === 'errors' ? (() => {
        const allReports = overview?.error_reports ?? [];
        const eq = errorSearch.trim().toLowerCase();
        const filteredReports = allReports.filter((rep) => {
          if (errorFilter !== 'all' && rep.status !== errorFilter) return false;
          if (!eq) return true;
          return (
            rep.full_name.toLowerCase().includes(eq) ||
            (rep.username ?? '').toLowerCase().includes(eq) ||
            String(rep.user_id).includes(eq) ||
            rep.phone.toLowerCase().includes(eq) ||
            rep.user_comment.toLowerCase().includes(eq) ||
            rep.console_logs.some((line) => line.toLowerCase().includes(eq))
          );
        });
        const resolvedCount = allReports.filter((r) => r.status === 'resolved').length;

        return (
          <div className="liquid-glass rounded-2xl p-4 sm:p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.08] pb-3">
              <div>
                <h3 className="font-display text-base font-semibold text-white flex items-center gap-2">
                  <Bug className="h-4 w-4 text-rose-400" />
                  Ошибки и проблемы ({allReports.length})
                </h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Обращения пользователей с привязанными логами консоли по номеру и попытке входа
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                {(['open', 'resolved', 'all'] as const).map((flt) => (
                  <button
                    key={flt}
                    type="button"
                    onClick={() => setErrorFilter(flt)}
                    className={`rounded-lg px-2.5 py-1.5 text-xs font-medium min-h-[34px] ${
                      errorFilter === flt ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                    }`}
                  >
                    {flt === 'open' ? 'Открытые' : flt === 'resolved' ? 'Решённые' : 'Все'}
                  </button>
                ))}
                {resolvedCount > 0 ? (
                  <button
                    type="button"
                    disabled={errorBusy}
                    onClick={() => handleDeleteErrorReport(undefined, true)}
                    className="liquid-btn-ghost rounded-lg px-2.5 py-1.5 text-xs text-rose-300 inline-flex items-center gap-1 min-h-[34px]"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Очистить решённые ({resolvedCount})
                  </button>
                ) : null}
              </div>
            </div>

            <div className="relative">
              <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                placeholder="Поиск по пользователю, @username, номеру или тексту логов..."
                value={errorSearch}
                onChange={(e) => setErrorSearch(e.target.value)}
                className="liquid-input w-full rounded-xl pl-8 pr-3 py-2 text-xs min-h-[40px]"
              />
            </div>

            {filteredReports.length === 0 ? (
              <div className="py-10 text-center text-xs text-slate-500">
                {allReports.length === 0
                  ? 'Сообщений об ошибках пока нет.'
                  : 'По выбранному фильтру записей не найдено.'}
              </div>
            ) : (
              <div className="space-y-3 max-h-[680px] overflow-y-auto pr-0.5">
                {filteredReports.map((rep) => (
                  <div key={rep.id} className="liquid-tile rounded-xl p-3.5 sm:p-4 space-y-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="space-y-1 min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs font-semibold text-white">#{rep.id}</span>
                          <span
                            className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
                              rep.status === 'resolved'
                                ? 'bg-emerald-500/15 border-emerald-500/35 text-emerald-300'
                                : 'bg-rose-500/15 border-rose-500/35 text-rose-200'
                            }`}
                          >
                            {rep.status === 'resolved' ? 'Решена' : 'Открыта'}
                          </span>
                          <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-white/[0.06] text-sky-300">
                            {rep.issue_type === 'send_code_failed' ? 'Ошибка отправки кода' : 'Не пришёл код'}
                          </span>
                          <span className="text-[11px] font-mono text-slate-400">
                            {formatDateTimeRu(rep.created_at)}
                          </span>
                        </div>

                        <div className="text-xs text-slate-200 flex flex-wrap items-center gap-x-3 gap-y-1">
                          <span>
                            Отправил: <span className="font-semibold text-white">{rep.full_name}</span>{' '}
                            {rep.username ? <span className="font-mono text-sky-300">@{rep.username}</span> : null}{' '}
                            <span className="font-mono text-slate-400">({rep.user_id})</span>
                          </span>
                          <span>
                            Номер: <span className="font-mono text-white">{rep.phone}</span>
                          </span>
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5">
                        <button
                          type="button"
                          disabled={errorBusy}
                          onClick={() =>
                            handleSetErrorReportStatus(rep.id, rep.status === 'resolved' ? 'open' : 'resolved')
                          }
                          className="liquid-btn-ghost rounded-lg px-2.5 py-1.5 text-[11px] inline-flex items-center gap-1 min-h-[34px]"
                        >
                          <CheckCircle2
                            className={`h-3.5 w-3.5 ${
                              rep.status === 'resolved' ? 'text-amber-300' : 'text-emerald-400'
                            }`}
                          />
                          {rep.status === 'resolved' ? 'Открыть снова' : 'Отметить решённой'}
                        </button>
                        <button
                          type="button"
                          disabled={errorBusy}
                          onClick={() => handleDeleteErrorReport(rep.id, false)}
                          className="liquid-btn-ghost rounded-lg px-2.5 py-1.5 text-[11px] text-rose-300 inline-flex items-center gap-1 min-h-[34px]"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-[11px] font-mono text-slate-300">
                      <div className="rounded-lg bg-white/[0.03] border border-white/[0.06] px-2.5 py-1.5 truncate">
                        Тип кода: {rep.code_type || '—'}
                      </div>
                      <div className="rounded-lg bg-white/[0.03] border border-white/[0.06] px-2.5 py-1.5 truncate">
                        Прокси: {rep.proxy_summary || 'Прямое подключение'}
                      </div>
                      <div className="rounded-lg bg-white/[0.03] border border-white/[0.06] px-2.5 py-1.5 truncate">
                        Устройство: {rep.device_info || '—'}
                      </div>
                    </div>

                    {rep.user_comment ? (
                      <div className="rounded-xl bg-amber-500/10 border border-amber-500/25 px-3 py-2 text-xs text-amber-100 whitespace-pre-wrap break-words">
                        Комментарий: {rep.user_comment}
                      </div>
                    ) : null}

                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[11px] font-mono text-slate-400 inline-flex items-center gap-1.5">
                          <Terminal className="h-3.5 w-3.5 text-sky-400" />
                          Логи консоли ({rep.console_logs.length})
                        </span>
                        <button
                          type="button"
                          onClick={() => handleCopyReportLogs(rep)}
                          className="liquid-btn-ghost rounded-lg px-2.5 py-1 text-[11px] inline-flex items-center gap-1 min-h-[30px]"
                        >
                          {copiedReportId === rep.id ? (
                            <>
                              <Check className="h-3 w-3 text-emerald-400" />
                              Скопировано
                            </>
                          ) : (
                            <>
                              <Copy className="h-3 w-3" />
                              Копировать логи
                            </>
                          )}
                        </button>
                      </div>
                      <pre className="max-h-56 overflow-y-auto whitespace-pre-wrap break-all font-mono text-[11px] leading-relaxed text-slate-200 bg-black/50 border border-white/[0.08] rounded-xl p-3">
                        {rep.console_logs.join('\n')}
                      </pre>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        );
      })() : null}

      {section === 'design' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <form onSubmit={handleSaveRgbSettings} className="lg:col-span-6 liquid-glass rounded-2xl p-4 sm:p-5 space-y-4">
            <div className="flex items-center justify-between gap-2 border-b border-white/[0.08] pb-3">
              <div className="flex items-center gap-2">
                <Palette className="h-4 w-4 text-sky-400" />
                <h3 className="font-display text-base font-semibold text-white">RGB-подсветка окна очистки и настройки</h3>
              </div>
              <span className="font-mono text-xs text-slate-400">
                {rgbModeDraft === 'gradient'
                  ? `${rgbToHex(rgbDraft)} → ${rgbToHex(rgbSecondaryDraft)}`
                  : rgbModeDraft === 'rainbow'
                    ? 'RGB-спектр'
                    : rgbToHex(rgbDraft)}
              </span>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => setRgbModeDraft('custom')}
                className={`rounded-xl py-2.5 px-2 text-xs font-medium min-h-[42px] ${
                  rgbModeDraft === 'custom' ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                }`}
              >
                1 цвет RGB
              </button>
              <button
                type="button"
                onClick={() => setRgbModeDraft('gradient')}
                className={`rounded-xl py-2.5 px-2 text-xs font-medium min-h-[42px] ${
                  rgbModeDraft === 'gradient' ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                }`}
              >
                2 цвета перелив
              </button>
              <button
                type="button"
                onClick={() => setRgbModeDraft('rainbow')}
                className={`rounded-xl py-2.5 px-2 text-xs font-medium min-h-[42px] ${
                  rgbModeDraft === 'rainbow' ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                }`}
              >
                RGB-спектр
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <div className="liquid-tile rounded-xl p-3 flex items-center justify-between gap-2.5">
                <div className="min-w-0">
                  <div className="text-xs font-medium text-white">Основной цвет</div>
                  <div className="text-[11px] font-mono text-slate-400 mt-0.5 truncate">
                    {rgbDraft[0]}, {rgbDraft[1]}, {rgbDraft[2]}
                  </div>
                </div>
                <input
                  type="color"
                  aria-label="Основной цвет RGB"
                  value={rgbToHex(rgbDraft)}
                  onChange={(e) => setRgbDraft(hexToRgb(e.target.value))}
                  className="h-9 w-12 rounded-lg bg-transparent border border-white/20 cursor-pointer shrink-0"
                />
              </div>

              <div className="liquid-tile rounded-xl p-3 flex items-center justify-between gap-2.5">
                <div className="min-w-0">
                  <div className="text-xs font-medium text-white">Второй цвет</div>
                  <div className="text-[11px] font-mono text-slate-400 mt-0.5 truncate">
                    {rgbSecondaryDraft[0]}, {rgbSecondaryDraft[1]}, {rgbSecondaryDraft[2]}
                  </div>
                </div>
                <input
                  type="color"
                  aria-label="Второй цвет RGB"
                  value={rgbToHex(rgbSecondaryDraft)}
                  onChange={(e) => setRgbSecondaryDraft(hexToRgb(e.target.value))}
                  className="h-9 w-12 rounded-lg bg-transparent border border-white/20 cursor-pointer shrink-0"
                />
              </div>
            </div>

            <div className="space-y-2.5">
              <div className="text-[11px] font-mono uppercase tracking-[0.08em] text-slate-400">
                Каналы основного RGB
              </div>
              {(['R', 'G', 'B'] as const).map((ch, idx) => (
                <div key={`p-${ch}`} className="space-y-1">
                  <div className="flex items-center justify-between text-xs font-mono">
                    <span className="text-slate-300">{ch} (основной)</span>
                    <span className="text-white tabular-nums">{rgbDraft[idx]}</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={255}
                    value={rgbDraft[idx]}
                    onChange={(e) => {
                      const val = Number.parseInt(e.target.value, 10) || 0;
                      setRgbDraft((prev) => {
                        const next: [number, number, number] = [...prev] as [number, number, number];
                        next[idx] = val;
                        return next;
                      });
                    }}
                    className="w-full accent-sky-400 cursor-pointer"
                  />
                </div>
              ))}
            </div>

            {rgbModeDraft === 'gradient' ? (
              <div className="space-y-2.5 border-t border-white/[0.08] pt-3">
                <div className="text-[11px] font-mono uppercase tracking-[0.08em] text-slate-400">
                  Каналы второго RGB
                </div>
                {(['R', 'G', 'B'] as const).map((ch, idx) => (
                  <div key={`s-${ch}`} className="space-y-1">
                    <div className="flex items-center justify-between text-xs font-mono">
                      <span className="text-slate-300">{ch} (второй)</span>
                      <span className="text-white tabular-nums">{rgbSecondaryDraft[idx]}</span>
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={255}
                      value={rgbSecondaryDraft[idx]}
                      onChange={(e) => {
                        const val = Number.parseInt(e.target.value, 10) || 0;
                        setRgbSecondaryDraft((prev) => {
                          const next: [number, number, number] = [...prev] as [number, number, number];
                          next[idx] = val;
                          return next;
                        });
                      }}
                      className="w-full accent-purple-400 cursor-pointer"
                    />
                  </div>
                ))}
              </div>
            ) : null}

            <div className="flex flex-wrap gap-1.5">
              {RGB_PRESETS.map((preset) => (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => {
                    setRgbDraft(preset.rgb);
                    setRgbSecondaryDraft(preset.rgb2);
                  }}
                  className="liquid-tile rounded-lg px-2.5 py-1.5 text-[11px] text-slate-200 inline-flex items-center gap-1.5"
                >
                  <span
                    className="h-2.5 w-4 rounded-full border border-white/30"
                    style={{
                      background: `linear-gradient(90deg, ${rgbToHex(preset.rgb)}, ${rgbToHex(preset.rgb2)})`,
                    }}
                  />
                  {preset.label}
                </button>
              ))}
            </div>

            <button
              type="submit"
              disabled={rgbBusy}
              className="liquid-btn-primary w-full rounded-xl py-3 px-4 text-xs inline-flex items-center justify-center gap-2 min-h-[44px]"
            >
              {rgbBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Palette className="h-4 w-4" />}
              Сохранить RGB-оформление в БД
            </button>
          </form>

          <div
            className={`lg:col-span-6 liquid-glass rounded-2xl p-5 flex flex-col justify-between relative overflow-hidden min-h-[320px] rgb-modal-card ${
              rgbModeDraft === 'rainbow'
                ? 'rgb-modal-card-rainbow'
                : rgbModeDraft === 'gradient'
                  ? 'rgb-modal-card-gradient'
                  : ''
            }`}
            style={
              {
                '--clear-r': rgbDraft[0],
                '--clear-g': rgbDraft[1],
                '--clear-b': rgbDraft[2],
                '--clear2-r': rgbSecondaryDraft[0],
                '--clear2-g': rgbSecondaryDraft[1],
                '--clear2-b': rgbSecondaryDraft[2],
              } as React.CSSProperties
            }
          >
            <div
              className={`absolute inset-0 pointer-events-none ${
                rgbModeDraft === 'rainbow'
                  ? 'rgb-shimmer-backdrop rgb-shimmer-rainbow'
                  : rgbModeDraft === 'gradient'
                    ? 'rgb-shimmer-gradient'
                    : 'rgb-shimmer-backdrop'
              }`}
            />
            <div className="relative z-10 flex items-center justify-between">
              <span className="text-[11px] uppercase tracking-[0.08em] text-slate-300 font-medium">
                Предпросмотр окна по центру
              </span>
              <span className="font-mono text-xs text-white/90">
                {rgbModeDraft === 'rainbow'
                  ? 'RGB-спектр'
                  : rgbModeDraft === 'gradient'
                    ? '2 RGB перелив'
                    : rgbToHex(rgbDraft)}
              </span>
            </div>

            <div className="relative z-10 my-5 flex flex-col items-center text-center gap-3">
              <div
                className={`h-20 w-20 rounded-2xl rgb-shimmer-orb flex flex-col items-center justify-center ${
                  rgbModeDraft === 'rainbow'
                    ? 'rgb-shimmer-orb-rainbow'
                    : rgbModeDraft === 'gradient'
                      ? 'rgb-shimmer-orb-gradient'
                      : ''
                }`}
              >
                <Eraser className="h-7 w-7 text-white" />
                <span className="font-mono text-xs font-bold text-white mt-0.5">82%</span>
              </div>
              <div>
                <div className="font-display text-base font-semibold text-white">Очистка и автонастройка</div>
                <div className="text-xs text-slate-300 font-mono mt-0.5">
                  Чаты очищены → 2FA и «Никто» применены → Ок
                </div>
              </div>
            </div>

            <div className="relative z-10 space-y-2.5">
              <div className="h-2.5 w-full rounded-full bg-black/60 border border-white/15 overflow-hidden">
                <div
                  className={`h-full rounded-full w-4/5 ${
                    rgbModeDraft === 'rainbow'
                      ? 'rgb-shimmer-bar-rainbow'
                      : rgbModeDraft === 'gradient'
                        ? 'rgb-shimmer-bar-gradient'
                        : 'rgb-shimmer-bar'
                  }`}
                />
              </div>
              <div className="flex items-center justify-between gap-3">
                <p className="text-[11px] text-slate-300/90">
                  Сохраняется в <span className="font-mono">settings.json</span> и бэкапе БД.
                </p>
                <span className="liquid-btn-primary rounded-lg px-3 py-1 text-[11px] font-semibold">
                  Ок
                </span>
              </div>
            </div>
          </div>
        </div>
      ) : null}

      {section === 'keys' ? (() => {
        const allKeys = overview?.activation_keys ?? [];
        const kStats = overview?.activation_keys_stats ?? {
          total: allKeys.length,
          valid: allKeys.filter((k) => !k.used).length,
          invalid: allKeys.filter((k) => k.used).length,
        };
        const visibleKeys = allKeys.filter((k) => {
          if (keyFilter === 'valid') return !k.used;
          if (keyFilter === 'invalid') return k.used;
          return true;
        });
        return (
          <div className="space-y-4">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <form onSubmit={handleGenerateKeys} className="lg:col-span-6 liquid-glass rounded-2xl p-5 space-y-4">
                <div className="flex items-center gap-2">
                  <Key className="h-4 w-4 text-emerald-400" />
                  <h3 className="font-display text-base font-semibold text-white">Генерация ключей</h3>
                </div>
                <p className="text-xs text-slate-400 leading-relaxed">
                  Создаёт одноразовые ключи формата <span className="font-mono text-slate-200">UFDOF-SADTD-DFUSG</span>. После активации ключ автоматически помечается как <span className="text-rose-300 font-medium">Невалиден</span>.
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <label className="space-y-1.5">
                    <span className="text-[11px] font-medium text-slate-300">Конвертации на ключ</span>
                    <input
                      type="number"
                      min={1}
                      max={100000}
                      value={keyGenConversions}
                      onChange={(e) => setKeyGenConversions(e.target.value)}
                      className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-sm font-mono text-white"
                      placeholder="1"
                    />
                  </label>
                  <label className="space-y-1.5">
                    <span className="text-[11px] font-medium text-slate-300">Сколько создать ключей</span>
                    <input
                      type="number"
                      min={1}
                      max={500}
                      value={keyGenCount}
                      onChange={(e) => setKeyGenCount(e.target.value)}
                      className="liquid-input w-full rounded-xl px-3.5 py-2.5 text-sm font-mono text-white"
                      placeholder="20"
                    />
                  </label>
                </div>
                <button
                  type="submit"
                  disabled={keyBusy}
                  className="liquid-btn-primary w-full rounded-xl py-3 px-4 text-xs sm:text-sm font-semibold inline-flex items-center justify-center gap-2 min-h-[44px]"
                >
                  {keyBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
                  Сгенерировать ключи
                </button>
              </form>

              <div className="lg:col-span-6 liquid-glass rounded-2xl p-5 flex flex-col gap-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="text-sm font-semibold text-white">Последняя партия</div>
                  {lastGeneratedKeys.length > 0 ? (
                    <button
                      type="button"
                      onClick={() =>
                        void handleCopyKeyText(
                          lastGeneratedKeys.map((k) => k.code).join('\n'),
                          '__batch__'
                        )
                      }
                      className="liquid-btn-ghost rounded-xl px-3 py-1.5 text-xs inline-flex items-center gap-1.5 min-h-[34px]"
                    >
                      {copiedKeyCode === '__batch__' ? (
                        <Check className="h-3.5 w-3.5 text-emerald-400" />
                      ) : (
                        <Copy className="h-3.5 w-3.5 text-slate-300" />
                      )}
                      Скопировать все ({lastGeneratedKeys.length})
                    </button>
                  ) : null}
                </div>
                {lastGeneratedKeys.length === 0 ? (
                  <div className="liquid-tile rounded-xl p-4 text-xs text-slate-400 flex-1 flex items-center justify-center text-center">
                    Сгенерируйте партию ключей — здесь появится список для быстрого копирования.
                  </div>
                ) : (
                  <textarea
                    readOnly
                    value={lastGeneratedKeys.map((k) => k.code).join('\n')}
                    className="liquid-input w-full flex-1 min-h-[148px] rounded-xl p-3 font-mono text-xs text-emerald-200 leading-relaxed resize-none"
                  />
                )}
              </div>
            </div>

            <div className="liquid-glass rounded-2xl p-4 sm:p-5 space-y-4">
              <div className="grid grid-cols-3 gap-2.5">
                <div className="liquid-tile rounded-xl p-3 text-center">
                  <div className="text-[11px] text-slate-400">Всего ключей</div>
                  <div className="font-mono text-lg font-semibold text-white tabular-nums">{kStats.total}</div>
                </div>
                <div className="liquid-tile rounded-xl p-3 text-center">
                  <div className="text-[11px] text-slate-400">Валидные</div>
                  <div className="font-mono text-lg font-semibold text-emerald-300 tabular-nums">{kStats.valid}</div>
                </div>
                <div className="liquid-tile rounded-xl p-3 text-center">
                  <div className="text-[11px] text-slate-400">Невалидные</div>
                  <div className="font-mono text-lg font-semibold text-rose-300 tabular-nums">{kStats.invalid}</div>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2.5">
                <div className="flex items-center gap-1.5">
                  {(
                    [
                      { id: 'all', label: `Все (${kStats.total})` },
                      { id: 'valid', label: `Валидные (${kStats.valid})` },
                      { id: 'invalid', label: `Невалидные (${kStats.invalid})` },
                    ] as const
                  ).map((f) => (
                    <button
                      key={f.id}
                      type="button"
                      onClick={() => setKeyFilter(f.id)}
                      className={`rounded-xl px-3 py-1.5 text-xs font-medium min-h-[36px] ${
                        keyFilter === f.id ? 'liquid-tile-active text-white' : 'liquid-btn-ghost text-slate-300'
                      }`}
                    >
                      {f.label}
                    </button>
                  ))}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={keyBusy || kStats.invalid === 0}
                    onClick={() => void handleClearInvalidKeys()}
                    className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs font-medium text-amber-200 inline-flex items-center gap-1.5 min-h-[38px] disabled:opacity-45"
                  >
                    <Eraser className="h-3.5 w-3.5" />
                    Очистить невалидные
                  </button>

                  {!confirmClearAllKeys ? (
                    <button
                      type="button"
                      disabled={keyBusy || kStats.total === 0}
                      onClick={() => setConfirmClearAllKeys(true)}
                      className="liquid-btn-danger rounded-xl px-3 py-2 text-xs font-medium inline-flex items-center gap-1.5 min-h-[38px] disabled:opacity-45"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Очистить все ключи
                    </button>
                  ) : (
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={keyBusy}
                        onClick={() => void handleClearAllKeys()}
                        className="liquid-btn-danger rounded-xl px-3 py-2 text-xs font-semibold inline-flex items-center gap-1.5 min-h-[38px]"
                      >
                        <Check className="h-3.5 w-3.5" />
                        Точно удалить ({kStats.total})
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmClearAllKeys(false)}
                        className="liquid-btn-ghost rounded-xl px-2.5 py-2 text-xs min-h-[38px]"
                      >
                        Отмена
                      </button>
                    </div>
                  )}
                </div>
              </div>

              {visibleKeys.length === 0 ? (
                <div className="liquid-tile rounded-xl p-5 text-center text-xs text-slate-400">
                  Ключей по выбранному фильтру пока нет.
                </div>
              ) : (
                <div className="space-y-2 max-h-[420px] overflow-y-auto pr-1">
                  {visibleKeys.map((item) => (
                    <div
                      key={item.code}
                      className={`rounded-xl px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2.5 ${
                        item.used ? 'liquid-tile opacity-80' : 'liquid-tile'
                      }`}
                    >
                      <div className="min-w-0 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs sm:text-sm font-semibold text-white tracking-wider">
                            {item.code}
                          </span>
                          <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-sky-500/15 border border-sky-400/30 text-sky-200 tabular-nums">
                            +{item.conversions} конв.
                          </span>
                          {item.used ? (
                            <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-rose-500/20 border border-rose-500/40 text-rose-200 inline-flex items-center gap-1">
                              <XCircle className="h-3 w-3" />
                              Невалиден
                            </span>
                          ) : (
                            <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-emerald-500/20 border border-emerald-500/40 text-emerald-200 inline-flex items-center gap-1">
                              <CheckCircle2 className="h-3 w-3" />
                              Валиден
                            </span>
                          )}
                        </div>
                        {item.used ? (
                          <div className="text-[11px] text-slate-400 font-mono">
                            Использован:{' '}
                            {item.used_by_username ? `@${item.used_by_username}` : `ID ${item.used_by_id ?? '?'}`}
                            {item.used_at ? ` · ${new Date(item.used_at * 1000).toLocaleString('ru-RU')}` : ''}
                          </div>
                        ) : (
                          <div className="text-[11px] text-slate-500 font-mono">
                            Создан: {new Date(item.created_at * 1000).toLocaleString('ru-RU')}
                          </div>
                        )}
                      </div>

                      <div className="flex items-center gap-1.5 shrink-0">
                        <button
                          type="button"
                          onClick={() => void handleCopyKeyText(item.code, item.code)}
                          className="liquid-btn-ghost rounded-lg p-2 min-h-[34px] min-w-[34px] inline-flex items-center justify-center"
                          title="Скопировать ключ"
                        >
                          {copiedKeyCode === item.code ? (
                            <Check className="h-3.5 w-3.5 text-emerald-400" />
                          ) : (
                            <Copy className="h-3.5 w-3.5 text-slate-300" />
                          )}
                        </button>
                        <button
                          type="button"
                          disabled={keyBusy}
                          onClick={() => void handleDeleteSingleKey(item.code)}
                          className="liquid-btn-ghost rounded-lg p-2 min-h-[34px] min-w-[34px] inline-flex items-center justify-center text-rose-300 hover:text-rose-200"
                          title="Удалить ключ"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        );
      })() : null}

      {section === 'database' ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="liquid-glass rounded-2xl p-5 space-y-4">
            <div className="flex items-center gap-2">
              <Download className="h-4 w-4 text-sky-400" />
              <h3 className="font-display text-base font-semibold text-white">Скачать резервную копию</h3>
            </div>
            <p className="text-xs text-slate-400 leading-relaxed">
              Единый ZIP-архив включает <span className="font-mono text-slate-200">licenses.json</span>,{' '}
              <span className="font-mono text-slate-200">activation_keys.json</span>,{' '}
              <span className="font-mono text-slate-200">leaderboard_prefs.json</span>,{' '}
              <span className="font-mono text-slate-200">tickets.json</span>,{' '}
              <span className="font-mono text-slate-200">proxies.json</span> и{' '}
              <span className="font-mono text-slate-200">settings.json</span>. Старые архивы без новых файлов импортируются автоматически без потери данных.
            </p>
            <button
              type="button"
              disabled={dbBusy}
              onClick={handleDownloadDb}
              className="liquid-btn-primary w-full rounded-xl py-3 px-4 text-xs inline-flex items-center justify-center gap-2 min-h-[44px]"
            >
              {dbBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
              Скачать базу (.zip)
            </button>
          </div>

          <div className="liquid-glass rounded-2xl p-5 space-y-4">
            <div className="flex items-center gap-2">
              <Upload className="h-4 w-4 text-sky-400" />
              <h3 className="font-display text-base font-semibold text-white">Восстановить из архива</h3>
            </div>
            <input
              ref={dbInputRef}
              type="file"
              accept=".zip"
              id="admin-db-zip-upload"
              className="hidden"
              onChange={(e) => setDbZipFile(e.target.files?.[0] ?? null)}
            />
            <label
              htmlFor="admin-db-zip-upload"
              className="liquid-tile rounded-xl border-dashed border-white/20 p-4 flex items-center justify-center text-xs text-slate-300 cursor-pointer min-h-[60px]"
            >
              {dbZipFile ? (
                <span className="inline-flex items-center gap-1.5 font-mono text-white">
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  {dbZipFile.name}
                </span>
              ) : (
                'Выбрать .zip бэкап базы данных'
              )}
            </label>
            <button
              type="button"
              disabled={dbBusy || !dbZipFile}
              onClick={handleRestoreDb}
              className="liquid-btn-ghost w-full rounded-xl py-3 px-4 text-xs inline-flex items-center justify-center gap-2 min-h-[44px]"
            >
              {dbBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
              Загрузить и восстановить
            </button>
          </div>
        </div>
      ) : null}

      {section === 'stars' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <form onSubmit={handleSaveStarsSettings} className="lg:col-span-6 liquid-glass rounded-2xl p-5 space-y-4">
            <div className="flex items-start justify-between gap-2">
              <div className="space-y-1">
                <h3 className="font-display text-base font-semibold text-white flex items-center gap-2">
                  <Star className="h-4 w-4 text-amber-400" />
                  Тарифы и пакеты Telegram Stars
                </h3>
                <p className="text-xs text-slate-400">
                  Настройте несколько вариантов покупки конвертаций для пользователей без лицензии.
                </p>
              </div>
              <span className="px-2 py-0.5 rounded-md bg-amber-500/15 border border-amber-500/30 text-amber-300 text-[10px] font-mono shrink-0">
                OWNER_ID
              </span>
            </div>

            <button
              type="button"
              onClick={() => {
                hapticImpact('light');
                starsDraftDirtyRef.current = true;
                setStarsEnabledDraft((v) => !v);
              }}
              className={`w-full rounded-xl p-3.5 flex items-center justify-between gap-3 text-left transition ${
                starsEnabledDraft ? 'liquid-tile-active' : 'liquid-tile'
              }`}
            >
              <div className="space-y-0.5">
                <div className="text-xs font-semibold text-white">Приём оплаты в Stars (XTR)</div>
                <div className="text-[11px] text-slate-400">
                  {starsEnabledDraft
                    ? 'Включено: пакеты видны в боте и на экране доступа Mini App'
                    : 'Выключено: покупка временно скрыта от пользователей'}
                </div>
              </div>
              <span
                className={`px-2.5 py-1 rounded-lg text-[11px] font-mono font-semibold shrink-0 ${
                  starsEnabledDraft
                    ? 'bg-emerald-500/20 border border-emerald-500/40 text-emerald-300'
                    : 'bg-slate-700/50 border border-white/10 text-slate-400'
                }`}
              >
                {starsEnabledDraft ? 'ВКЛ' : 'ВЫКЛ'}
              </span>
            </button>

            <div className="space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-slate-200">
                  Пакеты конвертаций ({starsPackagesDraft.length}/20)
                </span>
                <button
                  type="button"
                  onClick={handleAddStarsPackage}
                  className="liquid-btn-ghost rounded-xl px-3 py-1.5 text-xs inline-flex items-center gap-1.5 min-h-[36px]"
                >
                  <Plus className="h-3.5 w-3.5 text-amber-300" />
                  Добавить пакет
                </button>
              </div>

              {starsPackagesDraft.length === 0 ? (
                <div className="liquid-tile rounded-xl p-4 text-center text-xs text-slate-400">
                  Пакеты не добавлены. Нажмите «Добавить пакет», чтобы создать тариф.
                </div>
              ) : (
                <div className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
                  {starsPackagesDraft.map((pkg, idx) => {
                    const perOne =
                      pkg.conversions_count > 0
                        ? (pkg.stars_price / pkg.conversions_count).toFixed(2)
                        : '—';
                    return (
                      <div
                        key={pkg.id}
                        className={`rounded-xl p-3 space-y-2.5 transition ${
                          pkg.enabled ? 'liquid-tile' : 'liquid-tile opacity-60'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-2 min-w-0">
                            <span className="text-[11px] font-mono text-slate-400">#{idx + 1}</span>
                            <span className="text-xs font-semibold text-white font-mono truncate">
                              {pkg.conversions_count} конв. за {pkg.stars_price} ⭐
                            </span>
                            <span className="text-[10px] font-mono text-amber-300/90 shrink-0">
                              ≈ {perOne} ⭐/шт.
                            </span>
                          </div>
                          <div className="flex items-center gap-1.5 shrink-0">
                            <button
                              type="button"
                              onClick={() =>
                                handleUpdateStarsPackageField(pkg.id, { enabled: !pkg.enabled })
                              }
                              className={`px-2 py-1 rounded-lg text-[10px] font-mono font-semibold border transition ${
                                pkg.enabled
                                  ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300'
                                  : 'bg-slate-700/50 border-white/10 text-slate-400'
                              }`}
                            >
                              {pkg.enabled ? 'ВКЛ' : 'ВЫКЛ'}
                            </button>
                            <button
                              type="button"
                              onClick={() => handleRemoveStarsPackage(pkg.id)}
                              className="liquid-btn-ghost rounded-lg p-1.5 text-rose-300 min-h-[32px] min-w-[32px] inline-flex items-center justify-center"
                              aria-label={`Удалить пакет #${idx + 1}`}
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>

                        <div className="grid grid-cols-3 gap-2">
                          <div className="space-y-1">
                            <label className="block text-[10px] text-slate-400">Конв. (шт.)</label>
                            <input
                              type="text"
                              inputMode="numeric"
                              value={String(pkg.conversions_count || '')}
                              onChange={(e) => {
                                const digits = e.target.value.replace(/\D/g, '');
                                handleUpdateStarsPackageField(pkg.id, {
                                  conversions_count: digits ? Number.parseInt(digits, 10) : 0,
                                });
                              }}
                              className="liquid-input w-full rounded-lg px-2.5 py-2 text-xs font-mono text-white min-h-[38px]"
                              placeholder="5"
                            />
                          </div>
                          <div className="space-y-1">
                            <label className="block text-[10px] text-slate-400">Цена (⭐)</label>
                            <input
                              type="text"
                              inputMode="numeric"
                              value={String(pkg.stars_price || '')}
                              onChange={(e) => {
                                const digits = e.target.value.replace(/\D/g, '');
                                handleUpdateStarsPackageField(pkg.id, {
                                  stars_price: digits ? Number.parseInt(digits, 10) : 0,
                                });
                              }}
                              className="liquid-input w-full rounded-lg px-2.5 py-2 text-xs font-mono text-white min-h-[38px]"
                              placeholder="7"
                            />
                          </div>
                          <div className="space-y-1">
                            <label className="block text-[10px] text-slate-400">Метка (опц.)</label>
                            <input
                              type="text"
                              maxLength={32}
                              value={pkg.label ?? ''}
                              onChange={(e) =>
                                handleUpdateStarsPackageField(pkg.id, { label: e.target.value })
                              }
                              className="liquid-input w-full rounded-lg px-2.5 py-2 text-xs text-white min-h-[38px]"
                              placeholder="Выгодно"
                            />
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {starsPackagesDraft.some((p) => p.enabled) ? (
              <div className="liquid-tile rounded-xl p-3 space-y-2">
                <div className="text-[11px] text-slate-400">Предпросмотр кнопок для пользователя:</div>
                <div className="flex flex-wrap gap-1.5">
                  {starsPackagesDraft
                    .filter((p) => p.enabled)
                    .map((p) => (
                      <span
                        key={p.id}
                        className="px-2.5 py-1 rounded-lg bg-amber-500/12 border border-amber-400/35 text-[11px] font-mono text-amber-100"
                      >
                        ⭐ {p.conversions_count} конв. — {p.stars_price} ⭐
                        {p.label ? ` · ${p.label}` : ''}
                      </span>
                    ))}
                </div>
              </div>
            ) : null}

            <button
              type="submit"
              disabled={starsBusy}
              className="liquid-btn-primary w-full rounded-xl py-3 px-4 text-xs font-semibold inline-flex items-center justify-center gap-2 min-h-[44px]"
            >
              {starsBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
              Сохранить пакеты Stars
            </button>
          </form>

          <div className="lg:col-span-6 space-y-4">
            <div className="grid grid-cols-3 gap-2.5">
              <div className="liquid-glass rounded-2xl p-3.5">
                <div className="text-[11px] uppercase tracking-[0.08em] text-slate-400">Оплат</div>
                <div className="font-display text-xl font-semibold text-white mt-1 tabular-nums">
                  {overview?.stars_stats?.payments_count ?? 0}
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5">Успешных</div>
              </div>
              <div className="liquid-glass rounded-2xl p-3.5">
                <div className="text-[11px] uppercase tracking-[0.08em] text-slate-400">Собрано</div>
                <div className="font-display text-xl font-semibold text-amber-300 mt-1 tabular-nums">
                  {overview?.stars_stats?.total_stars ?? 0} ⭐
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5">Telegram Stars</div>
              </div>
              <div className="liquid-glass rounded-2xl p-3.5">
                <div className="text-[11px] uppercase tracking-[0.08em] text-slate-400">Выдано</div>
                <div className="font-display text-xl font-semibold text-emerald-300 mt-1 tabular-nums">
                  {overview?.stars_stats?.total_conversions ?? 0}
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5">Конвертаций</div>
              </div>
            </div>

            <div className="liquid-glass rounded-2xl p-5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-display text-base font-semibold text-white">История оплат Stars</h3>
                <span className="text-[11px] font-mono text-slate-400">
                  Последние {overview?.stars_payments?.length ?? 0}
                </span>
              </div>

              {!overview?.stars_payments?.length ? (
                <div className="liquid-tile rounded-xl p-4 text-xs text-slate-400 text-center">
                  Покупок за Telegram Stars пока не было.
                </div>
              ) : (
                <div className="space-y-2 max-h-[380px] overflow-y-auto pr-1">
                  {overview.stars_payments.map((pay) => (
                    <div
                      key={pay.charge_id}
                      className="liquid-tile rounded-xl p-3 flex items-center justify-between gap-3"
                    >
                      <div className="min-w-0 space-y-0.5">
                        <div className="text-xs font-semibold text-white truncate">
                          {pay.username ? `@${pay.username}` : `ID ${pay.user_id}`}
                          <span className="ml-2 text-[11px] font-mono text-slate-400">
                            #{pay.user_id}
                          </span>
                        </div>
                        <div className="text-[11px] font-mono text-slate-400 truncate">
                          {formatDateTimeRu(pay.created_at)} · {pay.charge_id.slice(0, 14)}
                        </div>
                      </div>
                      <div className="text-right shrink-0 space-y-0.5">
                        <div className="text-xs font-mono font-semibold text-amber-300 tabular-nums">
                          {pay.stars_paid} ⭐
                        </div>
                        <div className="text-[11px] font-mono text-emerald-300 tabular-nums">
                          {pay.kind === 'addon'
                            ? pay.mode === 'unlimited'
                              ? `∞ ${pay.feature_key === 'clear' ? 'Очистка' : pay.feature_key === 'passkey' ? 'Passkey' : 'Автонастройка'}`
                              : `+${pay.amount_granted ?? 1} шт. ${pay.feature_key === 'clear' ? 'Очистка' : pay.feature_key === 'passkey' ? 'Passkey' : 'Автонастройка'}`
                            : `+${pay.conversions_granted} конв.`}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      ) : null}

      {section === 'addons' ? (
        <form onSubmit={handleSaveAddonsSettings} className="space-y-4">
          <div className="liquid-glass rounded-2xl p-5 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-display text-base font-semibold text-white inline-flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-amber-300" />
                Доп. функции / Прайс (Telegram Stars)
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Включение самостоятельной покупки, цена безлимита, фиксированная цена за 1 шт. и пакетные предложения для каждой функции.
              </p>
            </div>
            <button
              type="submit"
              disabled={addonsBusy}
              className="liquid-btn-primary rounded-xl px-4 py-2.5 text-xs font-semibold inline-flex items-center gap-2 min-h-[42px]"
            >
              {addonsBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
              Сохранить прайс
            </button>
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
            {(
              [
                { key: 'clear' as const, title: 'Очистка аккаунта', icon: Eraser, accent: 'text-sky-300' },
                { key: 'passkey' as const, title: 'Создание Passkey', icon: Fingerprint, accent: 'text-rose-300' },
                { key: 'autosetup' as const, title: 'Автонастройка', icon: ShieldCheck, accent: 'text-emerald-300' },
              ]
            ).map(({ key, title, icon: Icon, accent }) => {
              const cfg = addonsDraft[key];
              return (
                <div key={key} className="liquid-glass rounded-2xl p-4 space-y-3.5">
                  <div className="flex items-center justify-between gap-2 pb-2.5 border-b border-white/[0.08]">
                    <div className="flex items-center gap-2 min-w-0">
                      <Icon className={`h-4 w-4 shrink-0 ${accent}`} />
                      <h4 className="font-display text-sm font-semibold text-white truncate">{title}</h4>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleUpdateAddonField(key, { enabled: !cfg.enabled })}
                      className={`px-2.5 py-1 rounded-lg text-[10px] font-mono font-semibold border shrink-0 ${
                        cfg.enabled
                          ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300'
                          : 'bg-slate-700/50 border-white/10 text-slate-400'
                      }`}
                    >
                      {cfg.enabled ? 'ПРОДАЖА ВКЛ' : 'ТОЛЬКО АДМИН'}
                    </button>
                  </div>

                  {/* Безлимитный доступ */}
                  <div className="liquid-tile rounded-xl p-3 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-white">Безлимит (на срок лицензии)</span>
                      <button
                        type="button"
                        onClick={() => handleUpdateAddonField(key, { unlimited_enabled: !cfg.unlimited_enabled })}
                        className={`px-2 py-0.5 rounded text-[10px] font-mono border ${
                          cfg.unlimited_enabled
                            ? 'bg-emerald-500/20 border-emerald-400/40 text-emerald-300'
                            : 'bg-slate-700/50 border-white/10 text-slate-400'
                        }`}
                      >
                        {cfg.unlimited_enabled ? 'ВКЛ' : 'ВЫКЛ'}
                      </button>
                    </div>
                    <div className="flex items-center gap-2">
                      <input
                        type="number"
                        min={1}
                        max={100000}
                        value={cfg.unlimited_price}
                        onChange={(e) =>
                          handleUpdateAddonField(key, {
                            unlimited_price: Math.max(1, Number.parseInt(e.target.value || '1', 10) || 1),
                          })
                        }
                        className="liquid-input flex-1 rounded-lg px-3 py-1.5 text-xs font-mono min-h-[36px]"
                        aria-label={`Цена безлимита для ${title}`}
                      />
                      <span className="text-xs font-mono text-amber-300 shrink-0">Stars ⭐</span>
                    </div>
                  </div>

                  {/* Фиксированная цена за 1 использование */}
                  <div className="liquid-tile rounded-xl p-3 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-white">Цена за 1 использование</span>
                      <button
                        type="button"
                        onClick={() => handleUpdateAddonField(key, { unit_enabled: !cfg.unit_enabled })}
                        className={`px-2 py-0.5 rounded text-[10px] font-mono border ${
                          cfg.unit_enabled
                            ? 'bg-emerald-500/20 border-emerald-400/40 text-emerald-300'
                            : 'bg-slate-700/50 border-white/10 text-slate-400'
                        }`}
                      >
                        {cfg.unit_enabled ? 'ВКЛ' : 'ВЫКЛ'}
                      </button>
                    </div>
                    <div className="flex items-center gap-2">
                      <input
                        type="number"
                        min={1}
                        max={100000}
                        value={cfg.unit_price}
                        onChange={(e) =>
                          handleUpdateAddonField(key, {
                            unit_price: Math.max(1, Number.parseInt(e.target.value || '1', 10) || 1),
                          })
                        }
                        className="liquid-input flex-1 rounded-lg px-3 py-1.5 text-xs font-mono min-h-[36px]"
                        aria-label={`Цена за 1 шт. для ${title}`}
                      />
                      <span className="text-xs font-mono text-amber-300 shrink-0">Stars ⭐</span>
                    </div>
                  </div>

                  {/* Пакеты использований */}
                  <div className="space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-white">Пакеты использований</span>
                      <button
                        type="button"
                        onClick={() => handleAddAddonPackage(key)}
                        className="liquid-btn-ghost rounded-lg px-2.5 py-1 text-[11px] inline-flex items-center gap-1 min-h-[30px]"
                      >
                        <Plus className="h-3 w-3" />
                        Добавить
                      </button>
                    </div>
                    {cfg.packages.length === 0 ? (
                      <div className="text-[11px] text-slate-500 text-center py-2">
                        Пакетов нет — нажмите «Добавить».
                      </div>
                    ) : (
                      <div className="space-y-2">
                        {cfg.packages.map((pkg) => (
                          <div key={pkg.id} className="liquid-tile rounded-xl p-2.5 space-y-2">
                            <div className="flex items-center justify-between gap-2">
                              <button
                                type="button"
                                onClick={() => handleUpdateAddonPackage(key, pkg.id, { enabled: !pkg.enabled })}
                                className={`px-2 py-0.5 rounded text-[10px] font-mono border ${
                                  pkg.enabled
                                    ? 'bg-emerald-500/20 border-emerald-400/40 text-emerald-300'
                                    : 'bg-slate-700/50 border-white/10 text-slate-400'
                                }`}
                              >
                                {pkg.enabled ? 'АКТИВЕН' : 'СКРЫТ'}
                              </button>
                              <button
                                type="button"
                                onClick={() => handleRemoveAddonPackage(key, pkg.id)}
                                className="text-slate-400 hover:text-rose-400 p-1"
                                aria-label="Удалить пакет"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            </div>
                            <div className="grid grid-cols-2 gap-1.5">
                              <label className="block space-y-0.5">
                                <span className="text-[10px] text-slate-400">Кол-во шт.</span>
                                <input
                                  type="number"
                                  min={1}
                                  max={100000}
                                  value={pkg.uses_count}
                                  onChange={(e) =>
                                    handleUpdateAddonPackage(key, pkg.id, {
                                      uses_count: Math.max(1, Number.parseInt(e.target.value || '1', 10) || 1),
                                    })
                                  }
                                  className="liquid-input w-full rounded-lg px-2 py-1 text-xs font-mono min-h-[34px]"
                                />
                              </label>
                              <label className="block space-y-0.5">
                                <span className="text-[10px] text-slate-400">Цена ⭐</span>
                                <input
                                  type="number"
                                  min={1}
                                  max={100000}
                                  value={pkg.stars_price}
                                  onChange={(e) =>
                                    handleUpdateAddonPackage(key, pkg.id, {
                                      stars_price: Math.max(1, Number.parseInt(e.target.value || '1', 10) || 1),
                                    })
                                  }
                                  className="liquid-input w-full rounded-lg px-2 py-1 text-xs font-mono min-h-[34px]"
                                />
                              </label>
                            </div>
                            <input
                              type="text"
                              placeholder="Подпись (например: Выгодно)"
                              value={pkg.label ?? ''}
                              onChange={(e) =>
                                handleUpdateAddonPackage(key, pkg.id, { label: e.target.value })
                              }
                              className="liquid-input w-full rounded-lg px-2 py-1 text-[11px] min-h-[32px]"
                            />
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </form>
      ) : null}

      {editingLicense ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-black/80 backdrop-blur-md"
          onClick={() => setEditingLicense(null)}
          role="dialog"
          aria-modal="true"
          aria-label="Редактирование лицензии"
        >
          <form
            onSubmit={handleSaveLicenseEdit}
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-lg max-h-[90vh] overflow-y-auto crimson-menu-panel rounded-[26px] p-4 sm:p-5 space-y-4"
          >
            <div className="flex items-start justify-between gap-3 border-b border-rose-500/15 pb-3">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <Pencil className="h-4 w-4 text-rose-400 shrink-0" />
                  <h3 className="font-display text-base font-semibold text-white truncate">
                    Лицензия: {editingLicense.label}
                  </h3>
                </div>
                <div className="text-[11px] font-mono text-slate-400 mt-1 tabular-nums">
                  {editingLicense.current ? (
                    <>
                      {editingLicense.current.is_active ? 'АКТИВНА' : 'НЕАКТИВНА'} · Конвертаций:{' '}
                      {editingLicense.current.converted_count}
                      {editingLicense.current.sub_active
                        ? ` · Подписка: ${formatRemainingShort(editingLicense.current.sub_remaining_seconds)}`
                        : ''}
                      {editingLicense.current.quota_active
                        ? ` · Квота: ${editingLicense.current.quota_remaining} шт.`
                        : ''}
                    </>
                  ) : (
                    'Лицензия ещё не создана — будет создана при сохранении'
                  )}
                </div>
              </div>
              <button
                type="button"
                onClick={() => setEditingLicense(null)}
                aria-label="Закрыть окно"
                className="crimson-orb-btn rounded-[11px] h-9 w-9 inline-flex items-center justify-center shrink-0"
              >
                <X className="h-4 w-4 text-white" />
              </button>
            </div>

            {/* Безлимитная подписка */}
            <div className="liquid-tile rounded-2xl p-3.5 space-y-2.5">
              <div className="text-xs font-semibold text-white flex items-center gap-2">
                <KeyRound className="h-3.5 w-3.5 text-sky-400" />
                Безлимитная подписка
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-1.5">
                {(
                  [
                    { id: 'keep', label: 'Не менять' },
                    { id: 'add', label: 'Продлить +' },
                    { id: 'set', label: 'Заново' },
                    { id: 'clear', label: 'Снять' },
                  ] as const
                ).map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setEditSubAction(opt.id)}
                    className={`rounded-lg py-1.5 px-2 text-[11px] font-medium transition ${
                      editSubAction === opt.id ? 'liquid-tile-active text-white' : 'liquid-btn-ghost text-slate-300'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
              {editSubAction === 'add' || editSubAction === 'set' ? (
                <div className="space-y-2">
                  <div className="grid grid-cols-5 gap-1.5">
                    {['1d', '7d', '14d', '1m', '3m'].map((d) => (
                      <button
                        key={d}
                        type="button"
                        onClick={() => setEditSubDuration(d)}
                        className={`rounded-lg py-1.5 text-[11px] font-mono ${
                          editSubDuration === d ? 'liquid-tile-active text-white' : 'liquid-btn-ghost text-slate-300'
                        }`}
                      >
                        {d}
                      </button>
                    ))}
                  </div>
                  <input
                    type="text"
                    placeholder="Срок: 12h, 7d, 1m, 1y"
                    value={editSubDuration}
                    onChange={(e) => setEditSubDuration(e.target.value)}
                    className="liquid-input w-full rounded-xl px-3 py-2 text-xs font-mono min-h-[38px]"
                  />
                </div>
              ) : null}
            </div>

            {/* Квота конвертаций */}
            <div className="liquid-tile rounded-2xl p-3.5 space-y-2.5">
              <div className="text-xs font-semibold text-white flex items-center gap-2">
                <Sparkles className="h-3.5 w-3.5 text-amber-300" />
                Квота конвертаций
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-1.5">
                {(
                  [
                    { id: 'keep', label: 'Не менять' },
                    { id: 'set', label: 'Задать' },
                    { id: 'add', label: 'Добавить +' },
                    { id: 'clear', label: 'Обнулить' },
                  ] as const
                ).map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setEditQuotaAction(opt.id)}
                    className={`rounded-lg py-1.5 px-2 text-[11px] font-medium transition ${
                      editQuotaAction === opt.id ? 'liquid-tile-active text-white' : 'liquid-btn-ghost text-slate-300'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
              {editQuotaAction === 'set' || editQuotaAction === 'add' ? (
                <div className="grid grid-cols-2 gap-2">
                  <div className="space-y-1">
                    <label className="block text-[10px] text-slate-400">
                      {editQuotaAction === 'set' ? 'Точный остаток (шт.)' : 'Прибавить (шт.)'}
                    </label>
                    <input
                      type="number"
                      min={0}
                      max={1000000}
                      value={editQuotaAmount}
                      onChange={(e) => setEditQuotaAmount(e.target.value)}
                      className="liquid-input w-full rounded-xl px-3 py-2 text-xs font-mono min-h-[38px]"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="block text-[10px] text-slate-400">Срок квоты</label>
                    <select
                      value={editQuotaDurMode}
                      onChange={(e) => setEditQuotaDurMode(e.target.value as 'keep' | 'clear' | 'set')}
                      className="liquid-input w-full rounded-xl px-2.5 py-2 text-xs min-h-[38px]"
                    >
                      <option value="keep">Без изменений</option>
                      <option value="clear">Бессрочно</option>
                      <option value="set">Задать срок</option>
                    </select>
                  </div>
                </div>
              ) : null}
              {editQuotaAction !== 'clear' && editQuotaDurMode === 'set' ? (
                <input
                  type="text"
                  placeholder="Срок квоты: 2h, 7d, 1m"
                  value={editQuotaDuration}
                  onChange={(e) => setEditQuotaDuration(e.target.value)}
                  className="liquid-input w-full rounded-xl px-3 py-2 text-xs font-mono min-h-[38px]"
                />
              ) : null}
            </div>

            {/* Независимое управление доп. функциями (безлимит + лимит использований) */}
            <div className="space-y-2.5">
              {/* Очистка */}
              <div className="liquid-tile rounded-2xl p-3.5 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-white inline-flex items-center gap-1.5">
                    <Eraser className="h-3.5 w-3.5 text-sky-400" />
                    Очистка аккаунта
                    <span className="text-[10px] font-mono text-slate-400">
                      (баланс: {editingLicense.current?.clear_quota ?? 0} шт.)
                    </span>
                  </span>
                  <button
                    type="button"
                    onClick={() => setEditClearAccess((v) => !v)}
                    className={`px-2 py-1 rounded-lg text-[10px] font-mono font-semibold border ${
                      editClearAccess
                        ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300'
                        : 'bg-slate-700/50 border-white/10 text-slate-400'
                    }`}
                  >
                    {editClearAccess ? 'БЕЗЛИМИТ ВКЛ' : 'БЕЗЛИМИТ ВЫКЛ'}
                  </button>
                </div>
                {editClearAccess ? (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                    <select
                      value={editClearDurMode}
                      onChange={(e) => setEditClearDurMode(e.target.value as 'keep' | 'clear' | 'set')}
                      className="liquid-input w-full rounded-lg px-2.5 py-1.5 text-[11px] min-h-[34px]"
                    >
                      <option value="keep">Срок без изменений</option>
                      <option value="clear">Бессрочно</option>
                      <option value="set">Задать срок</option>
                    </select>
                    {editClearDurMode === 'set' ? (
                      <input
                        type="text"
                        placeholder="14d, 1m"
                        value={editClearDuration}
                        onChange={(e) => setEditClearDuration(e.target.value)}
                        className="liquid-input w-full rounded-lg px-2.5 py-1.5 text-xs font-mono min-h-[34px]"
                      />
                    ) : null}
                  </div>
                ) : null}
                <div className="grid grid-cols-2 gap-1.5">
                  <select
                    value={editClearQuotaAction}
                    onChange={(e) =>
                      setEditClearQuotaAction(e.target.value as 'keep' | 'add' | 'sub' | 'set' | 'clear')
                    }
                    className="liquid-input rounded-lg px-2.5 py-1.5 text-[11px] min-h-[34px]"
                  >
                    <option value="keep">Штуки: без изменений</option>
                    <option value="add">Начислить (+)</option>
                    <option value="sub">Списать (−)</option>
                    <option value="set">Задать (=)</option>
                    <option value="clear">Обнулить (0)</option>
                  </select>
                  {editClearQuotaAction !== 'keep' && editClearQuotaAction !== 'clear' ? (
                    <input
                      type="number"
                      min={0}
                      max={100000}
                      value={editClearQuotaAmount}
                      onChange={(e) => setEditClearQuotaAmount(e.target.value)}
                      placeholder="Кол-во"
                      className="liquid-input rounded-lg px-2.5 py-1.5 text-xs font-mono min-h-[34px]"
                    />
                  ) : null}
                </div>
              </div>

              {/* Автонастройка */}
              <div className="liquid-tile rounded-2xl p-3.5 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-white inline-flex items-center gap-1.5">
                    <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
                    Автонастройка (2FA / Приватность)
                    <span className="text-[10px] font-mono text-slate-400">
                      (баланс: {editingLicense.current?.autosetup_quota ?? 0} шт.)
                    </span>
                  </span>
                  <button
                    type="button"
                    onClick={() => setEditAutoAccess((v) => !v)}
                    className={`px-2 py-1 rounded-lg text-[10px] font-mono font-semibold border ${
                      editAutoAccess
                        ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300'
                        : 'bg-slate-700/50 border-white/10 text-slate-400'
                    }`}
                  >
                    {editAutoAccess ? 'БЕЗЛИМИТ ВКЛ' : 'БЕЗЛИМИТ ВЫКЛ'}
                  </button>
                </div>
                {editAutoAccess ? (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                    <select
                      value={editAutoDurMode}
                      onChange={(e) => setEditAutoDurMode(e.target.value as 'keep' | 'clear' | 'set')}
                      className="liquid-input w-full rounded-lg px-2.5 py-1.5 text-[11px] min-h-[34px]"
                    >
                      <option value="keep">Срок без изменений</option>
                      <option value="clear">Бессрочно</option>
                      <option value="set">Задать срок</option>
                    </select>
                    {editAutoDurMode === 'set' ? (
                      <input
                        type="text"
                        placeholder="14d, 1m"
                        value={editAutoDuration}
                        onChange={(e) => setEditAutoDuration(e.target.value)}
                        className="liquid-input w-full rounded-lg px-2.5 py-1.5 text-xs font-mono min-h-[34px]"
                      />
                    ) : null}
                  </div>
                ) : null}
                <div className="grid grid-cols-2 gap-1.5">
                  <select
                    value={editAutoQuotaAction}
                    onChange={(e) =>
                      setEditAutoQuotaAction(e.target.value as 'keep' | 'add' | 'sub' | 'set' | 'clear')
                    }
                    className="liquid-input rounded-lg px-2.5 py-1.5 text-[11px] min-h-[34px]"
                  >
                    <option value="keep">Штуки: без изменений</option>
                    <option value="add">Начислить (+)</option>
                    <option value="sub">Списать (−)</option>
                    <option value="set">Задать (=)</option>
                    <option value="clear">Обнулить (0)</option>
                  </select>
                  {editAutoQuotaAction !== 'keep' && editAutoQuotaAction !== 'clear' ? (
                    <input
                      type="number"
                      min={0}
                      max={100000}
                      value={editAutoQuotaAmount}
                      onChange={(e) => setEditAutoQuotaAmount(e.target.value)}
                      placeholder="Кол-во"
                      className="liquid-input rounded-lg px-2.5 py-1.5 text-xs font-mono min-h-[34px]"
                    />
                  ) : null}
                </div>
              </div>

              {/* Passkey */}
              <div className="liquid-tile rounded-2xl p-3.5 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-white inline-flex items-center gap-1.5">
                    <Fingerprint className="h-3.5 w-3.5 text-rose-400" />
                    Passkey
                    <span className="text-[10px] font-mono text-slate-400">
                      (баланс: {editingLicense.current?.passkey_quota ?? 0} шт.)
                    </span>
                  </span>
                  <button
                    type="button"
                    onClick={() => setEditPasskeyAccess((v) => !v)}
                    className={`px-2 py-1 rounded-lg text-[10px] font-mono font-semibold border ${
                      editPasskeyAccess
                        ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300'
                        : 'bg-slate-700/50 border-white/10 text-slate-400'
                    }`}
                  >
                    {editPasskeyAccess ? 'БЕЗЛИМИТ ВКЛ' : 'БЕЗЛИМИТ ВЫКЛ'}
                  </button>
                </div>
                {editPasskeyAccess ? (
                  <div className="flex items-center gap-1.5">
                    <span className="text-[11px] text-slate-400 shrink-0">Слоты:</span>
                    <button
                      type="button"
                      onClick={() =>
                        setEditPasskeySlots((v) => String(Math.max(1, (Number.parseInt(v || '1', 10) || 1) - 1)))
                      }
                      className="liquid-btn-ghost rounded-lg px-2.5 py-1 text-xs font-mono min-h-[34px]"
                    >
                      −
                    </button>
                    <input
                      type="number"
                      min={1}
                      max={1000}
                      value={editPasskeySlots}
                      onChange={(e) => setEditPasskeySlots(e.target.value)}
                      className="liquid-input flex-1 rounded-lg px-2.5 py-1 text-xs font-mono text-center min-h-[34px]"
                      aria-label="Слоты Passkey"
                    />
                    <button
                      type="button"
                      onClick={() =>
                        setEditPasskeySlots((v) => String(Math.min(1000, (Number.parseInt(v || '1', 10) || 1) + 1)))
                      }
                      className="liquid-btn-ghost rounded-lg px-2.5 py-1 text-xs font-mono min-h-[34px]"
                    >
                      +
                    </button>
                  </div>
                ) : null}
                <div className="grid grid-cols-2 gap-1.5">
                  <select
                    value={editPasskeyQuotaAction}
                    onChange={(e) =>
                      setEditPasskeyQuotaAction(e.target.value as 'keep' | 'add' | 'sub' | 'set' | 'clear')
                    }
                    className="liquid-input rounded-lg px-2.5 py-1.5 text-[11px] min-h-[34px]"
                  >
                    <option value="keep">Штуки: без изменений</option>
                    <option value="add">Начислить (+)</option>
                    <option value="sub">Списать (−)</option>
                    <option value="set">Задать (=)</option>
                    <option value="clear">Обнулить (0)</option>
                  </select>
                  {editPasskeyQuotaAction !== 'keep' && editPasskeyQuotaAction !== 'clear' ? (
                    <input
                      type="number"
                      min={0}
                      max={100000}
                      value={editPasskeyQuotaAmount}
                      onChange={(e) => setEditPasskeyQuotaAmount(e.target.value)}
                      placeholder="Кол-во"
                      className="liquid-input rounded-lg px-2.5 py-1.5 text-xs font-mono min-h-[34px]"
                    />
                  ) : null}
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-rose-500/15">
              {editingLicense.current ? (
                editConfirmDelete ? (
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      disabled={licenseBusy}
                      onClick={async () => {
                        const lic = editingLicense.current;
                        if (!lic) return;
                        if (!inTelegram) {
                          setOverview((prev) =>
                            prev
                              ? {
                                  ...prev,
                                  licenses: prev.licenses.filter((l) => l !== lic),
                                }
                              : prev
                          );
                          onNotice(`Preview: лицензия ${lic.label} удалена.`);
                          setEditingLicense(null);
                          return;
                        }
                        await handleDeleteLicense(lic);
                        setEditingLicense(null);
                      }}
                      className="rounded-xl px-3 py-2 text-xs font-semibold bg-rose-600/90 text-white hover:bg-rose-500 min-h-[40px]"
                    >
                      Подтвердить удаление
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditConfirmDelete(false)}
                      className="liquid-btn-ghost rounded-xl px-2.5 py-2 text-xs min-h-[40px]"
                    >
                      Отмена
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    onClick={() => setEditConfirmDelete(true)}
                    className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs text-rose-300 inline-flex items-center gap-1.5 min-h-[40px]"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Удалить
                  </button>
                )
              ) : (
                <span />
              )}

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setEditingLicense(null)}
                  className="liquid-btn-ghost rounded-xl px-3.5 py-2 text-xs min-h-[42px]"
                >
                  Отмена
                </button>
                <button
                  type="submit"
                  disabled={licenseBusy}
                  className="liquid-btn-primary rounded-xl px-4 py-2 text-xs font-semibold inline-flex items-center gap-1.5 min-h-[42px]"
                >
                  {licenseBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Check className="h-3.5 w-3.5" />}
                  Сохранить
                </button>
              </div>
            </div>
          </form>
        </div>
      ) : null}
    </div>
  );
};

// ============================================================================
// ROOT APP SHELL & MOUNT
// ============================================================================

const DEFAULT_PROXY: ProxySummary = {
  configured: false,
  enabled: false,
  mode: 'none',
  public_id: null,
  public_label: null,
  masked_url: '',
  scheme: null,
  host: null,
  port: null,
  country_code: null,
  country_name: null,
  dial_code: null,
  flag: null,
  ip: null,
  display_label: null,
  public_proxies: [],
};

const DEFAULT_ACCESS: AccessSummary = {
  status: 'active',
  is_owner: false,
  mode: 'none',
  expires_at: null,
  remaining_seconds: null,
  quota_remaining: 0,
  quota_expires_at: null,
  quota_remaining_seconds: null,
  converted_count: 0,
  denial_message: '',
  clear_access: false,
  clear_unlimited: false,
  clear_expires_at: null,
  clear_quota: 0,
  autosetup_access: false,
  autosetup_unlimited: false,
  autosetup_expires_at: null,
  autosetup_quota: 0,
  passkey_access: false,
  passkey_unlimited: false,
  passkey_expires_at: null,
  passkey_quota: 0,
  passkey_eligible: false,
  passkey_slots: 0,
  passkey_used: 0,
  passkey_slots_remaining: 0,
  passkey_denial_reason: '',
};

const DEFAULT_UI_SETTINGS: UiSettings = {
  clear_rgb: [239, 35, 60],
  clear_rgb_secondary: [153, 27, 27],
  clear_hex: '#ef233c',
  clear_hex_secondary: '#991b1b',
  clear_rgb_mode: 'gradient',
  updated_at: null,
};

const DEFAULT_USER_AUTOSETTINGS: UserAutosettings = {
  two_fa_mode: 'none',
  two_fa_hint: '',
  privacy_nobody: false,
  selected_set_password_id: null,
  selected_disable_password_id: null,
  saved_2fa_passwords: [],
  updated_at: null,
};

const DEFAULT_ADDONS_PRICING: AddonsPricingConfig = {
  clear: {
    enabled: true,
    unlimited_enabled: true,
    unlimited_price: 150,
    unit_enabled: true,
    unit_price: 8,
    packages: [
      { id: 'clear_5', uses_count: 5, stars_price: 30, label: 'Старт', enabled: true },
      { id: 'clear_20', uses_count: 20, stars_price: 100, label: 'Выгодно', enabled: true },
    ],
  },
  passkey: {
    enabled: true,
    unlimited_enabled: true,
    unlimited_price: 200,
    unit_enabled: true,
    unit_price: 15,
    packages: [
      { id: 'pk_3', uses_count: 3, stars_price: 35, label: 'Старт', enabled: true },
      { id: 'pk_10', uses_count: 10, stars_price: 90, label: 'Про', enabled: true },
    ],
  },
  autosetup: {
    enabled: true,
    unlimited_enabled: true,
    unlimited_price: 150,
    unit_enabled: true,
    unit_price: 8,
    packages: [
      { id: 'auto_5', uses_count: 5, stars_price: 30, label: 'Старт', enabled: true },
      { id: 'auto_20', uses_count: 20, stars_price: 100, label: 'Выгодно', enabled: true },
    ],
  },
};

function cloneDefaultAddonsPricing(): AddonsPricingConfig {
  return {
    clear: {
      ...DEFAULT_ADDONS_PRICING.clear,
      packages: DEFAULT_ADDONS_PRICING.clear.packages.map((p) => ({ ...p })),
    },
    passkey: {
      ...DEFAULT_ADDONS_PRICING.passkey,
      packages: DEFAULT_ADDONS_PRICING.passkey.packages.map((p) => ({ ...p })),
    },
    autosetup: {
      ...DEFAULT_ADDONS_PRICING.autosetup,
      packages: DEFAULT_ADDONS_PRICING.autosetup.packages.map((p) => ({ ...p })),
    },
  };
}

function normalizeAddonsPricing(raw?: Partial<AddonsPricingConfig> | null): AddonsPricingConfig {
  const base = cloneDefaultAddonsPricing();
  if (!raw || typeof raw !== 'object') return base;
  (['clear', 'passkey', 'autosetup'] as AddonFeatureKey[]).forEach((k) => {
    const src = raw[k];
    if (!src || typeof src !== 'object') return;
    base[k] = {
      enabled: src.enabled !== undefined ? Boolean(src.enabled) : base[k].enabled,
      unlimited_enabled:
        src.unlimited_enabled !== undefined ? Boolean(src.unlimited_enabled) : base[k].unlimited_enabled,
      unlimited_price: Math.max(1, Number(src.unlimited_price ?? base[k].unlimited_price) || base[k].unlimited_price),
      unit_enabled: src.unit_enabled !== undefined ? Boolean(src.unit_enabled) : base[k].unit_enabled,
      unit_price: Math.max(1, Number(src.unit_price ?? base[k].unit_price) || base[k].unit_price),
      packages: Array.isArray(src.packages)
        ? src.packages.slice(0, 20).map((p, idx) => ({
            id: String(p.id || `${k}_pkg_${idx + 1}`),
            uses_count: Math.max(1, Number(p.uses_count) || 1),
            stars_price: Math.max(1, Number(p.stars_price) || 1),
            label: String(p.label ?? '').slice(0, 32),
            enabled: Boolean(p.enabled ?? true),
          }))
        : base[k].packages,
    };
  });
  return base;
}

const DEFAULT_STARS_OFFER: StarsOffer = {
  enabled: true,
  stars_price: 7,
  conversions_count: 5,
  packages: [
    { id: 'pkg_5', conversions_count: 5, stars_price: 7, label: 'Старт', enabled: true },
    { id: 'pkg_10', conversions_count: 10, stars_price: 12, label: 'Популярный', enabled: true },
    { id: 'pkg_15', conversions_count: 15, stars_price: 15, label: 'Выгодный', enabled: true },
  ],
  addons: cloneDefaultAddonsPricing(),
  updated_at: null,
};

const PREVIEW_INITIAL_LEADERBOARD: LeaderboardState = {
  total_users: 48,
  day_key: new Date().toISOString().slice(0, 10),
  my_hidden: false,
  my_conversions_today: 14,
  my_conversions_all_time: 127,
  top: [
    { rank: 1, name: 'bl4ckrose', is_hidden: false, is_me: true, conversions: 127 },
    { rank: 2, name: 'Session Ops', is_hidden: false, is_me: false, conversions: 94 },
    { rank: 3, name: 'Скрытый пользователь', is_hidden: true, is_me: false, conversions: 68 },
    { rank: 4, name: '@alpha_dev', is_hidden: false, is_me: false, conversions: 42 },
    { rank: 5, name: 'Client 941', is_hidden: false, is_me: false, conversions: 29 },
  ],
  top_all_time: [
    { rank: 1, name: 'bl4ckrose', is_hidden: false, is_me: true, conversions: 127 },
    { rank: 2, name: 'Session Ops', is_hidden: false, is_me: false, conversions: 94 },
    { rank: 3, name: 'Скрытый пользователь', is_hidden: true, is_me: false, conversions: 68 },
    { rank: 4, name: '@alpha_dev', is_hidden: false, is_me: false, conversions: 42 },
    { rank: 5, name: 'Client 941', is_hidden: false, is_me: false, conversions: 29 },
  ],
  top_daily: [
    { rank: 1, name: 'bl4ckrose', is_hidden: false, is_me: true, conversions: 14 },
    { rank: 2, name: 'Session Ops', is_hidden: false, is_me: false, conversions: 11 },
    { rank: 3, name: 'Скрытый пользователь', is_hidden: true, is_me: false, conversions: 8 },
    { rank: 4, name: '@alpha_dev', is_hidden: false, is_me: false, conversions: 5 },
    { rank: 5, name: 'Client 941', is_hidden: false, is_me: false, conversions: 3 },
  ],
};

const DISMISSED_ANNOUNCEMENTS_KEY = 'obsidian_dismissed_announcements_v1';

function readDismissedAnnouncements(): Record<string, number> {
  try {
    const raw = window.localStorage.getItem(DISMISSED_ANNOUNCEMENTS_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === 'object' ? (parsed as Record<string, number>) : {};
  } catch {
    return {};
  }
}

const PREVIEW_INITIAL_BOOTSTRAP: BootstrapResponse = {
  user: {
    id: 7965947895,
    username: 'bl4ckrose',
    first_name: 'bl4ckrose',
    last_name: '',
    full_name: 'bl4ckrose',
  },
  access: {
    status: 'owner',
    is_owner: true,
    mode: 'owner',
    expires_at: null,
    remaining_seconds: null,
    quota_remaining: 0,
    quota_expires_at: null,
    quota_remaining_seconds: null,
    converted_count: 14,
    denial_message: '',
    clear_access: true,
    clear_unlimited: true,
    clear_expires_at: null,
    clear_quota: 0,
    autosetup_access: true,
    autosetup_unlimited: true,
    autosetup_expires_at: null,
    autosetup_quota: 0,
    passkey_access: true,
    passkey_unlimited: true,
    passkey_expires_at: null,
    passkey_quota: 0,
    passkey_eligible: true,
    passkey_slots: 999,
    passkey_used: 1,
    passkey_slots_remaining: 998,
    passkey_denial_reason: '',
  },
  proxy: {
    configured: true,
    enabled: true,
    mode: 'public',
    public_id: 'pub-us-1',
    public_label: 'USA Residential',
    masked_url: 'socks5://208.70.8.182:1080',
    scheme: 'socks5',
    host: '208.70.8.182',
    port: 1080,
    country_code: 'US',
    country_name: 'USA',
    dial_code: '+1',
    flag: '🇺🇸',
    ip: '208.70.8.182',
    display_label: 'USA 🇺🇸 +1  ▪  iP: 208.70.8.182',
    public_proxies: [
      {
        id: 'pub-us-1',
        label: 'USA Residential',
        masked_url: 'socks5://208.70.8.182:1080',
        scheme: 'socks5',
        host: '208.70.8.182',
        port: 1080,
        country_code: 'US',
        country_name: 'USA',
        dial_code: '+1',
        flag: '🇺🇸',
        ip: '208.70.8.182',
        display_label: 'USA 🇺🇸 +1  ▪  iP: 208.70.8.182',
        selected: true,
      },
      {
        id: 'pub-de-2',
        label: 'Germany Frank',
        masked_url: 'socks5://91.107.214.88:1080',
        scheme: 'socks5',
        host: '91.107.214.88',
        port: 1080,
        country_code: 'DE',
        country_name: 'Германия',
        dial_code: '+49',
        flag: '🇩🇪',
        ip: '91.107.214.88',
        display_label: 'Германия 🇩🇪 +49  ▪  iP: 91.107.214.88',
        selected: false,
      },
      {
        id: 'pub-in-3',
        label: 'India Mumbai',
        masked_url: 'socks5://13.143.127.152:1080',
        scheme: 'socks5',
        host: '13.143.127.152',
        port: 1080,
        country_code: 'IN',
        country_name: 'Индия',
        dial_code: '+91',
        flag: '🇮🇳',
        ip: '13.143.127.152',
        display_label: 'Индия 🇮🇳 +91  ▪  iP: 13.143.127.152',
        selected: false,
      },
    ],
  },
  ui_settings: {
    clear_rgb: [239, 35, 60],
    clear_rgb_secondary: [153, 27, 27],
    clear_hex: '#ef233c',
    clear_hex_secondary: '#991b1b',
    clear_rgb_mode: 'gradient',
    updated_at: 1,
  },
  autosettings: {
    two_fa_mode: 'set',
    two_fa_hint: 'Основной',
    privacy_nobody: true,
    selected_set_password_id: 'prev-1',
    selected_disable_password_id: null,
    saved_2fa_passwords: [
      { id: 'prev-1', password: 'WorkPass2026', label: 'Основной', created_at: 1, last_used_at: 1 },
      { id: 'prev-2', password: 'Reserve#88', label: 'Резерв', created_at: 1, last_used_at: 1 },
    ],
    updated_at: 1,
  },
  announcements: [],
  admin_contact: '@admin',
  open_ticket_id: null,
  stars_offer: DEFAULT_STARS_OFFER,
  leaderboard: PREVIEW_INITIAL_LEADERBOARD,
};

export function App() {
  const [activeTab, setActiveTab] = useState<TabId>('studio');
  const [bootstrap, setBootstrap] = useState<BootstrapResponse | null>(() =>
    isInsideTelegram() ? null : PREVIEW_INITIAL_BOOTSTRAP
  );
  const [loading, setLoading] = useState(false);
  const [starsBusy, setStarsBusy] = useState(false);
  const [buyingPackageId, setBuyingPackageId] = useState<string | null>(null);
  const [buyingAddonKey, setBuyingAddonKey] = useState<string | null>(null);
  const [redeemKeyInput, setRedeemKeyInput] = useState('');
  const [redeemKeyBusy, setRedeemKeyBusy] = useState(false);
  const [keepUnlockedAfterRun, setKeepUnlockedAfterRun] = useState(false);
  const [leaderboardBusy, setLeaderboardBusy] = useState(false);
  const [previewLocked, setPreviewLocked] = useState(false);
  const [activeClearJob, setActiveClearJob] = useState<ClearJobState | null>(null);
  const [dismissedAnnouncements, setDismissedAnnouncements] = useState<Record<string, number>>(() =>
    readDismissedAnnouncements()
  );
  const [previewDemoSignal, setPreviewDemoSignal] = useState(0);
  const [downloadsOpen, setDownloadsOpen] = useState(false);
  const [downloadingName, setDownloadingName] = useState<string | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [noticeMsg, setNoticeMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState(false);

  const inTelegram = isInsideTelegram();

  const showNotice = useCallback((msg: string) => {
    setErrorMsg(null);
    setNoticeMsg(msg);
  }, []);

  const showError = useCallback((msg: string) => {
    setNoticeMsg(null);
    setErrorMsg(msg);
  }, []);

  const loadBootstrap = useCallback(async () => {
    if (!isInsideTelegram()) return;
    setLoading(true);
    try {
      const data = await apiFetch<BootstrapResponse>('/api/webapp/bootstrap');
      setBootstrap(data);
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Не удалось подключиться к серверу.');
    } finally {
      setLoading(false);
    }
  }, [showError]);

  useEffect(() => {
    initTelegramChrome();
    void loadBootstrap();
  }, [loadBootstrap]);

  useEffect(() => {
    if (!inTelegram) return;
    const sendPing = () => {
      void apiFetch<{ ok: boolean }>('/api/webapp/ping', {
        method: 'POST',
        body: JSON.stringify({
          tab: activeTab,
          creating_tdata: Boolean(activeClearJob && activeClearJob.status === 'running'),
        }),
      }).catch(() => {
        // Ignore transient ping errors
      });
    };
    sendPing();
    const timer = window.setInterval(sendPing, 25000);
    return () => window.clearInterval(timer);
  }, [inTelegram, activeTab, activeClearJob]);

  const access = bootstrap?.access ?? DEFAULT_ACCESS;
  const proxy = bootstrap?.proxy ?? DEFAULT_PROXY;
  const uiSettings = bootstrap?.ui_settings ?? DEFAULT_UI_SETTINGS;
  const autosettings = bootstrap?.autosettings ?? DEFAULT_USER_AUTOSETTINGS;

  useEffect(() => {
    const [r, g, b] = uiSettings.clear_rgb ?? DEFAULT_UI_SETTINGS.clear_rgb;
    const [r2, g2, b2] =
      uiSettings.clear_rgb_secondary ?? DEFAULT_UI_SETTINGS.clear_rgb_secondary ?? [153, 27, 27];
    const root = document.documentElement;
    root.style.setProperty('--clear-r', String(r));
    root.style.setProperty('--clear-g', String(g));
    root.style.setProperty('--clear-b', String(b));
    root.style.setProperty('--clear2-r', String(r2));
    root.style.setProperty('--clear2-g', String(g2));
    root.style.setProperty('--clear2-b', String(b2));
  }, [uiSettings]);

  const tgUnsafeUser = getTelegramWebApp()?.initDataUnsafe?.user;
  const userId = bootstrap?.user.id ?? tgUnsafeUser?.id ?? null;
  const userLabel =
    bootstrap?.user.full_name ||
    tgUnsafeUser?.first_name ||
    (userId ? `ID ${userId}` : 'Session & Converter');

  const isAllowed = inTelegram
    ? !bootstrap || access.status === 'owner' || access.status === 'active'
    : !previewLocked;
  const isOwner = Boolean(access.is_owner);
  const isCrimsonMenu = true;
  const starsOffer = bootstrap?.stars_offer ?? DEFAULT_STARS_OFFER;
  const enabledStarsPackages = getNormalizedStarsPackages(starsOffer).filter((p) => p.enabled);
  const leaderboard = bootstrap?.leaderboard ?? (inTelegram ? null : PREVIEW_INITIAL_LEADERBOARD);

  useEffect(() => {
    if (!mobileMenuOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setMobileMenuOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mobileMenuOpen]);

  const handleAccessUpdate = useCallback(
    (nextAccess: AccessSummary, options?: { preserveView?: boolean }) => {
      setBootstrap((prev) => (prev ? { ...prev, access: nextAccess } : prev));
      if (nextAccess.status === 'active' || nextAccess.status === 'owner') {
        setKeepUnlockedAfterRun(false);
      } else if (options?.preserveView) {
        setKeepUnlockedAfterRun(true);
      }
    },
    []
  );

  const handleProxyUpdate = useCallback((nextProxy: ProxySummary) => {
    setBootstrap((prev) => (prev ? { ...prev, proxy: nextProxy } : prev));
  }, []);

  const handleUiSettingsUpdate = useCallback((nextSettings: UiSettings) => {
    setBootstrap((prev) => (prev ? { ...prev, ui_settings: nextSettings } : prev));
  }, []);

  const handleAutosettingsUpdate = useCallback((nextAutosettings: UserAutosettings) => {
    setBootstrap((prev) => (prev ? { ...prev, autosettings: nextAutosettings } : prev));
  }, []);

  const handleStarsOfferUpdate = useCallback((nextOffer: StarsOffer) => {
    setBootstrap((prev) => (prev ? { ...prev, stars_offer: nextOffer } : prev));
  }, []);

  const handleRefreshLeaderboard = useCallback(async () => {
    if (!inTelegram) {
      hapticImpact('light');
      showNotice('Топ-5 обновлён (Preview).');
      return;
    }
    setLeaderboardBusy(true);
    try {
      const fresh = await apiFetch<LeaderboardState>('/api/webapp/stats/leaderboard');
      setBootstrap((prev) => (prev ? { ...prev, leaderboard: fresh } : prev));
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Не удалось обновить топ.');
    } finally {
      setLeaderboardBusy(false);
    }
  }, [inTelegram, showError, showNotice]);

  const handleToggleLeaderboardVisibility = useCallback(async () => {
    const nextHidden = !(leaderboard?.my_hidden ?? false);
    hapticImpact('light');
    if (!inTelegram) {
      const mapEntries = (entries: LeaderboardEntry[] | undefined, fullName: string) =>
        (entries ?? []).map((entry) =>
          entry.is_me
            ? {
                ...entry,
                is_hidden: nextHidden,
                name: nextHidden ? 'Скрытый пользователь' : fullName,
              }
            : entry
        );
      setBootstrap((prev) => {
        if (!prev?.leaderboard) return prev;
        const fn = prev.user.full_name || 'bl4ckrose';
        const nextTop = mapEntries(prev.leaderboard.top, fn);
        return {
          ...prev,
          leaderboard: {
            ...prev.leaderboard,
            my_hidden: nextHidden,
            top: nextTop,
            top_all_time: mapEntries(prev.leaderboard.top_all_time ?? prev.leaderboard.top, fn),
            top_daily: mapEntries(prev.leaderboard.top_daily, fn),
          },
        };
      });
      showNotice(
        nextHidden
          ? 'Ваше имя скрыто в топе.'
          : 'Ваше имя снова отображается в топе.'
      );
      return;
    }
    setLeaderboardBusy(true);
    try {
      const res = await apiFetch<{ ok: boolean; hidden: boolean; leaderboard: LeaderboardState }>(
        '/api/webapp/stats/visibility',
        {
          method: 'POST',
          body: JSON.stringify({ hidden: nextHidden }),
        }
      );
      if (res.leaderboard) {
        setBootstrap((prev) => (prev ? { ...prev, leaderboard: res.leaderboard } : prev));
      }
      showNotice(
        res.hidden
          ? 'Ваше имя скрыто в топе.'
          : 'Ваше имя снова отображается в топе.'
      );
    } catch (err) {
      hapticNotify('error');
      showError(err instanceof Error ? err.message : 'Не удалось изменить видимость имени.');
    } finally {
      setLeaderboardBusy(false);
    }
  }, [inTelegram, leaderboard?.my_hidden, showError, showNotice]);

  const handleRedeemKey = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      const formatted = formatActivationKeyInput(redeemKeyInput);
      if (!/^[A-Z0-9]{5}-[A-Z0-9]{5}-[A-Z0-9]{5}$/.test(formatted)) {
        showError('Введите ключ полностью. Пример: UFDOF-SADTD-DFUSG');
        return;
      }
      if (!inTelegram) {
        hapticNotify('success');
        setRedeemKeyInput('');
        setPreviewLocked(false);
        setBootstrap((prev) =>
          prev
            ? {
                ...prev,
                access: {
                  ...prev.access,
                  status: 'active',
                  mode: prev.access.mode === 'owner' ? 'owner' : 'quota',
                  quota_remaining: (prev.access.quota_remaining ?? 0) + 1,
                },
              }
            : prev
        );
        showNotice(`Preview: ключ ${formatted} активирован! Начислено +1 конв.`);
        return;
      }
      setRedeemKeyBusy(true);
      try {
        const res = await apiFetch<{
          ok: boolean;
          message: string;
          conversions_granted: number;
          access: AccessSummary;
          leaderboard?: LeaderboardState;
        }>('/api/webapp/keys/redeem', {
          method: 'POST',
          body: JSON.stringify({ key: formatted }),
        });
        setRedeemKeyInput('');
        setBootstrap((prev) =>
          prev
            ? {
                ...prev,
                access: res.access,
                leaderboard: res.leaderboard ?? prev.leaderboard,
              }
            : prev
        );
        hapticNotify('success');
        showNotice(res.message || `Ключ активирован! Начислено +${res.conversions_granted} конв.`);
      } catch (err) {
        hapticNotify('error');
        showError(err instanceof Error ? err.message : 'Не удалось активировать ключ.');
      } finally {
        setRedeemKeyBusy(false);
      }
    },
    [inTelegram, redeemKeyInput, showError, showNotice]
  );

  const handleBuyStars = useCallback(
    async (pkg?: StarsPackage) => {
      if (!starsOffer.enabled) {
        showError('Покупка конвертаций за Telegram Stars временно отключена.');
        return;
      }
      const chosen =
        pkg ?? enabledStarsPackages[0] ?? {
          id: `pkg_${starsOffer.conversions_count}`,
          conversions_count: starsOffer.conversions_count,
          stars_price: starsOffer.stars_price,
          enabled: true,
        };

      if (!inTelegram) {
        hapticNotify('success');
        showNotice(
          `Preview: откроется счёт Telegram Stars на ${chosen.stars_price} ⭐ за +${chosen.conversions_count} конв.`
        );
        return;
      }

      setStarsBusy(true);
      setBuyingPackageId(chosen.id);
      try {
        const res = await apiFetch<{
          ok: boolean;
          invoice_url: string;
          selected_package?: StarsPackage;
          stars_offer?: StarsOffer;
        }>('/api/webapp/stars/create-invoice', {
          method: 'POST',
          body: JSON.stringify({ package_id: chosen.id }),
        });
        if (res.stars_offer) {
          handleStarsOfferUpdate(res.stars_offer);
        }
        const paidCount = res.selected_package?.conversions_count ?? chosen.conversions_count;
        const tg = getTelegramWebApp();
        if (tg?.openInvoice) {
          tg.openInvoice(res.invoice_url, async (status) => {
            if (status === 'paid') {
              hapticNotify('success');
              showNotice('Оплата Stars прошла успешно! Обновляем доступ...');
              for (const delayMs of [400, 1200, 2200]) {
                await new Promise((resolve) => window.setTimeout(resolve, delayMs));
                try {
                  const fresh = await apiFetch<BootstrapResponse>('/api/webapp/bootstrap');
                  setBootstrap(fresh);
                  if (fresh.access.status === 'active' || fresh.access.status === 'owner') {
                    showNotice(`Начислено +${paidCount} конв.! Доступ активирован.`);
                    return;
                  }
                } catch {
                  // Retry polling
                }
              }
              await loadBootstrap();
            } else if (status === 'cancelled') {
              showNotice('Оплата Stars отменена.');
            } else if (status === 'failed') {
              hapticNotify('error');
              showError('Не удалось провести оплату Stars. Попробуйте ещё раз.');
            } else if (status === 'pending') {
              showNotice('Платёж обрабатывается Telegram. Нажмите «Обновить» через пару секунд.');
            }
          });
        } else if (tg?.openTelegramLink) {
          tg.openTelegramLink(res.invoice_url);
        } else {
          window.location.href = res.invoice_url;
        }
      } catch (err) {
        hapticNotify('error');
        showError(err instanceof Error ? err.message : 'Не удалось открыть оплату Telegram Stars.');
      } finally {
        setStarsBusy(false);
        setBuyingPackageId(null);
      }
    },
    [enabledStarsPackages, handleStarsOfferUpdate, inTelegram, loadBootstrap, showError, showNotice, starsOffer]
  );

  const handleBuyAddon = useCallback(
    async (featureKey: AddonFeatureKey, mode: 'unlimited' | 'unit' | 'pkg', packageId?: string) => {
      const addons = normalizeAddonsPricing(starsOffer.addons);
      const cfg = addons[featureKey];
      const titleMap: Record<AddonFeatureKey, string> = {
        clear: 'Очистить аккаунт',
        passkey: 'Создать Passkey при входе',
        autosetup: 'Автонастройка',
      };
      const featureTitle = titleMap[featureKey];

      if (!cfg.enabled) {
        showError(`Покупка функции «${featureTitle}» временно отключена. Её может выдать только администратор.`);
        return;
      }

      let previewDesc = '';
      if (mode === 'unlimited') {
        if (!cfg.unlimited_enabled) {
          showError(`Безлимитный тариф для «${featureTitle}» отключён.`);
          return;
        }
        previewDesc = `${cfg.unlimited_price} ⭐ за безлимит`;
      } else if (mode === 'unit') {
        if (!cfg.unit_enabled) {
          showError(`Поштучная покупка для «${featureTitle}» отключена.`);
          return;
        }
        previewDesc = `${cfg.unit_price} ⭐ за 1 исп.`;
      } else {
        const pkg = cfg.packages.find((p) => p.id === packageId && p.enabled);
        if (!pkg) {
          showError('Выбранный пакет недоступен.');
          return;
        }
        previewDesc = `${pkg.stars_price} ⭐ за ${pkg.uses_count} исп.`;
      }

      if (!inTelegram) {
        hapticNotify('success');
        showNotice(`Preview: откроется счёт Telegram Stars на «${featureTitle}» (${previewDesc}).`);
        return;
      }

      setBuyingAddonKey(featureKey);
      try {
        const res = await apiFetch<{
          ok: boolean;
          invoice_url: string;
          stars_offer?: StarsOffer;
          purchased?: {
            feature_key: AddonFeatureKey;
            mode: 'unlimited' | 'unit' | 'pkg';
            amount: number;
            stars_price: number;
          };
        }>('/api/webapp/stars/create-addon-invoice', {
          method: 'POST',
          body: JSON.stringify({
            feature_key: featureKey,
            mode,
            package_id: packageId || undefined,
          }),
        });
        if (res.stars_offer) {
          handleStarsOfferUpdate(res.stars_offer);
        }
        const paidLabel =
          res.purchased?.mode === 'unlimited'
            ? 'безлимит'
            : `+${res.purchased?.amount ?? 1} исп.`;
        const tg = getTelegramWebApp();
        if (tg?.openInvoice) {
          tg.openInvoice(res.invoice_url, async (status) => {
            if (status === 'paid') {
              hapticNotify('success');
              showNotice(`Оплата Stars прошла! Выдаём «${featureTitle}» (${paidLabel})...`);
              for (const delayMs of [400, 1200, 2200]) {
                await new Promise((resolve) => window.setTimeout(resolve, delayMs));
                try {
                  const fresh = await apiFetch<BootstrapResponse>('/api/webapp/bootstrap');
                  setBootstrap(fresh);
                  const acc = fresh.access;
                  const unlocked =
                    featureKey === 'clear'
                      ? Boolean(acc.clear_unlimited || (acc.clear_quota ?? 0) > 0 || acc.clear_access)
                      : featureKey === 'passkey'
                        ? Boolean(acc.passkey_unlimited || (acc.passkey_quota ?? 0) > 0 || acc.passkey_access)
                        : Boolean(acc.autosetup_unlimited || (acc.autosetup_quota ?? 0) > 0 || acc.autosetup_access);
                  if (unlocked) {
                    showNotice(`Функция «${featureTitle}» (${paidLabel}) активирована!`);
                    return;
                  }
                } catch {
                  // Retry polling
                }
              }
              await loadBootstrap();
            } else if (status === 'cancelled') {
              showNotice('Оплата Stars отменена.');
            } else if (status === 'failed') {
              hapticNotify('error');
              showError('Не удалось провести оплату Stars. Попробуйте ещё раз.');
            } else if (status === 'pending') {
              showNotice('Платёж обрабатывается Telegram. Нажмите «Обновить» через пару секунд.');
            }
          });
        } else if (tg?.openTelegramLink) {
          tg.openTelegramLink(res.invoice_url);
        } else {
          window.location.href = res.invoice_url;
        }
      } catch (err) {
        hapticNotify('error');
        showError(err instanceof Error ? err.message : 'Не удалось открыть оплату Telegram Stars.');
      } finally {
        setBuyingAddonKey(null);
      }
    },
    [handleStarsOfferUpdate, inTelegram, loadBootstrap, showError, showNotice, starsOffer.addons]
  );

  const handleDismissAnnouncement = useCallback((ann: AnnouncementItem) => {
    hapticImpact('light');
    setDismissedAnnouncements((prev) => {
      const next = { ...prev, [ann.id]: ann.updated_at };
      try {
        window.localStorage.setItem(DISMISSED_ANNOUNCEMENTS_KEY, JSON.stringify(next));
      } catch {
        // ignore storage quota errors
      }
      return next;
    });
  }, []);

  const visibleAnnouncements = (bootstrap?.announcements ?? []).filter(
    (ann) => ann.active && dismissedAnnouncements[ann.id] !== ann.updated_at
  );

  const navItems: {
    id: TabId;
    label: string;
    shortLabel: string;
    subtitle: string;
    icon: React.ComponentType<{ className?: string }>;
  }[] = [
    {
      id: 'studio',
      label: 'Получить сессию',
      shortLabel: 'Сессия',
      subtitle: 'Вход, 2FA и очистка',
      icon: KeyRound,
    },
    {
      id: 'converter',
      label: 'Конвертер',
      shortLabel: 'Конвертер',
      subtitle: 'TData, .session и String',
      icon: ArrowRightLeft,
    },
    {
      id: 'passkeys',
      label: 'Ключи доступа',
      shortLabel: 'Ключи',
      subtitle: 'Passkey, TData и .session',
      icon: Fingerprint,
    },
    {
      id: 'settings',
      label: 'Прокси и помощь',
      shortLabel: 'Прокси',
      subtitle: 'Сеть и поддержка',
      icon: Settings,
    },
    ...(isOwner
      ? [
          {
            id: 'admin' as TabId,
            label: 'Админ-панель',
            shortLabel: 'Админ',
            subtitle: 'Доступ и RGB-цвета',
            icon: Shield,
          },
        ]
      : []),
  ];

  const activeNavItem = navItems.find((item) => item.id === activeTab) ?? navItems[0];
  const activeProxyDisplay = proxy.enabled ? formatProxyShortLabel(proxy) : 'Прямое подключение';

  const renderAccessLine = () => {
    if (!inTelegram) {
      return 'Preview · Кроваво-красный';
    }
    if (!bootstrap) return loading ? 'Синхронизация профиля...' : 'Подключение...';
    const clearSuffix = access.clear_access && !isOwner ? ' · Очистка ✓' : '';
    if (isOwner) return `Владелец · Конвертаций: ${access.converted_count}`;
    if (access.mode === 'subscription') {
      return `Подписка: ${formatRemainingShort(access.remaining_seconds)} · Конв.: ${access.converted_count}${clearSuffix}`;
    }
    if (access.mode === 'quota') {
      const exp =
        access.quota_remaining_seconds != null
          ? ` (${formatRemainingShort(access.quota_remaining_seconds)})`
          : ' (бессрочно)';
      return `Осталось: ${access.quota_remaining} шт.${exp}${clearSuffix}`;
    }
    return 'Нет активного доступа';
  };

  const isRainbowBg = uiSettings.clear_rgb_mode === 'rainbow';
  const isGradientBg = uiSettings.clear_rgb_mode === 'gradient';

  return (
    <div
      className="relative min-h-screen text-slate-100 overflow-x-hidden flex flex-col lg:flex-row theme-blood-crimson"
    >
      {activeClearJob ? (
        <div
          aria-hidden="true"
          className="fixed inset-0 z-0 pointer-events-none overflow-hidden"
        >
          <div
            className={`absolute inset-0 ${
              isRainbowBg
                ? 'rgb-shimmer-backdrop rgb-shimmer-rainbow'
                : isGradientBg
                  ? 'rgb-shimmer-gradient'
                  : 'rgb-shimmer-backdrop'
            }`}
          />
        </div>
      ) : null}
      {isAllowed ? (
        isCrimsonMenu ? (
          <aside className="hidden lg:flex lg:flex-col lg:w-[278px] lg:shrink-0 lg:m-4 lg:rounded-[28px] lg:h-[calc(100vh-2rem)] lg:sticky lg:top-4 p-4 crimson-menu-panel justify-between">
            <div className="space-y-5">
              <div className="px-1.5 pt-1 pb-3 border-b border-rose-500/15">
                <div className="flex items-center gap-3">
                  <div className="h-10 w-10 rounded-[14px] crimson-orb-btn-active flex items-center justify-center shrink-0">
                    <Sparkles className="h-4 w-4 text-white" />
                  </div>
                  <div className="min-w-0">
                    <div className="font-display text-sm font-semibold text-white tracking-tight truncate">
                      Session & Converter
                    </div>
                  </div>
                </div>
              </div>

              <nav className="space-y-2" aria-label="Разделы Mini App">
                {navItems.map((item) => {
                  const Icon = item.icon;
                  const active = activeTab === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => {
                        hapticImpact('light');
                        setActiveTab(item.id);
                      }}
                      className={`w-full rounded-2xl p-2.5 flex items-center justify-between gap-3 text-left transition ${
                        active
                          ? 'crimson-menu-item-active text-white'
                          : 'crimson-menu-item text-slate-300'
                      }`}
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <span
                          className={`h-9 w-9 rounded-[12px] flex items-center justify-center shrink-0 ${
                            active ? 'crimson-orb-btn-active' : 'crimson-orb-btn'
                          }`}
                        >
                          <Icon className="h-4 w-4 text-white" />
                        </span>
                        <div className="min-w-0">
                          <div className="text-xs font-semibold leading-tight truncate whitespace-nowrap">
                            {item.label}
                          </div>
                          <div className="text-[11px] text-rose-100/55 truncate mt-0.5">
                            {item.subtitle}
                          </div>
                        </div>
                      </div>
                      {active ? (
                        <span className="w-1 h-5 rounded-full crimson-neon-bar shrink-0" />
                      ) : (
                        <ChevronRight className="h-3.5 w-3.5 text-rose-200/35 shrink-0" />
                      )}
                    </button>
                  );
                })}
              </nav>
            </div>

            <div className="space-y-2.5">
              <button
                type="button"
                onClick={() => {
                  hapticImpact('light');
                  setActiveTab('settings');
                }}
                className="w-full text-left crimson-menu-item rounded-2xl p-3 space-y-1 transition"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-medium text-rose-200/70 inline-flex items-center gap-1.5">
                    <Globe className="h-3.5 w-3.5 text-sky-400" />
                    Активный прокси
                  </span>
                  <ChevronRight className="h-3.5 w-3.5 text-rose-200/45" />
                </div>
                <div className="text-xs font-mono text-white truncate tabular-nums">
                  {activeProxyDisplay}
                </div>
              </button>

              <div className="crimson-menu-item rounded-2xl p-3 space-y-1">
                <div className="text-xs font-semibold text-white truncate">{userLabel}</div>
                <div className="text-[11px] font-mono text-rose-200/65 tabular-nums leading-snug">
                  {renderAccessLine()}
                </div>
              </div>
            </div>
          </aside>
        ) : (
          <aside className="hidden lg:flex lg:flex-col lg:w-64 lg:shrink-0 p-4 border-r border-white/[0.07] liquid-glass-dock sticky top-0 h-screen justify-between">
            <div className="space-y-6">
              <div className="px-2 pt-1">
                <div className="flex items-center gap-2.5">
                  <div className="h-9 w-9 rounded-xl liquid-tile-active flex items-center justify-center">
                    <Sparkles className="h-4 w-4 text-sky-400" />
                  </div>
                  <div>
                    <div className="font-display text-sm font-semibold text-white tracking-tight">
                      Session & Converter
                    </div>
                  </div>
                </div>
              </div>

              <nav className="space-y-1.5" aria-label="Разделы Mini App">
                {navItems.map((item) => {
                  const Icon = item.icon;
                  const active = activeTab === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => {
                        hapticImpact('light');
                        setActiveTab(item.id);
                      }}
                      className={`w-full rounded-xl px-3.5 py-3 text-sm font-medium flex items-center gap-3 min-h-[46px] whitespace-nowrap transition ${
                        active ? 'liquid-tile-active text-white' : 'liquid-tile text-slate-300'
                      }`}
                    >
                      <Icon className={`h-4 w-4 ${active ? 'text-sky-400' : 'text-slate-400'}`} />
                      {item.label}
                    </button>
                  );
                })}
              </nav>
            </div>

            <div className="liquid-tile rounded-2xl p-3.5 space-y-1.5">
              <div className="text-xs font-medium text-white truncate">{userLabel}</div>
              <div className="text-[11px] font-mono text-slate-400 tabular-nums leading-snug">
                {renderAccessLine()}
              </div>
            </div>
          </aside>
        )
      ) : null}

      <div className="relative z-10 flex-1 min-w-0 flex flex-col pb-28 lg:pb-8">
        <header className="sticky top-0 z-20 px-4 sm:px-6 pt-2.5 pb-2 bg-[#040102]/75 backdrop-blur-xl border-b border-rose-500/15">
          <div className="max-w-5xl mx-auto flex items-center justify-between gap-3">
            <div className="min-w-0">
              <div className="font-display text-base font-semibold text-white truncate flex items-center gap-2.5">
                {isCrimsonMenu ? (
                  <span className="lg:hidden inline-flex h-8 w-8 rounded-[11px] crimson-orb-btn-active items-center justify-center shrink-0">
                    {(() => {
                      const ActiveIcon = activeNavItem.icon;
                      return <ActiveIcon className="h-3.5 w-3.5 text-white" />;
                    })()}
                  </span>
                ) : (
                  <span className="lg:hidden inline-flex h-6 w-6 rounded-lg liquid-tile-active items-center justify-center shrink-0">
                    <Sparkles className="h-3.5 w-3.5 text-sky-400" />
                  </span>
                )}
                <span className="truncate">
                  {isCrimsonMenu ? activeNavItem.label : userLabel}
                </span>
              </div>
              <div className="text-[11px] sm:text-xs font-mono text-slate-400 tabular-nums truncate">
                {isCrimsonMenu ? (inTelegram ? renderAccessLine() : userLabel) : renderAccessLine()}
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              {inTelegram ? (
                <button
                  type="button"
                  onClick={loadBootstrap}
                  disabled={loading}
                  className={`${
                    isCrimsonMenu ? 'crimson-orb-btn rounded-[12px] h-10 w-10' : 'liquid-btn-ghost rounded-xl p-2.5 min-h-[42px] min-w-[42px]'
                  } inline-flex items-center justify-center shrink-0`}
                  aria-label="Обновить данные"
                >
                  <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin text-sky-400' : 'text-slate-200'}`} />
                </button>
              ) : null}

              {isAllowed && isCrimsonMenu ? (
                <button
                  type="button"
                  onClick={() => {
                    hapticImpact('light');
                    setMobileMenuOpen((open) => !open);
                  }}
                  aria-expanded={mobileMenuOpen}
                  aria-label="Открыть меню"
                  className="lg:hidden crimson-orb-btn rounded-[12px] h-10 w-10 inline-flex items-center justify-center shrink-0"
                >
                  {mobileMenuOpen ? <X className="h-4 w-4 text-white" /> : <Menu className="h-4 w-4 text-white" />}
                </button>
              ) : null}
            </div>
          </div>
        </header>

        <main className="flex-1 px-4 sm:px-6 py-4 sm:py-6">
          <div className="max-w-5xl mx-auto space-y-4">
            {!inTelegram ? (
              <div className="liquid-glass rounded-2xl p-2.5 sm:px-3.5 flex flex-wrap items-center justify-between gap-2">
                <div className="text-xs font-medium text-rose-100/80 px-1">
                  Кроваво-красный стиль · Preview
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      const nextClear = !access.clear_access;
                      if (!nextClear && activeTab === 'admin') {
                        setActiveTab('studio');
                      }
                      handleAccessUpdate({
                        ...access,
                        is_owner: nextClear,
                        clear_access: nextClear,
                      });
                    }}
                    className="liquid-btn-ghost rounded-xl px-3 py-1.5 text-xs whitespace-nowrap min-h-[34px]"
                  >
                    {access.clear_access ? 'Очистка ✓' : 'Без 2FA'}
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setActiveTab('studio');
                      setPreviewDemoSignal((n) => n + 1);
                    }}
                    className="liquid-btn-primary rounded-xl px-3 py-1.5 text-xs whitespace-nowrap min-h-[34px]"
                  >
                    Демо очистки
                  </button>

                  <button
                    type="button"
                    onClick={() => setPreviewLocked((v) => !v)}
                    className="liquid-btn-ghost rounded-xl px-3 py-1.5 text-xs whitespace-nowrap min-h-[34px]"
                  >
                    {previewLocked ? 'Вернуть доступ' : 'Экран без лицензии'}
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      hapticImpact('light');
                      setDownloadsOpen(true);
                    }}
                    className="liquid-btn-primary rounded-xl px-3 py-1.5 text-xs whitespace-nowrap min-h-[34px] inline-flex items-center gap-1.5"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Скачать файлы
                  </button>
                </div>
              </div>
            ) : null}

            {visibleAnnouncements.length > 0 ? (
              <div className="space-y-2.5">
                {visibleAnnouncements.map((ann) => {
                  const toneClasses =
                    ann.tone === 'warning'
                      ? 'bg-amber-500/12 border-amber-500/35 text-amber-50'
                      : ann.tone === 'success'
                        ? 'bg-emerald-500/12 border-emerald-500/35 text-emerald-50'
                        : 'bg-sky-500/12 border-sky-500/35 text-sky-50';
                  const iconColor =
                    ann.tone === 'warning'
                      ? 'text-amber-400'
                      : ann.tone === 'success'
                        ? 'text-emerald-400'
                        : 'text-sky-400';

                  return (
                    <div
                      key={ann.id}
                      className={`rounded-2xl px-4 py-3 border backdrop-blur-xl flex items-start justify-between gap-3 ${toneClasses}`}
                    >
                      <div className="flex items-start gap-2.5 min-w-0">
                        <Megaphone className={`h-4 w-4 shrink-0 mt-0.5 ${iconColor}`} />
                        <div className="min-w-0 space-y-0.5">
                          <div className="text-xs sm:text-sm font-semibold leading-snug">{ann.title}</div>
                          {ann.body ? (
                            <p className="text-xs opacity-90 whitespace-pre-wrap break-words leading-relaxed">
                              {ann.body}
                            </p>
                          ) : null}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleDismissAnnouncement(ann)}
                        className="shrink-0 rounded-lg px-2 py-1 text-[11px] bg-white/[0.08] hover:bg-white/[0.14] text-white/80 hover:text-white inline-flex items-center gap-1 min-h-[28px]"
                        aria-label="Скрыть объявление"
                      >
                        <X className="h-3.5 w-3.5" />
                        <span>Скрыть</span>
                      </button>
                    </div>
                  );
                })}
              </div>
            ) : null}

            {errorMsg ? (
              <div className="rounded-2xl px-4 py-3 text-xs sm:text-sm bg-rose-500/12 border border-rose-500/35 text-rose-100 flex items-start justify-between gap-3">
                <div className="flex items-start gap-2.5">
                  <AlertTriangle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
                  <span>{errorMsg}</span>
                </div>
                <button
                  type="button"
                  onClick={() => setErrorMsg(null)}
                  className="text-rose-300 hover:text-white p-0.5"
                  aria-label="Скрыть ошибку"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            ) : null}

            {noticeMsg ? (
              <div className="rounded-2xl px-4 py-3 text-xs sm:text-sm bg-sky-500/12 border border-sky-500/35 text-sky-100 flex items-start justify-between gap-3">
                <div className="flex items-start gap-2.5">
                  <Check className="h-4 w-4 text-sky-400 shrink-0 mt-0.5" />
                  <span>{noticeMsg}</span>
                </div>
                <button
                  type="button"
                  onClick={() => setNoticeMsg(null)}
                  className="text-sky-300 hover:text-white p-0.5"
                  aria-label="Скрыть уведомление"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            ) : null}

            {!isAllowed && !keepUnlockedAfterRun && bootstrap ? (
              <div className="space-y-4">
                <div className="liquid-glass rounded-2xl p-5 space-y-4">
                  <div className="space-y-1.5">
                    <h2 className="font-display text-lg font-semibold text-white">Доступ ограничен</h2>
                    <p className="text-sm text-slate-300 whitespace-pre-line leading-relaxed">
                      {access.denial_message || 'Для использования генератора и конвертера необходима активная лицензия.'}
                    </p>
                  </div>

                  {userId ? (
                    <button
                      type="button"
                      onClick={async () => {
                        const ok = await copyToClipboard(String(userId));
                        if (ok) {
                          setCopiedId(true);
                          window.setTimeout(() => setCopiedId(false), 1800);
                        }
                      }}
                      className="liquid-btn-ghost rounded-xl px-4 py-2.5 text-xs font-mono inline-flex items-center gap-2 min-h-[42px]"
                    >
                      {copiedId ? (
                        <Check className="h-3.5 w-3.5 text-emerald-400" />
                      ) : (
                        <Copy className="h-3.5 w-3.5 text-slate-300" />
                      )}
                      Ваш Telegram ID: {userId}
                    </button>
                  ) : null}
                </div>

                <form
                  onSubmit={handleRedeemKey}
                  className="liquid-glass rounded-2xl p-5 space-y-3.5 border border-emerald-500/25"
                >
                  <div className="space-y-1">
                    <h3 className="font-display text-base font-semibold text-white flex items-center gap-2">
                      <Key className="h-4 w-4 text-emerald-400" />
                      Активировать ключ доступа
                    </h3>
                    <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
                      Если у вас есть ключ формата <span className="font-mono text-slate-100">UFDOF-SADTD-DFUSG</span>, вставьте его ниже для мгновенного начисления конвертаций.
                    </p>
                  </div>
                  <div className="flex flex-col sm:flex-row gap-2.5">
                    <input
                      type="text"
                      value={redeemKeyInput}
                      onChange={(e) => setRedeemKeyInput(formatActivationKeyInput(e.target.value))}
                      placeholder="UFDOF-SADTD-DFUSG"
                      maxLength={17}
                      autoComplete="off"
                      spellCheck={false}
                      className="liquid-input flex-1 rounded-xl px-3.5 py-2.5 text-sm font-mono uppercase tracking-widest text-white placeholder:text-slate-500 min-h-[44px]"
                    />
                    <button
                      type="submit"
                      disabled={redeemKeyBusy}
                      className="liquid-btn-primary rounded-xl px-5 py-2.5 text-xs sm:text-sm font-semibold inline-flex items-center justify-center gap-2 min-h-[44px] shrink-0"
                    >
                      {redeemKeyBusy ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Key className="h-4 w-4" />
                      )}
                      Активировать
                    </button>
                  </div>
                </form>

                {starsOffer.enabled && enabledStarsPackages.length > 0 ? (
                  <div className="liquid-glass rounded-2xl p-5 space-y-4 border border-amber-500/25">
                    <div className="space-y-1">
                      <h3 className="font-display text-base font-semibold text-white flex items-center gap-2">
                        <Star className="h-4 w-4 text-amber-400" />
                        Купить конвертации за Telegram Stars
                      </h3>
                      <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
                        Выберите подходящий пакет — квота без срока действия начислится автоматически сразу после оплаты.
                      </p>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                      {enabledStarsPackages.map((pkg) => {
                        const perOne =
                          pkg.conversions_count > 0
                            ? (pkg.stars_price / pkg.conversions_count).toFixed(2)
                            : '—';
                        const isBuyingThis = starsBusy && buyingPackageId === pkg.id;
                        return (
                          <div
                            key={pkg.id}
                            className="liquid-tile rounded-2xl p-3.5 flex flex-col justify-between gap-3"
                          >
                            <div className="space-y-1">
                              <div className="flex items-center justify-between gap-2">
                                <span className="font-display text-lg font-semibold text-emerald-300 tabular-nums">
                                  +{pkg.conversions_count} конв.
                                </span>
                                {pkg.label ? (
                                  <span className="px-2 py-0.5 rounded-md bg-amber-500/15 border border-amber-400/30 text-[10px] font-medium text-amber-200 truncate">
                                    {pkg.label}
                                  </span>
                                ) : null}
                              </div>
                              <div className="flex items-baseline justify-between gap-2">
                                <span className="font-mono text-base font-semibold text-amber-300 tabular-nums">
                                  {pkg.stars_price} ⭐
                                </span>
                                <span className="text-[11px] font-mono text-slate-400 tabular-nums">
                                  ≈ {perOne} ⭐/шт.
                                </span>
                              </div>
                            </div>
                            <button
                              type="button"
                              onClick={() => void handleBuyStars(pkg)}
                              disabled={starsBusy}
                              className="liquid-btn-primary w-full rounded-xl py-2.5 px-3 text-xs font-semibold inline-flex items-center justify-center gap-1.5 min-h-[42px]"
                            >
                              {isBuyingThis ? (
                                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                              ) : (
                                <Star className="h-3.5 w-3.5 text-amber-200" />
                              )}
                              Купить за {pkg.stars_price} ⭐
                            </button>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                ) : null}

                <DailyLeaderboardCard
                  leaderboard={leaderboard}
                  busy={leaderboardBusy}
                  onToggleVisibility={handleToggleLeaderboardVisibility}
                  onRefresh={handleRefreshLeaderboard}
                />

                <SettingsSupportTab
                  proxy={proxy}
                  allowProxySection={false}
                  adminContact={bootstrap.admin_contact}
                  onProxyUpdate={handleProxyUpdate}
                  onNotice={showNotice}
                  onError={showError}
                />
              </div>
            ) : (
              <>
                {!isAllowed && keepUnlockedAfterRun ? (
                  <div className="mb-4 rounded-2xl border border-amber-400/35 bg-amber-500/10 p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                    <p className="text-sm text-amber-100 leading-relaxed">
                      Последняя конвертация из лимита выполнена. Скачайте готовые файлы ниже, затем активируйте новый ключ или продлите доступ.
                    </p>
                    <button
                      type="button"
                      onClick={() => {
                        hapticImpact('light');
                        setKeepUnlockedAfterRun(false);
                      }}
                      className="shrink-0 rounded-xl bg-amber-500/20 hover:bg-amber-500/30 border border-amber-400/40 px-4 py-2 text-xs font-semibold text-amber-100 transition-colors cursor-pointer"
                    >
                      Активировать ключ / Продлить
                    </button>
                  </div>
                ) : null}

                {activeTab === 'studio' ? (
                  <SessionStudioTab
                    access={access}
                    uiSettings={uiSettings}
                    autosettings={autosettings}
                    onAutosettingsUpdate={handleAutosettingsUpdate}
                    proxy={proxy}
                    onProxyUpdate={handleProxyUpdate}
                    onOpenProxyTab={() => setActiveTab('settings')}
                    onAccessUpdate={handleAccessUpdate}
                    onCleaningStateChange={setActiveClearJob}
                    starsOffer={starsOffer}
                    buyingAddonKey={buyingAddonKey}
                    onBuyAddon={handleBuyAddon}
                    leaderboard={leaderboard}
                    leaderboardBusy={leaderboardBusy}
                    onToggleLeaderboardVisibility={handleToggleLeaderboardVisibility}
                    onRefreshLeaderboard={handleRefreshLeaderboard}
                    previewDemoSignal={previewDemoSignal}
                    onNotice={showNotice}
                    onError={showError}
                  />
                ) : null}

                {activeTab === 'converter' ? (
                  <ConverterTab
                    onAccessUpdate={handleAccessUpdate}
                    onNotice={showNotice}
                    onError={showError}
                  />
                ) : null}

                {activeTab === 'passkeys' ? (
                  <PasskeysTab
                    access={access}
                    userId={userId}
                    onAccessUpdate={handleAccessUpdate}
                    onOpenSupportTab={() => setActiveTab('settings')}
                    onNotice={showNotice}
                    onError={showError}
                  />
                ) : null}

                {activeTab === 'settings' ? (
                  <SettingsSupportTab
                    proxy={proxy}
                    allowProxySection={true}
                    adminContact={bootstrap?.admin_contact ?? '@admin'}
                    onProxyUpdate={handleProxyUpdate}
                    onNotice={showNotice}
                    onError={showError}
                  />
                ) : null}

                {activeTab === 'admin' && isOwner ? (
                  <AdminTab
                    uiSettings={uiSettings}
                    onUiSettingsUpdate={handleUiSettingsUpdate}
                    onStarsOfferUpdate={handleStarsOfferUpdate}
                    onAnnouncementsRefresh={loadBootstrap}
                    onNotice={showNotice}
                    onError={showError}
                  />
                ) : null}
              </>
            )}
          </div>
        </main>
      </div>

      {isAllowed ? (
        isCrimsonMenu ? (
          <nav
            aria-label="Мобильная навигация"
            className="lg:hidden fixed bottom-0 inset-x-0 z-30 pt-3 pb-safe pointer-events-none crimson-orb-dock-fade"
          >
            <div className="max-w-md mx-auto px-2.5 pb-2 flex items-center justify-around gap-1 sm:gap-3 pointer-events-auto">
              {navItems.map((item) => {
                const Icon = item.icon;
                const active = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    aria-label={item.label}
                    onClick={() => {
                      hapticImpact('light');
                      setActiveTab(item.id);
                      setMobileMenuOpen(false);
                    }}
                    className="group relative flex flex-col items-center justify-center min-w-[52px] focus-visible:outline-none"
                  >
                    <span
                      className={`h-[48px] w-[48px] rounded-[16px] flex items-center justify-center ${
                        active ? 'crimson-orb-btn-active' : 'crimson-orb-btn'
                      }`}
                    >
                      <Icon className="h-[19px] w-[19px]" />
                    </span>
                    <span
                      className={`mt-1.5 text-[10px] font-medium leading-none whitespace-nowrap transition-colors ${
                        active ? 'text-white' : 'text-rose-100/60 group-hover:text-rose-100/85'
                      }`}
                    >
                      {item.shortLabel}
                    </span>
                  </button>
                );
              })}
            </div>
          </nav>
        ) : (
          <nav
            aria-label="Мобильная навигация"
            className="lg:hidden fixed bottom-0 inset-x-0 z-30 px-3 pt-2 pb-safe liquid-glass-dock border-t border-white/10"
          >
            <div
              className={`max-w-lg mx-auto grid gap-1.5 ${
                navItems.length >= 5
                  ? 'grid-cols-5'
                  : navItems.length === 4
                    ? 'grid-cols-4'
                    : 'grid-cols-3'
              }`}
            >
              {navItems.map((item) => {
                const Icon = item.icon;
                const active = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      hapticImpact('light');
                      setActiveTab(item.id);
                    }}
                    className={`rounded-xl py-2 px-1 flex flex-col items-center justify-center gap-1 min-h-[50px] whitespace-nowrap transition ${
                      active ? 'liquid-tile-active text-white' : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    <Icon className={`h-4 w-4 ${active ? 'text-sky-400' : 'text-slate-400'}`} />
                    <span className="text-[11px] font-medium leading-none">{item.shortLabel}</span>
                  </button>
                );
              })}
            </div>
          </nav>
        )
      ) : null}

      {isAllowed && isCrimsonMenu && mobileMenuOpen ? (
        <div
          className="lg:hidden fixed inset-0 z-40 flex items-start justify-center p-4 pt-16 bg-black/75 backdrop-blur-md"
          onClick={() => setMobileMenuOpen(false)}
          role="dialog"
          aria-modal="true"
          aria-label="Меню навигации"
        >
          <div
            className="w-full max-w-md crimson-menu-panel rounded-[26px] p-4 space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between gap-3 pb-3 border-b border-rose-500/15">
              <div className="min-w-0">
                <div className="font-display text-sm font-semibold text-white truncate">
                  Меню навигации
                </div>
                <div className="text-[11px] font-mono text-rose-200/65 truncate tabular-nums">
                  {userLabel} · {renderAccessLine()}
                </div>
              </div>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Закрыть меню"
                className="crimson-orb-btn rounded-[12px] h-9 w-9 inline-flex items-center justify-center shrink-0"
              >
                <X className="h-4 w-4 text-white" />
              </button>
            </div>

            <div className="space-y-2">
              {navItems.map((item) => {
                const Icon = item.icon;
                const active = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      hapticImpact('light');
                      setActiveTab(item.id);
                      setMobileMenuOpen(false);
                    }}
                    className={`w-full rounded-2xl p-2.5 flex items-center justify-between gap-3 text-left transition ${
                      active
                        ? 'crimson-menu-item-active text-white'
                        : 'crimson-menu-item text-slate-200'
                    }`}
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <span
                        className={`h-10 w-10 rounded-[13px] flex items-center justify-center shrink-0 ${
                          active ? 'crimson-orb-btn-active' : 'crimson-orb-btn'
                        }`}
                      >
                        <Icon className="h-4 w-4 text-white" />
                      </span>
                      <div className="min-w-0">
                        <div className="text-xs font-semibold leading-tight truncate">
                          {item.label}
                        </div>
                        <div className="text-[11px] text-rose-100/55 truncate mt-0.5">
                          {item.subtitle}
                        </div>
                      </div>
                    </div>
                    {active ? (
                      <span className="w-1 h-5 rounded-full crimson-neon-bar shrink-0" />
                    ) : (
                      <ChevronRight className="h-4 w-4 text-rose-200/40 shrink-0" />
                    )}
                  </button>
                );
              })}
            </div>

            <div className="pt-2 border-t border-rose-500/15 space-y-2">
              <button
                type="button"
                onClick={() => {
                  hapticImpact('light');
                  setActiveTab('settings');
                  setMobileMenuOpen(false);
                }}
                className="w-full crimson-menu-item rounded-2xl p-3 flex items-center justify-between gap-3 text-left"
              >
                <div className="min-w-0 space-y-0.5">
                  <div className="text-[11px] text-rose-200/70 inline-flex items-center gap-1.5">
                    <Globe className="h-3.5 w-3.5 text-sky-400" />
                    Активный прокси
                  </div>
                  <div className="text-xs font-mono text-white truncate tabular-nums">
                    {activeProxyDisplay}
                  </div>
                </div>
                <span className="text-[11px] font-medium text-rose-300 shrink-0">Сменить</span>
              </button>

              {userId ? (
                <button
                  type="button"
                  onClick={async () => {
                    const ok = await copyToClipboard(String(userId));
                    if (ok) {
                      setCopiedId(true);
                      window.setTimeout(() => setCopiedId(false), 1800);
                    }
                  }}
                  className="w-full crimson-menu-item rounded-2xl px-3 py-2.5 flex items-center justify-between gap-2 text-xs font-mono text-slate-200"
                >
                  <span>Telegram ID: {userId}</span>
                  {copiedId ? (
                    <Check className="h-3.5 w-3.5 text-emerald-400" />
                  ) : (
                    <Copy className="h-3.5 w-3.5 text-rose-200/60" />
                  )}
                </button>
              ) : null}
            </div>
          </div>
        </div>
      ) : null}

      {!inTelegram && downloadsOpen ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-black/80 backdrop-blur-md"
          onClick={() => setDownloadsOpen(false)}
          role="dialog"
          aria-modal="true"
          aria-label="Скачать обновлённые файлы"
        >
          <div
            className="w-full max-w-lg max-h-[90vh] overflow-y-auto crimson-menu-panel rounded-[26px] p-4 sm:p-5 space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3 border-b border-rose-500/15 pb-3">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <Download className="h-4 w-4 text-rose-400 shrink-0" />
                  <h3 className="font-display text-base font-semibold text-white">
                    Скачать обновлённые файлы
                  </h3>
                </div>
                <p className="text-xs text-slate-400 mt-1">
                  Готовые файлы для замены в вашем проекте (бот + Mini App)
                </p>
              </div>
              <button
                type="button"
                onClick={() => setDownloadsOpen(false)}
                aria-label="Закрыть окно"
                className="crimson-orb-btn rounded-[11px] h-9 w-9 inline-flex items-center justify-center shrink-0"
              >
                <X className="h-4 w-4 text-white" />
              </button>
            </div>

            {(() => {
              const handleDirectDownload = async (filename: string, url: string) => {
                setDownloadingName(filename);
                try {
                  const res = await fetch(url, { cache: 'no-store' });
                  if (!res.ok) throw new Error(`HTTP ${res.status}`);
                  const rawBlob = await res.blob();
                  const blob = new Blob([rawBlob], { type: 'application/octet-stream' });
                  const blobUrl = URL.createObjectURL(blob);
                  const a = document.createElement('a');
                  a.href = blobUrl;
                  a.download = filename;
                  document.body.appendChild(a);
                  a.click();
                  a.remove();
                  window.setTimeout(() => URL.revokeObjectURL(blobUrl), 4000);
                  hapticNotify('success');
                  showNotice(`Скачивание файла ${filename} началось.`);
                } catch {
                  hapticNotify('error');
                  showError(`Не удалось скачать ${filename}. Попробуйте ещё раз.`);
                } finally {
                  setDownloadingName(null);
                }
              };

              const downloadItems = [
                {
                  name: 'main.py',
                  desc: 'Бэкенд: перехват OpenTeleException (BaseException), passcode TData и расширенный allowlist',
                  size: 865308,
                  url: '/downloads/main.py',
                  icon: FileCode2,
                },
                {
                  name: 'app.tsx',
                  desc: 'Mini App: поле локального пароля TData и расширенный фильтр TData .zip',
                  size: 555640,
                  url: '/downloads/app.tsx',
                  icon: FileCode2,
                },
                {
                  name: 'app.txt',
                  desc: 'Копия app.tsx в формате .txt (если нужен текстовый формат)',
                  size: 555640,
                  url: '/downloads/app.txt',
                  icon: FileCode2,
                },
                {
                  name: 'app.css',
                  desc: 'Стили Blood Crimson и анимация короны лидера #1',
                  size: 18985,
                  url: '/downloads/app.css',
                  icon: Palette,
                },
                {
                  name: 'index.html',
                  desc: 'Входной HTML с подключением /app.tsx и метаданными',
                  size: 2014,
                  url: '/downloads/index.html',
                  icon: Globe,
                },
                {
                  name: 'metadata.json',
                  desc: 'Название и описание приложения',
                  size: 428,
                  url: '/downloads/metadata.json',
                  icon: Database,
                },
              ];

              return (
                <div className="space-y-3">
                  <button
                    type="button"
                    disabled={downloadingName !== null}
                    onClick={() =>
                      void handleDirectDownload(
                        'obsidian_updated_files.zip',
                        '/downloads/obsidian_updated_files.zip'
                      )
                    }
                    className="liquid-btn-primary w-full rounded-xl py-3 px-4 text-sm font-semibold inline-flex items-center justify-center gap-2 min-h-[46px]"
                  >
                    {downloadingName === 'obsidian_updated_files.zip' ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <FileArchive className="h-4 w-4" />
                    )}
                    Скачать всё одним архивом (.zip · {formatBytes(356650)})
                  </button>

                  <div className="space-y-2">
                    {downloadItems.map((item) => {
                      const Icon = item.icon;
                      const busy = downloadingName === item.name;
                      return (
                        <div
                          key={item.name}
                          className="liquid-tile rounded-xl px-3.5 py-2.5 flex items-center justify-between gap-3"
                        >
                          <div className="flex items-start gap-2.5 min-w-0">
                            <Icon className="h-4 w-4 text-rose-300 shrink-0 mt-0.5" />
                            <div className="min-w-0">
                              <div className="flex items-center gap-2">
                                <span className="font-mono text-xs sm:text-sm font-semibold text-white">
                                  {item.name}
                                </span>
                                <span className="font-mono text-[10px] text-slate-400 tabular-nums">
                                  {formatBytes(item.size)}
                                </span>
                              </div>
                              <div className="text-[11px] text-slate-400 leading-snug mt-0.5">
                                {item.desc}
                              </div>
                            </div>
                          </div>
                          <button
                            type="button"
                            disabled={downloadingName !== null}
                            onClick={() => void handleDirectDownload(item.name, item.url)}
                            className="liquid-btn-ghost rounded-xl px-3 py-2 text-xs font-medium inline-flex items-center gap-1.5 min-h-[38px] shrink-0 whitespace-nowrap"
                          >
                            {busy ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : (
                              <Download className="h-3.5 w-3.5 text-rose-300" />
                            )}
                            Скачать
                          </button>
                        </div>
                      );
                    })}
                  </div>
                </div>
              );
            })()}
          </div>
        </div>
      ) : null}
    </div>
  );
}

export default App;

// Mounted by /src/main.tsx

const rootEl = document.getElementById('root');
if (rootEl && !rootEl.dataset.mounted) {
  rootEl.dataset.mounted = '1';
  createRoot(rootEl).render(<App />);
}
