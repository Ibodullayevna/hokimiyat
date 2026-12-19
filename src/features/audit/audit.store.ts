import { useRegistrationStore } from "../users/registration.store";
import { create } from "zustand";

import { useSessionStore } from "../auth/session.store";
import { useAdministrationStore } from "../administration/stores/administration.store";
import { useDelegationStore } from "../delegations/delegation.store";

export type AuditCategory =
  | "TASK"
  | "DOCUMENT"
  | "SIGNATURE"
  | "USER"
  | "GROUP"
  | "MAHALLA"
  | "DELEGATION"
  | "SETTINGS"
  | "AUTH";

export interface AuditEntry {
  id: string;
  actor: string;
  action: string;
  category: AuditCategory;
  occurredAt: string;
  description?: string;
  reference?: string;
  channel: string;
  taskId?: string;
  directionId?: string;
  fromStatus?: string;
  toStatus?: string;
}

interface AuditState {
  entries: AuditEntry[];

  append: (
    entry: Omit<AuditEntry, "id" | "occurredAt">,
  ) => void;
}

export const useAuditStore = create<AuditState>((set) => ({
  entries: [],

  append(entry) {
    set((state) => ({
      entries: [
        {
          ...entry,
          id: crypto.randomUUID(),
          occurredAt: new Date().toISOString(),
        },
        ...state.entries,
      ],
    }));
  },
}));

export function logAction(
  category: AuditCategory,
  action: string,
  description?: string,
) {
  const user = useSessionStore.getState().user;

  if (!user) return;

  useAuditStore.getState().append({
    actor: user.fullName,
    category,
    action,
    description,
    channel: "WEB",
  });
}

const unsubscribeAdministration =
  useAdministrationStore.subscribe((state, previous) => {
    for (const item of state.employees) {
      const old = previous.employees.find(
        (entry) => entry.id === item.id,
      );

      if (!old) {
        logAction("USER", "Yangi xodim yaratildi", item.fullName);
      } else if (JSON.stringify(old) !== JSON.stringify(item)) {
        logAction(
          "USER",
          old.active !== item.active
            ? item.active
              ? "Xodim faollashtirildi"
              : "Xodim bloklandi"
            : "Xodim ma'lumotlari yangilandi",
          item.fullName,
        );
      }
    }

    for (const item of state.groups) {
      const old = previous.groups.find(
        (entry) => entry.id === item.id,
      );

      if (JSON.stringify(old) !== JSON.stringify(item)) {
        logAction(
          "GROUP",
          "Telegram guruhi yangilandi",
          item.name,
        );
      }
    }

    for (const item of state.mahallas) {
      const old = previous.mahallas.find(
        (entry) => entry.id === item.id,
      );

      if (JSON.stringify(old) !== JSON.stringify(item)) {
        logAction(
          "MAHALLA",
          old
            ? "Mahalla ma'lumotlari yangilandi"
            : "Yangi mahalla qo'shildi",
          item.name,
        );
      }
    }
  });

const unsubscribeDelegations =
  useDelegationStore.subscribe((state, previous) => {
    for (const item of state.items) {
      const old = previous.items.find(
        (entry) => entry.id === item.id,
      );

      if (!old || old.revokedAt !== item.revokedAt) {
        logAction(
          "DELEGATION",
          item.revokedAt
            ? "Vaqtinchalik vakolat bekor qilindi"
            : "Vaqtinchalik vakolat berildi",
          `${item.start} — ${item.end}. ${item.reason}`,
        );
      }
    }
  });

const unsubscribeSession =
  useSessionStore.subscribe((state, previous) => {
    if (state.user?.id === previous.user?.id) return;

    const actor = state.user ?? previous.user;

    if (!actor) return;

    useAuditStore.getState().append({
      actor: actor.fullName,
      category: "AUTH",
      action: !state.user
        ? "Tizimdan chiqildi"
        : previous.user
          ? "Demo roli almashtirildi"
          : "Tizimga kirildi",
      channel: "WEB",
    });
  });

const unsubscribeRegistrations =
  useRegistrationStore.subscribe((state, previous) => {
    for (const request of state.requests) {
      const old = previous.requests.find(
        (entry) => entry.id === request.id,
      );

      if (!old || old.status === request.status) continue;

      logAction(
        "USER",
        request.status === "APPROVED"
          ? "Telegram arizasi tasdiqlandi"
          : "Telegram arizasi rad etildi",
        request.fullName,
      );
    }
  });

if (import.meta.hot) {
  import.meta.hot.dispose(() => {
    unsubscribeAdministration();
    unsubscribeDelegations();
    unsubscribeSession();
    unsubscribeRegistrations();
  });
}

