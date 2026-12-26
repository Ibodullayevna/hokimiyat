import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  ArrowRight,
  Users,
  UserRoundPlus,
  MapPin,
  Send,
  Settings2,
  History,
  ShieldCheck,
  CircleCheck,
  CircleAlert,
  ChevronRight,
  Building2,
  Clock3,
  UserRoundX,
  type LucideIcon,
} from "lucide-react";

import { useAdministrationStore } from "../../administration/stores/administration.store";
import { useRegistrationStore } from "../../users/registration.store";
import { useAuditStore } from "../../audit/audit.store";
import type { Role } from "../../../shared/constants/permissions";
import { useRolesStore } from "../../roles/roles.store";
import { cn } from "../../../shared/lib/utils";

const roleColors: Record<Role, string> = {
  EXECUTOR: "#28796b",
  DEPUTY: "#c5a15d",
  FINAL_SIGNER: "#8975ae",
  MAYOR: "#5488ad",
  ADMIN: "#bc7770",
};

/** For roles created by administrators. */
const customRoleColors = ["#6f9a5b", "#b7794f", "#4f7f9a", "#a5688f", "#7d7a55"];

const shortcuts = [
  {
    title: "Foydalanuvchilar",
    description: "Xodimlar va vakolatlar",
    icon: Users,
    to: "/users",
    style: "bg-[#e3eee8] text-[#216657]",
  },
  {
    title: "Mahallalar",
    description: "Hududlar va mas'ullar",
    icon: MapPin,
    to: "/mahallas",
    style: "bg-[#f4ead5] text-[#906926]",
  },
  {
    title: "Telegram guruhlari",
    description: "Guruhlarni boshqarish",
    icon: Send,
    to: "/groups",
    style: "bg-[#e3edf5] text-[#426e94]",
  },
  {
    title: "Sozlamalar",
    description: "Tizim parametrlarini sozlash",
    icon: Settings2,
    to: "/settings",
    style: "bg-[#eee8f5] text-[#795d98]",
  },
];

interface AttentionItemProps {
  icon: LucideIcon;
  label: string;
  description: string;
  count: number;
  to: string;
  danger?: boolean;
}

function AttentionItem({
  icon: Icon,
  label,
  description,
  count,
  to,
  danger,
}: AttentionItemProps) {
  return (
    <Link
      to={to}
      className="group flex min-h-20 items-center gap-3 rounded-2xl px-3 py-3 transition-colors hover:bg-[#eff2ec] focus-visible:outline-2 focus-visible:outline-primary"
    >
      <div
        className={cn(
          "flex size-11 shrink-0 items-center justify-center rounded-[15px]",
          count === 0
            ? "bg-[#e4efe8] text-[#28745c]"
            : danger
              ? "bg-[#f8e7e4] text-[#ad514d]"
              : "bg-[#f4ead5] text-[#926c2b]",
        )}
      >
        {count === 0 ? <CircleCheck size={20} /> : <Icon size={20} />}
      </div>

      <div className="min-w-0 flex-1">
        <p className="text-sm font-semibold">{label}</p>
        <p className="mt-1 text-xs text-muted-foreground">
          {description}
        </p>
      </div>

      <span
        className={cn(
          "flex min-w-8 items-center justify-center rounded-xl px-2.5 py-1.5 text-sm font-semibold tabular-nums",
          count === 0
            ? "bg-[#e4efe8] text-[#28745c]"
            : danger
              ? "bg-[#f8e7e4] text-[#ad514d]"
              : "bg-[#f4ead5] text-[#926c2b]",
        )}
      >
        {count}
      </span>

      <ChevronRight
        size={16}
        className="shrink-0 text-muted-foreground transition-transform group-hover:translate-x-1"
      />
    </Link>
  );
}

function EmployeeDistribution() {
  const employees = useAdministrationStore((state) => state.employees);
  const roles = useRolesStore((state) => state.roles);

  const [selectedRole, setSelectedRole] = useState<Role | null>(null);

  const total = employees.length;
  const active = employees.filter((item) => item.active).length;

  const distribution = roles.map((item, index) => ({
    role: item.code,
    label: item.name,
    color: roleColors[item.code] ?? customRoleColors[index % customRoleColors.length],
    count: employees.filter((employee) => employee.role === item.code)
      .length,
  }));

  const segments = distribution.map((item, index) => {
    const previous = distribution
      .slice(0, index)
      .reduce((sum, entry) => sum + entry.count, 0);

    const start = total ? (previous / total) * 100 : 0;
    const end = total ? ((previous + item.count) / total) * 100 : 0;

    const color =
      selectedRole && selectedRole !== item.role
        ? "#e2e8e1"
        : item.color;

    return `${color} ${start}% ${end}%`;
  });

  const selected = distribution.find(
    (item) => item.role === selectedRole,
  );

  const rate = total ? Math.round((active / total) * 100) : 0;

  return (
    <section className="min-w-0 rounded-[24px] border bg-card p-5 sm:p-6">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">
            Foydalanuvchilar tarkibi
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Vakolatlar bo'yicha taqsimot
          </p>
        </div>

        <Link
          to="/users"
          aria-label="Foydalanuvchilarni ochish"
          className="flex size-11 shrink-0 items-center justify-center rounded-2xl border text-primary transition-colors hover:bg-primary hover:text-[#faf9f4]"
        >
          <ArrowUpRight size={19} />
        </Link>
      </div>

      <div className="mt-7 flex flex-col items-center justify-evenly gap-6 sm:flex-row xl:flex-col 2xl:flex-row">
        <button
          type="button"
          aria-label="Barcha rollarni ko'rsatish"
          onClick={() => setSelectedRole(null)}
          className="relative flex size-[190px] shrink-0 items-center justify-center rounded-full p-[17px] transition-transform duration-300 hover:scale-[1.025] focus-visible:outline-2 focus-visible:outline-primary"
          style={{
            background: total
              ? `conic-gradient(${segments.join(",")})`
              : "#e2e8e1",
          }}
        >
          <span className="flex size-full flex-col items-center justify-center rounded-full bg-card px-3 text-center">
            <Users size={21} className="mb-2 text-primary" />

            <span className="text-4xl font-semibold tracking-tight tabular-nums">
              {selected?.count ?? total}
            </span>

            <span className="mt-1 text-xs leading-4 text-muted-foreground">
              {selected ? selected.label : "Jami xodimlar"}
            </span>
          </span>
        </button>

        <div className="w-full min-w-0 flex-1 space-y-1">
          {distribution.map((item) => (
            <button
              key={item.role}
              type="button"
              aria-pressed={selectedRole === item.role}
              onClick={() =>
                setSelectedRole(
                  selectedRole === item.role ? null : item.role,
                )
              }
              className={cn(
                "flex min-h-11 w-full items-center gap-3 rounded-xl px-3 text-left text-sm transition-colors",
                selectedRole === item.role
                  ? "bg-[#e6eee8]"
                  : "hover:bg-[#eff2ec]",
              )}
            >
              <span
                className="size-2.5 shrink-0 rounded-full"
                style={{ backgroundColor: item.color }}
              />

              <span className="flex-1">
                {item.label}
              </span>

              <span className="font-semibold tabular-nums">
                {item.count}
              </span>
            </button>
          ))}
        </div>
      </div>

      <div className="mt-6 border-t pt-5">
        <div className="flex items-center justify-between gap-3">
          <span className="text-sm font-medium">
            Faol foydalanuvchilar
          </span>

          <span className="text-lg font-semibold text-primary">
            {rate}%
          </span>
        </div>

        <div
          role="progressbar"
          aria-label="Faol foydalanuvchilar"
          aria-valuenow={rate}
          aria-valuemin={0}
          aria-valuemax={100}
          className="mt-3 h-2.5 overflow-hidden rounded-full bg-[#e7e9e3]"
        >
          <div
            className="h-full rounded-full bg-[#28796b] transition-[width] duration-500"
            style={{ width: `${rate}%` }}
          />
        </div>

        <div className="mt-3 flex justify-between text-xs text-muted-foreground">
          <span>{active} ta faol</span>
          <span>{total - active} ta nofaol</span>
        </div>
      </div>
    </section>
  );
}

function AdministrationActivity() {
  const entries = useAuditStore((state) => state.entries);

  const recentEntries = entries
    .filter((entry) =>
      [
        "USER",
        "GROUP",
        "MAHALLA",
        "DELEGATION",
        "SETTINGS",
        "AUTH",
      ].includes(entry.category),
    )
    .slice(0, 5);

  return (
    <section className="min-w-0 rounded-[24px] border bg-card p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">
            So'nggi harakatlar
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Tizimdagi oxirgi o'zgarishlar
          </p>
        </div>

        <Link
          to="/audit"
          className="inline-flex min-h-11 items-center gap-2 rounded-xl px-3 text-sm font-medium text-primary transition-colors hover:bg-[#e7eee8]"
        >
          Jurnalga o'tish
          <ArrowRight size={16} />
        </Link>
      </div>

      {recentEntries.length === 0 ? (
        <div className="flex min-h-48 flex-col items-center justify-center gap-3 text-center">
          <div className="flex size-14 items-center justify-center rounded-2xl bg-[#e9eee8] text-primary">
            <History size={25} />
          </div>
          <p className="text-sm font-medium">
            Hozircha yangi harakatlar yo'q
          </p>
          <p className="text-xs text-muted-foreground">
            Amal bajarilganda shu yerda ko'rinadi.
          </p>
        </div>
      ) : (
        <div className="mt-5">
          {recentEntries.map((entry, index) => (
            <div
              key={entry.id}
              className="relative flex items-start gap-4 py-3"
            >
              {index < recentEntries.length - 1 && (
                <span className="absolute top-10 bottom-[-13px] left-[17px] w-px bg-[#dce4dc]" />
              )}

              <span className="relative flex size-9 shrink-0 items-center justify-center rounded-full bg-[#e5eee8] text-primary">
                <History size={16} />
              </span>

              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold">
                  {entry.action}
                </p>

                <p className="mt-1 text-xs leading-5 break-words text-muted-foreground">
                  {entry.actor}
                  {entry.description && ` · ${entry.description}`}
                </p>
              </div>

              <time
                dateTime={entry.occurredAt}
                className="shrink-0 text-xs tabular-nums text-muted-foreground"
              >
                {new Date(entry.occurredAt).toLocaleTimeString(
                  "uz-UZ",
                  {
                    hour: "2-digit",
                    minute: "2-digit",
                    timeZone: "Asia/Tashkent",
                  },
                )}
              </time>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

export function AdminDashboard() {
  const { employees, mahallas, groups } = useAdministrationStore();

  const requests = useRegistrationStore((state) => state.requests);

  const pendingRequests = requests.filter(
    (item) => item.status === "PENDING",
  ).length;

  const pendingGroups = groups.filter(
    (item) => item.status === "PENDING",
  ).length;

  const activeMahallas = mahallas.filter((item) => item.active);

  const activeEmployees = new Set(
    employees.filter((item) => item.active).map((item) => item.id),
  );

  const connectedMahallas = new Set(
    groups
      .filter((item) => item.status === "ACTIVE")
      .map((item) => item.mahallaId),
  );

  const withoutManager = activeMahallas.filter(
    (item) => !activeEmployees.has(item.managerId),
  ).length;

  const withoutGroup = activeMahallas.filter(
    (item) => !connectedMahallas.has(item.id),
  ).length;

  const readyMahallas = activeMahallas.filter(
    (item) =>
      activeEmployees.has(item.managerId) &&
      connectedMahallas.has(item.id),
  ).length;

  const issues =
    pendingRequests + pendingGroups + withoutManager + withoutGroup;

  return (
    <div className="space-y-5 pb-2">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="mb-2 flex items-center gap-2 text-xs font-semibold tracking-[0.12em] text-primary uppercase">
            <ShieldCheck size={16} />
            Tizim boshqaruvi
          </div>

          <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
            Administrator kabineti
          </h1>

          <p className="mt-2 text-sm text-muted-foreground">
            Xodimlar, hududlar va tizimdagi o'zgarishlar.
          </p>
        </div>

        <Link
          to="/settings"
          className="inline-flex min-h-11 items-center gap-2 rounded-2xl border bg-card px-4 text-sm font-medium transition-colors hover:bg-[#e6eee8]"
        >
          <Settings2 size={18} className="text-primary" />
          Tizim sozlamalari
        </Link>
      </header>

      <div className="grid min-w-0 gap-5 xl:grid-cols-[1.1fr_1fr]">
        <section className="min-w-0 rounded-[24px] border bg-card p-5 sm:p-6">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold">
                E'tibor talab qilinadi
              </h2>

              <p className="mt-1 text-sm text-muted-foreground">
                Tasdiqlash va biriktirish ishlari
              </p>
            </div>

            <span
              className={cn(
                "flex shrink-0 items-center gap-2 rounded-full px-3 py-2 text-xs font-semibold",
                issues
                  ? "bg-[#f4ead5] text-[#886321]"
                  : "bg-[#e4efe8] text-[#28745c]",
              )}
            >
              {issues ? <CircleAlert size={15} /> : <CircleCheck size={15} />}
              {issues ? `${issues} ta masala` : "Barchasi joyida"}
            </span>
          </div>

          <div className="mt-4 divide-y">
            <AttentionItem
              icon={UserRoundPlus}
              label="Telegram arizalari"
              description="Ro'yxatdan o'tishni kutayotgan xodimlar"
              count={pendingRequests}
              to="/users"
            />

            <AttentionItem
              icon={Clock3}
              label="Tasdiqlanmagan guruhlar"
              description="Administrator qarorini kutmoqda"
              count={pendingGroups}
              to="/groups"
            />

            <AttentionItem
              icon={UserRoundX}
              label="Faol mas'uli yo'q mahallalar"
              description="Mas'ul xodimni biriktirish kerak"
              count={withoutManager}
              to="/mahallas"
              danger
            />

            <AttentionItem
              icon={Send}
              label="Telegram guruhisiz mahallalar"
              description="Faol guruh biriktirilmagan"
              count={withoutGroup}
              to="/mahallas"
              danger
            />
          </div>
        </section>

        <EmployeeDistribution />
      </div>

      <section className="overflow-hidden rounded-[24px] border bg-card">
        <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-5 sm:px-6">
          <div>
            <h2 className="text-lg font-semibold">
              Tezkor boshqaruv
            </h2>

            <p className="mt-1 text-sm text-muted-foreground">
              Kerakli bo'limga bir bosishda o'ting
            </p>
          </div>
        </div>

        <div className="grid gap-3 px-5 pb-5 sm:grid-cols-2 sm:px-6 sm:pb-6 2xl:grid-cols-4">
          {shortcuts.map((item) => {
            const Icon = item.icon;

            return (
              <Link
                key={item.to}
                to={item.to}
                className="group flex min-w-0 items-center gap-3 rounded-[18px] bg-[#f0f2ed] p-4 transition-all duration-200 hover:-translate-y-0.5 hover:bg-[#e8eee7] hover:shadow-sm motion-reduce:transform-none"
              >
                <span
                  className={cn(
                    "flex size-12 shrink-0 items-center justify-center rounded-2xl",
                    item.style,
                  )}
                >
                  <Icon size={22} strokeWidth={1.8} />
                </span>

                <div className="min-w-0 flex-1">
                  <p className="text-sm font-semibold">
                    {item.title}
                  </p>

                  <p className="mt-1 text-xs text-muted-foreground">
                    {item.description}
                  </p>
                </div>

                <ArrowUpRight
                  size={17}
                  className="shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-primary"
                />
              </Link>
            );
          })}
        </div>
      </section>

      <div className="grid min-w-0 gap-5 xl:grid-cols-[1.5fr_1fr]">
        <AdministrationActivity />

        <section className="min-w-0 rounded-[24px] border bg-[#e5ede5] p-5 sm:p-6">
          <div className="flex items-center justify-between">
            <div className="flex size-12 items-center justify-center rounded-2xl bg-[#d2e2d7] text-primary">
              <Building2 size={24} />
            </div>

            <Link
              to="/mahallas"
              aria-label="Mahallalarni boshqarish"
              className="flex size-11 items-center justify-center rounded-2xl border border-[#c6d6ca] text-primary transition-colors hover:bg-[#d5e4d8]"
            >
              <ArrowUpRight size={19} />
            </Link>
          </div>

          <h2 className="mt-5 text-lg font-semibold">
            Mahallalar holati
          </h2>

          <p className="mt-1 text-sm text-muted-foreground">
            Faol mas'ul va Telegram guruhi biriktirilgan
          </p>

          <div className="mt-6 flex items-baseline gap-2">
            <span className="text-4xl font-semibold tracking-tight text-primary">
              {readyMahallas}
            </span>

            <span className="text-lg text-muted-foreground">
              / {activeMahallas.length}
            </span>
          </div>

          <div className="mt-5 flex flex-wrap gap-2">
            {activeMahallas.map((item) => {
              const ready =
                activeEmployees.has(item.managerId) &&
                connectedMahallas.has(item.id);

              return (
                <Link
                  key={item.id}
                  to="/mahallas"
                  className={cn(
                    "inline-flex min-h-11 items-center gap-2 rounded-xl px-3 py-2 text-xs font-medium transition-transform hover:-translate-y-0.5",
                    ready
                      ? "bg-[#d1e4d7] text-[#225c48]"
                      : "bg-[#f5e9cd] text-[#805d20]",
                  )}
                >
                  {ready ? (
                    <CircleCheck size={14} />
                  ) : (
                    <CircleAlert size={14} />
                  )}

                  {item.name}
                </Link>
              );
            })}
          </div>

          <div className="mt-6 flex flex-wrap gap-4 border-t border-[#cbdace] pt-4 text-xs text-muted-foreground">
            <span>{mahallas.length} ta mahalla</span>
            <span>{groups.length} ta Telegram guruhi</span>
          </div>
        </section>
      </div>
    </div>
  );
}
