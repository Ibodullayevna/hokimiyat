import { OfficeSelect } from "../../shared/components/forms/office-select";
import { useEffect, useRef, useState } from "react";
import {
  X,
  FilePlus2,
  Send,
  ClipboardCheck,
  PenLine,
  ShieldCheck,
  FileText,
  Info,
} from "lucide-react";
import { directions } from "../../shared/api/reference";
import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import { useSessionStore } from "../auth/session.store";
import { useTaskStore } from "./task.store";
import {
  executors,
  groups,
  mahallas,
  requirementLabels,
} from "./task.constants";
import type { DocumentRequirement } from "../../shared/types/domain";

interface CreateTaskDialogProps {
  onClose: () => void;
  onCreated: (taskId: string) => void;
}

const fieldClass =
  "min-h-12 w-full rounded-lg border border-input bg-card px-4 text-sm transition-colors hover:border-primary/40 focus:border-primary";

export function CreateTaskDialog({
  onClose,
  onCreated,
}: CreateTaskDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);

  const user = useSessionStore((state) => state.user);
  const createTask = useTaskStore((state) => state.createTask);

  const [submitting, setSubmitting] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [directionId, setDirectionId] = useState(
    user?.directionId ?? "",
  );
  const [groupId, setGroupId] = useState("");
  const [executorId, setExecutorId] = useState("");
  const [dueAt, setDueAt] = useState("");
  const [requirement, setRequirement] =
    useState<DocumentRequirement>("DOCUMENT");
  const [error, setError] = useState("");

  useEffect(() => {
    const dialog = dialogRef.current;

    if (dialog && !dialog.open) {
      dialog.showModal();
    }

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    return () => {
      if (dialog?.open) dialog.close();
      document.body.style.overflow = previousOverflow;
    };
  }, []);

  if (!user) return null;

  const availableDirections = directions.filter((item) =>
    hasPermission(user, PERMISSIONS.VIEW_ALL_TASKS) || item.id === user.directionId,
  );

  const selectedExecutor = executors.find(
    (item) => item.id === executorId,
  );

  const selectedMahalla = mahallas.find(
    (item) => item.id === selectedExecutor?.mahallaId,
  );

  return (
    <dialog
      ref={dialogRef}
      className="task-dialog"
      aria-labelledby="create-task-title"
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <form
        className="flex max-h-[inherit] flex-col overflow-hidden"
        onSubmit={async (event) => {
          event.preventDefault();
          if (submitting) return;
          setError("");
          setSubmitting(true);

          try {
            const taskId = await createTask({
              title,
              description,
              directionId,
              groupId,
              executorId,
              mahallaId: selectedExecutor?.mahallaId,
              dueAt: new Date(`${dueAt}:00+05:00`).toISOString(),
              requirement,
            }, user);

            onCreated(taskId);
          } catch (exception) {
            setError(
              exception instanceof Error
                ? exception.message
                : "Topshiriq yaratilmadi.",
            );
          } finally {
            setSubmitting(false);
          }
        }}
      >

        {/* Modal header */}
        <header className="flex shrink-0 items-center gap-4 border-b px-5 py-5 md:px-7">

          <div className="flex size-12 shrink-0 items-center justify-center rounded-xl bg-accent text-primary">
            <FilePlus2 size={25} strokeWidth={1.7} />
          </div>

          <div className="min-w-0 flex-1">
            <h2
              id="create-task-title"
              className="text-xl font-semibold tracking-tight"
            >
              Yangi topshiriq
            </h2>

            <p className="mt-1 text-xs text-muted-foreground sm:text-sm">
              Topshiriqning mazmuni va ijro parametrlarini belgilang.
            </p>
          </div>

          <button
            type="button"
            aria-label="Modalni yopish"
            onClick={onClose}
            className="flex size-11 shrink-0 items-center justify-center rounded-lg text-muted-foreground hover:bg-muted hover:text-foreground"
          >
            <X size={21} />
          </button>
        </header>

        {/* Scrollable content */}
        <div className="min-h-0 overflow-y-auto">

          <div className="grid gap-6 p-5 md:p-7 lg:grid-cols-[minmax(0,1fr)_250px]">

            <div className="space-y-6">

              <section className="space-y-4">

                <h3 className="text-sm font-semibold text-foreground">
                  Topshiriq ma'lumotlari
                </h3>

                <div>
                  <label
                    htmlFor="new-task-title"
                    className="mb-2 block text-sm font-medium"
                  >
                    Topshiriq nomi
                    <span className="ml-1 text-destructive">*</span>
                  </label>

                  <input
                    id="new-task-title"
                    autoFocus
                    required
                    maxLength={200}
                    value={title}
                    onChange={(event) => setTitle(event.target.value)}
                    placeholder="Topshiriqning qisqacha nomi"
                    className={fieldClass}
                  />

                  <div className="mt-1 flex justify-end text-xs text-muted-foreground">
                    {title.length}/200
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="new-task-description"
                    className="mb-2 block text-sm font-medium"
                  >
                    Topshiriq matni
                    <span className="ml-1 text-destructive">*</span>
                  </label>

                  <textarea
                    id="new-task-description"
                    rows={4}
                    required
                    value={description}
                    onChange={(event) => setDescription(event.target.value)}
                    placeholder="Bajarilishi lozim bo'lgan ishni batafsil yozing..."
                    className="w-full resize-y rounded-lg border border-input bg-card p-4 text-sm leading-6"
                  />
                </div>

              </section>

              <section className="border-t pt-6">

                <h3 className="mb-4 text-sm font-semibold">
                  Ijro parametrlari
                </h3>

                <div className="grid gap-x-4 gap-y-5 sm:grid-cols-2">

                  <div>
                    <label
                      htmlFor="new-task-direction"
                      className="mb-2 block text-sm font-medium"
                    >
                      Yo'nalish *
                    </label>

                    <OfficeSelect
                      required
                      id="new-task-direction"
                      value={directionId}
                      onChange={(event) => {
                        setDirectionId(event.target.value);
                        setGroupId("");
                        setExecutorId("");
                      }}
                      className={fieldClass}
                    >
                      <option value="">Tanlang</option>

                      {availableDirections.map((direction) => (
                        <option key={direction.id} value={direction.id}>
                          {direction.name}
                        </option>
                      ))}
                    </OfficeSelect>
                  </div>

                  <div>
                    <label
                      htmlFor="new-task-group"
                      className="mb-2 block text-sm font-medium"
                    >
                      Telegram guruhi
                    </label>

                    <OfficeSelect
                      id="new-task-group"
                      disabled={!directionId}
                      value={groupId}
                      onChange={(event) => setGroupId(event.target.value)}
                      className={fieldClass}
                    >
                      <option value="">Guruhsiz</option>

                      {groups
                        .filter((group) =>
                          group.directionId === directionId,
                        )
                        .map((group) => (
                          <option key={group.id} value={group.id}>
                            {group.name}
                          </option>
                        ))}
                    </OfficeSelect>
                  </div>

                  <div>
                    <label
                      htmlFor="new-task-executor"
                      className="mb-2 block text-sm font-medium"
                    >
                      Mas'ul ijrochi *
                    </label>

                    <OfficeSelect
                      id="new-task-executor"
                      required
                      disabled={!directionId}
                      value={executorId}
                      onChange={(event) => setExecutorId(event.target.value)}
                      className={fieldClass}
                    >
                      <option value="">Ijrochini tanlang</option>

                      {executors
                        .filter((item) =>
                          item.directionId === directionId,
                        )
                        .map((item) => (
                          <option key={item.id} value={item.id}>
                            {item.name}
                          </option>
                        ))}
                    </OfficeSelect>
                  </div>

                  <div>
                    <label
                      htmlFor="new-task-mahalla"
                      className="mb-2 block text-sm font-medium"
                    >
                      Mahalla
                    </label>

                    <input
                      id="new-task-mahalla"
                      readOnly
                      value={selectedMahalla?.name ?? ""}
                      placeholder="Avtomatik aniqlanadi"
                      className={`${fieldClass} bg-muted text-muted-foreground`}
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="new-task-deadline"
                      className="mb-2 block text-sm font-medium"
                    >
                      Ijro muddati *
                    </label>

                    <input
                      id="new-task-deadline"
                      required
                      type="datetime-local"
                      value={dueAt}
                      onChange={(event) => setDueAt(event.target.value)}
                      className={fieldClass}
                    />

                    <p className="mt-1 text-xs text-muted-foreground">
                      Toshkent vaqti
                    </p>
                  </div>

                  <div>
                    <label
                      htmlFor="new-task-requirement"
                      className="mb-2 block text-sm font-medium"
                    >
                      Talab qilinadigan hisobot *
                    </label>

                    <OfficeSelect
                      id="new-task-requirement"
                      value={requirement}
                      onChange={(event) =>
                        setRequirement(
                          event.target.value as DocumentRequirement,
                        )
                      }
                      className={fieldClass}
                    >
                      {Object.entries(requirementLabels).map(
                        ([value, label]) => (
                          <option key={value} value={value}>
                            {label}
                          </option>
                        ),
                      )}
                    </OfficeSelect>
                  </div>

                </div>
              </section>

              {error && (
                <div
                  role="alert"
                  className="rounded-lg bg-[#f4e0e0] p-4 text-sm text-destructive"
                >
                  {error}
                </div>
              )}

            </div>

            {/* Contextual side panel */}
            <aside className="h-fit space-y-4">

              <div className="rounded-xl bg-muted p-5">

                <h3 className="font-semibold">Ijro jarayoni</h3>

                <div className="mt-6 space-y-5">

                  {[
                    {
                      label: "Qabul qilish",
                      detail: "Mas'ul ijrochi",
                      icon: ClipboardCheck,
                      color: "bg-[#dce9e4] text-[#286f5e]",
                    },
                    {
                      label: "Hisobot yuborish",
                      detail: "Ijro natijasi",
                      icon: FileText,
                      color: "bg-[#e0e8f0] text-[#496883]",
                    },
                    {
                      label: "Birinchi imzo",
                      detail: "Yo'nalish rahbari",
                      icon: PenLine,
                      color: "bg-[#f1e7d4] text-[#91682c]",
                    },
                    {
                      label: "Yakuniy imzo",
                      detail: "Davlat aka",
                      icon: ShieldCheck,
                      color: "bg-[#e8e3f0] text-[#796095]",
                    },
                  ].map(({ label, detail, icon: Icon, color }) => (
                    <div key={label} className="flex items-center gap-3">

                      <div className={`flex size-10 shrink-0 items-center justify-center rounded-lg ${color}`}>
                        <Icon size={19} strokeWidth={1.8} />
                      </div>

                      <div>
                        <p className="text-xs font-semibold">
                          {label}
                        </p>

                        <p className="mt-0.5 text-xs text-muted-foreground">
                          {detail}
                        </p>
                      </div>

                    </div>
                  ))}

                </div>
              </div>

              <div className="flex items-start gap-3 rounded-xl border border-[#cadfd3] bg-[#e3eee8] p-4">
                <Info size={18} className="mt-0.5 shrink-0 text-primary" />

                <p className="text-xs leading-5 text-[#365e50]">
                  Topshiriq faqat ikki imzo qo'yilgandan keyin
                  bajarilgan deb hisoblanadi.
                </p>
              </div>

              {user.role === "MAYOR" && (
                <div className="rounded-xl border border-[#ddd5e9] bg-[#eae7f3] p-4">

                  <p className="text-xs font-semibold text-[#685583]">
                    Hokim topshirig'i
                  </p>

                  <p className="mt-2 text-xs leading-5 text-[#796b8b]">
                    Ushbu topshiriq ustuvor bo'lib,
                    ro'yxatlarda birinchi ko'rsatiladi.
                  </p>
                </div>
              )}

            </aside>

          </div>
        </div>

        {/* Sticky footer */}
        <footer className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-t bg-card px-5 py-4 md:px-7">

          <p className="text-xs text-muted-foreground">
            * Majburiy maydonlar
          </p>

          <div className="ml-auto flex gap-3">

            <button
              type="button"
              onClick={onClose}
              className="min-h-12 rounded-lg border px-5 text-sm font-medium transition-colors hover:bg-muted"
            >
              Bekor qilish
            </button>

            <button
              type="submit"
              disabled={submitting}
              className="inline-flex min-h-12 disabled:opacity-60 items-center justify-center gap-2 rounded-lg bg-primary px-5 text-sm font-medium text-primary-foreground shadow-sm hover:bg-primary/90"
            >
              <Send size={17} />
              Topshiriq berish
            </button>

          </div>
        </footer>

      </form>
    </dialog>
  );
}

