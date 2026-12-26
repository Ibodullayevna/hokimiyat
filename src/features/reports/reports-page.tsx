import { useState } from "react";
import { FileChartColumn, LoaderCircle } from "lucide-react";

import { api } from "../../shared/api/client";
import { directions } from "../../shared/api/reference";
import { useAction, useApi, type Page } from "../../shared/api/use-api";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { ExportButtons } from "../../shared/components/files/export-buttons";
import { DateRangeFilter } from "../../shared/components/filters/date-range-filter";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { PageHeader } from "../../shared/components/layout/page-header";
import { ErrorNote, LoadingPanel, Panel, primaryButton, selectClass } from "../../shared/components/layout/panel";
import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import type { ExportReport, ExportTable } from "../../shared/lib/office-export";
import { useSessionStore } from "../auth/session.store";
import type { StatsRow } from "../monitoring/stats.types";
import { formatDate } from "../tasks/task.constants";

type Kind = "DAILY" | "WEEKLY" | "MONTHLY" | "CUSTOM";

interface Report {
  id: string;
  kind: Kind;
  direction_name: string | null;
  start: string;
  end: string;
  narrative: string;
  source: "AI" | "TEMPLATE";
  note: string;
  created_at: string;
  facts: {
    totals: StatsRow;
    created_in_period: number;
    completed_in_period: number;
    rejected_in_period: number;
    waiting_review: number;
    directions: StatsRow[];
    low_mahallas: StatsRow[];
    overdue_tasks: { number: string; title: string; place: string; executor: string; days: number }[];
    most_rejected: { name: string; count: number }[];
  };
}

const KINDS: Record<Kind, string> = {
  DAILY: "Kunlik",
  WEEKLY: "Haftalik",
  MONTHLY: "Oylik",
  CUSTOM: "Tanlangan davr",
};

const day = (value: string) => value.split("-").reverse().join(".");
const heading = (report: Report) =>
  `${KINDS[report.kind]} hisobot: ${day(report.start)}${report.end === report.start ? "" : ` dan ${day(report.end)} gacha`}`;

function keyFigures({ facts }: Report): [string, string | number][] {
  return [
    ["Nazoratdagi majburiyatlar", facts.totals.total],
    ["Bajarilgan", facts.totals.completed],
    ["Bajarilmagan", facts.totals.not_completed],
    ["Muddati o'tgan", facts.totals.overdue],
    ["Tekshiruv kutmoqda", facts.waiting_review],
    ["Davrda berilgan", facts.created_in_period],
    ["Davrda bajarilgan", facts.completed_in_period],
    ["Davrda rad etilgan hisobotlar", facts.rejected_in_period],
    ["Ijro foizi", `${facts.totals.percent}%`],
  ];
}

function tables({ facts }: Report): ExportTable[] {
  const execution = (title: string, subject: string, rows: StatsRow[]): ExportTable => ({
    title,
    columns: [subject, "Jami", "Bajarilgan", "Muddati o'tgan", "Ijro"],
    rows: rows.map((row) => [row.name, row.total, row.completed, row.overdue, row.total ? `${row.percent}%` : "—"]),
  });

  return [
    execution("Yo'nalishlar bo'yicha", "Yo'nalish", facts.directions),
    execution("Ko'rsatkichi past mahallalar", "Mahalla", facts.low_mahallas),
    {
      title: "Muddati o'tgan topshiriqlar",
      columns: ["Raqami", "Topshiriq", "Joy", "Mas'ul", "Kechikish, kun"],
      rows: facts.overdue_tasks.map((item) => [item.number, item.title, item.place, item.executor, item.days]),
    },
    {
      title: "Eng ko'p rad etilganlar",
      columns: ["Topshiriq", "Rad etilgan, marta"],
      rows: facts.most_rejected.map((item) => [item.name, item.count]),
    },
  ].filter((table) => table.rows.length > 0);
}

const exportOf = (report: Report): ExportReport => ({
  title: heading(report),
  description: report.direction_name ?? "Barcha yo'nalishlar",
  paragraphs: report.narrative.split("\n").filter((text) => text.trim()),
  columns: ["Ko'rsatkich", "Qiymat"],
  rows: keyFigures(report),
  sections: tables(report),
});

export function ReportsPage() {
  const user = useSessionStore((state) => state.user);
  const [kind, setKind] = useState<Kind>("WEEKLY");
  const [direction, setDirection] = useState("");
  const [period, setPeriod] = useState({ start: "", end: "" });
  const [selectedId, setSelectedId] = useState("");
  const { data, error: loadError, loading, reload } = useApi<Page<Report>>("/reports/", { page_size: 30 });
  const { busy, error, run } = useAction();

  if (!user) return null;

  const seesAll = hasPermission(user, PERMISSIONS.VIEW_ALL_TASKS);
  const reports = data?.results ?? [];
  const selected = reports.find((item) => item.id === selectedId) ?? reports[0];

  return (
    <section className="space-y-5">
      <PageHeader
        title="Tahliliy hisobotlar"
        description="Raqamlar faqat bazadan olinadi. Hisobotni PDF yoki Excel shaklida yuklab olish mumkin."
      />

      <div className="grid items-center gap-3 rounded-[20px] border bg-card p-4 md:grid-cols-2 xl:grid-cols-4">
        <OfficeSelect
          aria-label="Hisobot davri"
          value={kind}
          onChange={(event) => setKind(event.target.value as Kind)}
          className={selectClass}
        >
          {Object.entries(KINDS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </OfficeSelect>
        {seesAll && (
          <OfficeSelect
            aria-label="Yo'nalish"
            value={direction}
            onChange={(event) => setDirection(event.target.value)}
            className={selectClass}
          >
            <option value="">Barcha yo'nalishlar</option>
            {directions.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </OfficeSelect>
        )}
        {kind === "CUSTOM" && (
          <div className="md:col-span-2">
            <DateRangeFilter
              from={period.start}
              to={period.end}
              onFromChange={(start) => setPeriod((current) => ({ ...current, start }))}
              onToChange={(end) => setPeriod((current) => ({ ...current, end }))}
            />
          </div>
        )}
        <button
          type="button"
          disabled={busy || (kind === "CUSTOM" && (!period.start || !period.end))}
          className={primaryButton}
          onClick={() =>
            void run(async () => {
              const response = await api.post<Report>("/reports/", {
                kind,
                direction: direction || null,
                ...(kind === "CUSTOM" && period),
              });
              setSelectedId(response.data.id);
              reload();
            })
          }
        >
          {busy ? <LoaderCircle size={18} className="animate-spin" /> : <FileChartColumn size={18} />}
          Hisobot tayyorlash
        </button>
      </div>

      <ErrorNote text={error || loadError} />
      {!data && loading && <LoadingPanel />}
      {data && !selected && (
        <Panel flush>
          <EmptyState icon={FileChartColumn} title="Hali hisobot tayyorlanmagan" />
        </Panel>
      )}

      {selected && (
        <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_300px]">
          <Panel
            title={heading(selected)}
            description={selected.direction_name ?? "Barcha yo'nalishlar"}
            actions={<ExportButtons filename={`hisobot-${selected.start}-${selected.end}`} report={exportOf(selected)} />}
          >
            <div className="space-y-6">
              <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                <OfficeBadge variant={selected.source === "AI" ? "info" : "neutral"}>
                  {selected.source === "AI" ? "Matnni AI yozgan" : "Tizim matni"}
                </OfficeBadge>
                {selected.note}
              </div>
              <div className="space-y-3 text-sm leading-7">
                {selected.narrative
                  .split("\n")
                  .filter((text) => text.trim())
                  .map((text, index) => (
                    <p key={index}>{text}</p>
                  ))}
              </div>
              <dl className="grid grid-cols-2 gap-3 lg:grid-cols-3">
                {keyFigures(selected).map(([label, value]) => (
                  <div key={label} className="rounded-[14px] bg-muted p-4">
                    <dt className="text-xs leading-5 text-muted-foreground">{label}</dt>
                    <dd className="mt-1 text-xl font-semibold tabular-nums">{value}</dd>
                  </div>
                ))}
              </dl>
              {tables(selected).map((table) => (
                <div key={table.title}>
                  <h3 className="mb-2 text-sm font-semibold">{table.title}</h3>
                  <div className="overflow-x-auto rounded-[14px] border">
                    <table className="w-full min-w-[520px] text-left text-sm">
                      <thead className="bg-muted text-xs text-muted-foreground">
                        <tr>
                          {table.columns.map((column) => (
                            <th key={column} className="px-4 py-2.5 font-medium">
                              {column}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {table.rows.map((row, index) => (
                          <tr key={index} className="border-t">
                            {row.map((cell, position) => (
                              <td key={position} className="px-4 py-2.5 tabular-nums">
                                {cell}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ))}
            </div>
          </Panel>

          <Panel flush title="Tayyor hisobotlar">
            <ul className="max-h-[640px] divide-y overflow-y-auto">
              {reports.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    aria-current={item.id === selected.id}
                    onClick={() => setSelectedId(item.id)}
                    className={`w-full px-5 py-3.5 text-left text-sm hover:bg-accent/40 ${
                      item.id === selected.id ? "bg-accent" : ""
                    }`}
                  >
                    <span className="block font-medium">{KINDS[item.kind]}</span>
                    <span className="mt-1 block text-xs text-muted-foreground">
                      {day(item.start)} — {day(item.end)}
                    </span>
                    <span className="block text-xs text-muted-foreground">Tayyorlandi: {formatDate(item.created_at)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </Panel>
        </div>
      )}
    </section>
  );
}
