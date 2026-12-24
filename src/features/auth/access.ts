import { hasPermission, type Permission } from "../../shared/constants/permissions";
import { useSessionStore } from "./session.store";

/** Early, friendly check before calling the API; the server is authoritative. */
export function requirePermission(permission: Permission) {
  const user = useSessionStore.getState().user;
  if (!user || !hasPermission(user, permission)) {
    throw new Error("Ushbu amal uchun ruxsat mavjud emas.");
  }
}
