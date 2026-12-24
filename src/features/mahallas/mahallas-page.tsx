import { DistributionPanel } from "../../shared/components/data-display/distribution-panel";
import { hasAnyPermission, hasPermission, PERMISSIONS, SECTION_ACCESS } from "../../shared/constants/permissions";
import { AdminMahallasPage } from "./admin-mahallas-page";
import { useAdministrationStore } from "../administration/stores/administration.store";
import { useState } from "react";
import { Link } from "react-router-dom";

import {
  MapPin,
  ArrowUpRight,
  CircleCheck,
  TriangleAlert,
  Building2,
} from "lucide-react";

import { useSessionStore } from "../auth/session.store";
import { useTaskStore, canViewTask } from "../tasks/task.store";

import {
  formatDate,
} from "../tasks/task.constants";

import {
  calculateMetrics,
  currentMonth,
  tashkentDate,
} from "../analytics/analytics.utils";

import { PageHeader } from "../../shared/components/layout/page-header";
import { MetricCard } from "../../shared/components/data-display/metric-card";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { SearchInput } from "../../shared/components/filters/search-input";
import { ProgressBar } from "../../shared/components/data-display/progress-bar";
import { ExportButtons } from "../../shared/components/files/export-buttons";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { StatusBadge } from "../../shared/components/data-display/status-badge";

const statusConfig = {
  good: {
    label: "Yaxshi",
    variant: "success",
    style: "bg-[#e2f0e7] text-[#287454]",
  },
  warning: {
    label: "Nazoratda",
    variant: "gold",
    style: "bg-[#f5ead4] text-[#99712e]",
  },
  danger: {
    label: "Muammoli",
    variant: "danger",
    style: "bg-[#f9e7e6] text-[#b44e54]",
  },
  empty: {
    label: "Ma'lumot yo'q",
    variant: "neutral",
    style: "bg-muted text-muted-foreground",
  },
} as const;

export function MahallasPage() {
  const sessionUser = useSessionStore((state) => state.user);

  if (sessionUser && hasPermission(sessionUser, PERMISSIONS.MANAGE_MAHALLAS)) {
    return <AdminMahallasPage />;
  }

  return <MahallasMonitoringPage />;
}

function MahallasMonitoringPage() {
  const mahallas = useAdministrationStore((state) => state.mahallas);
  const user = useSessionStore((state) => state.user);
  const tasks = useTaskStore((state) => state.tasks);

  const [search, setSearch] = useState("");
  const [month, setMonth] = useState(currentMonth);
  const [filter, setFilter] = useState("");
  const [selectedId, setSelectedId] = useState("");

  if (!user) return null;

  // Without access to tasks there is nothing to monitor: show the plain list.
  const admin = !hasAnyPermission(user, SECTION_ACCESS.tasks);

  const visible = tasks.filter(
    (task) =>
      canViewTask(task, user) &&
      tashkentDate(task.createdAt).slice(0, 7) === month,
  );

  const rows = mahallas
    .map((mahalla) => {
      const assigned = visible.filter(
        (task) => task.mahallaId === mahalla.id,
      );

      const metrics = calculateMetrics(assigned);

      const status: keyof typeof statusConfig =
        !metrics.total
          ? "empty"
          : metrics.overdue > 0
            ? "danger"
            : metrics.completionRate >= 85
              ? "good"
              : "warning";

      return {
        ...mahalla,
        ...metrics,
        tasks: assigned,
        status,
      };
    })
    .sort(
      (a, b) =>
        Number(b.total > 0) - Number(a.total > 0) ||
        b.completionRate - a.completionRate ||
        a.overdue - b.overdue ||
        a.name.localeCompare(b.name),
    )
    .map((item, index) => ({
      ...item,
      rank: item.total ? index + 1 : null,
    }));

  const filtered = rows.filter(
    (item) =>
      item.name.toLowerCase().includes(search.trim().toLowerCase()) &&
      (!filter || item.status === filter),
  );

  const selected = rows.find((item) => item.id === selectedId);

  return (
    <section className="space-y-5">
      <PageHeader
        title={admin ? "Mahallalar" : "Mahallalar monitoringi"}
        description={
          admin
            ? "Tizimdagi mahallalar ro'yxati."
            : "Oylik ijro ko'rsatkichlari va mahallalar reytingi."
        }
        actions={
          !admin && (
            <ExportButtons
              filename="Mahallalar-reytingi"
              report={{
                title: "Mahallalar reytingi",
                description: `Hisobot oyi: ${month}`,
                columns: [
                  "O'rin",
                  "Mahalla",
                  "Jami",
                  "Bajarildi",
                  "Kechikkan",
                  "Bajarilish",
                  "Holat",
                ],
                rows: filtered.map((item) => [
                  String(item.rank ?? "—"),
                  item.name,
                  String(item.total),
                  String(item.completed),
                  String(item.overdue),
                  item.total
                    ? `${item.completionRate}%`
                    : "—",
                  statusConfig[item.status].label,
                ]),
              }}
            />
          )
        }
      />

      {!admin && (
        <DistributionPanel
          title="Mahallalar holati"
          selected={filter}
          onSelect={setFilter}
          items={[
            {
              key: "good",
              label: "Yaxshi",
              value: rows.filter(
                (item) => item.status === "good",
              ).length,
              color: "#438c70",
              background: "#e3f1e8",
            },
            {
              key: "warning",
              label: "Nazoratda",
              value: rows.filter(
                (item) => item.status === "warning",
              ).length,
              color: "#cfab64",
              background: "#f6ecd6",
            },
            {
              key: "danger",
              label: "Muammoli",
              value: rows.filter(
                (item) => item.status === "danger",
              ).length,
              color: "#c97270",
              background: "#f9e7e6",
            },
            {
              key: "empty",
              label: "Topshiriqsiz",
              value: rows.filter(
                (item) => item.status === "empty",
              ).length,
              color: "#a5b2ab",
              background: "#e9eeea",
            },
          ]}
        />
      )}

      <div className="flex flex-wrap items-center gap-3 rounded-[20px] border bg-card p-4">
        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder="Mahalla nomi bo'yicha qidirish..."
          className="w-full sm:min-w-60 sm:flex-1"
        />

        {!admin && (
          <>
            <input
              type="month"
              aria-label="Hisobot oyi"
              value={month}
              onChange={(event) => {
                setMonth(event.target.value || currentMonth());
              }}
              className="min-h-11 rounded-[14px] border bg-card px-4 text-sm outline-none focus:border-primary"
            />

            <OfficeSelect
              value={filter}
              aria-label="Mahalla holati"
              onChange={(event) => setFilter(event.target.value)}
              className="min-h-11 rounded-lg border bg-card px-3"
            >
              <option value="">Barcha holatlar</option>

              {Object.entries(statusConfig).map(([key, value]) => (
                <option key={key} value={key}>
                  {value.label}
                </option>
              ))}
            </OfficeSelect>
          </>
        )}
      </div>

      {!admin && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold">
            Oylik reyting
          </h2>

          <OfficeBadge variant="gold">
            Demo mezonlari
          </OfficeBadge>
        </div>
      )}

      {!filtered.length ? (
        <div className="rounded-[20px] border bg-card">
          <EmptyState
            icon={MapPin}
            title="Mahalla topilmadi"
            description="Qidiruv yoki filtrlarni o'zgartiring."
          />
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-3">
          {filtered.map((item) => {
            const config = statusConfig[item.status];

            return (
              <article
                key={item.id}
                className="min-w-0 rounded-[20px] border bg-card p-5 transition-all duration-200 hover:border-primary/30 hover:shadow-[0_5px_20px_rgba(23,62,59,0.06)]"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex min-w-0 items-center gap-3">
                    <div className={`flex size-12 shrink-0 items-center justify-center rounded-[16px] ${
                      admin ? "bg-accent text-primary" : config.style
                    }`}>
                      <MapPin size={23} strokeWidth={1.7} />
                    </div>

                    <div className="min-w-0">
                      <h3 className="text-base font-semibold">
                        {item.name}
                      </h3>

                      <p className="mt-1 text-xs text-muted-foreground">
                        Mahalla fuqarolar yig'ini
                      </p>
                    </div>
                  </div>

                  {!admin && (
                    <OfficeBadge dot variant={config.variant}>
                      {config.label}
                    </OfficeBadge>
                  )}
                </div>

                {!admin && (
                  <>
                    <div className="mt-5 grid grid-cols-3 gap-3 rounded-[16px] bg-muted/75 p-4">
                      <div>
                        <p className="text-xs text-muted-foreground">
                          Jami
                        </p>

                        <p className="mt-1 text-xl font-semibold">
                          {item.total}
                        </p>
                      </div>

                      <div>
                        <p className="text-xs text-muted-foreground">
                          Bajarildi
                        </p>

                        <p className="mt-1 text-xl font-semibold text-primary">
                          {item.completed}
                        </p>
                      </div>

                      <div>
                        <p className="text-xs text-muted-foreground">
                          Kechikkan
                        </p>

                        <p className="mt-1 text-xl font-semibold text-destructive">
                          {item.overdue}
                        </p>
                      </div>
                    </div>

                    <div className="mt-5">
                      <div className="mb-2 flex items-center justify-between">
                        <span className="text-xs font-medium text-muted-foreground">
                          Ijro darajasi
                        </span>

                        {item.rank && (
                          <span className="text-xs font-semibold text-primary">
                            {item.rank}-o'rin
                          </span>
                        )}
                      </div>

                      {item.total ? (
                        <ProgressBar value={item.completionRate} />
                      ) : (
                        <p className="text-xs text-muted-foreground">
                          Topshiriq mavjud emas
                        </p>
                      )}
                    </div>

                    <div className="mt-5 flex items-center justify-between border-t pt-4">
                      <span className="text-xs text-muted-foreground">
                        {month}
                      </span>

                      <button
                        type="button"
                        onClick={() => setSelectedId(item.id)}
                        className="inline-flex min-h-10 items-center gap-2 rounded-xl px-3 text-sm font-medium text-primary transition-colors hover:bg-accent"
                      >
                        Batafsil
                        <ArrowUpRight size={16} />
                      </button>
                    </div>
                  </>
                )}
              </article>
            );
          })}
        </div>
      )}

      {selected && !admin && (
        <OfficeDialog
          title={selected.name}
          description="Mahalla bo'yicha topshiriqlar va ijro holati."
          wide
          onClose={() => setSelectedId("")}
        >
          <div className="space-y-5">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <MetricCard
                label="Jami"
                value={selected.total}
                icon={Building2}
                color="blue"
              />

              <MetricCard
                label="Bajarildi"
                value={selected.completed}
                icon={CircleCheck}
                color="green"
              />

              <MetricCard
                label="Kechikkan"
                value={selected.overdue}
                icon={TriangleAlert}
                color="red"
              />
            </div>

            <h3 className="font-semibold">
              Topshiriqlar
            </h3>

            {!selected.tasks.length ? (
              <EmptyState
                title="Topshiriqlar mavjud emas"
              />
            ) : (
              <div className="divide-y overflow-hidden rounded-[16px] border">
                {selected.tasks.map((task) => (
                  <Link
                    key={task.id}
                    to={`/tasks/${task.id}`}
                    className="flex flex-wrap items-center justify-between gap-4 p-4 transition-colors hover:bg-accent/40"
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
                      size={18}
                      className="text-primary"
                    />
                  </Link>
                ))}
              </div>
            )}
          </div>
        </OfficeDialog>
      )}
    </section>
  );
}



