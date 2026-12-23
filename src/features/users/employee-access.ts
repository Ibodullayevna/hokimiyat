import type { ManagedEmployee } from "../administration/types/administration.types";

export type EmployeeAccess = "ACTIVE" | "WAITING" | "BLOCKED";

export const ACCESS_LABELS: Record<EmployeeAccess, string> = {
  ACTIVE: "Faol",
  WAITING: "Kirishi kutilmoqda",
  BLOCKED: "Bloklangan",
};

export const ACCESS_VARIANTS = {
  ACTIVE: "success",
  WAITING: "warning",
  BLOCKED: "neutral",
} as const;

export const ACCESS_HINTS: Record<EmployeeAccess, string> = {
  ACTIVE: "Xodim tizimga kira oladi.",
  WAITING: "Xodim SMS kod yoki Telegram orqali birinchi marta kirganda avtomatik faollashadi.",
  BLOCKED: "Xodim tizimga kira olmaydi.",
};

export function employeeAccess(
  employee: Pick<ManagedEmployee, "active" | "blocked">,
): EmployeeAccess {
  if (employee.active) return "ACTIVE";
  return employee.blocked ? "BLOCKED" : "WAITING";
}
