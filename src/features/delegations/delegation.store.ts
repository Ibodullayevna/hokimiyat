import { create } from "zustand";

import { api, fetchAll, toApiError } from "../../shared/api/client";
import { dayToIso, isoToDay } from "../../shared/api/mappers";
import { requirePermission } from "../auth/access";
import { PERMISSIONS, SECTION_ACCESS } from "../../shared/constants/permissions";
import { employeeHasAny } from "../roles/roles.store";
import { useAdministrationStore } from "../administration/stores/administration.store";

export interface Delegation {
  id: string;
  ownerId: string;
  substituteId: string;
  /** Tashkent calendar day, YYYY-MM-DD */
  start: string;
  /** Tashkent calendar day, YYYY-MM-DD (inclusive) */
  end: string;
  reason: string;
  createdAt: string;
  createdBy: string;
  revokedAt?: string;
}

interface ApiDelegation {
  id: string;
  owner: string;
  substitute: string;
  start: string;
  end: string;
  reason: string;
  created_by_name: string | null;
  created_at: string;
  revoked_at: string | null;
}

const mapDelegation = (item: ApiDelegation): Delegation => ({
  id: item.id,
  ownerId: item.owner,
  substituteId: item.substitute,
  start: isoToDay(item.start),
  end: isoToDay(item.end),
  reason: item.reason,
  createdAt: item.created_at,
  createdBy: item.created_by_name ?? "",
  revokedAt: item.revoked_at ?? undefined,
});

interface DelegationState {
  items: Delegation[];

  load: () => Promise<void>;
  reset: () => void;

  createDelegation: (
    data: Pick<Delegation, "ownerId" | "substituteId" | "start" | "end" | "reason">,
  ) => Promise<void>;

  revoke: (id: string) => Promise<void>;
}

export const useDelegationStore = create<DelegationState>((set) => ({
  items: [],

  async load() {
    const rows = await fetchAll<ApiDelegation>("/delegations/");
    set({ items: rows.map(mapDelegation) });
  },

  reset() {
    set({ items: [] });
  },

  async createDelegation(data) {
    requirePermission(PERMISSIONS.MANAGE_DELEGATIONS);

    const employees = useAdministrationStore.getState().employees;
    const owner = employees.find((item) => item.id === data.ownerId);
    const substitute = employees.find((item) => item.id === data.substituteId);

    if (!owner || !substitute || owner.id === substitute.id) {
      throw new Error("Xodimlarni to'g'ri tanlang.");
    }
    if (
      !employeeHasAny(owner, SECTION_ACCESS.approvals) ||
      !employeeHasAny(substitute, SECTION_ACCESS.approvals)
    ) {
      throw new Error("Imzolash vakolatiga ega xodimni tanlang.");
    }
    if (!data.start || !data.end || data.start > data.end) {
      throw new Error("Vakolat muddatini tekshiring.");
    }
    if (!data.reason.trim()) {
      throw new Error("Vakolat berish sababini kiriting.");
    }

    try {
      const { data: saved } = await api.post<ApiDelegation>("/delegations/", {
        owner: data.ownerId,
        substitute: data.substituteId,
        start: dayToIso(data.start),
        end: dayToIso(data.end, true),
        reason: data.reason.trim(),
      });
      set((state) => ({ items: [mapDelegation(saved), ...state.items] }));
    } catch (error) {
      throw toApiError(error);
    }
  },

  async revoke(id) {
    requirePermission(PERMISSIONS.MANAGE_DELEGATIONS);
    try {
      const { data } = await api.post<ApiDelegation>(`/delegations/${id}/revoke/`);
      const saved = mapDelegation(data);
      set((state) => ({ items: state.items.map((item) => (item.id === id ? saved : item)) }));
    } catch (error) {
      throw toApiError(error);
    }
  },
}));
