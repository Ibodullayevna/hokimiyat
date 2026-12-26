import { useState } from "react";
import { Link } from "react-router-dom";
import { Archive, Download, FileText, Send } from "lucide-react";

import { directions, mahallas, organizations } from "../../shared/api/reference";
import { useApi, type Page } from "../../shared/api/use-api";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { DateRangeFilter } from "../../shared/components/filters/date-range-filter";
import { SearchInput } from "../../shared/components/filters/search-input";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { PageHeader } from "../../shared/components/layout/page-header";
import { ErrorNote, LoadingPanel, selectClass } from "../../shared/components/layout/panel";
import { Pagination } from "../../shared/components/navigation/pagination";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { formatFileSize } from "../../shared/lib/format-file-size";
import type { SubmissionAnalysis } from "../../shared/types/domain";
import { AnalysisDetails } from "../review/submission-card";
import { formatDate } from "../tasks/task.constants";

interface ArchiveRow {
  id: string;
  task: string;
  number: string;
  title: string;
  direction_name: string;
  mahalla_name: string | null;
  organization_name: string | null;
  executor_name: string;
  approved_by_name: string;
  source: "AI" | "HUMAN" | "SIGNATURE";
  approved_at: string;
  summary: string;
}

interface ArchiveDetail extends ArchiveRow {
  snapshot: {
    description: string;
    created_at: string | null;
    submitted_at: string | null;
    submitted_by: string | null;
    report_text: string;
    files: {
      id: string;
      name: string;
      size: number;
      uploaded_by: string;
      uploaded_at: string;
      telegram: { message_id: string } | null;
      url: string;
    }[];
    ai: SubmissionAnalysis | null;
  };
}

const SOURCES = { AI: "AI tasdiqlagan", HUMAN: "Xodim tasdiqlagan", SIGNATURE: "Ikki imzo bilan" };
const PAGE_SIZE = 15;
const EMPTY = { search: "", direction: "", mahalla: "", organization: "", source: "", date_from: "", date_to: "" };

export function ArchivePage() {
  const [filters, setFilters] = useState(EMPTY);
  const [page, setPage] = useState(1);
  const [openId, setOpenId] = useState("");
  const { data, error, loading } = useApi<Page<ArchiveRow>>("/archive/", { ...filters, page, page_size: PAGE_SIZE });

  function set(values: Partial<typeof EMPTY>) {
    setFilters((current) => ({ ...current, ...values }));
    setPage(1);
  }

  const select = (name: "direction" | "mahalla" | "organization" | "source", label: string, items: [string, string][]) => (
    <OfficeSelect
      aria-label={label}
      value={filters[name]}
      onChange={(event) => set({ [name]: event.target.value })}
      className={selectClass}
    >
      <option value="">{label}</option>
      {items.map(([value, text]) => (
        <option key={value} value={value}>
          {text}
        </option>
      ))}
    </OfficeSelect>
  );

  return (
    <section className="space-y-5">
      <PageHeader title="Arxiv" description="Tasdiqlangan topshiriqlar, ularning rasm va hujjatlari hamda tekshiruv natijasi." />

      <div className="grid grid-cols-2 gap-3 rounded-[20px] border bg-card p-4 xl:grid-cols-4">
        <div className="col-span-2">
          <SearchInput
            value={filters.search}
            onChange={(search) => set({ search })}
            placeholder="Raqam, nom, mahalla yoki mas'ul..."
          />
        </div>
        <div className="col-span-2">
          <DateRangeFilter
            from={filters.date_from}
            to={filters.date_to}
            onFromChange={(date_from) => set({ date_from })}
            onToChange={(date_to) => set({ date_to })}
          />
        </div>
        {directions.length > 1 && select("direction", "Barcha yo'nalishlar", directions.map((item) => [item.id, item.name]))}
        {select("mahalla", "Barcha mahallalar", mahallas.map((item) => [item.id, item.name]))}
        {select("organization", "Barcha tashkilotlar", organizations.map((item) => [item.id, item.name]))}
        {select("source", "Kim tasdiqlagan", Object.entries(SOURCES))}
      </div>

      <ErrorNote text={error} />
      {!data && loading && <LoadingPanel />}
      {data && (
        <div className={`overflow-hidden rounded-[20px] border bg-card ${loading ? "opacity-60" : ""}`} aria-busy={loading}>
          {!data.results.length && <EmptyState icon={Archive} title="Arxivda yozuv topilmadi" />}
          <div className="divide-y">
            {data.results.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setOpenId(item.id)}
                className="flex w-full flex-wrap items-center gap-4 p-5 text-left hover:bg-accent/25"
              >
                <span className="min-w-0 flex-1 basis-60">
                  <span className="text-sm font-semibold text-primary">{item.number}</span>
                  <span className="mt-1 block text-sm font-medium">{item.title}</span>
                  <span className="mt-1 block text-xs text-muted-foreground">
                    {[item.mahalla_name ?? item.organization_name, item.executor_name].filter(Boolean).join(", ")}
                  </span>
                </span>
                <span className="text-xs text-muted-foreground">{formatDate(item.approved_at)}</span>
                <OfficeBadge variant={item.source === "AI" ? "info" : "success"}>{SOURCES[item.source]}</OfficeBadge>
              </button>
            ))}
          </div>
          <Pagination total={data.count} page={page} pageSize={PAGE_SIZE} onChange={setPage} />
        </div>
      )}

      {openId && <ArchiveDialog id={openId} onClose={() => setOpenId("")} />}
    </section>
  );
}

function ArchiveDialog({ id, onClose }: { id: string; onClose: () => void }) {
  const { data, error } = useApi<ArchiveDetail>(`/archive/${id}/`);

  return (
    <OfficeDialog wide title={data ? `${data.number}: ${data.title}` : "Arxiv yozuvi"} onClose={onClose}>
      <ErrorNote text={error} />
      {!data && !error && <LoadingPanel />}
      {data && (
        <div className="space-y-5 text-sm">
          <dl className="grid gap-4 rounded-[14px] bg-muted p-4 sm:grid-cols-2">
            <Info label="Yo'nalish" value={data.direction_name} />
            <Info label="Mahalla yoki tashkilot" value={data.mahalla_name ?? data.organization_name} />
            <Info label="Mas'ul" value={data.executor_name} />
            <Info label="Tasdiqladi" value={`${data.approved_by_name || "AI"}, ${formatDate(data.approved_at)}`} />
            <Info
              label="Hisobot yuborilgan"
              value={
                data.snapshot.submitted_at
                  ? `${data.snapshot.submitted_by}, ${formatDate(data.snapshot.submitted_at)}`
                  : null
              }
            />
          </dl>
          {data.summary && !data.snapshot.ai && <p className="leading-6">{data.summary}</p>}
          {data.snapshot.report_text && (
            <p className="leading-6 whitespace-pre-wrap text-muted-foreground">{data.snapshot.report_text}</p>
          )}
          <div className="space-y-2">
            <h3 className="font-semibold">Fayllar</h3>
            {!data.snapshot.files.length && <p className="text-muted-foreground">Fayl biriktirilmagan.</p>}
            {data.snapshot.files.map((file) => (
              <a
                key={file.id}
                href={file.url}
                target="_blank"
                rel="noreferrer"
                className="flex items-center gap-3 rounded-[14px] border p-3 hover:bg-accent"
              >
                <FileText size={18} className="shrink-0 text-primary" />
                <span className="min-w-0 flex-1">
                  <span className="block font-medium break-all">{file.name}</span>
                  <span className="mt-0.5 block text-xs text-muted-foreground">
                    {file.uploaded_by}, {formatDate(file.uploaded_at)}, {formatFileSize(file.size)}
                  </span>
                </span>
                {file.telegram && <Send size={15} aria-label="Telegramdan yuborilgan" className="text-muted-foreground" />}
                <Download size={17} className="shrink-0 text-primary" />
              </a>
            ))}
          </div>
          {data.snapshot.ai && <AnalysisDetails analysis={data.snapshot.ai} />}
          <Link to={`/tasks/${data.task}`} className="inline-block font-medium text-primary hover:underline">
            Topshiriq sahifasini ochish
          </Link>
        </div>
      )}
    </OfficeDialog>
  );
}

function Info({ label, value }: { label: string; value?: string | null }) {
  if (!value) return null;
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-1 font-medium">{value}</dd>
    </div>
  );
}
