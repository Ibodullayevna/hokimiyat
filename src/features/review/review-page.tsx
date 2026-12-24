import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowUpRight, SearchCheck } from "lucide-react";

import type { ApiTask } from "../../shared/api/mappers";
import { useApi, type Page } from "../../shared/api/use-api";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { SearchInput } from "../../shared/components/filters/search-input";
import { PageHeader } from "../../shared/components/layout/page-header";
import { ErrorNote, LoadingPanel, secondaryButton, Tabs } from "../../shared/components/layout/panel";
import { Pagination } from "../../shared/components/navigation/pagination";
import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import type { Submission } from "../../shared/types/domain";
import { useSessionStore } from "../auth/session.store";
import { useTaskStore } from "../tasks/task.store";
import { SubmissionBadge, SubmissionCard } from "./submission-card";

type ReviewItem = Submission & {
  task: Pick<ApiTask, "id" | "number" | "title" | "mahalla_name" | "organization_name" | "executor_name" | "direction_name">;
  can_review: boolean;
};

type Filter = "queue" | "all" | "MANUAL_REVIEW" | "APPROVED" | "REJECTED" | "suspicious";

const PAGE_SIZE = 10;

export function ReviewPage() {
  const user = useSessionStore((state) => state.user);
  const refreshTask = useTaskStore((state) => state.refreshTask);
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [openId, setOpenId] = useState("");

  const reviewer = Boolean(user && hasPermission(user, PERMISSIONS.REVIEW_EVIDENCE));
  const filter = (params.get("suspicious") ? "suspicious" : params.get("status") ?? (reviewer ? "queue" : "all")) as Filter;

  const query = {
    page,
    page_size: PAGE_SIZE,
    search: search.trim(),
    ...(filter === "queue" && { queue: true }),
    ...(filter === "suspicious" && { suspicious: true }),
    ...(["MANUAL_REVIEW", "APPROVED", "REJECTED"].includes(filter) && { status: filter }),
  };
  const { data, error, loading, reload } = useApi<Page<ReviewItem>>("/submissions/", query);

  return (
    <section className="space-y-5">
      <PageHeader
        title="AI natijalari va tekshiruv"
        description="Yuborilgan hisobotlar, AI xulosasi va tekshiruvchi qarori."
      />

      <Tabs
        value={filter}
        onChange={(value) => {
          setPage(1);
          setOpenId("");
          setParams(value === "suspicious" ? { suspicious: "true" } : { status: value });
        }}
        items={[
          ...(reviewer ? [{ key: "queue" as const, label: "Qaror kutayotganlar" }] : []),
          { key: "all", label: "Barchasi" },
          { key: "MANUAL_REVIEW", label: "Qo'lda tekshiruvda" },
          { key: "APPROVED", label: "Tasdiqlangan" },
          { key: "REJECTED", label: "Rad etilgan" },
          { key: "suspicious", label: "Shubhali fayllar" },
        ]}
      />

      <SearchInput
        value={search}
        onChange={(value) => {
          setSearch(value);
          setPage(1);
        }}
        placeholder="Topshiriq raqami, nomi, mahalla yoki yuboruvchi..."
      />

      <ErrorNote text={error} />
      {!data && loading && <LoadingPanel />}

      {data && (
        <div className={`overflow-hidden rounded-[20px] border bg-card ${loading ? "opacity-60" : ""}`} aria-busy={loading}>
          {!data.results.length && (
            <EmptyState
              icon={SearchCheck}
              title={filter === "queue" ? "Qaror kutayotgan hisobot yo'q" : "Hisobot topilmadi"}
            />
          )}
          <div className="divide-y">
            {data.results.map((item) => {
              const open = openId === item.id;
              const flags = item.analysis?.files.reduce((sum, file) => sum + file.flags.length, 0) ?? 0;
              return (
                <div key={item.id}>
                  <button
                    type="button"
                    aria-expanded={open}
                    onClick={() => setOpenId(open ? "" : item.id)}
                    className="flex w-full flex-wrap items-center gap-x-4 gap-y-2 p-5 text-left hover:bg-accent/25"
                  >
                    <span className="min-w-0 flex-1 basis-60">
                      <span className="text-sm font-semibold text-primary">{item.task.number}</span>
                      <span className="mt-1 block text-sm font-medium">{item.task.title}</span>
                      <span className="mt-1 block text-xs text-muted-foreground">
                        {[item.task.mahalla_name ?? item.task.organization_name, item.task.executor_name]
                          .filter(Boolean)
                          .join(", ")}
                      </span>
                    </span>
                    {flags > 0 && <OfficeBadge variant="purple">{flags} ta shubha</OfficeBadge>}
                    <SubmissionBadge status={item.status} />
                  </button>

                  {open && (
                    <div className="space-y-4 border-t bg-muted/40 p-5">
                      <Link to={`/tasks/${item.task.id}`} className={secondaryButton}>
                        Topshiriq va fayllarni ochish
                        <ArrowUpRight size={16} />
                      </Link>
                      <SubmissionCard
                        submission={item}
                        canReview={item.can_review}
                        onDone={() => {
                          reload();
                          void refreshTask(item.task.id).catch(() => undefined);
                        }}
                      />
                    </div>
                  )}
                </div>
              );
            })}
          </div>
          <Pagination total={data.count} page={page} pageSize={PAGE_SIZE} onChange={setPage} />
        </div>
      )}
    </section>
  );
}
