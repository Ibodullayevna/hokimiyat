import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  CircleCheck,
  CircleX,
  ClipboardList,
  Eye,
  FileWarning,
  Gauge,
  Layers,
  ShieldAlert,
  Sparkles,
  Timer,
} from "lucide-react";

import { directions, mahallas } from "../../shared/api/reference";
import { useApi } from "../../shared/api/use-api";
import { MetricCard } from "../../shared/components/data-display/metric-card";
import { DateRangeFilter } from "../../shared/components/filters/date-range-filter";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { PageHeader } from "../../shared/components/layout/page-header";
import { ErrorNote, LoadingPanel, Panel, secondaryButton, selectClass } from "../../shared/components/layout/panel";
import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import { TASK_STATUS_LABELS } from "../../shared/types/domain";
import { useSessionStore } from "../auth/session.store";
import { executors } from "../tasks/task.constants";
import { ExecutionTable } from "./execution-table";
import type { Stats, StatsRow } from "./stats.types";
import { TrendChart, type Interval } from "./trend-chart";

const EMPTY = {
  date_from: "",
  date_to: "",
  direction: "",
  mahalla: "",
  organization: "",
  executor: "",
  status: "",
};

const INTERVALS: [Interval, string][] = [
  ["day", "Kunlik"],
  ["week", "Haftalik"],
  ["month", "Oylik"],
  ["year", "Yillik"],
];

const byName = (a: { name: string }, b: { name: string }) => a.name.localeCompare(b.name);

/** Hokim sees the whole district, a cabinet sees its own numbers: the server limits the data. */
export function MonitoringPage() {
  const user = useSessionStore((state) => state.user);
  const navigate = useNavigate();
  const [filters, setFilters] = useState(EMPTY);
  const [interval, setInterval] = useState<Interval>("week");
  const [organizations, setOrganizations] = useState<StatsRow[]>([]);

  const { data, error, loading } = useApi<Stats>("/stats/", { ...filters, interval });

  if (!user) return null;

  const seesAll = hasPermission(user, PERMISSIONS.VIEW_ALL_TASKS);
  const set = (values: Partial<typeof EMPTY>) => setFilters((current) => ({ ...current, ...values }));
  const filtered = Object.values(filters).some(Boolean);
  // The list comes with the first answer and stays complete while a filter is active.
  if (data && data.by_organization.length > organizations.length) setOrganizations(data.by_organization);

  const period =
    filters.date_from || filters.date_to
      ? `Davr: ${filters.date_from || "boshidan"} — ${filters.date_to || "bugun"}`
      : "Davr: barcha vaqt";

  const select = (name: "direction" | "mahalla" | "organization" | "executor" | "status", label: string, options: [string, string][]) => (
    <OfficeSelect
      aria-label={label}
      value={filters[name]}
      onChange={(event) => set({ [name]: event.target.value })}
      className={selectClass}
    >
      <option value="">{label}</option>
      {options.map(([value, text]) => (
        <option key={value} value={value}>
          {text}
        </option>
      ))}
    </OfficeSelect>
  );

  return (
    <section className="space-y-5">
      <PageHeader
        title={seesAll ? "Hokim nazorat paneli" : "Kabinet ijrosi"}
        description={
          seesAll
            ? "Barcha o'rinbosarlar, mahallalar va tashkilotlar bo'yicha umumiy ijro."
            : "Faqat o'z yo'nalishingiz bo'yicha ko'rsatkichlar."
        }
      />

      <div className="grid grid-cols-2 gap-3 rounded-[20px] border bg-card p-4 xl:grid-cols-4">
        <div className="col-span-2">
          <DateRangeFilter
            from={filters.date_from}
            to={filters.date_to}
            onFromChange={(date_from) => set({ date_from })}
            onToChange={(date_to) => set({ date_to })}
          />
        </div>
        {seesAll && select("direction", "Barcha o'rinbosarlar", directions.map((item) => [item.id, item.name]))}
        {select("mahalla", "Barcha mahallalar", [...mahallas].sort(byName).map((item) => [item.id, item.name]))}
        {select("organization", "Barcha tashkilotlar", organizations.map((item) => [item.id, item.name]))}
        {select(
          "executor",
          "Barcha mas'ullar",
          executors
            .filter((item) => !filters.direction || item.directionId === filters.direction)
            .sort(byName)
            .map((item) => [item.id, item.name]),
        )}
        {select("status", "Barcha holatlar", [["OVERDUE", "Muddati o'tgan"], ...Object.entries(TASK_STATUS_LABELS)])}
        {filtered && (
          <button type="button" onClick={() => setFilters(EMPTY)} className={secondaryButton}>
            Filtrlarni tozalash
          </button>
        )}
      </div>

      <ErrorNote text={error} />

      {!data ? (
        !error && <LoadingPanel />
      ) : (
        <div className={`space-y-5 transition-opacity ${loading ? "opacity-60" : ""}`} aria-busy={loading}>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 2xl:grid-cols-6">
            <MetricCard
              label="Ijro foizi"
              value={`${data.totals.percent}%`}
              icon={Gauge}
              color="teal"
              description={`${data.totals.completed} / ${data.totals.total} majburiyat`}
            />
            <MetricCard
              label="Topshiriqlar"
              value={data.totals.orders}
              icon={ClipboardList}
              color="purple"
              description={`${data.totals.total} ta majburiyat`}
            />
            <MetricCard label="Bajarilgan" value={data.totals.completed} icon={CircleCheck} color="green" />
            <MetricCard label="Bajarilmagan" value={data.totals.not_completed} icon={Layers} color="gold" />
            <MetricCard
              label="Jarayonda"
              value={data.totals.in_progress + data.totals.new}
              icon={Timer}
              color="blue"
              description={`${data.totals.new} tasi hali qabul qilinmagan`}
            />
            <MetricCard
              label="Muddati o'tgan"
              value={data.totals.overdue}
              icon={AlertTriangle}
              color="red"
              onClick={() => navigate("/tasks?filter=overdue")}
            />
          </div>

          <Panel title="Hisobotlarni tekshirish" description={`Jami ${data.reviews.reports} ta hisobot yuborilgan.`}>
            <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 2xl:grid-cols-6">
              <MetricCard label="AI tasdiqlagan" value={data.reviews.ai_approved} icon={Sparkles} color="green" />
              <MetricCard label="AI rad etgan" value={data.reviews.ai_rejected} icon={CircleX} color="red" />
              <MetricCard
                label="Hozir qo'lda tekshiruvda"
                value={data.totals.manual_review}
                icon={Eye}
                color="gold"
                onClick={() => navigate("/ai-review?status=MANUAL_REVIEW")}
              />
              <MetricCard
                label="Xodim hal qilgan"
                value={data.reviews.human_approved + data.reviews.human_rejected}
                icon={CircleCheck}
                color="teal"
                description={`${data.reviews.human_approved} tasdiq, ${data.reviews.human_rejected} rad`}
              />
              <MetricCard
                label="Noto'g'ri yuborilgan"
                value={data.reviews.wrong_reports}
                icon={FileWarning}
                color="red"
                onClick={() => navigate("/ai-review?status=REJECTED")}
              />
              <MetricCard
                label="Shubhali fayllar"
                value={data.reviews.suspicious_files}
                icon={ShieldAlert}
                color="purple"
                onClick={() => navigate("/ai-review?suspicious=true")}
              />
            </div>
          </Panel>

          <Panel
            title="Ijro dinamikasi"
            actions={
              <div className="flex flex-wrap gap-1 rounded-[14px] bg-muted p-1">
                {INTERVALS.map(([value, text]) => (
                  <button
                    key={value}
                    type="button"
                    aria-pressed={interval === value}
                    onClick={() => setInterval(value)}
                    className={`min-h-9 rounded-[11px] px-3 text-xs font-medium ${
                      interval === value ? "bg-card text-primary shadow-sm" : "text-muted-foreground"
                    }`}
                  >
                    {text}
                  </button>
                ))}
              </div>
            }
          >
            <TrendChart points={data.trend} interval={interval} />
          </Panel>

          {(seesAll || data.by_direction.length > 1) && (
            <ExecutionTable
              title="O'rinbosarlar kabineti bo'yicha ijro"
              subject="Yo'nalish"
              rows={data.by_direction}
              period={period}
              onSelect={(row) => set({ direction: row.id })}
            />
          )}
          <ExecutionTable
            title="Mahallalar bo'yicha ijro"
            subject="Mahalla"
            rows={data.by_mahalla}
            period={period}
            onSelect={(row) => set({ mahalla: row.id })}
          />
          {data.by_organization.length > 0 && (
            <ExecutionTable
              title="Tashkilotlar bo'yicha ijro"
              subject="Tashkilot"
              rows={data.by_organization}
              period={period}
              onSelect={(row) => set({ organization: row.id })}
            />
          )}
          <ExecutionTable title="Mas'ullar bo'yicha ijro" subject="Mas'ul xodim" rows={data.by_executor} period={period} />
        </div>
      )}
    </section>
  );
}
