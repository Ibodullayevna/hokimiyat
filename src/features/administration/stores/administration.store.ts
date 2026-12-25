import { create } from "zustand";

import { api, fetchAll, toApiError } from "../../../shared/api/client";
import type { ApiUser } from "../../../shared/api/mappers";
import { loadReference } from "../../../shared/api/reference";
import { requirePermission } from "../../auth/access";
import { PERMISSIONS } from "../../../shared/constants/permissions";
import type {
  ManagedEmployee,
  ManagedGroup,
  ManagedMahalla,
} from "../types/administration.types";

interface ApiMahalla {
  id: string;
  name: string;
  active: boolean;
  manager: string | null;
  created_at: string;
}

interface ApiGroup {
  id: string;
  name: string;
  telegram_id: string;
  direction: string | null;
  mahalla: string | null;
  status: ManagedGroup["status"];
  monitoring: boolean;
  created_at: string;
}

const mapEmployee = (item: ApiUser): ManagedEmployee => ({
  id: item.id,
  fullName: item.full_name,
  position: item.position,
  phone: item.phone ?? "",
  telegramId: item.telegram_id ?? "",
  directionId: item.direction ?? "",
  mahallaId: item.mahalla ?? "",
  organizationId: item.organization ?? "",
  role: item.role,
  extraPermissions: item.extra_permissions,
  deniedPermissions: item.denied_permissions,
  active: item.active,
  blocked: item.blocked,
});

const mapMahalla = (item: ApiMahalla): ManagedMahalla => ({
  id: item.id,
  name: item.name,
  active: item.active,
  managerId: item.manager ?? "",
  createdAt: item.created_at,
});

const mapGroup = (item: ApiGroup): ManagedGroup => ({
  id: item.id,
  name: item.name,
  telegramId: item.telegram_id,
  directionId: item.direction ?? "",
  mahallaId: item.mahalla ?? "",
  status: item.status,
  monitoring: item.monitoring,
  createdAt: item.created_at,
});

interface AdministrationState {
  mahallas: ManagedMahalla[];
  employees: ManagedEmployee[];
  groups: ManagedGroup[];

  load: (options: { employees: boolean }) => Promise<void>;
  reset: () => void;

  /** Resolves to the saved mahalla id (new mahallas get their id from the server). */
  saveMahalla: (item: ManagedMahalla) => Promise<string>;
  saveEmployee: (item: ManagedEmployee) => Promise<void>;
  saveGroup: (item: ManagedGroup) => Promise<void>;
}

function upsert<T extends { id: string }>(list: T[], item: T): T[] {
  return list.some((entry) => entry.id === item.id)
    ? list.map((entry) => (entry.id === item.id ? item : entry))
    : [item, ...list];
}

const blank = (value: string) => (value ? value : null);

export const useAdministrationStore = create<AdministrationState>((set, get) => {
  async function reloadReferenceData() {
    await loadReference(true).catch(() => undefined);
  }

  return {
    mahallas: [],
    employees: [],
    groups: [],

    async load({ employees }) {
      const [users, mahallas, groups] = await Promise.all([
        employees ? fetchAll<ApiUser>("/users/") : Promise.resolve([]),
        fetchAll<ApiMahalla>("/mahallas/"),
        fetchAll<ApiGroup>("/groups/"),
      ]);

      set({
        employees: users.map(mapEmployee),
        mahallas: mahallas.map(mapMahalla),
        groups: groups.map(mapGroup),
      });
    },

    reset() {
      set({ mahallas: [], employees: [], groups: [] });
    },

    async saveMahalla(item) {
      requirePermission(PERMISSIONS.MANAGE_MAHALLAS);
      if (!item.name.trim()) throw new Error("Mahalla nomini kiriting.");

      const exists = get().mahallas.some((entry) => entry.id === item.id);
      const body = { name: item.name.trim(), active: item.active, manager: blank(item.managerId) };

      let saved: ManagedMahalla;
      try {
        const { data } = exists
          ? await api.patch<ApiMahalla>(`/mahallas/${item.id}/`, body)
          : await api.post<ApiMahalla>("/mahallas/", body);
        saved = mapMahalla(data);

        set((state) => ({
          // The server moves a manager to their new mahalla; mirror it.
          mahallas: upsert(
            state.mahallas.map((entry) =>
              saved.managerId && entry.managerId === saved.managerId && entry.id !== saved.id
                ? { ...entry, managerId: "" }
                : entry,
            ),
            saved,
          ),
          employees: state.employees.map((employee) =>
            employee.id === saved.managerId ? { ...employee, mahallaId: saved.id } : employee,
          ),
        }));
      } catch (error) {
        throw toApiError(error);
      }

      await reloadReferenceData();
      return saved.id;
    },

    async saveEmployee(item) {
      requirePermission(PERMISSIONS.MANAGE_USERS);
      if (!item.fullName.trim() || !item.position.trim()) {
        throw new Error("F.I.Sh. va lavozimni kiriting.");
      }

      const exists = get().employees.some((entry) => entry.id === item.id);
      const body = {
        full_name: item.fullName.trim(),
        position: item.position.trim(),
        phone: item.phone,
        telegram_id: blank(item.telegramId),
        direction: blank(item.directionId),
        mahalla: blank(item.mahallaId),
        organization: blank(item.organizationId),
        role: item.role,
        extra_permissions: item.extraPermissions,
        denied_permissions: item.deniedPermissions,
        active: item.active,
        blocked: item.blocked,
      };

      try {
        const { data } = exists
          ? await api.patch<ApiUser>(`/users/${item.id}/`, body)
          : await api.post<ApiUser>("/users/", body);
        const saved = mapEmployee(data);

        set((state) => ({
          employees: upsert(
            state.employees.filter((entry) => entry.id !== item.id || exists),
            saved,
          ),
          mahallas: state.mahallas.map((mahalla) =>
            mahalla.managerId === saved.id && (!saved.active || mahalla.id !== saved.mahallaId)
              ? { ...mahalla, managerId: "" }
              : mahalla,
          ),
        }));
      } catch (error) {
        throw toApiError(error);
      }

      await reloadReferenceData();
    },

    async saveGroup(item) {
      requirePermission(PERMISSIONS.MANAGE_GROUPS);
      if (!item.name.trim()) throw new Error("Guruh nomini kiriting.");
      if (item.status === "ACTIVE" && !item.directionId && !item.mahallaId) {
        throw new Error("Yo'nalish yoki mahallani tanlang.");
      }

      const exists = get().groups.some((entry) => entry.id === item.id);
      const body = {
        name: item.name.trim(),
        telegram_id: item.telegramId,
        direction: blank(item.directionId),
        mahalla: blank(item.mahallaId),
        status: item.status,
        monitoring: item.monitoring,
      };

      try {
        const { data } = exists
          ? await api.patch<ApiGroup>(`/groups/${item.id}/`, body)
          : await api.post<ApiGroup>("/groups/", body);
        set((state) => ({ groups: upsert(state.groups, mapGroup(data)) }));
      } catch (error) {
        throw toApiError(error);
      }

      await reloadReferenceData();
    },
  };
});
