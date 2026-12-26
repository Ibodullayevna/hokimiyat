import { Link, useParams } from "react-router-dom";
import { AlertTriangle, ArrowLeft, CircleCheck, ClipboardList, Eye, Gauge } from "lucide-react";

import type { ApiTask } from "../../shared/api/mappers";
import { useApi } from "../../shared/api/use-api";
import { MetricCard } from "../../shared/components/data-display/metric-card";
import { ProgressBar } from "../../shared/components/data-display/progress-bar";
import { StatusBadge } from "../../shared/components/data-display/status-badge";
import { ExportButtons } from "../../shared/components/files/export-buttons";
import { PageHeader } from "../../shared/components/layout/page-header";
import { ErrorNote, LoadingPanel, Panel } from "../../shared/components/layout/panel";
import { TASK_STATUS_LABELS } from "../../shared/types/domain";
import { formatDate } from "../tasks/task.constants";
import type { Batch } from "./batch.types";

export function BatchDetailPage() {
  const { batchId } = useParams();
  const batch = useApi<Batch>(`/batches/${batchId}/`);
  const tasks = useApi<ApiTask[]>(`/batches/${batchId}/tasks/`);

  if (!batch.data) return batch.error ? <ErrorNote text={batch.error} /> : <LoadingPanel />;

  const { data } = batch;
  const rows = tasks.data ?? [];
  const place = (task: ApiTask) => task.mahalla_name ?? task.organization_name ?? task.executor_name;

  return (
    <section className="space-y-5">
      <Link to="/batches" className="inline-flex min-h-11 items-center gap-2 text-sm text-muted-foreground hover:text-primary">
        <ArrowLeft size={18} />
        Umumiy topshiriqlar
      </Link>
      <PageHeader
        title={data.title}
        description={`${data.number}. ${data.direction_name}. Bergan: ${data.creator_name}. Muddat: ${formatDate(data.due_at)}`}
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <MetricCard label="Bajarilganlar ulushi" value={`${data.percent}%`} icon={Gauge} color="teal" />
        <MetricCard label="Jami" value={data.total} icon={ClipboardList} color="purple" />
        <MetricCard label="Bajarilgan" value={data.completed} icon={CircleCheck} />
        <MetricCard label="Tekshiruvda" value={data.in_review} icon={Eye} color="gold" />
        <MetricCard label="Kechikkan" value={data.overdue} icon={AlertTriangle} color="red" />
      </div>

      <Panel title="Topshiriq matni">
        <p className="text-sm leading-7 whitespace-pre-wrap">{data.description}</p>
      </Panel>

      <ErrorNote text={tasks.error} />
      <Panel
        flush
        title="Mas'ullar bo'yicha holat"
        actions={
          <ExportButtons
            filename={data.number}
            report={{
              title: data.title,
              description: `${data.number}. Muddat: ${formatDate(data.due_at)}`,
              columns: ["Mahalla yoki tashkilot", "Mas'ul", "Holat", "Ijro foizi", "Topshiriq raqami"],
              rows: rows.map((task) => [
                place(task),
                task.executor_name,
                TASK_STATUS_LABELS[task.status],
                `${task.progress_percent}%`,
                task.number,
              ]),
            }}
          />
        }
      >
        <ul className="divide-y">
          {rows.map((task) => (
            <li key={task.id}>
              <Link to={`/tasks/${task.id}`} className="flex flex-wrap items-center gap-4 px-5 py-4 hover:bg-accent/25">
                <span className="min-w-0 flex-1 basis-52">
                  <span className="block text-sm font-semibold">{place(task)}</span>
                  <span className="mt-1 block text-xs text-muted-foreground">
                    {task.executor_name}, {task.number}
                  </span>
                </span>
                {task.is_overdue && <span className="text-xs font-medium text-[#a33e43]">Muddati o'tgan</span>}
                <span className="w-40">
                  <ProgressBar value={task.progress_percent} label={`${place(task)}: ijro foizi`} />
                </span>
                <StatusBadge status={task.status} />
              </Link>
            </li>
          ))}
        </ul>
      </Panel>
    </section>
  );
}
