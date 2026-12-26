/**
 * Loads everything the signed-in user can see, in one go, right after login.
 * Each store fetches only what the user is allowed to read.
 */
import { clearReference, loadReference } from "../shared/api/reference";
import {
  hasAnyPermission,
  hasPermission,
  PERMISSIONS,
  SECTION_ACCESS,
  USER_LIST_ACCESS,
} from "../shared/constants/permissions";
import type { User } from "../shared/types/domain";
import { useAdministrationStore } from "../features/administration/stores/administration.store";
import { useAuditStore } from "../features/audit/audit.store";
import { useDelegationStore } from "../features/delegations/delegation.store";
import { useExtensionStore } from "../features/extensions/extension.store";
import { useRolesStore } from "../features/roles/roles.store";
import { useSettingsStore } from "../features/settings/settings.store";
import { useTaskStore } from "../features/tasks/task.store";
import { useInboxStore } from "../features/unclassified/inbox.store";
import { useRegistrationStore } from "../features/users/registration.store";

export async function loadAppData(user: User) {
  const canListUsers = hasAnyPermission(user, USER_LIST_ACCESS);
  const seesTasks = hasAnyPermission(user, SECTION_ACCESS.tasks);

  await loadReference(canListUsers);

  await Promise.all([
    useRolesStore.getState().load(),
    useSettingsStore.getState().load(),
    useAdministrationStore.getState().load({ employees: canListUsers }),
    useDelegationStore.getState().load(),
    seesTasks ? useTaskStore.getState().load() : Promise.resolve(),
    seesTasks ? useExtensionStore.getState().load() : Promise.resolve(),
    hasPermission(user, PERMISSIONS.CLASSIFY_DOCUMENTS)
      ? useInboxStore.getState().load()
      : Promise.resolve(),
    hasPermission(user, PERMISSIONS.MANAGE_USERS) ? useRegistrationStore.getState().load() : Promise.resolve(),
    hasPermission(user, PERMISSIONS.VIEW_AUDIT)
      ? useAuditStore.getState().load()
      : Promise.resolve(),
  ]);
}

export function resetAppData() {
  clearReference();
  useRolesStore.getState().reset();
  useTaskStore.getState().reset();
  useExtensionStore.getState().reset();
  useInboxStore.getState().reset();
  useAdministrationStore.getState().reset();
  useRegistrationStore.getState().reset();
  useDelegationStore.getState().reset();
  useAuditStore.getState().reset();
}
