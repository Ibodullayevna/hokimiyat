/**
 * Permission codes known to the backend (apps/core/permissions.py). Roles themselves are
 * data: they are loaded from the API (see features/roles/roles.store.ts), and the
 * signed-in user's effective permissions arrive with /auth/me/.
 */
export const PERMISSIONS = {
  VIEW_ALL_TASKS: "VIEW_ALL_TASKS",
  VIEW_DIRECTION_TASKS: "VIEW_DIRECTION_TASKS",
  CREATE_TASK: "CREATE_TASK",
  ACCEPT_TASK: "ACCEPT_TASK",
  SUBMIT_REPORT: "SUBMIT_REPORT",
  COMMENT: "COMMENT",
  CHANGE_DEADLINE: "CHANGE_DEADLINE",
  CANCEL_TASK: "CANCEL_TASK",
  FIRST_SIGN: "FIRST_SIGN",
  FINAL_SIGN: "FINAL_SIGN",
  RETURN_TASK: "RETURN_TASK",
  REQUEST_EXTENSION: "REQUEST_EXTENSION",
  REVIEW_EXTENSION: "REVIEW_EXTENSION",
  APPROVE_EXTENSION: "APPROVE_EXTENSION",
  CLASSIFY_DOCUMENTS: "CLASSIFY_DOCUMENTS",
  VIEW_ANALYTICS: "VIEW_ANALYTICS",
  EXPORT_DATA: "EXPORT_DATA",
  VIEW_AUDIT: "VIEW_AUDIT",
  VIEW_USERS: "VIEW_USERS",
  MANAGE_USERS: "MANAGE_USERS",
  MANAGE_ROLES: "MANAGE_ROLES",
  MANAGE_DELEGATIONS: "MANAGE_DELEGATIONS",
  MANAGE_DIRECTIONS: "MANAGE_DIRECTIONS",
  MANAGE_MAHALLAS: "MANAGE_MAHALLAS",
  MANAGE_GROUPS: "MANAGE_GROUPS",
  MANAGE_SETTINGS: "MANAGE_SETTINGS",
  VIEW_SYSTEM: "VIEW_SYSTEM",
  VIEW_UNIT_TASKS: "VIEW_UNIT_TASKS",
  REVIEW_EVIDENCE: "REVIEW_EVIDENCE",
  MANAGE_CABINET: "MANAGE_CABINET",
  MANAGE_AI: "MANAGE_AI",
} as const;

export type Permission = (typeof PERMISSIONS)[keyof typeof PERMISSIONS];

/** Role code. Built-in: MAYOR, FINAL_SIGNER, DEPUTY, EXECUTOR, ADMIN, SECTOR_HEAD, MAHALLA_HEAD, REVIEWER; others are created by admins. */
export type Role = string;

interface PermissionHolder {
  permissions: readonly string[];
}

export function hasPermission(user: PermissionHolder, permission: Permission): boolean {
  return user.permissions.includes(permission);
}

export function hasAnyPermission(user: PermissionHolder, permissions: readonly Permission[]): boolean {
  return permissions.some((permission) => user.permissions.includes(permission));
}

const P = PERMISSIONS;

/** Any of these makes tasks part of the user's work. */
const TASKS: Permission[] = [
  P.VIEW_ALL_TASKS,
  P.VIEW_DIRECTION_TASKS,
  P.VIEW_UNIT_TASKS,
  P.ACCEPT_TASK,
  P.CREATE_TASK,
];

/** Who may open a section: holders of any listed permission. Used by the router and the sidebar. */
export const SECTION_ACCESS = {
  tasks: TASKS,
  createTask: [P.CREATE_TASK],
  batches: [P.CREATE_TASK, P.VIEW_ALL_TASKS, P.VIEW_DIRECTION_TASKS],
  review: TASKS,
  archive: TASKS,
  monitoring: [P.VIEW_ANALYTICS],
  reports: [P.VIEW_ANALYTICS],
  rating: [P.VIEW_ANALYTICS],
  cabinet: [P.MANAGE_CABINET],
  organizations: [P.MANAGE_MAHALLAS],
  ai: [P.MANAGE_AI],
  documents: TASKS,
  extensions: TASKS,
  approvals: [P.FIRST_SIGN, P.FINAL_SIGN],
  unclassified: [P.CLASSIFY_DOCUMENTS],
  analytics: [P.VIEW_ANALYTICS],
  mahallas: [P.VIEW_USERS, P.MANAGE_MAHALLAS],
  audit: [P.VIEW_AUDIT],
  users: [P.VIEW_USERS, P.MANAGE_USERS, P.MANAGE_DELEGATIONS],
  groups: [P.VIEW_USERS, P.MANAGE_GROUPS],
  directions: [P.MANAGE_DIRECTIONS],
  roles: [P.MANAGE_ROLES],
  settings: [P.MANAGE_SETTINGS],
  system: [P.VIEW_SYSTEM],
} satisfies Record<string, Permission[]>;

/** Mirrors the API rule for GET /users/. */
export const USER_LIST_ACCESS: Permission[] = [
  P.VIEW_USERS,
  P.MANAGE_USERS,
  P.CREATE_TASK,
  P.MANAGE_DELEGATIONS,
  P.MANAGE_DIRECTIONS,
  P.MANAGE_MAHALLAS,
  P.MANAGE_CABINET,
];
