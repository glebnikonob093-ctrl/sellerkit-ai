/**
 * Тонкая обёртка над Telegram WebApp SDK. Если страница открыта вне TG —
 * возвращаем безопасные дефолты, чтобы Mini App работал и в браузере для
 * локальной разработки.
 */

interface TelegramWebAppUser {
  id: number;
  first_name?: string;
  last_name?: string;
  username?: string;
  language_code?: string;
}

interface TelegramThemeParams {
  bg_color?: string;
  text_color?: string;
  button_color?: string;
  button_text_color?: string;
  hint_color?: string;
  secondary_bg_color?: string;
}

interface TelegramWebApp {
  initData: string;
  initDataUnsafe?: { user?: TelegramWebAppUser };
  themeParams?: TelegramThemeParams;
  colorScheme?: "light" | "dark";
  ready: () => void;
  expand: () => void;
  HapticFeedback?: {
    impactOccurred: (style: "light" | "medium" | "heavy" | "rigid" | "soft") => void;
    notificationOccurred: (style: "error" | "success" | "warning") => void;
  };
  MainButton?: {
    setText: (text: string) => void;
    show: () => void;
    hide: () => void;
    onClick: (cb: () => void) => void;
    offClick: (cb: () => void) => void;
  };
  openLink?: (url: string) => void;
  showAlert?: (msg: string) => void;
  close?: () => void;
}

declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramWebApp };
  }
}

export function getTelegram(): TelegramWebApp | null {
  return typeof window !== "undefined" && window.Telegram?.WebApp
    ? window.Telegram.WebApp
    : null;
}

export function getInitData(): string {
  return getTelegram()?.initData ?? "";
}

export function getInitUser(): TelegramWebAppUser | null {
  return getTelegram()?.initDataUnsafe?.user ?? null;
}

export function applyTheme(): void {
  const tg = getTelegram();
  if (!tg) return;
  tg.ready();
  tg.expand();
  const params = tg.themeParams;
  if (params?.bg_color) {
    document.documentElement.style.setProperty(
      "--tg-theme-bg-color",
      params.bg_color,
    );
  }
}

export function haptic(kind: "light" | "medium" | "heavy" = "light"): void {
  getTelegram()?.HapticFeedback?.impactOccurred(kind);
}

export function notifyError(): void {
  getTelegram()?.HapticFeedback?.notificationOccurred("error");
}

export function notifySuccess(): void {
  getTelegram()?.HapticFeedback?.notificationOccurred("success");
}
