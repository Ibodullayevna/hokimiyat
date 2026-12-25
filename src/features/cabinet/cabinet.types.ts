import { loadReference } from "../../shared/api/reference";

export interface StaffMember {
  id: string;
  full_name: string;
  phone: string;
  position: string;
  role: string;
  role_name: string;
  direction: string | null;
  mahalla: string | null;
  mahalla_name: string | null;
  organization: string | null;
  organization_name: string | null;
  telegram_id: string | null;
  can_execute: boolean;
  active: boolean;
  blocked: boolean;
  last_login: string | null;
}

export interface CabinetUnit {
  id: string;
  name: string;
  kind?: string;
  active: boolean;
  manager?: string | null;
  manager_name?: string | null;
  head?: string | null;
  head_name?: string | null;
  directions: string[];
}

export interface CabinetGroup {
  id: string;
  name: string;
  telegram_id: string;
  mahalla: string | null;
  mahalla_name: string | null;
  organization: string | null;
  organization_name: string | null;
  status: string;
  monitoring: boolean;
  members_count: number;
}

/** Forms elsewhere (new task, filters) use shared lists: refresh them after a change here. */
export function refreshReference() {
  void loadReference(true).catch(() => undefined);
}
