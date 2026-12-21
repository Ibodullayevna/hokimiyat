import { create } from "zustand";

import { setSessionExpiredHandler, toApiError, tokens } from "../../shared/api/client";
import { fetchMe, fetchUnreadCount, telegramAuth, type TgMe } from "./tg-api";
import { webApp } from "./telegram";

type Status = "loading" | "ready" | "not_linked" | "outside" | "error";

interface TgState {
  status: Status;
  me: TgMe | null;
  unread: number;
  error: string;
  init: () => Promise<void>;
  refreshUnread: () => Promise<void>;
  setUnread: (value: number) => void;
}

let authenticating: Promise<void> | null = null;

export const useTgStore = create<TgState>((set, get) => ({
  status: "loading",
  me: null,
  unread: 0,
  error: "",

  init() {
    authenticating ??= (async () => {
      set({ status: "loading", error: "" });
      const initData = webApp()?.initData ?? "";
      try {
        if (initData) {
          const pair = await telegramAuth(initData);
          tokens.set(pair.access, pair.refresh);
        } else if (!tokens.access && !tokens.refresh) {
          set({ status: "outside" });
          return;
        }
        const me = await fetchMe();
        set({ me, status: "ready" });
        void get().refreshUnread();
      } catch (error) {
        const apiError = toApiError(error);
        if (apiError.code === "telegram_not_linked") {
          set({ status: "not_linked", error: apiError.message });
        } else if (!initData && apiError.status === 401) {
          tokens.clear();
          set({ status: "outside" });
        } else {
          set({ status: "error", error: apiError.message });
        }
      }
    })().finally(() => {
      authenticating = null;
    });
    return authenticating;
  },

  async refreshUnread() {
    try {
      set({ unread: await fetchUnreadCount() });
    } catch {
      // The badge is optional.
    }
  },

  setUnread(value) {
    set({ unread: Math.max(0, value) });
  },
}));

// Expired refresh token inside Telegram: sign in again with the launch data.
setSessionExpiredHandler(() => {
  void useTgStore.getState().init();
});
