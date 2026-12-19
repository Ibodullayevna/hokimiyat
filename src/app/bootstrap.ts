/**
 * Loads everything the signed-in user can see, in one go, right after login.
 * Each store fetches only what the user's role is allowed to read.
 */
import { clearReference, loadReference } from "../shared/api/reference";
import { hasPermission, PERMISSIONS } from "../shared/constants/permissions";
import type { User } from "../shared/types/domain";
import { useAdministrationStore } from "../features/administration/stores/administration.store";
import { useAuditStore } from "../features/audit/audit.store";
import { useDelegationStore } from "../features/delegations/delegation.store";
import { useExtensionStore } from "../features/extensions/extension.store";
import { useSettingsStore } from "../features/settings/settings.store";
import { useTaskStore } from "../features/tasks/task.store";
import { useInboxStore } from "../features/unclassified/inbox.store";
import { useRegistrationStore } from "../features/users/registration.store";

export async function loadAppData(user: User) {
  const canListUsers =
    hasPermission(user.role, PERMISSIONS.VIEW_USERS) ||
    hasPermission(user.role, PERMISSIONS.CREATE_TASK);
  const seesTasks = user.role !== "ADMIN";

  await loadReference(canListUsers);

  await Promise.all([
    useSettingsStore.getState().load(),
    useAdministrationStore.getState().load({ employees: canListUsers }),
    useDelegationStore.getState().load(),
    seesTasks ? useTaskStore.getState().load() : Promise.resolve(),
    seesTasks ? useExtensionStore.getState().load() : Promise.resolve(),
    ["FINAL_SIGNER", "DEPUTY"].includes(user.role)
      ? useInboxStore.getState().load()
      : Promise.resolve(),
    user.role === "ADMIN" ? useRegistrationStore.getState().load() : Promise.resolve(),
    hasPermission(user.role, PERMISSIONS.VIEW_AUDIT)
      ? useAuditStore.getState().load()
      : Promise.resolve(),
  ]);
}

export function resetAppData() {
  clearReference();
  useTaskStore.getState().reset();
  useExtensionStore.getState().reset();
  useInboxStore.getState().reset();
  useAdministrationStore.getState().reset();
  useRegistrationStore.getState().reset();
  useDelegationStore.getState().reset();
  useAuditStore.getState().reset();
}
