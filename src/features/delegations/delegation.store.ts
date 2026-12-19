import { create } from "zustand";
import { useSessionStore } from "../auth/session.store";
import { useAdministrationStore } from "../administration/stores/administration.store";

export interface Delegation {
  id: string;
  ownerId: string;
  substituteId: string;
  start: string;
  end: string;
  reason: string;
  createdAt: string;
  createdBy: string;
  revokedAt?: string;
}

interface DelegationState {
  items: Delegation[];

  createDelegation: (
    data: Pick<
      Delegation,
      "ownerId" | "substituteId" | "start" | "end" | "reason"
    >,
  ) => void;

  revoke: (id: string) => void;
}

export const useDelegationStore = create<DelegationState>(
  (set, get) => ({
    items: [],

    createDelegation(data) {
      const user = useSessionStore.getState().user;

      if (user?.role !== "ADMIN") {
        throw new Error("Ruxsat mavjud emas.");
      }

      const employees =
        useAdministrationStore.getState().employees;

      const owner = employees.find(
        (item) => item.id === data.ownerId,
      );

      const substitute = employees.find(
        (item) => item.id === data.substituteId,
      );

      if (
        !owner ||
        !substitute ||
        !owner.active ||
        !substitute.active ||
        owner.id === substitute.id
      ) {
        throw new Error("Xodimlarni to'g'ri tanlang.");
      }

      if (
        !["DEPUTY", "FINAL_SIGNER"].includes(owner.role) ||
        !["DEPUTY", "FINAL_SIGNER"].includes(substitute.role)
      ) {
        throw new Error("Imzolash vakolatiga ega xodimni tanlang.");
      }

      if (
        !data.start ||
        !data.end ||
        data.start > data.end
      ) {
        throw new Error("Vakolat muddatini tekshiring.");
      }

      if (!data.reason.trim()) {
        throw new Error("Vakolat berish sababini kiriting.");
      }

      const conflict = get().items.some(
        (item) =>
          !item.revokedAt &&
          item.ownerId === data.ownerId &&
          item.start <= data.end &&
          item.end >= data.start,
      );

      if (conflict) {
        throw new Error("Bu davr uchun vakolat avval berilgan.");
      }

      set((state) => ({
        items: [
          {
            ...data,
            id: crypto.randomUUID(),
            createdAt: new Date().toISOString(),
            createdBy: user.fullName,
          },
          ...state.items,
        ],
      }));
    },

    revoke(id) {
      if (useSessionStore.getState().user?.role !== "ADMIN") {
        throw new Error("Ruxsat mavjud emas.");
      }

      set((state) => ({
        items: state.items.map((item) =>
          item.id === id && !item.revokedAt
            ? {
                ...item,
                revokedAt: new Date().toISOString(),
              }
            : item,
        ),
      }));
    },
  }),
);
