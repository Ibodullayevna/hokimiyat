import type { Role } from "../../../shared/constants/permissions";

export interface ManagedMahalla {
  id: string;
  name: string;
  active: boolean;
  managerId: string;
  createdAt: string;
}

export interface ManagedEmployee {
  id: string;
  fullName: string;
  position: string;
  phone: string;
  telegramId: string;
  directionId: string;
  mahallaId: string;
  organizationId: string;
  role: Role;
  extraPermissions: string[];
  deniedPermissions: string[];
  active: boolean;
  /** Inactive and not blocked: the first SMS or Telegram login activates the employee. */
  blocked: boolean;
}

export interface ManagedGroup {
  id: string;
  name: string;
  telegramId: string;
  directionId: string;
  mahallaId: string;
  status: "ACTIVE" | "PENDING" | "DISABLED";
  monitoring: boolean;
  createdAt: string;
}
