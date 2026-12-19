import { useSettingsStore } from "../../../features/settings/settings.store";
import { useRef, useState } from "react";
import { CloudUpload, X } from "lucide-react";
import { FileIcon } from "./file-icon";
import { formatFileSize } from "../../lib/format-file-size";

interface FileUploaderProps {
  value: File | null;
  onChange: (file: File | null) => void;
  disabled?: boolean;
  maxSizeMB?: number;
}

const extensions = [
  "pdf", "docx", "xlsx",
  "jpg", "jpeg", "png", "heic",
];

export function FileUploader({
  value,
  onChange,
  disabled = false,
  maxSizeMB: customLimit,
}: FileUploaderProps) {
  const input = useRef<HTMLInputElement>(null);

  const configuredLimit = useSettingsStore(
    (state) => state.settings.fileLimit,
  );

  const maxSizeMB = Math.min(
    customLimit ?? configuredLimit,
    configuredLimit,
  );

  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");

  function selectFile(file?: File) {
    if (!file || disabled) return;

    setError("");

    const extension = file.name.split(".").pop()?.toLowerCase();

    if (!extensions.includes(extension ?? "")) {
      setError("Ushbu fayl formatiga ruxsat berilmagan.");
      return;
    }

    if (file.size === 0) {
      setError("Bo'sh faylni yuklab bo'lmaydi.");
      return;
    }

    if (file.size > maxSizeMB * 1024 * 1024) {
      setError(`Fayl hajmi ${maxSizeMB} MB dan oshmasligi kerak.`);
      return;
    }

    onChange(file);
  }

  return (
    <div className="space-y-3">
      <input
        ref={input}
        type="file"
        hidden
        disabled={disabled}
        accept={extensions.map((item) => `.${item}`).join(",")}
        onChange={(event) => {
          selectFile(event.target.files?.[0]);
          event.target.value = "";
        }}
      />

      {!value ? (
        <button
          type="button"
          disabled={disabled}
          onClick={() => input.current?.click()}
          onDragOver={(event) => {
            event.preventDefault();
            if (!disabled) setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            if (event.dataTransfer.files.length > 1) {
              setError("Bir vaqtda bitta fayl tanlang.");
              return;
            }
            selectFile(event.dataTransfer.files[0]);
          }}
          className={`flex min-h-52 w-full flex-col items-center justify-center rounded-[20px] border-2 border-dashed p-6 text-center transition-all duration-200 ${
            dragging
              ? "border-primary bg-accent"
              : "border-[#ccd9d1] bg-[#f3f6f1] hover:border-primary/60 hover:bg-accent/50"
          }`}
        >
          <span className="mb-4 flex size-14 items-center justify-center rounded-[18px] bg-[#dfede6] text-primary">
            <CloudUpload size={27} strokeWidth={1.7} />
          </span>

          <span className="text-sm font-semibold">
            Faylni shu yerga olib keling
          </span>

          <span className="mt-1 text-sm text-primary">
            yoki qurilmadan tanlang
          </span>

          <span className="mt-4 text-xs leading-5 text-muted-foreground">
            PDF, DOCX, XLSX, JPG, PNG, HEIC
            <br />
            Maksimal hajm: {maxSizeMB} MB
          </span>
        </button>
      ) : (
        <div className="flex items-center gap-3 rounded-[18px] border border-[#c6ddd0] bg-[#edf5ef] p-4">
          <FileIcon name={value.name} />

          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold">
              {value.name}
            </p>

            <p className="mt-1 text-xs text-muted-foreground">
              {formatFileSize(value.size)}
            </p>
          </div>

          <button
            type="button"
            disabled={disabled}
            aria-label="Faylni olib tashlash"
            onClick={() => {
              onChange(null);
              setError("");
            }}
            className="flex size-10 items-center justify-center rounded-xl text-muted-foreground hover:bg-red-100 hover:text-red-600"
          >
            <X size={17} />
          </button>
        </div>
      )}

      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}

