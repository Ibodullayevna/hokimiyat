import { useEffect, useState } from "react";

import {
  AlertTriangle,
  Eye,
  FolderOpen,
  Link2,
  Send,
  Clock3,
  LoaderCircle,
} from "lucide-react";

import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import { useSessionStore } from "../auth/session.store";
import { useTaskStore } from "../tasks/task.store";
import { directions } from "../../shared/api/reference";
import { formatDate } from "../tasks/task.constants";

import {
  useInboxStore,
  getInboxDocument,
  canReadInbox,
  canAttachInbox,
  type InboxDocument,
} from "./inbox.store";

import type { TaskDocument } from "../../shared/types/domain";

import { PageHeader } from "../../shared/components/layout/page-header";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { OfficeTooltip } from "../../shared/components/overlays/office-tooltip";
import { SearchInput } from "../../shared/components/filters/search-input";
import { FilePreview } from "../../shared/components/files/file-preview";
import { FileIcon } from "../../shared/components/files/file-icon";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { ExportButtons } from "../../shared/components/files/export-buttons";
import { formatDuration } from "../../shared/lib/format-duration";

export function UnclassifiedPage() {
  const user = useSessionStore((state) => state.user);

  const tasks = useTaskStore((state) => state.tasks);

  const { items, attach } = useInboxStore();

  const [now, setNow] = useState(() => Date.now());

  const [search, setSearch] = useState("");
  const [direction, setDirection] = useState("");
  const [overdue, setOverdue] = useState(false);

  const [selected, setSelected] = useState<InboxDocument | null>(null);

  const [preview, setPreview] = useState<TaskDocument | null>(null);

  const [taskId, setTaskId] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 60000);

    return () => window.clearInterval(timer);
  }, []);

  if (!user) return null;

  const visible = items.filter((item) => canReadInbox(item, user));

  function age(item: InboxDocument) {
    return Math.max(0, Math.floor((now - Date.parse(item.receivedAt)) / 60000));
  }

  const late = visible.filter((item) => age(item) >= 1440);

  const filtered = visible
    .filter((item) => {
      const text = [item.name, item.sender, item.group].join(" ").toLowerCase();

      return (
        text.includes(search.trim().toLowerCase()) &&
        (!direction || item.directionId === direction) &&
        (!overdue || age(item) >= 1440)
      );
    })
    .sort((a, b) => Date.parse(a.receivedAt) - Date.parse(b.receivedAt));

  const available = selected
    ? tasks.filter((task) => canAttachInbox(selected, task, user))
    : [];

  const chosenTask = available.find((task) => task.id === taskId);

  async function openPreview(item: InboxDocument) {
    setLoading(true);
    setError("");

    try {
      setPreview(await getInboxDocument(item));
    } catch {
      setError("Hujjatni ochish imkoni bo'lmadi.");
    } finally {
      setLoading(false);
    }
  }

  async function submit() {
    if (!selected || !user || !taskId || loading) return;

    setLoading(true);
    setError("");

    try {
      await attach(selected.id, taskId, user);

      setMessage(
        `${selected.name} hujjati ${chosenTask?.number} topshirig'iga biriktirildi.`,
      );

      setSelected(null);
      setTaskId("");
    } catch (error) {
      setError(error instanceof Error ? error.message : "Xatolik yuz berdi.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="space-y-5">
      <PageHeader
        title="Saralanmagan hujjatlar"
        description="Telegram guruhlaridan kelgan va topshiriqqa biriktirilmagan materiallar."
      />

      <div className="grid gap-4 sm:grid-cols-2">
        <button
          onClick={() => setOverdue(false)}
          className={`flex items-center gap-4 rounded-[20px] border bg-card p-5 text-left transition-all ${
            !overdue
              ? "border-primary/40 ring-2 ring-primary/5"
              : "hover:border-primary/30"
          }`}
        >
          <span className="flex size-13 shrink-0 items-center justify-center rounded-[17px] bg-accent text-primary">
            <FolderOpen size={25} strokeWidth={1.7} />
          </span>

          <span>
            <span className="block text-sm text-muted-foreground">
              Barcha materiallar
            </span>

            <span className="mt-1 block text-2xl font-semibold">
              {visible.length}
            </span>
          </span>
        </button>

        <button
          onClick={() => setOverdue(true)}
          className={`flex items-center gap-4 rounded-[20px] border bg-card p-5 text-left transition-all ${
            overdue
              ? "border-destructive/40 ring-2 ring-destructive/5"
              : "hover:border-destructive/30"
          }`}
        >
          <span className="flex size-13 shrink-0 items-center justify-center rounded-[17px] bg-[#f9e7e6] text-destructive">
            <AlertTriangle size={24} strokeWidth={1.7} />
          </span>

          <span>
            <span className="block text-sm text-muted-foreground">
              24 soatdan oshgan
            </span>

            <span className="mt-1 block text-2xl font-semibold text-destructive">
              {late.length}
            </span>
          </span>
        </button>
      </div>

      {message && (
        <div
          role="status"
          className="rounded-[16px] border border-[#c6dfd0] bg-[#e6f3eb] p-4 text-sm text-primary"
        >
          {message}
        </div>
      )}

      {error && !selected && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}

      <div className="overflow-hidden rounded-[20px] border bg-card">
        <div className="flex flex-wrap items-center gap-3 border-b p-4">
          <SearchInput
            value={search}
            onChange={setSearch}
            placeholder="Fayl, guruh yoki yuboruvchi..."
            className="w-full sm:min-w-60 sm:flex-1"
          />

          {hasPermission(user, PERMISSIONS.VIEW_ALL_TASKS) && (
            <OfficeSelect
              aria-label="Yo'nalish"
              value={direction}
              onChange={(event) => setDirection(event.target.value)}
              className="min-h-11 rounded-lg border bg-card px-3"
            >
              <option value="">Barcha yo'nalishlar</option>

              {directions.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </OfficeSelect>
          )}

          <ExportButtons
            filename="Saralanmagan-hujjatlar"
            report={{
              title: "Saralanmagan hujjatlar",
              description: `Jami ${filtered.length} ta material`,
              columns: [
                "Hujjat",
                "Guruh",
                "Yuboruvchi",
                "Qabul qilingan",
                "Kutilgan vaqt",
              ],
              rows: filtered.map((item) => [
                item.name,
                item.group,
                item.sender,
                formatDate(item.receivedAt),
                formatDuration(age(item)),
              ]),
            }}
          />
        </div>

        {!filtered.length ? (
          <EmptyState
            icon={FolderOpen}
            title="Saralanmagan hujjatlar topilmadi"
            description="Tanlangan filtrlar bo'yicha material mavjud emas."
          />
        ) : (
          <div className="divide-y">
            {filtered.map((item) => (
              <article
                key={item.id}
                className="grid gap-4 p-5 transition-colors hover:bg-accent/20 md:grid-cols-2 xl:grid-cols-[1.6fr_1.4fr_1fr_auto] xl:items-center"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <FileIcon name={item.name} />

                  <div className="min-w-0">
                    <button
                      disabled={loading}
                      onClick={() => openPreview(item)}
                      className="block max-w-full truncate text-left text-sm font-semibold hover:text-primary"
                    >
                      {item.name}
                    </button>

                    <p className="mt-1 text-xs text-muted-foreground">
                      {item.sender}
                    </p>
                  </div>
                </div>

                <div>
                  <p className="flex items-center gap-2 text-sm font-medium">
                    <Send size={16} className="shrink-0 text-[#4786ad]" />

                    {item.group}
                  </p>

                  <p className="mt-1 text-xs text-muted-foreground">
                    {formatDate(item.receivedAt)}
                  </p>
                </div>

                <div>
                  <OfficeBadge variant={age(item) >= 1440 ? "danger" : "gold"}>
                    <Clock3 size={13} />
                    {formatDuration(age(item))}
                  </OfficeBadge>
                </div>

                <div className="flex items-center gap-2">
                  <OfficeTooltip label="Hujjatni ko'rish">
                    <button
                      type="button"
                      disabled={loading}
                      aria-label="Hujjatni ko'rish"
                      onClick={() => openPreview(item)}
                      className="flex size-11 items-center justify-center rounded-[14px] border text-primary transition-colors hover:bg-accent"
                    >
                      <Eye size={18} />
                    </button>
                  </OfficeTooltip>

                  <button
                    type="button"
                    disabled={loading}
                    onClick={() => {
                      setSelected(item);
                      setTaskId("");
                      setError("");
                      setMessage("");
                    }}
                    className="inline-flex min-h-11 items-center gap-2 rounded-[14px] bg-primary px-4 text-sm font-medium text-white transition-all hover:bg-primary/90 active:scale-[0.98]"
                  >
                    <Link2 size={17} />
                    Biriktirish
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>

      {preview && (
        <FilePreview file={preview} sample onClose={() => setPreview(null)} />
      )}

      {selected && (
        <OfficeDialog
          title="Hujjatni biriktirish"
          description="Tegishli topshiriqni tanlang."
          onClose={() => {
            if (!loading) setSelected(null);
          }}
          footer={
            <>
              <button
                disabled={loading}
                onClick={() => setSelected(null)}
                className="min-h-11 rounded-lg border px-5 text-sm font-medium hover:bg-muted"
              >
                Bekor qilish
              </button>

              <button
                disabled={!taskId || loading}
                onClick={submit}
                className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-primary px-5 text-sm font-medium text-white disabled:opacity-50"
              >
                {loading ? (
                  <LoaderCircle size={17} className="animate-spin" />
                ) : (
                  <Link2 size={17} />
                )}
                Biriktirish
              </button>
            </>
          }
        >
          <div className="space-y-5">
            <div className="flex items-center gap-3 rounded-[16px] bg-muted p-4">
              <FileIcon name={selected.name} />

              <div className="min-w-0">
                <p className="break-all text-sm font-semibold">
                  {selected.name}
                </p>

                <p className="mt-1 text-xs text-muted-foreground">
                  {selected.group}
                </p>
              </div>
            </div>

            <div>
              <label
                htmlFor="attach-task"
                className="mb-2 block text-sm font-medium"
              >
                Topshiriq
              </label>

              <OfficeSelect
                id="attach-task"
                value={taskId}
                onChange={(event) => setTaskId(event.target.value)}
                className="min-h-11 w-full rounded-lg border bg-card px-3"
              >
                <option value="">Topshiriqni tanlang</option>

                {available.map((task) => (
                  <option key={task.id} value={task.id}>
                    {`${task.number} · ${task.title}`}
                  </option>
                ))}
              </OfficeSelect>
            </div>

            {!available.length && (
              <p className="text-sm text-muted-foreground">
                Ushbu yo'nalishda mos faol topshiriq mavjud emas.
              </p>
            )}

            {chosenTask && (
              <div className="rounded-[16px] border p-4">
                <p className="text-sm font-semibold">{chosenTask.title}</p>

                <p className="mt-2 text-xs text-muted-foreground">
                  Ijro muddati: {formatDate(chosenTask.dueAt)}
                </p>
              </div>
            )}

            {chosenTask && chosenTask.signatures.length > 0 && (
              <div className="rounded-[14px] bg-[#f6ecd6] p-4 text-sm text-[#846122]">
                Yangi hujjat biriktirilganda amaldagi imzolar qayta olinishi
                talab qilinishi mumkin.
              </div>
            )}

            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
          </div>
        </OfficeDialog>
      )}
    </section>
  );
}
