import { useState } from "react";
import { Link } from "react-router-dom";
import { CirclePause, Flag, Gauge, MapPin, Trophy } from "lucide-react";

import { useApi, type Page } from "../../shared/api/use-api";
import { MetricCard } from "../../shared/components/data-display/metric-card";
import { ProgressBar } from "../../shared/components/data-display/progress-bar";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { ExportButtons } from "../../shared/components/files/export-buttons";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { PageHeader } from "../../shared/components/layout/page-header";
import { ErrorNote, LoadingPanel, Panel, selectClass } from "../../shared/components/layout/panel";
import type { Batch } from "../batches/batch.types";
import { formatDate } from "../tasks/task.constants";
import type { Rating, RatingRow } from "./monitoring.types";

const PLACE_STYLES: Record<number, string> = {
  1: "bg-[#f5ead4] text-[#99712e]",
  2: "bg-[#e8ece8] text-[#52655b]",
  3: "bg-[#f4e4d9] text-[#955c36]",
};

export function RatingPage() {
  const [batch, setBatch] = useState("");
  const batches = useApi<Page<Batch>>("/batches/", { page_size: 100 });
  const { data, error, loading } = useApi<Rating>("/rating/", { batch });
  const selected = batches.data?.results.find((item) => item.id === batch);

  return (
    <section className="space-y-5">
      <PageHeader
        title="Mahallalar reytingi"
        description="Ijro foizi bo'yicha. Foizi teng bo'lsa, oldin yakunlagan mahalla yuqorida turadi."
        actions={
          <ExportButtons
            filename="Mahallalar-reytingi"
            report={{
              title: "Mahallalar reytingi",
              description: selected ? `${selected.number}. ${selected.title}` : "Hamma joriy topshiriqlar",
              columns: ["O'rin", "Mahalla yoki tashkilot", "Ijro foizi", "Topshiriqlar", "Yakunlangan vaqti"],
              rows: (data?.rows ?? []).map((row) => [
                row.place,
                row.name,
                `${row.percent}%`,
                row.tasks,
                row.completed_at ? formatDate(row.completed_at) : "",
              ]),
            }}
          />
        }
      />

      <div className="max-w-2xl">
        <OfficeSelect
          aria-label="Topshiriq"
          value={batch}
          onChange={(event) => setBatch(event.target.value)}
          className={selectClass}
        >
          <option value="">Hamma joriy topshiriqlar (o'rtacha)</option>
          {(batches.data?.results ?? []).map((item) => (
            <option key={item.id} value={item.id}>
              {item.number}. {item.title}
            </option>
          ))}
        </OfficeSelect>
      </div>

      <ErrorNote text={error} />
      {!data ? (
        !error && <LoadingPanel />
      ) : (
        <div className={`space-y-5 transition-opacity ${loading ? "opacity-60" : ""}`}>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard label="O'rtacha ijro" value={`${data.average}%`} icon={Gauge} color="teal" />
            <MetricCard label="Qatnashayotgan mahalla va tashkilotlar" value={data.rows.length} icon={MapPin} color="blue" />
            <MetricCard label="Hali boshlamagan" value={data.not_started} icon={CirclePause} color="red" />
            <MetricCard
              label="Birinchi bo'lib 100%"
              value={data.first?.name ?? "Hali yo'q"}
              description={data.first?.completed_at ? formatDate(data.first.completed_at) : undefined}
              icon={Flag}
              color="gold"
            />
          </div>

          <Panel flush title="Reyting">
            {!data.rows.length ? (
              <EmptyState icon={Trophy} title="Reyting uchun topshiriq yo'q" />
            ) : (
              <ol className="divide-y">
                {data.rows.map((row) => (
                  <li key={row.unit_id}>
                    <Row row={row} />
                  </li>
                ))}
              </ol>
            )}
          </Panel>
        </div>
      )}
    </section>
  );
}

function Row({ row }: { row: RatingRow }) {
  const content = (
    <>
      <span
        className={`flex size-9 shrink-0 items-center justify-center rounded-[12px] text-sm font-semibold tabular-nums ${
          (row.percent > 0 && PLACE_STYLES[row.place]) || "text-muted-foreground"
        }`}
      >
        {row.place}
      </span>
      <span className="min-w-0 flex-1 basis-44">
        <span className="block text-sm font-semibold">{row.name}</span>
        <span className="mt-1 block text-xs text-muted-foreground">
          {row.number || `${row.tasks} ta topshiriq`}
          {row.completed_at && `, yakunlangan: ${formatDate(row.completed_at)}`}
        </span>
      </span>
      <span className="w-full sm:w-72">
        <ProgressBar value={row.percent} label={`${row.name}: ijro foizi`} />
      </span>
    </>
  );
  const style = "flex flex-wrap items-center gap-4 px-5 py-3.5";

  return row.task_id ? (
    <Link to={`/tasks/${row.task_id}`} className={`${style} hover:bg-accent/25`}>
      {content}
    </Link>
  ) : (
    <div className={style}>{content}</div>
  );
}
