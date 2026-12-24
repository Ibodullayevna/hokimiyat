import {
  ArrowUpRight,
  BriefcaseBusiness,
  Building2,
  MapPin,
  Send,
  Phone,
  ShieldCheck,
} from "lucide-react";

import { Link } from "react-router-dom";

import type { ManagedEmployee } from "../administration/types/administration.types";

import { ACCESS_LABELS, ACCESS_VARIANTS, employeeAccess } from "./employee-access";
import { useAdministrationStore } from "../administration/stores/administration.store";
import { useSessionStore } from "../auth/session.store";
import { useTaskStore, canViewTask } from "../tasks/task.store";

import { directions } from "../../shared/api/reference";
import { hasAnyPermission, hasPermission, PERMISSIONS, SECTION_ACCESS } from "../../shared/constants/permissions";
import { useRoleName } from "../roles/roles.store";

import { calculateMetrics } from "../analytics/analytics.utils";
import { formatDate } from "../tasks/task.constants";

import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { UserAvatar } from "../../shared/components/data-display/user-avatar";
import { ProgressBar } from "../../shared/components/data-display/progress-bar";
import { StatusBadge } from "../../shared/components/data-display/status-badge";
import { EmptyState } from "../../shared/components/feedback/empty-state";

interface EmployeeProfileProps {
  employee: ManagedEmployee;
  onClose: () => void;
}

export function EmployeeProfile({
  employee,
  onClose,
}: EmployeeProfileProps) {
  const user = useSessionStore((state) => state.user);

  const tasks = useTaskStore((state) => state.tasks);

  const mahallas = useAdministrationStore(
    (state) => state.mahallas,
  );

  const roleName = useRoleName();

  if (!user) return null;

  const admin = hasPermission(user, PERMISSIONS.MANAGE_USERS);
  const showTasks = hasAnyPermission(user, SECTION_ACCESS.tasks);

  const mahalla = mahallas.find(
    (item) => item.id === employee.mahallaId,
  );

  const direction = directions.find(
    (item) => item.id === employee.directionId,
  );

  const related = tasks.filter((task) => {
    if (!canViewTask(task, user)) return false;

    if (employee.role === "EXECUTOR") {
      return task.executorId === employee.id;
    }

    if (employee.role === "DEPUTY") {
      return task.directionId === employee.directionId;
    }

    if (employee.role === "FINAL_SIGNER") {
      return (
        task.status === "FINAL_REVIEW" ||
        task.signatures.some(
          (signature) => signature.signerId === employee.id,
        )
      );
    }

    if (employee.role === "MAYOR") {
      return task.creatorId === employee.id;
    }

    // Custom roles and administrators: anything the employee took part in.
    return (
      task.executorId === employee.id ||
      task.creatorId === employee.id ||
      task.signatures.some((signature) => signature.signerId === employee.id)
    );
  });

  const metrics = calculateMetrics(related);

  const information = [
    {
      icon: BriefcaseBusiness,
      label: "Lavozim",
      value: employee.position,
    },
    {
      icon: Building2,
      label: "Yo'nalish",
      value: direction?.name ?? "—",
    },
    {
      icon: MapPin,
      label: "Mahalla",
      value: mahalla?.name ?? "—",
    },
    {
      icon: Send,
      label: "Telegram",
      value: employee.telegramId ? "Ulangan" : "Ulanmagan",
    },
    ...(admin
      ? [
          {
            icon: Phone,
            label: "Telefon",
            value: employee.phone || "Kiritilmagan",
          },
          {
            icon: ShieldCheck,
            label: "Telegram ID",
            value: employee.telegramId || "Biriktirilmagan",
          },
        ]
      : []),
  ];

  const statistics = [
    {
      label: "Jami",
      value: metrics.total,
      style: "text-[#315e85]",
    },
    {
      label: "Bajarildi",
      value: metrics.completed,
      style: "text-[#287454]",
    },
    {
      label: "Imzoda",
      value: metrics.signing,
      style: "text-[#7954a3]",
    },
    {
      label: "Kechikkan",
      value: metrics.overdue,
      style: "text-[#b44e54]",
    },
  ];

  return (
    <OfficeDialog
      title="Xodim profili"
      wide
      onClose={onClose}
    >
      <div className="space-y-5">
        <div
          className="relative overflow-hidden rounded-[22px] p-6"
          style={{
            background:
              "radial-gradient(circle at 90% 0%,#346a5e,transparent 55%),linear-gradient(135deg,#123934,#194b42)",
          }}
        >
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -right-10 -top-24 size-64 rounded-full border border-[#dfbf80]/15"
          />

          <div
            aria-hidden="true"
            className="pointer-events-none absolute -right-4 -top-16 size-48 rounded-full border border-[#dfbf80]/10"
          />

          <div className="relative flex flex-wrap items-center gap-5">
            <div className="rounded-full border border-white/20 p-1.5">
              <UserAvatar
                name={employee.fullName}
                size="lg"
                active={employee.active}
              />
            </div>

            <div className="min-w-0 flex-1">
              <h3 className="text-xl font-semibold text-[#fcfbf8]">
                {employee.fullName}
              </h3>

              <p className="mt-1.5 text-sm text-[#bcd5cb]">
                {roleName(employee.role)}
              </p>
            </div>

            <OfficeBadge
              dot
              variant={ACCESS_VARIANTS[employeeAccess(employee)]}
            >
              {ACCESS_LABELS[employeeAccess(employee)]}
            </OfficeBadge>
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          {information.map((item) => {
            const Icon = item.icon;

            return (
              <div
                key={item.label}
                className="flex items-center gap-3 rounded-[16px] border bg-card p-4"
              >
                <span className="flex size-10 shrink-0 items-center justify-center rounded-[13px] bg-accent text-primary">
                  <Icon size={19} strokeWidth={1.7} />
                </span>

                <div className="min-w-0">
                  <p className="text-xs text-muted-foreground">
                    {item.label}
                  </p>

                  <p className="mt-1 break-words text-sm font-medium">
                    {item.value}
                  </p>
                </div>
              </div>
            );
          })}
        </div>

        {showTasks && (
          <>
            <div className="rounded-[18px] border p-5">
              <h3 className="mb-5 text-sm font-semibold">
                {employee.role === "DEPUTY"
                  ? "Yo'nalish bo'yicha ijro"
                  : "Bog'liq topshiriqlar"}
              </h3>

              <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                {statistics.map((item) => (
                  <div key={item.label}>
                    <p className="text-xs text-muted-foreground">
                      {item.label}
                    </p>

                    <p
                      className={`mt-1 text-2xl font-semibold tabular-nums ${item.style}`}
                    >
                      {item.value}
                    </p>
                  </div>
                ))}
              </div>

              {metrics.total > 0 && (
                <div className="mt-5 border-t pt-4">
                  <p className="mb-2 text-xs text-muted-foreground">
                    Bajarilish darajasi
                  </p>

                  <ProgressBar value={metrics.completionRate} />
                </div>
              )}
            </div>

            <div>
              <h3 className="mb-3 text-sm font-semibold">
                Topshiriqlar tarixi
              </h3>

              {!related.length ? (
                <EmptyState
                  title="Topshiriqlar mavjud emas"
                  description="Ushbu xodimga bog'langan topshiriq topilmadi."
                />
              ) : (
                <div className="max-h-80 divide-y overflow-auto rounded-[18px] border">
                  {related.map((task) => (
                    <Link
                      key={task.id}
                      to={`/tasks/${task.id}`}
                      className="flex flex-wrap items-center gap-3 p-4 transition-colors hover:bg-accent/40"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="text-xs font-semibold text-primary">
                          {task.number}
                        </p>

                        <p className="mt-1 text-sm font-medium">
                          {task.title}
                        </p>

                        <p className="mt-1 text-xs text-muted-foreground">
                          {formatDate(task.dueAt)}
                        </p>
                      </div>

                      <StatusBadge status={task.status} />

                      <ArrowUpRight
                        size={17}
                        className="text-primary"
                      />
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </OfficeDialog>
  );
}
