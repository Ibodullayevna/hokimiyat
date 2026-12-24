import { useState } from "react";
import { ChartNoAxesColumn } from "lucide-react";

import { ProgressBar } from "../../shared/components/data-display/progress-bar";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { ExportButtons } from "../../shared/components/files/export-buttons";
import { SearchInput } from "../../shared/components/filters/search-input";
import { Panel } from "../../shared/components/layout/panel";
import { Pagination } from "../../shared/components/navigation/pagination";
import type { StatsRow } from "./stats.types";

interface ExecutionTableProps {
  title: string;
  /** Heading of the first column, e.g. "Mahalla". */
  subject: string;
  rows: StatsRow[];
  period?: string;
  onSelect?: (row: StatsRow) => void;
}

const PAGE_SIZE = 10;

/** One row per mahalla, organization, cabinet or person. Percent = completed / all × 100. */
export function ExecutionTable({ title, subject, rows, period, onSelect }: ExecutionTableProps) {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);

  const filtered = rows.filter((row) => row.name.toLowerCase().includes(search.trim().toLowerCase()));
  const current = Math.min(page, Math.max(1, Math.ceil(filtered.length / PAGE_SIZE)));
  const visible = filtered.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE);

  return (
    <Panel
      flush
      title={title}
      description="Tekshiruvdagi va rad etilgan hisobotlar bajarilgan hisoblanmaydi."
      actions={
        <ExportButtons
          filename={title.replace(/\s+/g, "-")}
          report={{
            title,
            description: period,
            columns: [subject, "Jami", "Bajarilgan", "Bajarilmagan", "Tekshiruvda", "Muddati o'tgan", "Ijro"],
            rows: filtered.map((row) => [
              row.name,
              row.total,
              row.completed,
              row.not_completed,
              row.in_review,
              row.overdue,
              row.total ? `${row.percent}%` : "—",
            ]),
          }}
        />
      }
    >
      {rows.length > PAGE_SIZE && (
        <div className="border-b p-4">
          <SearchInput
            value={search}
            onChange={(value) => {
              setSearch(value);
              setPage(1);
            }}
            placeholder={`${subject} nomini qidirish...`}
          />
        </div>
      )}

      {!visible.length ? (
        <EmptyState icon={ChartNoAxesColumn} title="Ma'lumot yo'q" />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead className="text-xs text-muted-foreground">
              <tr>
                <th className="px-5 py-3 font-medium">{subject}</th>
                <th className="px-3 py-3 text-right font-medium">Jami</th>
                <th className="px-3 py-3 text-right font-medium">Bajarilgan</th>
                <th className="px-3 py-3 text-right font-medium">Bajarilmagan</th>
                <th className="px-3 py-3 text-right font-medium">Tekshiruvda</th>
                <th className="px-3 py-3 text-right font-medium">Muddati o'tgan</th>
                <th className="w-52 px-5 py-3 font-medium">Ijro</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((row) => (
                <tr key={row.id} className="border-t hover:bg-accent/25">
                  <td className="px-5 py-3.5">
                    {onSelect ? (
                      <button
                        type="button"
                        onClick={() => onSelect(row)}
                        className="text-left font-medium text-primary hover:underline"
                      >
                        {row.name}
                      </button>
                    ) : (
                      <span className="font-medium">{row.name}</span>
                    )}
                    {row.deputy && <p className="mt-0.5 text-xs text-muted-foreground">{row.deputy}</p>}
                  </td>
                  <td className="px-3 py-3.5 text-right tabular-nums">{row.total}</td>
                  <td className="px-3 py-3.5 text-right tabular-nums">{row.completed}</td>
                  <td className="px-3 py-3.5 text-right tabular-nums">{row.not_completed}</td>
                  <td className="px-3 py-3.5 text-right tabular-nums">{row.in_review}</td>
                  <td
                    className={`px-3 py-3.5 text-right tabular-nums ${row.overdue ? "font-semibold text-[#a33e43]" : ""}`}
                  >
                    {row.overdue}
                  </td>
                  <td className="px-5 py-3.5">
                    {row.total ? (
                      <ProgressBar value={row.percent} label={`${row.name}: ijro`} />
                    ) : (
                      <span className="text-xs text-muted-foreground">Topshiriq berilmagan</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Pagination total={filtered.length} page={current} pageSize={PAGE_SIZE} onChange={setPage} />
    </Panel>
  );
}
