import { create } from "zustand";

import {
  api,
  setSessionExpiredHandler,
  tokens,
  toApiError,
} from "../../shared/api/client";
import { mapUser, type ApiUser } from "../../shared/api/mappers";
import type { User } from "../../shared/types/domain";

interface LoginResponse {
  access: string;
  refresh: string;
  user: ApiUser;
}

export interface OtpChallenge {
  phone: string;
  maskedPhone: string;
  expiresIn: number;
  resendIn: number;
  requestedAt: number;
}

type Status = "idle" | "restoring" | "loading" | "ready";

interface SessionState {
  user: User | null;
  status: Status;
  /** Set when data loading after login failed (network/server). */
  loadError: string;

  restore: () => Promise<void>;
  requestOtp: (phone: string) => Promise<OtpChallenge>;
  verifyOtp: (phone: string, code: string) => Promise<void>;
  telegramLogin: (initData: string) => Promise<void>;
  reload: () => Promise<void>;
  /** Re-read the profile, e.g. after the user's own role was edited. */
  refreshUser: () => Promise<void>;
  signOut: () => void;
}

/** Telegram Mini App launch data, if the page was opened inside Telegram. */
export function getTelegramInitData(): string {
  const webApp = (window as unknown as { Telegram?: { WebApp?: { initData?: string; ready?: () => void } } })
    .Telegram?.WebApp;

  if (webApp?.initData) {
    webApp.ready?.();
    return webApp.initData;
  }

  const hash = new URLSearchParams(window.location.hash.slice(1));
  return hash.get("tgWebAppData") ?? "";
}

async function loadData(user: User) {
  // Imported lazily so the login page does not pull every feature store.
  const { loadAppData } = await import("../../app/bootstrap");
  await loadAppData(user);
}

export const useSessionStore = create<SessionState>((set, get) => {
  async function start(response: LoginResponse) {
    tokens.set(response.access, response.refresh);
    const user = mapUser(response.user);
    set({ status: "loading", loadError: "" });
    try {
      await loadData(user);
      set({ user, status: "ready" });
    } catch (error) {
      set({ user, status: "ready", loadError: toApiError(error).message });
    }
  }

  setSessionExpiredHandler(() => {
    if (get().user) get().signOut();
  });

  return {
    user: null,
    status: tokens.access ? "restoring" : "idle",
    loadError: "",

    async restore() {
      if (!tokens.access && !tokens.refresh) {
        set({ status: "idle" });
        return;
      }

      try {
        const { data } = await api.get<ApiUser>("/auth/me/");
        const user = mapUser(data);
        set({ status: "loading" });
        try {
          await loadData(user);
          set({ user, status: "ready", loadError: "" });
        } catch (error) {
          set({ user, status: "ready", loadError: toApiError(error).message });
        }
      } catch {
        tokens.clear();
        set({ user: null, status: "idle" });
      }
    },

    async requestOtp(phone) {
      const { data } = await api.post<{
        phone: string;
        expires_in: number;
        resend_in: number;
      }>("/auth/otp/request/", { phone });

      return {
        phone,
        maskedPhone: data.phone,
        expiresIn: data.expires_in,
        resendIn: data.resend_in,
        requestedAt: Date.now(),
      };
    },

    async verifyOtp(phone, code) {
      const { data } = await api.post<LoginResponse>("/auth/otp/verify/", { phone, code });
      await start(data);
    },

    async telegramLogin(initData) {
      const { data } = await api.post<LoginResponse>("/auth/telegram/", { init_data: initData });
      await start(data);
    },

    async reload() {
      const user = get().user;
      if (!user) return;
      try {
        await loadData(user);
        set({ loadError: "" });
      } catch (error) {
        set({ loadError: toApiError(error).message });
      }
    },

    async refreshUser() {
      const { data } = await api.get<ApiUser>("/auth/me/");
      if (get().user) set({ user: mapUser(data) });
    },

    signOut() {
      const refresh = tokens.refresh;
      const access = tokens.access;
      if (refresh && access) {
        api
          .post("/auth/logout/", { refresh }, { headers: { Authorization: `Bearer ${access}` } })
          .catch(() => undefined);
      }
      tokens.clear();
      set({ user: null, status: "idle", loadError: "" });
      import("../../app/bootstrap").then(({ resetAppData }) => resetAppData());
    },
  };
});
