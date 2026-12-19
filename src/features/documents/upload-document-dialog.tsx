import { useState } from "react";
import { LoaderCircle, Upload } from "lucide-react";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { FileUploader } from "../../shared/components/files/file-uploader";
import { useTaskStore } from "../tasks/task.store";
import type { Task, User } from "../../shared/types/domain";

interface UploadDocumentDialogProps {
  user: User;
  tasks: Task[];
  onClose: () => void;
  onUploaded: () => void;
}

export function UploadDocumentDialog({
  user,
  tasks,
  onClose,
  onUploaded,
}: UploadDocumentDialogProps) {
  const [taskId, setTaskId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const upload = useTaskStore((state) => state.uploadDocument);

  const available = tasks.filter(
    (task) =>
      !["COMPLETED", "CANCELLED"].includes(task.status) &&
      task.requirement !== "LIVE_PHOTO",
  );

  const selected = available.find((task) => task.id === taskId);

  const existing = selected?.documents.some((item) => item.name === file?.name);

  async function submit() {
    if (!selected || !file || loading) return;

    setLoading(true);
    setError("");

    try {
      await upload(selected.id, user, file);
      onUploaded();
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Faylni yuklashda xatolik yuz berdi.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <OfficeDialog
      title="Hujjat yuklash"
      description="Hujjat biriktiriladigan topshiriqni tanlang."
      onClose={() => {
        if (!loading) onClose();
      }}
      footer={
        <>
          <button
            type="button"
            disabled={loading}
            onClick={onClose}
            className="min-h-11 rounded-lg border px-5 text-sm font-medium hover:bg-muted"
          >
            Bekor qilish
          </button>

          <button
            type="button"
            disabled={!selected || !file || loading}
            onClick={submit}
            className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-primary px-5 text-sm font-medium text-white transition-colors hover:bg-primary/90 disabled:opacity-50"
          >
            {loading ? (
              <LoaderCircle size={17} className="animate-spin" />
            ) : (
              <Upload size={17} />
            )}

            {loading ? "Yuklanmoqda..." : "Yuklash"}
          </button>
        </>
      }
    >
      <div className="space-y-5">
        <div>
          <label
            htmlFor="upload-task"
            className="mb-2 block text-sm font-medium"
          >
            Topshiriq
          </label>

          <OfficeSelect
            id="upload-task"
            value={taskId}
            onChange={(event) => {
              setTaskId(event.target.value);
              setError("");
            }}
            className="min-h-11 w-full rounded-lg border bg-card px-3 text-sm"
          >
            <option value="">Topshiriqni tanlang</option>

            {available.map((task) => (
              <option key={task.id} value={task.id}>
                {`${task.number} · ${task.title}`}
              </option>
            ))}
          </OfficeSelect>

          {!available.length && (
            <p className="mt-2 text-sm text-muted-foreground">
              Hujjat yuklash uchun faol topshiriq mavjud emas.
            </p>
          )}
        </div>

        <FileUploader
          value={file}
          disabled={loading}
          onChange={(value) => {
            setFile(value);
            setError("");
          }}
        />

        {existing && (
          <div className="rounded-lg bg-[#f6ecd6] p-4 text-sm text-[#846122]">
            Shu nomdagi hujjat mavjud. Yangi versiya yaratiladi.
          </div>
        )}

        {selected && selected.signatures.length > 0 && (
          <div className="rounded-lg bg-[#f6ecd6] p-4 text-sm text-[#846122]">
            Yangi hujjat yuklanganda qayta imzolash talab qilinishi mumkin.
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="rounded-lg bg-[#f9e7e6] p-4 text-sm text-destructive"
          >
            {error}
          </div>
        )}
      </div>
    </OfficeDialog>
  );
}
