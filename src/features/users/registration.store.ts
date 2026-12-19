import { create } from "zustand";

import { api, fetchAll, toApiError } from "../../shared/api/client";
import { useSessionStore } from "../auth/session.store";
import { useAdministrationStore } from "../administration/stores/administration.store";

export interface TelegramRequest {
  id: string;
  telegramId: string;
  fullName: string;
  phone: string;
  createdAt: string;
  status: "PENDING" | "APPROVED" | "REJECTED";
  employeeId?: string;
}

interface ApiRegistration {
  id: string;
  telegram_id: string;
  full_name: string;
  phone: string;
  status: TelegramRequest["status"];
  employee: string | null;
  created_at: string;
}

const mapRequest = (item: ApiRegistration): TelegramRequest => ({
  id: item.id,
  telegramId: item.telegram_id,
  fullName: item.full_name,
  phone: item.phone,
  createdAt: item.created_at,
  status: item.status,
  employeeId: item.employee ?? undefined,
});

interface RegistrationStore {
  requests: TelegramRequest[];
  load: () => Promise<void>;
  reset: () => void;
  approve: (requestId: string, employeeId: string) => Promise<void>;
  reject: (requestId: string) => Promise<void>;
}

function requireAdmin() {
  if (useSessionStore.getState().user?.role !== "ADMIN") {
    throw new Error("Faqat administrator uchun.");
  }
}

export const useRegistrationStore = create<RegistrationStore>((set) => {
  async function post(path: string, body: unknown = {}) {
    requireAdmin();
    try {
      const { data } = await api.post<ApiRegistration>(path, body);
      const saved = mapRequest(data);
      set((state) => ({
        requests: state.requests.map((item) => (item.id === saved.id ? saved : item)),
      }));
    } catch (error) {
      throw toApiError(error);
    }
  }

  return {
    requests: [],

    async load() {
      const rows = await fetchAll<ApiRegistration>("/registration-requests/");
      set({ requests: rows.map(mapRequest) });
    },

    reset() {
      set({ requests: [] });
    },

    async approve(requestId, employeeId) {
      await post(`/registration-requests/${requestId}/approve/`, { employee: employeeId });
      await useAdministrationStore.getState().load({ employees: true });
    },

    async reject(requestId) {
      await post(`/registration-requests/${requestId}/reject/`);
    },
  };
});
