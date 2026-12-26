import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FilePlus2, Layers3 } from "lucide-react";

import { useApi, type Page } from "../../shared/api/use-api";
import { ProgressBar } from "../../shared/components/data-display/progress-bar";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { SearchInput } from "../../shared/components/filters/search-input";
import { PageHeader } from "../../shared/components/layout/page-header";
import { ErrorNote, LoadingPanel, primaryButton } from "../../shared/components/layout/panel";
import { Pagination } from "../../shared/components/navigation/pagination";
import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import { useSessionStore } from "../auth/session.store";
import { formatDate } from "../tasks/task.constants";
import type { Batch } from "./batch.types";

const PAGE_SIZE = 10;

export function BatchesPage() {
  const user = useSessionStore((state) => state.user);
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const { data, error, loading } = useApi<Page<Batch>>("/batches/", {
    search: search.trim(),
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <section className="space-y-5">
      <PageHeader
        title="Umumiy topshiriqlar"
        description="Bir nechta mahalla yoki tashkilotga berilgan topshiriqlar va ularning ijrosi."
        actions={
          user && hasPermission(user, PERMISSIONS.CREATE_TASK) ? (
            <button type="button" onClick={() => navigate("/tasks/new")} className={primaryButton}>
              <FilePlus2 size={18} />
              Yangi topshiriq
            </button>
          ) : undefined
        }
      />
      <SearchInput
        value={search}
        onChange={(value) => {
          setSearch(value);
          setPage(1);
        }}
        placeholder="Raqami yoki nomi..."
      />
      <ErrorNote text={error} />
      {!data && loading && <LoadingPanel />}
      {data && (
        <div className="overflow-hidden rounded-[20px] border bg-card">
          {!data.results.length && <EmptyState icon={Layers3} title="Umumiy topshiriq yo'q" />}
          <div className="divide-y">
            {data.results.map((batch) => (
              <Link
                key={batch.id}
                to={`/batches/${batch.id}`}
                className="grid gap-4 p-5 hover:bg-accent/25 lg:grid-cols-[minmax(0,1fr)_300px]"
              >
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-primary">{batch.number}</p>
                  <p className="mt-1 font-medium">{batch.title}</p>
                  <p className="mt-1 text-xs leading-5 text-muted-foreground">
                    {batch.direction_name}. Muddat: {formatDate(batch.due_at)}
                  </p>
                </div>
                <div className="space-y-2">
                  <ProgressBar value={batch.percent} label={`${batch.number}: ijro`} />
                  <p className="text-xs leading-5 text-muted-foreground">
                    {batch.total} tadan {batch.completed} tasi bajarilgan, {batch.in_review} tasi tekshiruvda
                    {batch.overdue > 0 && (
                      <span className="font-medium text-[#a33e43]">, {batch.overdue} tasi kechikkan</span>
                    )}
                  </p>
                </div>
              </Link>
            ))}
          </div>
          <Pagination total={data.count} page={page} pageSize={PAGE_SIZE} onChange={setPage} />
        </div>
      )}
    </section>
  );
}
