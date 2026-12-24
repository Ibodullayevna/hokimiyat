import { Upload } from "lucide-react";
import { EmployeeImport } from "./employee-import";
import { TelegramRequests } from "./telegram-requests";
import { ACCESS_LABELS, ACCESS_VARIANTS, employeeAccess } from "./employee-access";
import { useRegistrationStore } from "./registration.store";
import { EmployeeProfile } from "./employee-profile";
import { useState } from "react";
import {
  Pencil,
  Plus,
  ShieldCheck,
  Users,
  Send,
  UserRoundCheck,
  ArrowRight,
} from "lucide-react";

import { useSessionStore } from "../auth/session.store";
import { useAdministrationStore } from "../administration/stores/administration.store";
import { useDelegationStore } from "../delegations/delegation.store";

import type { ManagedEmployee } from "../administration/types/administration.types";

import { useRoleName, useRolesStore } from "../roles/roles.store";
import { EmployeeDialog } from "./employee-dialog";
import { DelegationDialog } from "../delegations/delegation-dialog";

import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";

import { PageHeader } from "../../shared/components/layout/page-header";
import { SearchInput } from "../../shared/components/filters/search-input";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { UserAvatar } from "../../shared/components/data-display/user-avatar";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { ExportButtons } from "../../shared/components/files/export-buttons";
import { Pagination } from "../../shared/components/navigation/pagination";
import { OfficeTooltip } from "../../shared/components/overlays/office-tooltip";
import { tashkentDate } from "../analytics/analytics.utils";

export function UsersPage() {
  const user = useSessionStore((state) => state.user);

  const { employees, mahallas } = useAdministrationStore();
  const { items, revoke } = useDelegationStore();

  const [search, setSearch] = useState("");
  const [role, setRole] = useState("");
  const [tab, setTab] = useState("all");
  const [page, setPage] = useState(1);
  const [dialog, setDialog] = useState(false);

  const [profile, setProfile] =
    useState<ManagedEmployee | null>(null);
  const [delegation, setDelegation] = useState(false);
  const [importOpen, setImportOpen] = useState(false);

  const roles = useRolesStore((state) => state.roles);
  const roleName = useRoleName();

  const registrations = useRegistrationStore(
    (state) => state.requests,
  );

  const [selected, setSelected] =
    useState<ManagedEmployee | undefined>();

  if (!user) return null;

  const admin = hasPermission(user, PERMISSIONS.MANAGE_USERS);
  const delegates = hasPermission(user, PERMISSIONS.MANAGE_DELEGATIONS);
  const mayor = user.role === "MAYOR";
  const today = tashkentDate(new Date());

  const filtered = employees.filter((employee) => {
    const text = [
      employee.fullName,
      employee.position,
      admin ? employee.phone : "",
    ].join(" ").toLowerCase();

    if (!text.includes(search.trim().toLowerCase())) return false;
    if (role && employee.role !== role) return false;
    if (tab === "active" && !employee.active) return false;
    if (tab === "waiting" && employeeAccess(employee) !== "WAITING") return false;
    if (tab === "blocked" && employeeAccess(employee) !== "BLOCKED") return false;
    if (tab === "pending" && employee.telegramId) return false;

    return true;
  });

  const pageSize = 10;

  const current = Math.min(
    page,
    Math.max(1, Math.ceil(filtered.length / pageSize)),
  );

  const rows = filtered.slice(
    (current - 1) * pageSize,
    current * pageSize,
  );

  const tabs = [
    ...(admin
      ? [
          {
            key: "telegram",
            label: "Telegram arizalari",
            count: registrations.filter(
              (item) => item.status === "PENDING",
            ).length,
          },
        ]
      : []),
    { key: "all", label: "Barchasi", count: employees.length },

    {
      key: "active",
      label: "Faol",
      count: employees.filter((item) => item.active).length,
    },

    {
      key: "pending",
      label: "Telegram ulanmagan",
      count: employees.filter((item) => !item.telegramId).length,
    },

    {
      key: "waiting",
      label: ACCESS_LABELS.WAITING,
      count: employees.filter((item) => employeeAccess(item) === "WAITING").length,
    },

    {
      key: "blocked",
      label: ACCESS_LABELS.BLOCKED,
      count: employees.filter((item) => employeeAccess(item) === "BLOCKED").length,
    },

    {
      key: "delegations",
      label: "Vaqtinchalik vakolatlar",
      count: items.length,
    },
  ];

  const primary =
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] bg-primary px-5 text-sm font-medium text-white transition-all hover:bg-primary/90 active:scale-[0.98]";

  return (
    <section className="space-y-5">
      <PageHeader
        title={mayor ? "Xodimlar faoliyati" : "Foydalanuvchilar"}
        description={
          mayor
            ? "Xodimlar, yo'nalishlar va ijro ko'rsatkichlari."
            : "Xodimlar, tizim rollari va vaqtinchalik vakolatlar."
        }
        actions={
          <>
            {admin && (
              <button
                type="button"
                onClick={() => setImportOpen(true)}
                className="inline-flex min-h-11 items-center gap-2 rounded-[14px] border border-[#c9dfd1] bg-[#e8f3eb] px-4 text-sm font-medium text-[#287454] transition-colors hover:bg-[#dceee2]"
              >
                <Upload size={17} />
                Excel import
              </button>
            )}

            {delegates && (
              <button
                onClick={() => setDelegation(true)}
                className="inline-flex min-h-11 items-center gap-2 rounded-[14px] border bg-card px-4 text-sm font-medium text-primary hover:bg-accent"
              >
                <ShieldCheck size={18} />
                Vakolat berish
              </button>
            )}

            {admin && (
              <button
                className={primary}
                onClick={() => {
                  setSelected(undefined);
                  setDialog(true);
                }}
              >
                <Plus size={18} />
                Xodim qo'shish
              </button>
            )}
          </>
        }
      />

      <div className="flex flex-wrap items-center gap-5 rounded-[22px] bg-[#173e3b] p-5 text-[#f8f7ef] md:px-7">
        <div className="flex size-14 items-center justify-center rounded-[18px] border border-white/15 bg-white/10 text-[#dfbf80]">
          <Users size={27} strokeWidth={1.7} />
        </div>

        <div>
          <p className="text-xs text-[#bcd5cb]">Jami xodimlar</p>
          <p className="mt-1 text-3xl font-semibold">
            {employees.length}
          </p>
        </div>

        <div className="hidden h-12 border-l border-white/15 md:block" />

        <div className="flex flex-wrap gap-6 md:gap-10">
          <div>
            <p className="flex items-center gap-2 text-xs text-[#bcd5cb]">
              <UserRoundCheck size={15} />
              Faol xodimlar
            </p>
            <p className="mt-1 text-xl font-semibold">
              {employees.filter((item) => item.active).length}
            </p>
          </div>

          <div>
            <p className="flex items-center gap-2 text-xs text-[#bcd5cb]">
              <Send size={15} />
              Telegram ulangan
            </p>
            <p className="mt-1 text-xl font-semibold">
              {employees.filter((item) => item.telegramId).length}
            </p>
          </div>
        </div>

        {!admin && (
          <span className="ml-auto rounded-full bg-white/10 px-4 py-2 text-xs text-[#e5ca93]">
            Faqat ko'rish rejimi
          </span>
        )}
      </div>

      <div className="overflow-hidden rounded-[20px] border bg-card">
        <div className="flex gap-1 overflow-x-auto border-b px-4 pt-2">
          {tabs.map((item) => (
            <button
              key={item.key}
              onClick={() => {
                setTab(item.key);
                setPage(1);
              }}
              className={`flex min-h-12 shrink-0 items-center gap-2 border-b-2 px-4 text-sm font-medium ${
                tab === item.key
                  ? "border-primary text-primary"
                  : "border-transparent text-muted-foreground"
              }`}
            >
              {item.label}

              <span className="rounded-full bg-muted px-2 py-0.5 text-xs">
                {item.count}
              </span>
            </button>
          ))}
        </div>

        {tab === "telegram" && admin ? (
          <TelegramRequests />
        ) : tab === "delegations" ? (
          !items.length ? (
            <EmptyState
              icon={ShieldCheck}
              title="Vaqtinchalik vakolatlar mavjud emas"
              description="Belgilangan imzolovchilar shu yerda ko'rinadi."
            />
          ) : (
            <div className="divide-y">
              {items.map((item) => {
                const owner = employees.find(
                  (entry) => entry.id === item.ownerId,
                );

                const substitute = employees.find(
                  (entry) => entry.id === item.substituteId,
                );

                const active =
                  !item.revokedAt &&
                  item.start <= today &&
                  item.end >= today;

                return (
                  <article
                    key={item.id}
                    className="flex flex-wrap items-center justify-between gap-5 p-5"
                  >
                    <div>
                      <div className="flex flex-wrap items-center gap-3 text-sm font-semibold">
                        {owner?.fullName}
                        <ArrowRight size={17} className="text-primary" />
                        {substitute?.fullName}
                      </div>

                      <p className="mt-2 text-xs text-muted-foreground">
                        {item.start} — {item.end}
                      </p>

                      <p className="mt-2 text-sm">{item.reason}</p>
                    </div>

                    <OfficeBadge variant={active ? "success" : "neutral"}>
                      {item.revokedAt
                        ? "Bekor qilingan"
                        : active
                          ? "Faol"
                          : item.start > today
                            ? "Rejalashtirilgan"
                            : "Tugagan"}
                    </OfficeBadge>

                    {delegates && !item.revokedAt && item.end >= today && (
                      <button
                        onClick={() => {
                          revoke(item.id).catch((error: unknown) =>
                            window.alert(error instanceof Error ? error.message : "Xatolik."),
                          );
                        }}
                        className="min-h-11 rounded-lg border px-4 text-sm text-destructive hover:bg-[#f9e7e6]"
                      >
                        Bekor qilish
                      </button>
                    )}
                  </article>
                );
              })}
            </div>
          )
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-3 p-4">
              <SearchInput
                value={search}
                placeholder="F.I.Sh., lavozim yoki telefon..."
                className="w-full sm:min-w-56 sm:flex-1"
                onChange={(value) => {
                  setSearch(value);
                  setPage(1);
                }}
              />

              <OfficeSelect
                aria-label="Rol"
                value={role}
                onChange={(event) => {
                  setRole(event.target.value);
                  setPage(1);
                }}
                className="min-h-11 rounded-lg border bg-card px-3"
              >
                <option value="">Barcha rollar</option>

                {roles.map((item) => (
                  <option key={item.code} value={item.code}>
                    {item.name}
                  </option>
                ))}
              </OfficeSelect>

              <ExportButtons
                filename="Xodimlar"
                report={{
                  title: "Foydalanuvchilar ro'yxati",
                  columns: ["F.I.Sh.", "Lavozim", "Rol", "Holat"],
                  rows: filtered.map((employee) => [
                    employee.fullName,
                    employee.position,
                    roleName(employee.role),
                    ACCESS_LABELS[employeeAccess(employee)],
                  ]),
                }}
              />
            </div>

            {!rows.length ? (
              <EmptyState
                icon={Users}
                title="Xodim topilmadi"
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[970px] text-left text-sm">
                  <thead className="border-y bg-muted/70 text-xs text-muted-foreground">
                    <tr>
                      {[
                        "Xodim",
                        "Tizimdagi rol",
                        "Mahalla",
                        "Telegram",
                        "Holat",
                        ...(admin ? ["Amallar"] : []),
                      ].map((label) => (
                        <th
                          key={label}
                          className="px-5 py-4 font-medium"
                        >
                          {label}
                        </th>
                      ))}
                    </tr>
                  </thead>

                  <tbody className="divide-y">
                    {rows.map((employee) => (
                      <tr
                        key={employee.id}
                        className="transition-colors hover:bg-accent/30"
                      >
                        <td className="px-5 py-4">
                          <div className="flex items-center gap-3">
                            <button
                              type="button"
                              aria-label={`${employee.fullName} profilini ko'rish`}
                              onClick={() => setProfile(employee)}
                              className="shrink-0 rounded-full transition-transform duration-200 hover:scale-105"
                            >
                              <UserAvatar
                                name={employee.fullName}
                                active={employee.active}
                              />
                            </button>

                            <div>
                              <button
                                type="button"
                                onClick={() => setProfile(employee)}
                                className="text-left font-semibold transition-colors hover:text-primary hover:underline"
                              >
                                {employee.fullName}
                              </button>

                              <p className="mt-1 text-xs text-muted-foreground">
                                {employee.position}
                              </p>

                              {admin && employee.phone && (
                                <p className="mt-1 text-xs text-muted-foreground">
                                  {employee.phone}
                                </p>
                              )}
                            </div>
                          </div>
                        </td>

                        <td className="px-5 py-4">
                          <OfficeBadge
                            variant={
                              employee.role === "MAYOR"
                                ? "gold"
                                : employee.role === "ADMIN"
                                  ? "purple"
                                  : employee.role === "EXECUTOR"
                                    ? "neutral"
                                    : "info"
                            }
                          >
                            {roleName(employee.role)}
                          </OfficeBadge>

                          {employee.extraPermissions.length + employee.deniedPermissions.length > 0 && (
                            <p className="mt-1.5 text-xs text-muted-foreground">
                              Shaxsiy ruxsatlar:
                              {employee.extraPermissions.length > 0 && ` +${employee.extraPermissions.length}`}
                              {employee.deniedPermissions.length > 0 && ` −${employee.deniedPermissions.length}`}
                            </p>
                          )}
                        </td>

                        <td className="px-5 py-4 text-muted-foreground">
                          {mahallas.find(
                            (item) => item.id === employee.mahallaId,
                          )?.name ?? "—"}
                        </td>

                        <td className="px-5 py-4">
                          <OfficeBadge
                            variant={employee.telegramId ? "info" : "warning"}
                          >
                            <Send size={13} />
                            {employee.telegramId
                              ? "Ulangan"
                              : "Ulanmagan"}
                          </OfficeBadge>
                        </td>

                        <td className="px-5 py-4">
                          <OfficeBadge
                            dot
                            variant={ACCESS_VARIANTS[employeeAccess(employee)]}
                          >
                            {ACCESS_LABELS[employeeAccess(employee)]}
                          </OfficeBadge>
                        </td>

                        {admin && (
                          <td className="px-5 py-4">
                            <OfficeTooltip label="Tahrirlash">
                              <button
                                aria-label="Xodimni tahrirlash"
                                onClick={() => {
                                  setSelected(employee);
                                  setDialog(true);
                                }}
                                className="flex size-11 items-center justify-center rounded-[14px] border text-primary transition-colors hover:bg-accent"
                              >
                                <Pencil size={17} />
                              </button>
                            </OfficeTooltip>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <Pagination
              page={current}
              total={filtered.length}
              pageSize={pageSize}
              onChange={setPage}
            />
          </>
        )}
      </div>

      {profile && (
        <EmployeeProfile
          employee={profile}
          onClose={() => setProfile(null)}
        />
      )}
      {importOpen && admin && (
        <EmployeeImport
          onClose={() => setImportOpen(false)}
        />
      )}

      {dialog && admin && (
        <EmployeeDialog
          employee={selected}
          onClose={() => setDialog(false)}
        />
      )}

      {delegation && delegates && (
        <DelegationDialog
          onClose={() => setDelegation(false)}
        />
      )}
    </section>
  );
}


