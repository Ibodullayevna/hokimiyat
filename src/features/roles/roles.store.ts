import { useCallback } from "react";
import { create } from "zustand";

import { api, fetchAll, toApiError } from "../../shared/api/client";
import { PERMISSIONS, type Permission } from "../../shared/constants/permissions";
import type { ManagedEmployee } from "../administration/types/administration.types";
import { requirePermission } from "../auth/access";
import { useSessionStore } from "../auth/session.store";

export interface AccessRole {
  id: string;
  code: string;
  name: string;
  description: string;
  permissions: string[];
  isSystem: boolean;
  usersCount: number;
}

export interface PermissionInfo {
  code: string;
  label: string;
  description: string;
  /** Only role managers may hand it out. */
  sensitive: boolean;
  /** Role codes that always keep this permission. */
  locked_for: string[];
}

export interface PermissionGroup {
  group: string;
  permissions: PermissionInfo[];
}

interface ApiRole {
  id: string;
  code: string;
  name: string;
  description: string;
  permissions: string[];
  is_system: boolean;
  users_count: number;
}

const mapRole = (item: ApiRole): AccessRole => ({
  id: item.id,
  code: item.code,
  name: item.name,
  description: item.description,
  permissions: item.permissions,
  isSystem: item.is_system,
  usersCount: item.users_count,
});

export type RoleDraft = Pick<AccessRole, "name" | "description" | "permissions"> & { id?: string };

interface RolesState {
  roles: AccessRole[];
  catalogue: PermissionGroup[];
  load: () => Promise<void>;
  reset: () => void;
  saveRole: (draft: RoleDraft) => Promise<void>;
  deleteRole: (id: string) => Promise<void>;
}

export const useRolesStore = create<RolesState>((set, get) => {
  async function loadRoles() {
    set({ roles: (await fetchAll<ApiRole>("/roles/")).map(mapRole) });
  }

  return {
    roles: [],
    catalogue: [],

    async load() {
      const [, { data }] = await Promise.all([loadRoles(), api.get<PermissionGroup[]>("/permissions/")]);
      set({ catalogue: data });
    },

    reset() {
      set({ roles: [], catalogue: [] });
    },

    async saveRole(draft) {
      requirePermission(PERMISSIONS.MANAGE_ROLES);
      const body = {
        name: draft.name.trim(),
        description: draft.description.trim(),
        permissions: draft.permissions,
      };
      if (!body.name) throw new Error("Rol nomini kiriting.");

      try {
        const { data } = draft.id
          ? await api.patch<ApiRole>(`/roles/${draft.id}/`, body)
          : await api.post<ApiRole>("/roles/", body);
        const saved = mapRole(data);
        set({
          roles: draft.id
            ? get().roles.map((role) => (role.id === saved.id ? saved : role))
            : [...get().roles, saved],
        });

        // The editor may have changed their own role: refresh menus and buttons.
        const session = useSessionStore.getState();
        if (session.user?.role === saved.code) await session.refreshUser();
      } catch (error) {
        throw toApiError(error);
      }
    },

    async deleteRole(id) {
      requirePermission(PERMISSIONS.MANAGE_ROLES);
      try {
        await api.delete(`/roles/${id}/`);
        set({ roles: get().roles.filter((role) => role.id !== id) });
      } catch (error) {
        throw toApiError(error);
      }
    },
  };
});

/** Role code → its current name. */
export function useRoleName() {
  const roles = useRolesStore((state) => state.roles);
  return useCallback((code: string) => roles.find((role) => role.code === code)?.name ?? code, [roles]);
}

/** Role permissions plus the personally granted ones, minus the withdrawn ones. */
export function employeePermissions(
  employee: Pick<ManagedEmployee, "role" | "extraPermissions" | "deniedPermissions">,
  roles: AccessRole[] = useRolesStore.getState().roles,
): string[] {
  const base = roles.find((role) => role.code === employee.role)?.permissions ?? [];
  return [...new Set([...base, ...employee.extraPermissions])].filter(
    (code) => !employee.deniedPermissions.includes(code),
  );
}

export function employeeHasAny(
  employee: Pick<ManagedEmployee, "role" | "extraPermissions" | "deniedPermissions">,
  permissions: readonly Permission[],
) {
  const own = employeePermissions(employee);
  return permissions.some((permission) => own.includes(permission));
}
