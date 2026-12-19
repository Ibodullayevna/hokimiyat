import { DocumentActions } from "./document-actions";
import { ExportButtons } from "../../shared/components/files/export-buttons";
import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  Eye,
  FileText,
  Upload,
  CheckCircle2,
} from "lucide-react";

import { useSessionStore } from "../auth/session.store";
import {
  useTaskStore,
  canViewTask,
  currentDocuments,
} from "../tasks/task.store";

import { formatDate } from "../tasks/task.constants";
import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";

import type { TaskDocument } from "../../shared/types/domain";

import { PageHeader } from "../../shared/components/layout/page-header";
import { SearchInput } from "../../shared/components/filters/search-input";
import { DateRangeFilter } from "../../shared/components/filters/date-range-filter";
import { FilterReset } from "../../shared/components/filters/filter-reset";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { OfficeTooltip } from "../../shared/components/overlays/office-tooltip";
import { FileIcon } from "../../shared/components/files/file-icon";
import { FilePreview } from "../../shared/components/files/file-preview";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { Pagination } from "../../shared/components/navigation/pagination";
import { formatFileSize } from "../../shared/lib/format-file-size";

import { UploadDocumentDialog } from "./upload-document-dialog";

const channels = {
  WEB: "Web",
  TELEGRAM: "Telegram",
  TABLET: "Planshet",
};

const tabs = [
  { value: "all", label: "Barchasi" },
  { value: "pdf", label: "PDF" },
  { value: "docx", label: "Word" },
  { value: "xlsx", label: "Excel" },
  { value: "image", label: "Rasmlar" },
];

function fileType(name: string) {
  const extension = name.split(".").pop()?.toLowerCase() ?? "";

  return ["jpg", "jpeg", "png", "heic"].includes(extension)
    ? "image"
    : extension;
}

export function DocumentsPage() {
  const user = useSessionStore((state) => state.user);

  const tasks = useTaskStore((state) => state.tasks);

  const markViewed = useTaskStore((state) => state.markDocumentViewed);

  const [search, setSearch] = useState("");
  const [type, setType] = useState("all");
  const [channel, setChannel] = useState("");
  const [version, setVersion] = useState("latest");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [page, setPage] = useState(1);

  const [uploadOpen, setUploadOpen] = useState(false);
  const [preview, setPreview] = useState<TaskDocument | null>(null);
  const [message, setMessage] = useState("");

  if (!user) return null;

  const visibleTasks = tasks.filter((task) => canViewTask(task, user));

  const canUpload = hasPermission(user.role, PERMISSIONS.SUBMIT_REPORT);

  const documents = visibleTasks.flatMap((task) => {
    const files =
      version === "latest" ? currentDocuments(task) : task.documents;

    return files.map((file) => ({
      file,
      task,
    }));
  });

  const query = search.trim().toLowerCase();

  const matching = documents.filter(({ file, task }) => {
    const content = [file.name, file.uploadedBy, task.number, task.title]
      .join(" ")
      .toLowerCase();

    if (query && !content.includes(query)) return false;
    if (channel && file.channel !== channel) return false;

    const date = new Date(Date.parse(file.uploadedAt) + 5 * 3600000)
      .toISOString()
      .slice(0, 10);

    if (from && date < from) return false;
    if (to && date > to) return false;

    return true;
  });

  const filtered = matching
    .filter(({ file }) => type === "all" || fileType(file.name) === type)
    .sort(
      (a, b) => Date.parse(b.file.uploadedAt) - Date.parse(a.file.uploadedAt),
    );

  const pageSize = 10;

  const current = Math.max(
    1,
    Math.min(page, Math.ceil(filtered.length / pageSize)),
  );

  const rows = filtered.slice((current - 1) * pageSize, current * pageSize);

  function reset() {
    setSearch("");
    setType("all");
    setChannel("");
    setVersion("latest");
    setFrom("");
    setTo("");
    setPage(1);
  }

  const selectClass = "min-h-11 min-w-0 rounded-lg border bg-card px-3 text-sm";

  return (
    <section className="space-y-5">
      <PageHeader
        title="Elektron hujjatlar"
        description="Topshiriqlarga biriktirilgan hujjatlar va hisobotlar."
        actions={
          canUpload && (
            <button
              type="button"
              onClick={() => {
                setMessage("");
                setUploadOpen(true);
              }}
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-primary px-5 text-sm font-medium text-white shadow-sm transition-all hover:bg-primary/90 active:scale-[0.98]"
            >
              <Upload size={18} />
              Hujjat yuklash
            </button>
          )
        }
      />

      {message && (
        <div
          role="status"
          className="flex items-center gap-3 rounded-lg border border-[#c6dfd0] bg-[#e6f3eb] p-4 text-sm text-[#276347]"
        >
          <CheckCircle2 size={18} />
          {message}

          <button
            type="button"
            onClick={() => setMessage("")}
            className="ml-auto text-xs font-medium"
          >
            Yopish
          </button>
        </div>
      )}

      <div className="overflow-hidden rounded-[20px] border bg-card">
        <div className="flex gap-1 overflow-x-auto border-b px-4 pt-2">
          {tabs.map((tab) => {
            const count =
              tab.value === "all"
                ? matching.length
                : matching.filter(
                    ({ file }) => fileType(file.name) === tab.value,
                  ).length;

            const active = type === tab.value;

            return (
              <button
                key={tab.value}
                type="button"
                aria-pressed={active}
                onClick={() => {
                  setType(tab.value);
                  setPage(1);
                }}
                className={`flex min-h-12 shrink-0 items-center gap-2 border-b-2 px-4 text-sm font-medium transition-colors ${
                  active
                    ? "border-primary text-primary"
                    : "border-transparent text-muted-foreground hover:text-primary"
                }`}
              >
                {tab.label}

                <span
                  className={`rounded-full px-2 py-0.5 text-xs ${
                    active ? "bg-accent" : "bg-muted"
                  }`}
                >
                  {count}
                </span>
              </button>
            );
          })}
        </div>

        <div className="space-y-3 p-4">
          <div className="flex flex-wrap items-center gap-3">
            <SearchInput
              value={search}
              onChange={(value) => {
                setSearch(value);
                setPage(1);
              }}
              placeholder="Fayl nomi, topshiriq yoki yuklagan shaxs..."
              className="w-full sm:min-w-60 sm:flex-1"
            />

            <OfficeSelect
              aria-label="Hujjat manbasi"
              value={channel}
              onChange={(event) => {
                setChannel(event.target.value);
                setPage(1);
              }}
              className={selectClass}
            >
              <option value="">Barcha manbalar</option>
              <option value="TELEGRAM">Telegram</option>
              <option value="WEB">Web platforma</option>
              <option value="TABLET">Planshet</option>
            </OfficeSelect>

            <OfficeSelect
              aria-label="Versiyalar"
              value={version}
              onChange={(event) => {
                setVersion(event.target.value);
                setPage(1);
              }}
              className={selectClass}
            >
              <option value="latest">Oxirgi versiyalar</option>
              <option value="all">Barcha versiyalar</option>
            </OfficeSelect>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <DateRangeFilter
              from={from}
              to={to}
              onFromChange={(value) => {
                setFrom(value);
                setPage(1);
              }}
              onToChange={(value) => {
                setTo(value);
                setPage(1);
              }}
            />

            <FilterReset onClick={reset} />

            <div className="sm:ml-auto">
              <ExportButtons
                filename="Elektron-hujjatlar"
                report={{
                  title: "Elektron hujjatlar reyestri",
                  description: [
                    `Jami: ${filtered.length} ta`,
                    `Davr: ${from || "Barchasi"} — ${to || "Barchasi"}`,
                    `Manba: ${channel || "Barchasi"}`,
                    `Qidiruv: ${search || "—"}`,
                    `Format: ${tabs.find(item => item.value === type)?.label}`,
                    version === "latest"
                      ? "Oxirgi versiyalar"
                      : "Barcha versiyalar",
                  ].join(" · "),

                  columns: [
                    "Hujjat",
                    "Topshiriq",
                    "Yuklagan shaxs",
                    "Sana",
                    "Manba",
                    "Versiya",
                    "Holat",
                  ],

                  rows: filtered.map(({ file, task }) => [
                    file.name,
                    `${task.number} · ${task.title}`,
                    file.uploadedBy,
                    formatDate(file.uploadedAt),
                    channels[file.channel],
                    `v${file.version}`,
                    file.scanStatus === "SAFE"
                      ? "Tekshirilgan"
                      : file.scanStatus === "PENDING"
                        ? "Kutilmoqda"
                        : "Rad etilgan",
                  ]),
                }}
              />
            </div>
          </div>
        </div>

        {!rows.length ? (
          <EmptyState
            icon={FileText}
            title="Hujjatlar topilmadi"
            description="Tanlangan filtrlarni o'zgartiring yoki boshqa so'z bilan qidiring."
            action={<FilterReset onClick={reset} />}
          />
        ) : (
          <>
            <div className="hidden grid-cols-[2fr_1.6fr_1.2fr_1fr_1fr_208px] gap-4 border-y bg-muted/70 px-5 py-3.5 text-xs font-medium text-muted-foreground xl:grid">
              <span>Hujjat</span>
              <span>Topshiriq</span>
              <span>Yuklagan shaxs</span>
              <span>Yuklangan vaqt</span>
              <span>Holat</span>
              <span />
            </div>

            <div className="divide-y">
              {rows.map(({ file, task }) => {
                const open = () => {
                  if (
                    file.scanStatus === "SAFE" &&
                    file.url &&
                    ["pdf", "jpg", "jpeg", "png"].includes(
                      file.name.split(".").pop()?.toLowerCase() ?? "",
                    )
                  ) {
                    markViewed(task.id, file.id, user);
                  }

                  setPreview(file);
                };

                return (
                  <article
                    key={`${task.id}-${file.id}`}
                    className="grid min-w-0 grid-cols-1 gap-4 px-4 py-4 transition-colors hover:bg-accent/25 md:grid-cols-2 xl:grid-cols-[2fr_1.6fr_1.2fr_1fr_1fr_208px] xl:items-center xl:px-5"
                  >
                    <button
                      type="button"
                      onClick={open}
                      className="flex min-w-0 items-center gap-3 text-left"
                    >
                      <FileIcon name={file.name} />

                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold hover:text-primary">
                          {file.name}
                        </p>

                        <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                          <span>{formatFileSize(file.size)}</span>
                          <span>·</span>
                          <span>v{file.version}</span>
                        </div>
                      </div>
                    </button>

                    <div className="min-w-0">
                      <Link
                        to={`/tasks/${task.id}`}
                        className="inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline"
                      >
                        {task.number}
                        <ArrowUpRight size={14} />
                      </Link>

                      <p className="mt-1 line-clamp-2 text-xs leading-5 text-muted-foreground">
                        {task.title}
                      </p>
                    </div>

                    <div className="min-w-0">
                      <p className="break-words text-sm">{file.uploadedBy}</p>

                      <p className="mt-1 text-xs text-muted-foreground">
                        {channels[file.channel]}
                      </p>
                    </div>

                    <div className="text-sm text-muted-foreground">
                      {formatDate(file.uploadedAt)}
                    </div>

                    <OfficeBadge
                      dot
                      variant={
                        file.scanStatus === "SAFE"
                          ? "success"
                          : file.scanStatus === "PENDING"
                            ? "warning"
                            : "danger"
                      }
                    >
                      {file.scanStatus === "SAFE"
                        ? "Tekshirilgan"
                        : file.scanStatus === "PENDING"
                          ? "Kutilmoqda"
                          : "Rad etilgan"}
                    </OfficeBadge>

                    <div className="flex flex-wrap items-center gap-1.5 xl:justify-end">
                    <OfficeTooltip label="Hujjatni ko'rish">
                      <button
                        type="button"
                        aria-label={`${file.name} faylini ko'rish`}
                        onClick={open}
                        className="flex size-11 items-center justify-center rounded-[14px] border text-primary transition-all hover:border-primary/30 hover:bg-accent"
                      >
                        <Eye size={18} strokeWidth={1.8} />
                      </button>
                    </OfficeTooltip>

                    <DocumentActions
                      task={task}
                      file={file}
                      user={user}
                    />
                    </div>
                  </article>
                );
              })}
            </div>

            <Pagination
              page={current}
              pageSize={pageSize}
              total={filtered.length}
              onChange={setPage}
            />
          </>
        )}
      </div>

      {preview && (
        <FilePreview file={preview} onClose={() => setPreview(null)} />
      )}

      {uploadOpen && (
        <UploadDocumentDialog
          user={user}
          tasks={visibleTasks}
          onClose={() => setUploadOpen(false)}
          onUploaded={() => {
            setUploadOpen(false);
            reset();
            setMessage("Hujjat topshiriqqa muvaffaqiyatli biriktirildi.");
          }}
        />
      )}
    </section>
  );
}

