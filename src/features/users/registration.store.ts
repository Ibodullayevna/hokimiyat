import { create } from "zustand";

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

interface RegistrationStore {
  requests: TelegramRequest[];
  approve: (requestId: string, employeeId: string) => void;
  reject: (requestId: string) => void;
}

const initialRequests: TelegramRequest[] = [
  {
    id: "registration-1",
    telegramId: "900000001",
    fullName: "Madina Ismoilova",
    phone: "+998000000001",
    createdAt: new Date(Date.now() - 1800000).toISOString(),
    status: "PENDING",
  },
  {
    id: "registration-2",
    telegramId: "900000002",
    fullName: "Azizbek Aliyev",
    phone: "+998000000002",
    createdAt: new Date(Date.now() - 3600000).toISOString(),
    status: "PENDING",
  },
  {
    id: "registration-3",
    telegramId: "900000003",
    fullName: "Nodira Salimova",
    phone: "+998000000003",
    createdAt: new Date(Date.now() - 7200000).toISOString(),
    status: "PENDING",
  },
];

function requireAdmin() {
  if (useSessionStore.getState().user?.role !== "ADMIN") {
    throw new Error("Faqat administrator uchun.");
  }
}

export const useRegistrationStore =
  create<RegistrationStore>((set, get) => ({
    requests: initialRequests,

    approve(requestId, employeeId) {
      requireAdmin();

      const request = get().requests.find(
        (item) =>
          item.id === requestId &&
          item.status === "PENDING",
      );

      const administration = useAdministrationStore.getState();

      const employee = administration.employees.find(
        (item) => item.id === employeeId,
      );

      if (!request || !employee) {
        throw new Error("Ariza yoki xodim topilmadi.");
      }

      if (!employee.phone || employee.phone !== request.phone) {
        throw new Error("Telefon raqamlari mos kelmaydi.");
      }

      if (employee.telegramId) {
        throw new Error("Xodimga Telegram akkaunti avval biriktirilgan.");
      }

      if (
        administration.employees.some(
          (item) => item.telegramId === request.telegramId,
        )
      ) {
        throw new Error("Ushbu Telegram ID avval ishlatilgan.");
      }

      administration.saveEmployee({
        ...employee,
        telegramId: request.telegramId,
        active: true,
      });

      set((state) => ({
        requests: state.requests.map((item) =>
          item.id === requestId
            ? {
                ...item,
                status: "APPROVED",
                employeeId,
              }
            : item,
        ),
      }));
    },

    reject(requestId) {
      requireAdmin();

      set((state) => ({
        requests: state.requests.map((item) =>
          item.id === requestId && item.status === "PENDING"
            ? { ...item, status: "REJECTED" }
            : item,
        ),
      }));
    },
  }));
