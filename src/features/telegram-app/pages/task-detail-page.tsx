import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  CalendarClock,
  Camera,
  CheckCircle2,
  FileText,
  ImagePlus,
  LoaderCircle,
  Paperclip,
  Send,
  ShieldCheck,
  Upload,
} from "lucide-react";

import { StatusBadge } from "../../../shared/components/data-display/status-badge";
import { LiveCamera } from "../../../shared/components/files/live-camera";
import { getCameraCapture } from "../../../shared/lib/camera-capture";
import { formatFileSize } from "../../../shared/lib/format-file-size";
import { toApiError } from "../../../shared/api/client";
import { formatDate, requirementLabels } from "../../tasks/task.constants";
import {
  acceptTask,
  fetchExtensions,
  fetchTask,
  requestExtension,
  submitReport,
  uploadDocument,
  type TgDocument,
  type TgExtension,
  type TgTaskDetail,
} from "../tg-api";
import { useTgStore } from "../tg.store";
import { haptic, openExternal, useBackButton } from "../telegram";
import type { DocumentRequirement } from "../../../shared/types/domain";

const ACCEPT: Record<DocumentRequirement, string> = {
  EXCEL: ".xlsx",
  SIGNED_PDF: ".pdf",
  PHOTO: "image/*",
  LIVE_PHOTO: "image/*",
  DOCUMENT: ".pdf,.docx,.xlsx,.jpg,.jpeg,.png,.heic",
  TEXT_ONLY: ".pdf,.docx,.xlsx,.jpg,.jpeg,.png,.heic",
};

const EXTENSION_LABELS: Record<TgExtension["status"], string> = {
  DEPUTY_REVIEW: "O'rinbosar ko'rib chiqmoqda",
  FINAL_REVIEW: "Yakuniy qaror kutilmoqda",
  APPROVED: "Tasdiqlandi",
  REJECTED: "Rad etildi",
};

const EXECUTION = new Set(["IN_PROGRESS", "RETURNED", "REJECTED"]);

export function TgTaskDetailPage() {
  const { taskId = "" } = useParams();
  const navigate = useNavigate();
  const me = useTgStore((state) => state.me);
  const [task, setTask] = useState<TgTaskDetail | null>(null);
  const [extensions, setExtensions] = useState<TgExtension[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useBackButton(() => (window.history.length > 1 ? navigate(-1) : navigate("/tg")));

  const [version, setVersion] = useState(0);
  const meId = me ? String(me.id) : "";

  useEffect(() => {
    let cancelled = false;
    fetchTask(taskId)
      .then(async (data) => {
        if (cancelled) return;
        setTask(data);
        setError("");
        if (String(data.executor) === meId) {
          const items = await fetchExtensions(taskId);
          if (!cancelled) setExtensions(items);
        }
      })
      .catch((exception) => {
        if (!cancelled) setError(toApiError(exception).message);
      });
    return () => {
      cancelled = true;
    };
  }, [taskId, meId, version]);

  if (error && !task) {
    return <p className="tg-card m-3 p-4 text-sm text-(--tg-danger)">{error}</p>;
  }
  if (!task) {
    return (
      <div className="flex justify-center py-16">
        <LoaderCircle className="animate-spin text-(--tg-accent)" />
      </div>
    );
  }

  const isExecutor = String(task.executor) === meId;
  const inExecution = EXECUTION.has(task.status);
  const canUpload = inExecution && task.requirement !== "TEXT_ONLY";
  const currentDocuments = task.documents.filter((document) => document.is_current);

  function done(message: string, updated?: TgTaskDetail) {
    haptic("success");
    setNotice(message);
    if (updated) setTask(updated);
    setVersion((value) => value + 1);
  }

  return (
    <div className="space-y-3 px-3 pt-3">
      <section className="tg-card space-y-3 p-4">
        <div className="flex items-center justify-between gap-2">
          <span className="text-sm font-semibold text-(--tg-accent)">{task.number}</span>
          <StatusBadge status={task.status} />
        </div>
        <h1 className="text-lg leading-snug font-semibold">{task.title}</h1>
        <p className="text-sm leading-6 whitespace-pre-line">{task.description}</p>
        <dl className="grid grid-cols-2 gap-3 border-t border-(--tg-separator) pt-3 text-sm">
          <Info label="Muddat" value={formatDate(task.due_at)} danger={task.is_overdue} />
          <Info label="Talab" value={requirementLabels[task.requirement]} />
          <Info label="Ijrochi" value={task.executor_name} />
          <Info label="Yo'nalish" value={task.direction_name} />
          {task.mahalla_name && <Info label="Mahalla" value={task.mahalla_name} />}
          {task.organization_name && <Info label="Tashkilot" value={task.organization_name} />}
          {task.group_name && <Info label="Guruh" value={task.group_name} />}
        </dl>
        {task.criteria.length > 0 && (
          <div className="border-t border-(--tg-separator) pt-3 text-sm">
            <h2 className="tg-hint text-xs font-semibold uppercase">Hisobotda bo'lishi kerak</h2>
            <ol className="mt-1 list-decimal space-y-1 pl-5">
              {task.criteria.map((item) => (
                <li key={item.position}>{item.text}</li>
              ))}
            </ol>
          </div>
        )}
      </section>

      {task.status === "RETURNED" && task.return_reason && (
        <Banner tone="warning" title="Tuzatish uchun qaytarilgan" text={task.return_reason} />
      )}
      {task.status === "REJECTED" && (
        <Banner tone="danger" title="Hisobot rad etildi. Kamchilikni to'g'rilab, qayta yuboring." text={task.return_reason} />
      )}
      {["SUBMITTED", "AI_PROCESSING"].includes(task.status) && (
        <Banner tone="info" title="Hisobot tekshirilmoqda" text={task.submissions[0]?.waiting_note} />
      )}
      {task.status === "MANUAL_REVIEW" && (
        <Banner tone="warning" title="Hisobotni tekshiruvchi ko'rib chiqadi" text={task.submissions[0]?.reason} />
      )}
      {task.status === "CANCELLED" && <Banner tone="danger" title="Bekor qilingan" text={task.cancellation_reason} />}
      {notice && <Banner tone="success" title={notice} />}
      {error && <Banner tone="danger" title={error} />}

      {task.status === "NEW" && isExecutor && (
        <AcceptSection taskId={task.id} onDone={(updated) => done("Topshiriq qabul qilindi", updated)} onError={setError} />
      )}
      {task.status === "NEW" && !isExecutor && (
        <Banner tone="info" title="Ijrochi topshiriqni qabul qilgach, rasm va hujjat yuklash mumkin bo'ladi." />
      )}

      {canUpload && (
        <UploadSection
          task={task}
          onUploaded={(count) => done(count > 1 ? `${count} ta fayl yuklandi` : "Fayl yuklandi")}
          onError={setError}
        />
      )}

      {inExecution && isExecutor && (
        <ReportSection
          task={task}
          hasDocuments={currentDocuments.length > 0}
          onDone={(updated) => 
            done(
              task.review_mode === "AI"
                ? "Hisobot tekshirishga yuborildi."
                : "Hisobot topshirildi. Imzo kutilmoqda.",
              updated,
            )
          }
          onError={setError}
        />
      )}

      {inExecution && isExecutor && (
        <ExtensionSection
          task={task}
          extensions={extensions}
          onDone={() => done("Muddat uzaytirish so'rovi yuborildi")}
          onError={setError}
        />
      )}

      {task.report_text && (
        <section className="tg-card space-y-1 p-4">
          <h2 className="tg-hint text-xs font-semibold uppercase">Hisobot</h2>
          <p className="text-sm whitespace-pre-line">{task.report_text}</p>
        </section>
      )}

      <DocumentsSection documents={currentDocuments} />
      <TimelineSection task={task} />
    </div>
  );
}

function Info({ label, value, danger = false }: { label: string; value: string; danger?: boolean }) {
  return (
    <div className="min-w-0">
      <dt className="tg-hint text-xs">{label}</dt>
      <dd className={`truncate font-medium ${danger ? "text-(--tg-danger)" : ""}`}>{value}</dd>
    </div>
  );
}

function Banner({ tone, title, text }: { tone: "warning" | "danger" | "success" | "info"; title: string; text?: string }) {
  const colors = {
    warning: "bg-[#f4e4d9] text-[#7d4a26]",
    danger: "bg-[#f9e8e5] text-[#a34541]",
    success: "bg-[#deeee2] text-[#286747]",
    info: "tg-card tg-hint",
  }[tone];
  return (
    <div role={tone === "danger" ? "alert" : "status"} className={`rounded-2xl p-4 text-sm ${colors}`}>
      <p className="font-semibold">{title}</p>
      {text && <p className="mt-1 whitespace-pre-line">{text}</p>}
    </div>
  );
}

function useBusy() {
  const [busy, setBusy] = useState(false);
  const run = useCallback(async (action: () => Promise<void>, onError: (message: string) => void) => {
    setBusy(true);
    onError("");
    try {
      await action();
    } catch (exception) {
      haptic("error");
      onError(toApiError(exception).message);
    } finally {
      setBusy(false);
    }
  }, []);
  return [busy, run] as const;
}

function AcceptSection({
  taskId,
  onDone,
  onError,
}: {
  taskId: string;
  onDone: (task: TgTaskDetail) => void;
  onError: (message: string) => void;
}) {
  const [busy, run] = useBusy();
  return (
    <section className="tg-card p-4">
      <p className="tg-hint mb-3 text-sm">Topshiriq bilan tanishib chiqing va ijroga qabul qiling.</p>
      <button
        type="button"
        className="tg-btn"
        disabled={busy}
        onClick={() => void run(async () => onDone(await acceptTask(taskId)), onError)}
      >
        {busy ? <LoaderCircle className="animate-spin" size={18} /> : <CheckCircle2 size={18} />}
        Qabul qilish
      </button>
    </section>
  );
}

function UploadSection({
  task,
  onUploaded,
  onError,
}: {
  task: TgTaskDetail;
  onUploaded: (count: number) => void;
  onError: (message: string) => void;
}) {
  const [busy, run] = useBusy();
  const [progress, setProgress] = useState(0);
  const [liveFile, setLiveFile] = useState<File | null>(null);
  const [cameraKey, setCameraKey] = useState(0);
  const fileInput = useRef<HTMLInputElement>(null);
  const cameraInput = useRef<HTMLInputElement>(null);
  const live = task.requirement === "LIVE_PHOTO";

  async function sendFiles(files: File[]) {
    if (!files.length) return;
    await run(async () => {
      for (const [index, file] of files.entries()) {
        await uploadDocument(task.id, file, undefined, (percent) =>
          setProgress(Math.round(((index + percent / 100) / files.length) * 100)),
        );
      }
      onUploaded(files.length);
    }, onError);
    setProgress(0);
  }

  async function sendLive() {
    const capture = liveFile && getCameraCapture(liveFile);
    if (!liveFile || !capture) return;
    await run(async () => {
      await uploadDocument(
        task.id,
        liveFile,
        { original: capture.original, capturedAt: capture.capturedAt, location: capture.location },
        setProgress,
      );
      setLiveFile(null);
      setCameraKey((key) => key + 1);
      onUploaded(1);
    }, onError);
    setProgress(0);
  }

  return (
    <section className="tg-card space-y-3 p-4">
      <div className="flex items-center gap-2">
        {live ? <Camera size={18} className="text-(--tg-accent)" /> : <Paperclip size={18} className="text-(--tg-accent)" />}
        <h2 className="font-semibold">{live ? "Jonli foto yuborish" : "Rasm va hujjat yuklash"}</h2>
      </div>
      <p className="tg-hint text-sm">
        {live
          ? "Faqat kameradan hozir olingan surat qabul qilinadi. Suratga vaqt, joylashuv va topshiriq raqami qo'shiladi."
          : `Talab: ${requirementLabels[task.requirement]}. Bir nechta fayl tanlash mumkin.`}
      </p>

      {live ? (
        <>
          <LiveCamera key={cameraKey} taskId={task.id} taskNumber={task.number} onChange={setLiveFile} disabled={busy} />
          <button type="button" className="tg-btn" disabled={!liveFile || busy} onClick={() => void sendLive()}>
            {busy ? <LoaderCircle className="animate-spin" size={18} /> : <Send size={18} />}
            {busy ? `Yuborilmoqda ${progress}%` : "Suratni yuborish"}
          </button>
        </>
      ) : (
        <div className="grid grid-cols-2 gap-2">
          <input
            ref={fileInput}
            type="file"
            multiple
            accept={ACCEPT[task.requirement]}
            className="hidden"
            onChange={(event) => {
              void sendFiles(Array.from(event.target.files ?? []));
              event.target.value = "";
            }}
          />
          <input
            ref={cameraInput}
            type="file"
            accept="image/*"
            capture="environment"
            className="hidden"
            onChange={(event) => {
              void sendFiles(Array.from(event.target.files ?? []));
              event.target.value = "";
            }}
          />
          <button
            type="button"
            className={`tg-btn ${task.requirement === "PHOTO" ? "" : "col-span-2"}`}
            disabled={busy}
            onClick={() => fileInput.current?.click()}
          >
            {busy ? <LoaderCircle className="animate-spin" size={18} /> : <Upload size={18} />}
            {busy ? `${progress}%` : "Fayl tanlash"}
          </button>
          {task.requirement === "PHOTO" && (
            <button
              type="button"
              className="tg-btn tg-btn-secondary"
              disabled={busy}
              onClick={() => cameraInput.current?.click()}
            >
              <ImagePlus size={18} />
              Kamera
            </button>
          )}
        </div>
      )}
    </section>
  );
}

function ReportSection({
  task,
  hasDocuments,
  onDone,
  onError,
}: {
  task: TgTaskDetail;
  hasDocuments: boolean;
  onDone: (task: TgTaskDetail) => void;
  onError: (message: string) => void;
}) {
  const [busy, run] = useBusy();
  const [text, setText] = useState(task.report_text);
  const textOnly = task.requirement === "TEXT_ONLY";
  const ready = textOnly ? text.trim().length > 0 : hasDocuments;

  return (
    <section className="tg-card space-y-3 p-4">
      <div className="flex items-center gap-2">
        <FileText size={18} className="text-(--tg-accent)" />
        <h2 className="font-semibold">Hisobot topshirish</h2>
      </div>
      <textarea
        rows={4}
        value={text}
        onChange={(event) => setText(event.target.value)}
        placeholder={textOnly ? "Bajarilgan ish haqida yozing (majburiy)" : "Izoh (ixtiyoriy)"}
      />
      {!ready && (
        <p className="tg-hint text-xs">
          {textOnly ? "Hisobot matnini kiriting." : "Avval talabga mos fayl yuklang."}
        </p>
      )}
      <button
        type="button"
        className="tg-btn"
        disabled={!ready || busy}
        onClick={() => void run(async () => onDone(await submitReport(task.id, text)), onError)}
      >
        {busy ? <LoaderCircle className="animate-spin" size={18} /> : <Send size={18} />}
        Topshirish
      </button>
    </section>
  );
}

function toLocalInput(date: Date) {
  const offset = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

function ExtensionSection({
  task,
  extensions,
  onDone,
  onError,
}: {
  task: TgTaskDetail;
  extensions: TgExtension[];
  onDone: () => void;
  onError: (message: string) => void;
}) {
  const [busy, run] = useBusy();
  const [open, setOpen] = useState(false);
  const [dueAt, setDueAt] = useState(() => toLocalInput(new Date(new Date(task.due_at).getTime() + 3 * 86_400_000)));
  const [reason, setReason] = useState("");
  const pending = extensions.find((item) => item.status === "DEPUTY_REVIEW" || item.status === "FINAL_REVIEW");

  return (
    <section className="tg-card space-y-3 p-4">
      <div className="flex items-center gap-2">
        <CalendarClock size={18} className="text-(--tg-accent)" />
        <h2 className="font-semibold">Muddatni uzaytirish</h2>
      </div>

      {extensions.slice(0, 3).map((item) => (
        <div key={item.id} className="rounded-xl bg-(--tg-bg) p-3 text-sm">
          <p className="font-medium">
            {formatDate(item.requested_due_at)} — {EXTENSION_LABELS[item.status]}
          </p>
          <p className="tg-hint mt-1">{item.decision_reason || item.reason}</p>
        </div>
      ))}

      {pending ? (
        <p className="tg-hint text-sm">So'rovingiz ko'rib chiqilmoqda.</p>
      ) : open ? (
        <form
          className="space-y-3"
          onSubmit={(event) => {
            event.preventDefault();
            void run(async () => {
              await requestExtension(task.id, new Date(dueAt).toISOString(), reason);
              setOpen(false);
              setReason("");
              onDone();
            }, onError);
          }}
        >
          <label className="block space-y-1 text-sm">
            <span className="tg-hint">Yangi muddat</span>
            <input type="datetime-local" value={dueAt} min={toLocalInput(new Date())} onChange={(e) => setDueAt(e.target.value)} required />
          </label>
          <label className="block space-y-1 text-sm">
            <span className="tg-hint">Sabab</span>
            <textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)} required />
          </label>
          <button type="submit" className="tg-btn" disabled={busy || !reason.trim()}>
            {busy ? <LoaderCircle className="animate-spin" size={18} /> : <Send size={18} />}
            So'rov yuborish
          </button>
        </form>
      ) : (
        <button type="button" className="tg-btn tg-btn-secondary" onClick={() => setOpen(true)}>
          Muddat uzaytirishni so'rash
        </button>
      )}
    </section>
  );
}

const CHANNEL_LABELS: Record<TgDocument["channel"], string> = { WEB: "Veb", TABLET: "Planshet", TELEGRAM: "Telegram" };

function DocumentsSection({ documents }: { documents: TgDocument[] }) {
  if (!documents.length) return null;
  const images = documents.filter((item) => item.mime_type.startsWith("image/") && item.url);
  const files = documents.filter((item) => !images.includes(item));

  return (
    <section className="tg-card space-y-3 p-4">
      <h2 className="tg-hint text-xs font-semibold uppercase">Fayllar ({documents.length})</h2>
      {images.length > 0 && (
        <div className="grid grid-cols-3 gap-2">
          {images.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => item.url && openExternal(item.url)}
              className="relative aspect-square overflow-hidden rounded-xl bg-(--tg-bg)"
            >
              <img src={item.url ?? ""} alt={item.name} loading="lazy" className="size-full object-cover" />
              {item.live_photo && (
                <span className="absolute top-1 left-1 rounded-full bg-black/60 p-1 text-white">
                  <ShieldCheck size={12} />
                </span>
              )}
            </button>
          ))}
        </div>
      )}
      {files.map((item) => (
        <button
          key={item.id}
          type="button"
          onClick={() => item.url && openExternal(item.url)}
          className="flex w-full items-center gap-3 rounded-xl bg-(--tg-bg) p-3 text-left"
        >
          <FileText size={20} className="shrink-0 text-(--tg-accent)" />
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-medium">{item.name}</span>
            <span className="tg-hint block text-xs">
              {item.uploaded_by_name} · {CHANNEL_LABELS[item.channel]} · {formatFileSize(item.size)}
            </span>
          </span>
        </button>
      ))}
    </section>
  );
}

function TimelineSection({ task }: { task: TgTaskDetail }) {
  const events = [...task.timeline].reverse().slice(0, 8);
  if (!events.length) return null;
  return (
    <section className="tg-card p-4">
      <h2 className="tg-hint mb-3 text-xs font-semibold uppercase">Tarix</h2>
      <ol className="space-y-3">
        {events.map((event) => (
          <li key={event.id} className="flex gap-3 text-sm">
            <span className="mt-1.5 size-2 shrink-0 rounded-full bg-(--tg-accent)" />
            <div className="min-w-0">
              <p className="font-medium">{event.action}</p>
              <p className="tg-hint text-xs">
                {event.actor_name} · {formatDate(event.occurred_at)}
              </p>
              {event.reason && <p className="tg-hint mt-0.5 truncate text-xs">{event.reason}</p>}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
