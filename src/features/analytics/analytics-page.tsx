import { useState } from "react";

import {
  ClipboardList,
  CircleCheck,
  TriangleAlert,
  PenLine,
  ChartNoAxesCombined,
} from "lucide-react";

import { directions } from "../../mocks/data";
import { useSessionStore } from "../auth/session.store";
import { useTaskStore, canViewTask } from "../tasks/task.store";

import { executors, mahallas } from "../tasks/task.constants";

import { TASK_STATUS_LABELS } from "../../shared/types/domain";

import { PageHeader } from "../../shared/components/layout/page-header";
import { MetricCard } from "../../shared/components/data-display/metric-card";
import { ProgressBar } from "../../shared/components/data-display/progress-bar";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { ExportButtons } from "../../shared/components/files/export-buttons";
import { FilterReset } from "../../shared/components/filters/filter-reset";
import { DateRangeFilter } from "../../shared/components/filters/date-range-filter";
import { EmptyState } from "../../shared/components/feedback/empty-state";

import {
  calculateMetrics,
  tashkentDate,
} from "./analytics.utils";

import { WeeklyChart } from "./weekly-chart";

export function AnalyticsPage() {
  const user = useSessionStore((state) => state.user);
  const tasks = useTaskStore((state) => state.tasks);

  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [direction, setDirection] = useState("");
  const [mahalla, setMahalla] = useState("");
  const [status, setStatus] = useState("");
  const [mode, setMode] = useState<"direction" | "executor">(
    "direction",
  );

  if (!user) return null;

  const visible = tasks.filter((task) =>
    canViewTask(task, user),
  );

  const scoped = visible.filter((task) => {
    if (direction && task.directionId !== direction) return false;
    if (mahalla && task.mahallaId !== mahalla) return false;
    if (status && task.status !== status) return false;

    return true;
  });

  const filtered = scoped.filter((task) => {
    const date = tashkentDate(task.createdAt);

    if (from && date < from) return false;
    if (to && date > to) return false;

    return true;
  });

  const metrics = calculateMetrics(filtered);

  const groups =
    mode === "direction"
      ? directions
          .filter((item) =>
            user.role !== "DEPUTY" ||
            item.id === user.directionId,
          )
          .filter((item) => !direction || item.id === direction)
          .map((item) => ({
            id: item.id,
            name: item.name,
            tasks: filtered.filter(
              (task) => task.directionId === item.id,
            ),
          }))
      : executors
          .filter((executor) =>
            visible.some(
              (task) => task.executorId === executor.id,
            ),
          )
          .map((executor) => ({
            id: executor.id,
            name: executor.name,
            tasks: filtered.filter(
              (task) => task.executorId === executor.id,
            ),
          }));

  const rows = groups
    .map((group) => ({
      id: group.id,
      name: group.name,
      ...calculateMetrics(group.tasks),
    }))
    .filter((row) => row.total > 0)
    .sort((a, b) => b.completionRate - a.completionRate);

  function reset() {
    setFrom("");
    setTo("");
    setDirection("");
    setMahalla("");
    setStatus("");
  }

  const selectStyle =
    "min-h-11 min-w-0 rounded-[14px] border bg-card px-3 text-sm";

  const columns = [
    mode === "direction" ? "Yo'nalish" : "Ijrochi",
    "Jami",
    "Bajarildi",
    "Kechikkan",
    "Muddatida",
    "O'rt. kechikish",
    "Qaytarilgan",
    "O'rt. imzo vaqti",
  ];

  return (
    <section className="space-y-5">
      <PageHeader
        title="Tahlil va hisobotlar"
        description="Ijro intizomi va topshiriqlar samaradorligi."
        actions={
          <ExportButtons
            filename="Ijro-intizomi"
            report={{
              title: "Ijro intizomi hisoboti",
              description:
                `Davr: ${from || "Barchasi"} — ${to || "Barchasi"}`,
              columns,
              rows: rows.map((row) => [
                row.name,
                String(row.total),
                String(row.completed),
                String(row.overdue),
                row.onTimeRate === null
                  ? "—"
                  : `${row.onTimeRate}%`,
                `${row.avgDelay} kun`,
                String(row.returned),
                row.avgSigning === null
                  ? "—"
                  : `${row.avgSigning} soat`,
              ]),
            }}
          />
        }
      />

      <div className="flex flex-wrap items-center gap-3 rounded-[20px] border bg-card p-4">
        <DateRangeFilter
          from={from}
          to={to}
          onFromChange={setFrom}
          onToChange={setTo}
        />

        {user.role !== "DEPUTY" && (
          <OfficeSelect
            aria-label="Yo'nalish"
            value={direction}
            onChange={(event) => setDirection(event.target.value)}
            className={selectStyle}
          >
            <option value="">Barcha yo'nalishlar</option>

            {directions.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </OfficeSelect>
        )}

        <OfficeSelect
          aria-label="Mahalla"
          value={mahalla}
          onChange={(event) => setMahalla(event.target.value)}
          className={selectStyle}
        >
          <option value="">Barcha mahallalar</option>

          {mahallas.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </OfficeSelect>

        <OfficeSelect
          aria-label="Holat"
          value={status}
          onChange={(event) => setStatus(event.target.value)}
          className={selectStyle}
        >
          <option value="">Barcha holatlar</option>

          {Object.entries(TASK_STATUS_LABELS).map(
            ([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ),
          )}
        </OfficeSelect>

        <FilterReset onClick={reset} />
      </div>

      <div className="grid grid-cols-2 gap-4 xl:grid-cols-5">
        <MetricCard
          label="Jami topshiriqlar"
          value={metrics.total}
          icon={ClipboardList}
          color="blue"
        />

        <MetricCard
          label="Bajarilgan"
          value={metrics.completed}
          icon={CircleCheck}
          color="green"
        />

        <MetricCard
          label="Imzo jarayonida"
          value={metrics.signing}
          icon={PenLine}
          color="purple"
        />

        <MetricCard
          label="Kechikkan"
          value={metrics.overdue}
          icon={TriangleAlert}
          color="red"
        />

        <MetricCard
          label="Bajarilish darajasi"
          value={metrics.total ? `${metrics.completionRate}%` : "—"}
          icon={ChartNoAxesCombined}
          color="gold"
        />
      </div>

      <div className="grid gap-4 xl:grid-cols-[1.8fr_1fr]">
        <WeeklyChart tasks={scoped} endDate={to || undefined} />

        <div className="rounded-[20px] border bg-card p-5">
          <h2 className="text-base font-semibold">
            Yo'nalishlar bo'yicha ijro
          </h2>

          <p className="mt-1 text-xs text-muted-foreground">
            Bajarilgan topshiriqlar ulushi
          </p>

          <div className="mt-6 space-y-5">
            {directions
              .filter(
                (item) =>
                  user.role !== "DEPUTY" ||
                  item.id === user.directionId,
              )
              .filter(
                (item) => !direction || item.id === direction,
              )
              .map((item) => {
                const data = calculateMetrics(
                  filtered.filter(
                    (task) => task.directionId === item.id,
                  ),
                );

                return (
                  <div key={item.id}>
                    <div className="mb-2 flex items-center justify-between gap-3">
                      <span className="text-sm font-medium">
                        {item.name}
                      </span>

                      <span className="text-xs tabular-nums text-muted-foreground">
                        {data.completed}/{data.total}
                      </span>
                    </div>

                    <ProgressBar value={data.completionRate} />
                  </div>
                );
              })}
          </div>
        </div>
      </div>

      <div className="overflow-hidden rounded-[20px] border bg-card">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b p-5">
          <div>
            <h2 className="text-base font-semibold">
              Ijro intizomi
            </h2>

            <p className="mt-1 text-xs text-muted-foreground">
              Tanlangan davr bo'yicha ko'rsatkichlar
            </p>
          </div>

          <div className="flex gap-1 rounded-[15px] bg-muted p-1">
            {(["direction", "executor"] as const).map((item) => (
              <button
                type="button"
                key={item}
                onClick={() => setMode(item)}
                className={`min-h-10 rounded-xl px-4 text-sm font-medium transition-all ${
                  mode === item
                    ? "bg-card text-primary shadow-sm"
                    : "text-muted-foreground hover:text-primary"
                }`}
              >
                {item === "direction"
                  ? "Yo'nalishlar"
                  : "Ijrochilar"}
              </button>
            ))}
          </div>
        </div>

        {!rows.length ? (
          <EmptyState
            title="Ma'lumot topilmadi"
            description="Tanlangan davr yoki filtrlarni o'zgartiring."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[1020px] text-left text-sm">
              <thead className="bg-muted/70 text-xs text-muted-foreground">
                <tr>
                  {columns.map((column) => (
                    <th
                      key={column}
                      className="whitespace-nowrap px-5 py-4 font-medium"
                    >
                      {column}
                    </th>
                  ))}
                </tr>
              </thead>

              <tbody className="divide-y">
                {rows.map((row) => (
                  <tr
                    key={row.id}
                    className="transition-colors hover:bg-accent/30"
                  >
                    <td className="px-5 py-5 font-medium">
                      {row.name}
                    </td>

                    <td className="px-5 py-5">{row.total}</td>

                    <td className="px-5 py-5 font-medium text-primary">
                      {row.completed}
                    </td>

                    <td className={`px-5 py-5 ${
                      row.overdue
                        ? "font-semibold text-destructive"
                        : "text-muted-foreground"
                    }`}>
                      {row.overdue}
                    </td>

                    <td className="px-5 py-5">
                      {row.onTimeRate === null ? (
                        "—"
                      ) : (
                        <ProgressBar value={row.onTimeRate} />
                      )}
                    </td>

                    <td className="px-5 py-5">
                      {row.avgDelay} kun
                    </td>

                    <td className="px-5 py-5">
                      {row.returned}
                    </td>

                    <td className="px-5 py-5">
                      {row.avgSigning === null
                        ? "—"
                        : `${row.avgSigning} soat`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
