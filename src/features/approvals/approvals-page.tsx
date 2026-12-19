import { useState } from "react";
import { Link } from "react-router-dom";
import {
  Search,
  PenLine,
  Clock3,
  AlertCircle,
  FileText,
  CheckCircle2,
  Eye,
  ArrowUpRight,
  RotateCcw,
  CheckCheck,
  Inbox,
  ExternalLink,
} from "lucide-react";
import { useSessionStore } from "../auth/session.store";
import {
  useTaskStore,
  canViewTask,
  currentDocuments,
  currentSignatures,
} from "../tasks/task.store";
import { getCurrentDelay } from "../tasks/task.metrics";
import {
  formatDate,
  requirementLabels,
  executors,
} from "../tasks/task.constants";
import { directions } from "../../mocks/data";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import type { Task, TaskDocument } from "../../shared/types/domain";

function arrivalTime(task: Task) {
  const event = [...task.timeline]
    .reverse()
    .find(
      (item) =>
        item.toStatus === task.status && item.fromStatus !== item.toStatus,
    );

  return event?.occurredAt ?? task.createdAt;
}

function waitingTime(date: string) {
  const hours = Math.max(
    0,
    Math.floor((Date.now() - Date.parse(date)) / 3600000),
  );

  if (hours < 24) return `${hours} soat`;

  return `${Math.floor(hours / 24)} kun ${hours % 24} soat`;
}

export function ApprovalsPage() {
  const user = useSessionStore((state) => state.user);
  const store = useTaskStore();

  const [search, setSearch] = useState("");
  const [activeId, setActiveId] = useState("");
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  const [action, setAction] = useState<"sign" | "return" | "bulk" | null>(null);

  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [preview, setPreview] = useState<TaskDocument | null>(null);
  const [previewOpened, setPreviewOpened] = useState(false);

  if (!user) return null;

  const isFinal = user.role === "FINAL_SIGNER";

  const queue = store.tasks
    .filter(
      (task) =>
        canViewTask(task, user) &&
        task.status === (isFinal ? "FINAL_REVIEW" : "DEPUTY_REVIEW"),
    )
    .sort((a, b) => Date.parse(arrivalTime(a)) - Date.parse(arrivalTime(b)));

  const overdue = queue.filter((task) => Boolean(getCurrentDelay(task)));

  const filtered = queue.filter((task) => {
    if (overdueOnly && !getCurrentDelay(task)) return false;

    return `${task.title} ${task.number}`
      .toLowerCase()
      .includes(search.toLowerCase().trim());
  });

  const task = filtered.find((item) => item.id === activeId) ?? filtered[0];

  const documents = task ? currentDocuments(task) : [];

  const selectedTasks = queue.filter((item) => selectedIds.includes(item.id));

  const allReviewed =
    selectedTasks.length > 0 &&
    selectedTasks.every((item) =>
      currentDocuments(item).every((document) =>
        document.viewedBy.includes(user.id),
      ),
    );

  function toggleSelection(id: string) {
    setSelectedIds((previous) =>
      previous.includes(id)
        ? previous.filter((item) => item !== id)
        : [...previous, id],
    );
  }

  function openAction(value: "sign" | "return" | "bulk") {
    setAction(value);
    setError("");
    setNotice("");
    setReason("");
  }

  function confirmAction() {
    if (!user) return;

    try {
      if (action === "bulk") {
        store.bulkSignTasks(
          selectedTasks.map((item) => item.id),
          user,
        );

        setSelectedIds([]);
        setNotice("Tanlangan topshiriqlar yakuniy imzolandi.");
      }

      if (action === "sign" && task) {
        store.signTask(task.id, user);

        setNotice(`${task.number} muvaffaqiyatli imzolandi.`);
      }

      if (action === "return" && task) {
        store.returnTask(task.id, user, reason);

        setNotice(`${task.number} ijrochiga qaytarildi.`);
      }

      setAction(null);
      setError("");
    } catch (exception) {
      setError(
        exception instanceof Error ? exception.message : "Amal bajarilmadi.",
      );
    }
  }

  return (
    <section className="space-y-5">
      {/* Page heading */}
      <header>
        <p className="text-xs font-medium text-muted-foreground">
          Ish yuritish / Imzo navbati
        </p>

        <h1 className="mt-1 text-2xl font-semibold tracking-tight md:text-3xl">
          Imzo navbati
        </h1>

        <p className="mt-2 text-sm text-muted-foreground">
          {isFinal
            ? "Birinchi imzodan o'tgan topshiriqlarni yakuniy tasdiqlash."
            : "Yo'nalishingizga tegishli hisobotlarni tekshirish va imzolash."}
        </p>
      </header>

      {/* Queue summary */}
      <div className="grid gap-3 sm:grid-cols-3">
        <article className="flex items-center gap-4 rounded-xl border bg-card p-5">
          <div className="flex size-12 items-center justify-center rounded-xl bg-accent text-primary">
            <PenLine size={23} />
          </div>

          <div>
            <p className="text-xs text-muted-foreground">Imzo kutilmoqda</p>
            <p className="mt-1 text-3xl font-semibold tabular-nums">
              {queue.length}
            </p>
          </div>
        </article>

        <article className="flex items-center gap-4 rounded-xl border border-[#e9d9ba] bg-gold-soft p-5">
          <div className="flex size-12 items-center justify-center rounded-xl bg-[#e9d9ba] text-gold-foreground">
            <Clock3 size={23} />
          </div>

          <div>
            <p className="text-xs text-gold-foreground">Eng eski topshiriq</p>
            <p className="mt-1 text-2xl font-semibold text-gold-foreground">
              {queue[0] ? waitingTime(arrivalTime(queue[0])) : "—"}
            </p>
          </div>
        </article>

        <article className="flex items-center gap-4 rounded-xl border bg-card p-5">
          <div className="flex size-12 items-center justify-center rounded-xl bg-[#f4e0e0] text-destructive">
            <AlertCircle size={23} />
          </div>

          <div>
            <p className="text-xs text-muted-foreground">Muddati o'tgan</p>
            <p className="mt-1 text-3xl font-semibold text-destructive tabular-nums">
              {overdue.length}
            </p>
          </div>
        </article>
      </div>

      {notice && (
        <div
          role="status"
          className="rounded-xl border border-[#cadfd3] bg-accent p-4 text-sm text-primary"
        >
          {notice}
        </div>
      )}

      {/* Workbench */}
      <div className="grid items-start gap-5 xl:grid-cols-[345px_minmax(0,1fr)]">
        {/* Queue list */}
        <section className="overflow-hidden rounded-xl border bg-card">
          <header className="border-b p-4">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold">Topshiriqlar</h2>

              <span className="rounded-lg bg-muted px-2.5 py-1 text-xs">
                {filtered.length}
              </span>
            </div>

            <div className="relative mt-4">
              <Search
                size={18}
                className="absolute left-3 top-3.5 text-muted-foreground"
              />

              <input
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Topshiriqni qidirish..."
                className="min-h-11 w-full rounded-lg border bg-card pl-10 pr-3 text-sm"
              />
            </div>

            <label className="mt-4 flex min-h-8 cursor-pointer items-center gap-2 text-xs text-muted-foreground">
              <input
                type="checkbox"
                checked={overdueOnly}
                onChange={(event) => setOverdueOnly(event.target.checked)}
                className="size-4 accent-primary"
              />
              Faqat kechikkan topshiriqlar
            </label>
          </header>

          {isFinal && selectedTasks.length > 0 && (
            <div className="border-b bg-gold-soft p-4">
              <p className="text-xs font-semibold text-gold-foreground">
                {selectedTasks.length} ta topshiriq tanlandi
              </p>

              <button
                disabled={!allReviewed}
                onClick={() => openAction("bulk")}
                className="mt-3 flex min-h-11 w-full items-center justify-center gap-2 rounded-lg bg-sidebar text-sm font-medium text-white"
              >
                <CheckCheck size={18} />
                Birgalikda imzolash
              </button>

              {!allReviewed && (
                <p className="mt-2 text-xs leading-5 text-gold-foreground">
                  Tanlangan topshiriqlarning barcha hujjatlari ko'rib chiqilishi
                  kerak.
                </p>
              )}
            </div>
          )}

          <div className="max-h-[680px] divide-y overflow-y-auto">
            {filtered.map((item) => {
              const active = task?.id === item.id;
              const delay = getCurrentDelay(item);

              const reviewed = currentDocuments(item).every((document) =>
                document.viewedBy.includes(user.id),
              );

              return (
                <div
                  key={item.id}
                  className={`flex items-start gap-3 border-l-3 p-4 transition-colors ${
                    active
                      ? "border-l-gold bg-accent"
                      : "border-l-transparent hover:bg-muted"
                  }`}
                >
                  {isFinal && (
                    <input
                      type="checkbox"
                      aria-label={`${item.number} ni tanlash`}
                      checked={selectedIds.includes(item.id)}
                      onChange={() => toggleSelection(item.id)}
                      className="mt-1 size-4 shrink-0 accent-primary"
                    />
                  )}

                  <button
                    onClick={() => setActiveId(item.id)}
                    className="min-w-0 flex-1 text-left"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-primary">
                        {item.number}
                      </span>

                      <span
                        className={`text-xs ${
                          delay ? "text-destructive" : "text-muted-foreground"
                        }`}
                      >
                        {waitingTime(arrivalTime(item))}
                      </span>
                    </div>

                    <p className="mt-2 text-sm font-medium leading-5">
                      {item.title}
                    </p>

                    <p className="mt-2 text-xs text-muted-foreground">
                      {
                        directions.find(
                          (direction) => direction.id === item.directionId,
                        )?.name
                      }
                    </p>

                    <div className="mt-3 flex flex-wrap gap-2">
                      {delay && (
                        <span className="rounded-md bg-[#f4e0e0] px-2 py-1 text-[10px] font-medium text-destructive">
                          Kechikkan
                        </span>
                      )}

                      {item.isMayorTask && (
                        <span className="rounded-md bg-gold-soft px-2 py-1 text-[10px] font-medium text-gold-foreground">
                          Hokim topshirig'i
                        </span>
                      )}

                      {reviewed && (
                        <span className="flex items-center gap-1 text-[10px] font-medium text-success">
                          <CheckCircle2 size={12} />
                          Ko'rilgan
                        </span>
                      )}
                    </div>
                  </button>
                </div>
              );
            })}

            {filtered.length === 0 && (
              <div className="p-10 text-center">
                <Inbox
                  size={36}
                  className="mx-auto mb-3 text-muted-foreground"
                />

                <p className="font-medium">Navbat bo'sh</p>

                <p className="mt-1 text-xs text-muted-foreground">
                  Imzolanishi kerak bo'lgan topshiriq mavjud emas.
                </p>
              </div>
            )}
          </div>
        </section>

        {/* Selected task */}
        {task ? (
          <section className="space-y-5">
            <article className="rounded-xl border bg-card p-5 md:p-6">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-3">
                  <span className="text-sm font-semibold text-primary">
                    {task.number}
                  </span>

                  <span className="rounded-md bg-gold-soft px-3 py-1 text-xs font-medium text-gold-foreground">
                    {isFinal ? "Yakuniy imzoda" : "Zam imzosida"}
                  </span>
                </div>

                <Link
                  to={`/tasks/${task.id}`}
                  className="flex min-h-10 items-center gap-2 text-xs font-medium text-primary"
                >
                  Batafsil
                  <ArrowUpRight size={17} />
                </Link>
              </div>

              <h2 className="mt-4 text-xl font-semibold leading-7">
                {task.title}
              </h2>

              <p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-muted-foreground">
                {task.description}
              </p>

              <div className="mt-6 grid gap-4 border-t pt-5 sm:grid-cols-2">
                <div>
                  <p className="text-xs text-muted-foreground">
                    Mas'ul ijrochi
                  </p>

                  <p className="mt-1 text-sm font-medium">
                    {
                      executors.find((item) => item.id === task.executorId)
                        ?.name
                    }
                  </p>
                </div>

                <div>
                  <p className="text-xs text-muted-foreground">Yo'nalish</p>

                  <p className="mt-1 text-sm font-medium">
                    {
                      directions.find((item) => item.id === task.directionId)
                        ?.name
                    }
                  </p>
                </div>

                <div>
                  <p className="text-xs text-muted-foreground">
                    Imzolash muddati
                  </p>

                  <p
                    className={`mt-1 text-sm font-medium ${
                      getCurrentDelay(task) ? "text-destructive" : ""
                    }`}
                  >
                    {formatDate(task.stageDueAt)}
                  </p>
                </div>

                <div>
                  <p className="text-xs text-muted-foreground">
                    Kutilgan hisobot
                  </p>

                  <p className="mt-1 text-sm font-medium">
                    {requirementLabels[task.requirement]}
                  </p>
                </div>
              </div>

              {isFinal && (
                <div className="mt-5 rounded-lg border border-[#cadfd3] bg-accent p-4">
                  <div className="flex items-center gap-2">
                    <CheckCircle2 size={19} className="text-primary" />
                    <span className="text-sm font-medium text-primary">
                      Birinchi imzo
                    </span>
                  </div>

                  {currentSignatures(task)
                    .filter((signature) => signature.stage === "DEPUTY")
                    .map((signature) => (
                      <p
                        key={signature.id}
                        className="mt-2 text-xs text-muted-foreground"
                      >
                        {signature.signerName} ·{" "}
                        {formatDate(signature.signedAt)}
                      </p>
                    ))}
                </div>
              )}
            </article>

            {/* Documents */}
            <section className="overflow-hidden rounded-xl border bg-card">
              <header className="flex items-center justify-between border-b p-5">
                <div>
                  <h2 className="font-semibold">Hisobot hujjatlari</h2>

                  <p className="mt-1 text-xs text-muted-foreground">
                    Imzolanadigan amaldagi fayl versiyalari
                  </p>
                </div>

                <span className="rounded-md bg-muted px-3 py-1 text-xs">
                  {
                    documents.filter((document) =>
                      document.viewedBy.includes(user.id),
                    ).length
                  }
                  /{documents.length} ko'rilgan
                </span>
              </header>

              <div className="divide-y">
                {documents.map((document) => (
                  <div key={document.id} className="flex items-start gap-4 p-5">
                    <div className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-[#eae7f3] text-[#796095]">
                      <FileText size={22} />
                    </div>

                    <div className="min-w-0 flex-1">
                      <p className="break-all text-sm font-semibold">
                        {document.name}
                      </p>

                      <p className="mt-1 text-xs leading-5 text-muted-foreground">
                        {document.uploadedBy}
                        {" · "}
                        {document.version}-versiya
                        {" · "}
                        {document.channel}
                      </p>

                      <p className="mt-1 text-xs text-muted-foreground">
                        {formatDate(document.uploadedAt)}
                      </p>

                      {document.viewedBy.includes(user.id) && (
                        <p className="mt-2 flex items-center gap-1 text-xs text-success">
                          <CheckCircle2 size={13} />
                          Ko'rib chiqilgan
                        </p>
                      )}
                    </div>

                    <button
                      onClick={() => {
                        setPreview(document);
                        setPreviewOpened(
                          !document.url ||
                            document.mimeType.startsWith("image/") ||
                            document.mimeType === "application/pdf",
                        );
                      }}
                      className="flex min-h-11 shrink-0 items-center gap-2 rounded-lg border px-3 text-sm text-primary hover:bg-accent"
                    >
                      <Eye size={17} />

                      <span className="hidden sm:inline">Ko'rish</span>
                    </button>
                  </div>
                ))}

                {task.reportText && (
                  <div className="p-5">
                    <h3 className="mb-3 text-sm font-semibold">
                      Matnli hisobot
                    </h3>

                    <p className="whitespace-pre-wrap text-sm leading-6">
                      {task.reportText}
                    </p>
                  </div>
                )}

                {!documents.length && !task.reportText && (
                  <p className="p-8 text-center text-sm text-muted-foreground">
                    Hisobot mavjud emas.
                  </p>
                )}
              </div>
            </section>

            {/* Main actions */}
            <footer className="flex flex-wrap items-center justify-end gap-3 rounded-xl border bg-card p-4">
              <button
                onClick={() => openAction("return")}
                className="inline-flex min-h-12 items-center gap-2 rounded-lg border border-[#dcc69f] px-5 text-sm font-medium text-gold-foreground hover:bg-gold-soft"
              >
                <RotateCcw size={18} />
                Qaytarish
              </button>

              <button
                onClick={() => openAction("sign")}
                className="inline-flex min-h-12 items-center gap-2 rounded-lg bg-primary px-6 text-sm font-medium text-primary-foreground shadow-sm hover:bg-primary/90"
              >
                <PenLine size={18} />
                {isFinal ? "Yakuniy imzolash" : "Imzolash"}
              </button>
            </footer>
          </section>
        ) : (
          <section className="rounded-xl border bg-card p-16 text-center">
            <CheckCircle2 size={44} className="mx-auto mb-4 text-success" />

            <h2 className="font-semibold">Topshiriq tanlanmagan</h2>

            <p className="mt-2 text-sm text-muted-foreground">
              Ko'rib chiqish uchun navbatdan topshiriq tanlang.
            </p>
          </section>
        )}
      </div>

      {/* Sign or return confirmation */}
      {action && (
        <OfficeDialog
          title={
            action === "return"
              ? "Topshiriqni qaytarish"
              : action === "bulk"
                ? "Ommaviy imzolash"
                : "Imzolashni tasdiqlash"
          }
          description={
            action === "bulk"
              ? `${selectedTasks.length} ta tanlangan topshiriqni yakuniy imzolaysizmi?`
              : `${task?.number ?? ""} topshirig'i bo'yicha amalni tasdiqlang.`
          }
          onClose={() => setAction(null)}
          footer={
            <>
              <button
                onClick={() => setAction(null)}
                className="min-h-11 rounded-lg border px-5 font-medium"
              >
                Orqaga
              </button>

              <button
                onClick={confirmAction}
                disabled={action === "return" && !reason.trim()}
                className="min-h-11 rounded-lg bg-primary px-5 font-medium text-primary-foreground"
              >
                Tasdiqlash
              </button>
            </>
          }
        >
          {action === "return" ? (
            <div>
              <label
                htmlFor="return-reason"
                className="mb-2 block text-sm font-medium"
              >
                Qaytarish sababi *
              </label>

              <textarea
                id="return-reason"
                autoFocus
                rows={5}
                value={reason}
                onChange={(event) => setReason(event.target.value)}
                placeholder="Ijrochi nimani tuzatishi kerakligini yozing..."
                className="w-full rounded-lg border p-4 text-sm"
              />
            </div>
          ) : (
            <div className="flex items-start gap-3 rounded-xl bg-gold-soft p-4 text-gold-foreground">
              <PenLine size={22} className="shrink-0" />

              <p className="text-sm leading-6">
                Imzo joriy hujjat versiyalariga bog'lanadi. Imzolagan shaxs va
                imzo vaqti tarixda saqlanadi.
              </p>
            </div>
          )}

          {error && (
            <p
              role="alert"
              className="mt-4 rounded-lg bg-[#f4e0e0] p-3 text-sm text-destructive"
            >
              {error}
            </p>
          )}
        </OfficeDialog>
      )}

      {/* Document viewer */}
      {preview && task && (
        <OfficeDialog
          title={preview.name}
          description={`${preview.uploadedBy} · ${formatDate(preview.uploadedAt)}`}
          wide
          onClose={() => setPreview(null)}
          footer={
            <>
              <button
                onClick={() => setPreview(null)}
                className="min-h-11 rounded-lg border px-4"
              >
                Yopish
              </button>

              <button
                disabled={!previewOpened}
                onClick={() => {
                  store.markDocumentViewed(task.id, preview.id, user);

                  setPreview(null);
                }}
                className="flex min-h-11 items-center gap-2 rounded-lg bg-primary px-5 font-medium text-white"
              >
                <CheckCircle2 size={18} />
                Ko'rib chiqildi
              </button>
            </>
          }
        >
          {preview.url ? (
            <>
              {preview.mimeType.startsWith("image/") ? (
                <img
                  src={preview.url}
                  alt={preview.name}
                  className="mx-auto max-h-[480px] rounded-xl object-contain"
                />
              ) : preview.mimeType === "application/pdf" ? (
                <iframe
                  src={preview.url}
                  title={preview.name}
                  className="h-[480px] w-full rounded-lg border"
                />
              ) : (
                <div className="rounded-xl bg-muted p-8 text-center">
                  <FileText size={42} className="mx-auto mb-4 text-primary" />

                  <a
                    href={preview.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    onClick={() => setPreviewOpened(true)}
                    className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-primary px-4 text-white"
                  >
                    Faylni ochish
                    <ExternalLink size={16} />
                  </a>
                </div>
              )}
            </>
          ) : (
            <div className="rounded-xl border bg-background p-6">
              <p className="mb-4 text-xs font-medium text-gold-foreground">
                Namunaviy hujjat ko'rinishi
              </p>

              <h3 className="text-center text-lg font-semibold">
                IJRO HISOBOTI
              </h3>

              <div className="mt-6 space-y-3 text-sm">
                <p>
                  <strong>Topshiriq:</strong> {task.number}
                </p>
                <p>
                  <strong>Mazmuni:</strong> {task.title}
                </p>
                <p>
                  <strong>Ijrochi:</strong> {preview.uploadedBy}
                </p>
                <p>
                  <strong>Holati:</strong> Ko'rib chiqish uchun topshirilgan
                </p>
              </div>

              <p className="mt-6 border-t pt-4 text-xs text-muted-foreground">
                Demo ma'lumotlar. Haqiqiy hujjat nusxasi backend orqali olinadi.
              </p>
            </div>
          )}

          <div className="mt-5 space-y-2 rounded-lg border bg-muted p-4 text-xs text-muted-foreground">
            <p>Versiya: {preview.version}</p>
            <p className="break-all">SHA-256: {preview.checksum}</p>
          </div>
        </OfficeDialog>
      )}
    </section>
  );
}
