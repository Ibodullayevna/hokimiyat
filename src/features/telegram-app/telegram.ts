import { useEffect, useRef } from "react";

/** The subset of https://core.telegram.org/bots/webapps used by the Mini App. */
export interface TelegramWebApp {
  initData: string;
  initDataUnsafe: {
    start_param?: string;
    user?: { id: number; first_name?: string; last_name?: string; username?: string; photo_url?: string };
  };
  version: string;
  platform: string;
  colorScheme: "light" | "dark";
  ready(): void;
  expand(): void;
  close(): void;
  isVersionAtLeast(version: string): boolean;
  openLink(url: string, options?: { try_instant_view?: boolean }): void;
  openTelegramLink(url: string): void;
  setHeaderColor?(color: string): void;
  setBackgroundColor?(color: string): void;
  disableVerticalSwipes?(): void;
  BackButton: {
    isVisible: boolean;
    show(): void;
    hide(): void;
    onClick(callback: () => void): void;
    offClick(callback: () => void): void;
  };
  HapticFeedback?: {
    impactOccurred(style: "light" | "medium" | "heavy" | "rigid" | "soft"): void;
    notificationOccurred(type: "error" | "success" | "warning"): void;
    selectionChanged(): void;
  };
}

export function webApp(): TelegramWebApp | undefined {
  const app = (window as unknown as { Telegram?: { WebApp?: TelegramWebApp } }).Telegram?.WebApp;
  return app && app.initData ? app : undefined;
}

/** Launch parameter of a t.me/<bot>/<app>?startapp=... link. */
export function startParam(): string {
  const fromApp = webApp()?.initDataUnsafe.start_param;
  if (fromApp) return fromApp;
  const search = new URLSearchParams(window.location.search);
  const hash = new URLSearchParams(window.location.hash.slice(1));
  return search.get("tgWebAppStartParam") ?? hash.get("tgWebAppStartParam") ?? "";
}

export function taskIdFromStartParam(value: string): string | null {
  const match = /^task_([0-9a-f-]{36})$/i.exec(value);
  return match ? match[1].toLowerCase() : null;
}

export function haptic(kind: "success" | "error" | "warning" | "light") {
  const feedback = webApp()?.HapticFeedback;
  if (!feedback) return;
  if (kind === "light") feedback.impactOccurred("light");
  else feedback.notificationOccurred(kind);
}

/** Open a file or external page: inside Telegram through its in-app browser. */
export function openExternal(url: string) {
  const app = webApp();
  const absolute = new URL(url, window.location.href).toString();
  if (app) app.openLink(absolute);
  else window.open(absolute, "_blank", "noopener");
}

/** Show Telegram's native back button while ``onBack`` is set. */
export function useBackButton(onBack: (() => void) | null) {
  const handler = useRef(onBack);
  const enabled = onBack !== null;

  useEffect(() => {
    handler.current = onBack;
  });

  useEffect(() => {
    const button = webApp()?.BackButton;
    if (!button || !enabled) return;
    const listener = () => handler.current?.();
    button.onClick(listener);
    button.show();
    return () => {
      button.offClick(listener);
      button.hide();
    };
  }, [enabled]);
}
