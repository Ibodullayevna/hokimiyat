import { ReviewDocumentViewer } from "../../shared/components/files/review-document-viewer";
import { Camera as LiveCameraIcon } from "lucide-react";
import { UploadDocumentDialog as CameraDocumentDialog } from "../documents/upload-document-dialog";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle2,
  Clock3,
  FileText,
  Upload,
  PenLine,
  RotateCcw,
  Eye,
  AlertCircle,

} from "lucide-react";
import { useSessionStore } from "../auth/session.store";
import { TaskProgressPanel } from "./task-progress-panel";
import { useTaskStore, canSignTask, canViewTask, currentSignatures } from "./task.store";
import { getCurrentDelay } from "./task.metrics";
import { directions } from "../../shared/api/reference";
import { executors, formatDate, requirementLabels } from "./task.constants";
import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import { StatusBadge } from "../../shared/components/data-display/status-badge";
import { EXECUTION_STATUSES, REVIEW_STATUSES, type TaskDocument } from "../../shared/types/domain";
import { SubmissionCard } from "../review/submission-card";

type Action = "accept" | "submit" | "sign" | "return" | "cancel" | "deadline";

const actionLabels: Record<Action, string> = {
  accept: "Topshiriqni qabul qilish",
  submit: "Hisobotni topshirish",
  sign: "Imzolashni tasdiqlash",
  return: "Topshiriqni qaytarish",
  cancel: "Topshiriqni bekor qilish",
  deadline: "Ijro muddatini o'zgartirish",
};

export function TaskDetailPage() {
  const { taskId } = useParams();
  const user = useSessionStore((state) => state.user);
  const store = useTaskStore();

  const [action, setAction] = useState<Action | null>(null);
  const [busy, setBusy] = useState(false);
  const [reason, setReason] = useState("");
  const [comment, setComment] = useState("");
  const [reportText, setReportText] = useState("");
  const [deadline, setDeadline] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [cameraDialogOpen, setCameraDialogOpen] = useState(false);
  const [preview, setPreview] = useState<TaskDocument | null>(null);
  const [previewOpened, setPreviewOpened] = useState(false);

  const task = store.tasks.find((item) => item.id === taskId);

  if (!user || !task || !canViewTask(task, user)) {
    return (
      <section className="rounded-[20px] border bg-card shadow-[0_5px_24px_rgba(23,62,59,0.035)] p-10 text-center">
        <h1 className="text-xl font-semibold">
          Topshiriq topilmadi yoki kirish cheklangan.
        </h1>

        <Link to="/tasks" className="mt-4 inline-block text-primary">
          Reyestrga qaytish
        </Link>
      </section>
    );
  }

  const delay = getCurrentDelay(task);
  const signatures = currentSignatures(task);

  const canSign = canSignTask(task, user);
  const isExecutor = task.executorId === user.id;
  // The server decides; this only hides the form from people who cannot use it.
  const canReview = hasPermission(user, PERMISSIONS.REVIEW_EVIDENCE) && !isExecutor;

  const steps = [
    { status: "NEW", label: "Yangi" },
    { status: "IN_PROGRESS", label: "Ijroda" },
    ...(task.reviewMode === "AI"
      ? [{ status: "MANUAL_REVIEW", label: "Tekshiruvda" }]
      : [
          { status: "DEPUTY_REVIEW", label: "Zam imzosi" },
          { status: "FINAL_REVIEW", label: "Yakuniy imzo" },
        ]),
    { status: "COMPLETED", label: "Bajarildi" },
  ];

  const activeStep = steps.findIndex((step) =>
    REVIEW_STATUSES.includes(task.status)
      ? step.status === "MANUAL_REVIEW"
      : EXECUTION_STATUSES.includes(task.status)
        ? step.status === "IN_PROGRESS"
        : step.status === task.status,
  );

  function openAction(value: Action) {
    setReason("");
    setError("");
    setNotice("");
    setDeadline("");
    setAction(value);
  }

  async function confirmAction() {
    if (!action || !task || !user || busy) return;

    setBusy(true);
    try {
      if (action === "accept") {
        await store.acceptTask(task.id, user);
      }

      if (action === "submit") {
        await store.submitTask(task.id, user, reportText || task.reportText || "");
      }

      if (action === "sign") {
        await store.signTask(task.id, user);
      }

      if (action === "return") {
        await store.returnTask(task.id, user, reason);
      }

      if (action === "cancel") {
        await store.cancelTask(task.id, user, reason);
      }

      if (action === "deadline") {
        if (!deadline) throw new Error("Yangi muddatni kiriting.");

        await store.changeDeadline(
          task.id,
          user,
          new Date(`${deadline}:00+05:00`).toISOString(),
          reason,
        );
      }

      setAction(null);
      setError("");
      setNotice("Amal muvaffaqiyatli bajarildi.");
    } catch (exception) {
      setError(
        exception instanceof Error ? exception.message : "Amal bajarilmadi.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="w-full min-w-0 space-y-6">
      {/* Page heading */}
      <Link
        to="/tasks"
        className="inline-flex min-h-11 items-center gap-2 text-sm text-muted-foreground hover:text-primary"
      >
        <ArrowLeft size={18} />
        Topshiriqlar reyestri
      </Link>

      <header className="rounded-[20px] border bg-card shadow-[0_5px_24px_rgba(23,62,59,0.035)] p-5 md:p-7">
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-semibold text-primary">{task.number}</span>

          <StatusBadge status={task.status} />

          {task.isMayorTask && (
            <span className="rounded-md bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700">
              Hokim topshirig'i
            </span>
          )}
        </div>

        <h1 className="mt-3 text-2xl font-semibold tracking-tight md:text-3xl">
          {task.title}
        </h1>

        <dl className="mt-5 grid gap-x-6 gap-y-4 rounded-2xl bg-muted p-4 sm:grid-cols-2 2xl:grid-cols-4">

          <div>
            <dt className="text-xs text-muted-foreground">
              Topshiriq bergan
            </dt>
            <dd className="mt-1 text-sm font-medium">
              {task.timeline.find(
                (event) => event.toStatus === "NEW",
              )?.actorName ?? "Ma'lumot mavjud emas"}
            </dd>
          </div>

          <div>
            <dt className="text-xs text-muted-foreground">
              Berilgan sana
            </dt>
            <dd className="mt-1 text-sm font-medium tabular-nums">
              {formatDate(task.createdAt)}
            </dd>
          </div>

          <div>
            <dt className="text-xs text-muted-foreground">
              Umumiy ijro muddati
            </dt>
            <dd className="mt-1 text-sm font-medium tabular-nums">
              {formatDate(task.dueAt)}
            </dd>
          </div>

          <div>
            <dt className="text-xs text-muted-foreground">
              {task.completedAt
                ? "Yakunlangan"
                : "Joriy bosqich muddati"}
            </dt>
            <dd className={delay
              ? "mt-1 text-sm font-semibold text-destructive tabular-nums"
              : "mt-1 text-sm font-medium tabular-nums"}>
              {formatDate(task.completedAt ?? task.stageDueAt)}
            </dd>
          </div>

        </dl>

        <div className="mt-7 border-t pt-6">
          <h2 className="mb-5 text-sm font-semibold">Ijro bosqichlari</h2>

          <ol className="grid gap-3 sm:auto-cols-fr sm:grid-flow-col sm:gap-0">
            {steps.map((step, index) => {
              const completed =
                index < activeStep ||
                (task.status === "COMPLETED" && index === activeStep);

              const active =
                index === activeStep && task.status !== "COMPLETED";

              return (
                <li
                  key={step.status}
                  className="relative flex items-center gap-3 sm:flex-col sm:gap-2 sm:text-center"
                >
                  {index < steps.length - 1 && (
                    <span
                      aria-hidden="true"
                      className={
                        completed
                          ? "workflow-connector bg-primary/40"
                          : "workflow-connector bg-border"
                      }
                    />
                  )}

                  <div
                    className={
                      completed
                        ? "flex size-12 shrink-0 items-center justify-center rounded-full border border-[#bdd7c8] bg-accent text-primary"
                        : active
                          ? "flex size-12 shrink-0 items-center justify-center rounded-full border border-gold bg-gold-soft text-gold-foreground"
                          : "flex size-12 shrink-0 items-center justify-center rounded-full border bg-muted text-muted-foreground"
                    }
                  >
                    {completed ? (
                      <CheckCircle2 size={23} strokeWidth={1.8} />
                    ) : (
                      <Clock3 size={22} strokeWidth={1.7} />
                    )}
                  </div>

                  <div>
                    <p className="text-sm font-semibold">{step.label}</p>

                    <p className="mt-1 text-xs text-muted-foreground">
                      {completed
                        ? "Yakunlandi"
                        : active
                          ? "Joriy bosqich"
                          : "Kutilmoqda"}
                    </p>
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      </header>

      {delay && (
        <div className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-red-800">
          <AlertCircle size={22} className="shrink-0" />

          <div>
            <p className="font-semibold">Bosqich muddati o'tgan</p>

            <p className="mt-1 text-sm">
              Mas'ul: {delay.responsibleName}. Kechikish:{" "}
              {Math.floor(delay.minutes / 1440)} kun{" "}
              {Math.floor((delay.minutes % 1440) / 60)} soat.
            </p>
          </div>
        </div>
      )}

      {task.returnReason && ["RETURNED", "REJECTED"].includes(task.status) && (
        <div className="rounded-xl border border-orange-200 bg-orange-50 p-4 text-orange-800">
          <p className="font-semibold">{task.status === "REJECTED" ? "Hisobot rad etildi" : "Qaytarish sababi"}</p>
          <p className="mt-1 text-sm">{task.returnReason}</p>
        </div>
      )}

      {task.cancellationReason && (
        <div className="rounded-xl border bg-slate-100 p-4 text-slate-700">
          <p className="font-semibold">Bekor qilish sababi</p>
          <p className="mt-1 text-sm">{task.cancellationReason}</p>
        </div>
      )}

      {notice && (
        <div
          role="status"
          className="rounded-lg bg-emerald-50 p-4 text-sm text-emerald-800"
        >
          {notice}
        </div>
      )}

      {error && !action && (
        <div
          role="alert"
          className="rounded-lg bg-red-50 p-4 text-sm text-red-700"
        >
          {error}
        </div>
      )}

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_340px] 2xl:grid-cols-[minmax(0,1fr)_390px]">
        <div className="space-y-5">
          <section className="rounded-[20px] border bg-card shadow-[0_5px_24px_rgba(23,62,59,0.035)] p-5 md:p-6">
            <h2 className="text-base font-semibold tracking-tight">
              Topshiriq mazmuni
            </h2>

            <p className="mt-4 whitespace-pre-wrap leading-7 text-slate-600">
              {task.description}
            </p>

            <div className="mt-5 grid gap-4 border-t pt-5 sm:grid-cols-2">
              <div>
                <p className="text-xs text-muted-foreground">Yo'nalish</p>
                <p className="mt-1 font-medium">
                  {
                    directions.find((item) => item.id === task.directionId)
                      ?.name
                  }
                </p>
              </div>

              <div>
                <p className="text-xs text-muted-foreground">Mas'ul ijrochi</p>
                <p className="mt-1 font-medium">
                  {executors.find((item) => item.id === task.executorId)?.name}
                </p>
              </div>

              <div>
                <p className="text-xs text-muted-foreground">
                  Dastlabki muddat
                </p>
                <p className="mt-1 font-medium">
                  {formatDate(task.originalDueAt)}
                </p>
              </div>

              <div>
                <p className="text-xs text-muted-foreground">
                  Talab qilingan hisobot
                </p>
                <p className="mt-1 font-medium">
                  {requirementLabels[task.requirement]}
                </p>
              </div>

              {(task.mahallaName || task.organizationName) && (
                <div>
                  <p className="text-xs text-muted-foreground">
                    {task.mahallaName ? "Mahalla" : "Tashkilot"}
                  </p>
                  <p className="mt-1 font-medium">
                    {task.mahallaName ?? task.organizationName}
                  </p>
                </div>
              )}

              <div>
                <p className="text-xs text-muted-foreground">Tasdiqlash usuli</p>
                <p className="mt-1 font-medium">
                  {task.reviewMode === "AI" ? "AI va tekshiruvchi" : "Ikki bosqichli imzo"}
                  {task.isConfidential && ", maxfiy"}
                </p>
              </div>
            </div>

            {task.criteria.length > 0 && (
              <div className="mt-5 border-t pt-5">
                <h3 className="text-sm font-semibold">Hisobotda bo'lishi kerak</h3>
                <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm leading-6">
                  {task.criteria.map((item) => (
                    <li key={item.position}>
                      {item.text}
                      {item.min_files > 1 && (
                        <span className="text-muted-foreground">
                          {" "}
                          (kamida {item.min_files} ta{" "}
                          {item.evidence === "PHOTO" ? "rasm" : item.evidence === "DOCUMENT" ? "hujjat" : "fayl"})
                        </span>
                      )}
                    </li>
                  ))}
                </ol>
              </div>
            )}
          </section>

          {task.submissions.length > 0 && (
            <section className="rounded-[20px] border bg-card shadow-[0_5px_24px_rgba(23,62,59,0.035)]">
              <h2 className="border-b p-5 text-base font-semibold tracking-tight">Hisobotlar va tekshiruv natijasi</h2>
              <div className="divide-y">
                {task.submissions.map((item) => (
                  <div key={item.id} className="p-5">
                    <SubmissionCard
                      submission={item}
                      canReview={canReview && item.status === "MANUAL_REVIEW"}
                      onDone={() => {
                        setNotice("Qaror saqlandi.");
                        void store.refreshTask(task.id).catch(() => undefined);
                      }}
                    />
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Documents */}
          <section className="rounded-[20px] border bg-card shadow-[0_5px_24px_rgba(23,62,59,0.035)]">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b p-5">
              <div>
                <h2 className="text-base font-semibold tracking-tight">
                  Hujjatlar va hisobotlar
                </h2>
                <p className="mt-1 text-xs text-muted-foreground">
                  {task.documents.length} ta hujjat va versiya
                </p>
              </div>

              {hasPermission(user, PERMISSIONS.SUBMIT_REPORT) &&
                !["NEW", "COMPLETED", "CANCELLED"].includes(task.status) && (
                  <button
                    type="button"
                    disabled={uploading}
                    onClick={() => setCameraDialogOpen(true)}
                    className="inline-flex min-h-12 shrink-0 items-center justify-center gap-2.5 rounded-2xl bg-[#176b5f] px-5 text-sm font-semibold text-[#faf9f4] shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:bg-[#12594f] hover:shadow-md active:scale-[0.98]"
                  >
                    <LiveCameraIcon size={20} strokeWidth={1.8} />
                    Suratga olish
                  </button>
                )}

              {cameraDialogOpen && (
                <CameraDocumentDialog
                  initialMode="camera"
                  user={user}
                  tasks={[task]}
                  onClose={() => setCameraDialogOpen(false)}
                  onUploaded={() => {
                    setCameraDialogOpen(false);
                    setError("");
                    setNotice("Hujjat muvaffaqiyatli biriktirildi.");
                  }}
                />
              )}

              {hasPermission(user, PERMISSIONS.SUBMIT_REPORT) &&
                !["NEW", "CANCELLED"].includes(task.status) &&
                task.requirement !== "LIVE_PHOTO" && (
                  <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-lg border px-3 text-sm font-medium text-primary hover:bg-blue-50">
                    <Upload size={17} />
                    {uploading ? "Yuklanmoqda..." : "Fayl biriktirish"}

                    <input
                      type="file"
                      accept=".pdf,.docx,.xlsx,.jpg,.jpeg,.png,.heic,.mp4,.mov"
                      disabled={uploading}
                      className="sr-only"
                      onChange={async (event) => {
                        const file = event.target.files?.[0];
                        event.target.value = "";

                        if (!file) return;

                        setUploading(true);
                        setError("");

                        try {
                          await store.uploadDocument(task.id, user, file);
                          setNotice("Hujjat biriktirildi.");
                        } catch (exception) {
                          setError(
                            exception instanceof Error
                              ? exception.message
                              : "Yuklash muvaffaqiyatsiz.",
                          );
                        } finally {
                          setUploading(false);
                        }
                      }}
                    />
                  </label>
                )}
            </div>

            <div className="divide-y">
              {task.documents.map((document) => (
                <div key={document.id} className="flex items-start gap-4 p-5">
                  <div className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-primary">
                    <FileText size={22} />
                  </div>

                  <div className="min-w-0 flex-1">
                    <p className="break-all text-sm font-semibold">
                      {document.name}
                    </p>

                    <p className="mt-1 text-xs leading-5 text-muted-foreground">
                      {document.uploadedBy} · {document.channel}
                    </p>

                    <p className="text-xs text-muted-foreground">
                      {formatDate(document.uploadedAt)}
                      {" · "}
                      {document.version}-versiya
                      {" · "}
                      {(document.size / 1024).toFixed(1)} KB
                    </p>

                    <p title={document.checksum} className="mt-2 font-mono text-[11px] text-muted-foreground">
                      SHA-256: {document.checksum.slice(0, 12)}...{document.checksum.slice(-8)}
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      setPreview(document);
                      setPreviewOpened(!document.url && document.scanStatus === "SAFE");
                    }}
                    aria-label="Hujjatni ko'rish"
                    className="flex size-11 shrink-0 items-center justify-center rounded-lg border text-primary hover:bg-blue-50"
                  >
                    <Eye size={19} />
                  </button>
                </div>
              ))}

              {task.documents.length === 0 && (
                <p className="p-8 text-center text-sm text-muted-foreground">
                  Hozircha hujjat biriktirilmagan.
                </p>
              )}
            </div>

            {task.reportText && (
              <div className="border-t p-5">
                <h3 className="mb-2 text-sm font-semibold">Matnli hisobot</h3>
                <p className="whitespace-pre-wrap text-sm text-slate-600">
                  {task.reportText}
                </p>
              </div>
            )}

            {isExecutor && hasPermission(user, PERMISSIONS.SUBMIT_REPORT) &&
              task.requirement === "TEXT_ONLY" &&
              EXECUTION_STATUSES.includes(task.status) && (
                <div className="border-t p-5">
                  <label className="mb-2 block text-sm font-medium">
                    Matnli hisobot
                  </label>

                  <textarea
                    value={reportText}
                    onChange={(event) => setReportText(event.target.value)}
                    rows={4}
                    className="w-full rounded-lg border p-3"
                    placeholder="Bajarilgan ishlar to'g'risida hisobot..."
                  />
                </div>
              )}
          </section>

          {/* Comments */}
          <section className="rounded-[20px] border bg-card shadow-[0_5px_24px_rgba(23,62,59,0.035)] p-5">
            <h2 className="text-base font-semibold tracking-tight">
              Izohlar va ko'rsatmalar
            </h2>

            <div className="mt-4 space-y-4">
              {task.comments.map((item) => (
                <article key={item.id} className="rounded-lg bg-slate-50 p-4">
                  <div className="flex flex-wrap justify-between gap-2">
                    <p className="text-sm font-semibold">{item.authorName}</p>
                    <p className="text-xs text-muted-foreground">
                      {formatDate(item.createdAt)}
                    </p>
                  </div>

                  <p className="mt-2 whitespace-pre-wrap text-sm leading-6">
                    {item.text}
                  </p>
                </article>
              ))}

              {task.comments.length === 0 && (
                <p className="text-sm text-muted-foreground">
                  Izohlar mavjud emas.
                </p>
              )}
            </div>

            {hasPermission(user, PERMISSIONS.COMMENT) && (
              <form
                className="mt-5 space-y-3"
                onSubmit={async (event) => {
                  event.preventDefault();

                  try {
                    await store.addComment(task.id, user, comment);
                    setComment("");
                    setError("");
                  } catch (exception) {
                    setError(
                      exception instanceof Error
                        ? exception.message
                        : "Izoh saqlanmadi.",
                    );
                  }
                }}
              >
                <textarea
                  required
                  value={comment}
                  onChange={(event) => setComment(event.target.value)}
                  placeholder="Izoh yoki ko'rsatma yozing..."
                  rows={3}
                  className="w-full rounded-lg border p-3"
                />

                <button className="min-h-11 rounded-lg bg-primary px-4 font-medium text-white">
                  Izoh yuborish
                </button>
              </form>
            )}
          </section>
        </div>

        <aside className="space-y-5">
          <TaskProgressPanel task={task} />

          {/* Actions */}
          <section className="rounded-[20px] border bg-card shadow-[0_5px_24px_rgba(23,62,59,0.035)] p-5">
            <h2 className="text-base font-semibold tracking-tight">
              Topshiriq amallari
            </h2>

            <div className="mt-4 space-y-3">
              {isExecutor && hasPermission(user, PERMISSIONS.ACCEPT_TASK) && task.status === "NEW" && (
                <button
                  onClick={() => openAction("accept")}
                  className="min-h-12 w-full rounded-lg bg-primary font-medium text-white"
                >
                  Qabul qildim
                </button>
              )}

              {isExecutor && hasPermission(user, PERMISSIONS.SUBMIT_REPORT) &&
                EXECUTION_STATUSES.includes(task.status) && (
                  <button
                    onClick={() => openAction("submit")}
                    className="min-h-12 w-full rounded-lg bg-primary font-medium text-white"
                  >
                    Hisobotni topshirish
                  </button>
                )}

              {canSign && (
                <>
                  <button
                    onClick={() => openAction("sign")}
                    className="flex min-h-12 w-full items-center justify-center gap-2 rounded-lg bg-primary font-medium text-white"
                  >
                    <PenLine size={18} />
                    Imzolash
                  </button>

                  {hasPermission(user, PERMISSIONS.RETURN_TASK) && <button
                    onClick={() => openAction("return")}
                    className="flex min-h-12 w-full items-center justify-center gap-2 rounded-lg border border-amber-200 text-amber-700 hover:bg-amber-50"
                  >
                    <RotateCcw size={17} />
                    Qaytarish
                  </button>}
                </>
              )}

              {hasPermission(user, PERMISSIONS.CHANGE_DEADLINE) && (
                <button
                  onClick={() => openAction("deadline")}
                  className="min-h-11 w-full rounded-lg border text-sm font-medium hover:bg-slate-50"
                >
                  Muddatni o'zgartirish
                </button>
              )}

              {hasPermission(user, PERMISSIONS.CANCEL_TASK) &&
                task.status !== "CANCELLED" && (
                  <button
                    onClick={() => openAction("cancel")}
                    className="min-h-11 w-full rounded-lg border border-red-200 text-sm font-medium text-red-600 hover:bg-red-50"
                  >
                    Topshiriqni bekor qilish
                  </button>
                )}

              {task.status === "COMPLETED" && (
                <div className="rounded-lg bg-emerald-50 p-4 text-sm font-medium text-emerald-700">
                  {task.reviewMode === "AI"
                    ? "Hisobot tasdiqlangan va arxivga joylangan."
                    : "Ikki bosqichli tasdiqlash yakunlangan."}
                </div>
              )}
            </div>
          </section>

          {/* Signatures */}
          {task.reviewMode === "SIGNATURE" && (
          <section className="rounded-[20px] border bg-card shadow-[0_5px_24px_rgba(23,62,59,0.035)] p-5">
            <h2 className="text-base font-semibold tracking-tight">
              Imzo zanjiri
            </h2>

            <div className="mt-5 space-y-4">
              {(["DEPUTY", "FINAL"] as const).map((stage) => {
                const signature = signatures.find(
                  (item) => item.stage === stage,
                );

                return (
                  <div key={stage} className="flex items-start gap-3">
                    <div
                      className={`flex size-9 shrink-0 items-center justify-center rounded-full ${
                        signature
                          ? "bg-emerald-50 text-success"
                          : "bg-slate-100 text-slate-400"
                      }`}
                    >
                      {signature ? (
                        <CheckCircle2 size={19} />
                      ) : (
                        <Clock3 size={19} />
                      )}
                    </div>

                    <div>
                      <p className="text-sm font-medium">
                        {stage === "DEPUTY" ? "Birinchi imzo" : "Yakuniy imzo"}
                      </p>

                      {signature ? (
                        <>
                          <p className="mt-1 text-xs text-slate-600">
                            {signature.signerName}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            {formatDate(signature.signedAt)}
                          </p>
                        </>
                      ) : (
                        <p className="mt-1 text-xs text-muted-foreground">
                          Imzo qo'yilmagan
                        </p>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          )}

          {/* Timeline */}
          <section className="rounded-xl border bg-card shadow-[0_5px_24px_rgba(23,62,59,0.035)] p-5">
            <h2 className="text-base font-semibold tracking-tight">
              Harakatlar tarixi
            </h2>

            <div className="mt-5 space-y-5 border-l border-slate-200 pl-4">
              {[...task.timeline].reverse().map((event) => (
                <article key={event.id} className="relative">
                  <span className="absolute -left-5.25 top-1.5 size-2.5 rounded-full border-2 border-white bg-primary" />

                  <p className="text-sm font-medium">{event.action}</p>

                  <p className="mt-1 text-xs leading-5 text-muted-foreground">
                    {event.actorName}
                    <br />
                    {formatDate(event.occurredAt)}
                  </p>

                  {event.reason && (
                    <p className="mt-2 rounded-md bg-slate-50 p-2 text-xs text-slate-600">
                      {event.reason}
                    </p>
                  )}
                </article>
              ))}
            </div>
          </section>
        </aside>
      </div>

      {action && (
        <OfficeDialog
          title={actionLabels[action]}
          description={`${task.number} topshirig'i bo'yicha amalni tasdiqlang.`}
          onClose={() => setAction(null)}
          footer={
            <>
              <button
                onClick={() => setAction(null)}
                className="min-h-11 rounded-xl border px-4"
              >
                Orqaga
              </button>

              <button
                onClick={confirmAction}
                disabled={busy}
                className={action === "cancel"
                  ? "min-h-11 rounded-xl bg-destructive px-5 font-medium text-white"
                  : "min-h-11 rounded-xl bg-primary px-5 font-medium text-white"}
              >
                Tasdiqlash
              </button>
            </>
          }
        >

          {action === "deadline" && (
            <div className="mb-4">
              <label className="mb-2 block text-sm font-medium">
                Yangi ijro muddati
              </label>

              <input
                type="datetime-local"
                value={deadline}
                onChange={(event) => setDeadline(event.target.value)}
                className="min-h-12 w-full rounded-xl border px-3"
              />
            </div>
          )}

          {["return", "cancel", "deadline"].includes(action) && (
            <div>
              <label className="mb-2 block text-sm font-medium">
                Amal sababi
              </label>

              <textarea
                rows={4}
                value={reason}
                onChange={(event) => setReason(event.target.value)}
                placeholder="Sababni yozing..."
                className="w-full rounded-xl border p-4"
              />
            </div>
          )}

          {["accept", "submit", "sign"].includes(action) && (
            <p className="rounded-xl bg-gold-soft p-4 text-sm leading-6 text-gold-foreground">
              Amal bajarilgach, topshiriqning holati va harakatlar
              tarixi yangilanadi.
            </p>
          )}

          {error && (
            <p role="alert" className="mt-4 rounded-xl bg-[#f4e0e0] p-3 text-sm text-destructive">
              {error}
            </p>
          )}

        </OfficeDialog>
      )}

      {preview && (
        <OfficeDialog
          title={preview.name}
          description={`${preview.uploadedBy} · ${formatDate(preview.uploadedAt)}`}
          extraWide
          onClose={() => setPreview(null)}
          footer={
            <>
              <button
                onClick={() => setPreview(null)}
                className="min-h-11 rounded-xl border px-4"
              >
                Yopish
              </button>

              <button
                disabled={!previewOpened || preview.scanStatus !== "SAFE"}
                onClick={() => {
                  void store.markDocumentViewed(task.id, preview.id, user);
                  setPreview(null);
                }}
                className="flex min-h-11 items-center gap-2 rounded-xl bg-primary px-5 font-medium text-white"
              >
                <CheckCircle2 size={17} />
                Ko'rib chiqildi
              </button>
            </>
          }
        >

          {preview.url ? (
            <ReviewDocumentViewer
              key={`${preview.id}-${preview.version}`}
              file={preview}
              onReady={setPreviewOpened}
            />
          ) : (
            <div className="rounded-2xl border bg-background p-7">
              <p className="mb-5 text-xs font-semibold text-gold-foreground">
                Namunaviy hujjat
              </p>

              <h3 className="text-center text-xl font-semibold">
                IJRO HISOBOTI
              </h3>

              <div className="mt-6 space-y-3 text-sm">
                <p><strong>Raqami:</strong> {task.number}</p>
                <p><strong>Topshiriq:</strong> {task.title}</p>
                <p><strong>Ijrochi:</strong> {preview.uploadedBy}</p>
              </div>

              <p className="mt-6 border-t pt-4 text-xs text-muted-foreground">
                Demo ma'lumotlar. Haqiqiy fayl backend orqali olinadi.
              </p>
            </div>
          )}

          <div className="mt-5 space-y-2 rounded-xl bg-muted p-4">
            <p className="text-sm font-medium">
              {preview.version}-versiya
            </p>

            <p className="break-all font-mono text-xs text-muted-foreground">
              SHA-256: {preview.checksum}
            </p>
          </div>

        </OfficeDialog>
      )}
    </section>
  );
}





