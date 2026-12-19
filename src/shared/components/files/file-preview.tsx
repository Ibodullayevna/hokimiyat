import { useState } from "react";

import {
  Download,
  ChevronDown,
  Info,
  ShieldCheck,
} from "lucide-react";

import type { TaskDocument } from "../../types/domain";
import { formatFileSize } from "../../lib/format-file-size";

import { FileIcon } from "./file-icon";
import { OfficeDialog } from "../overlays/office-dialog";
import { OfficeBadge } from "../data-display/office-badge";
import { DocumentViewer } from "./document-viewer";

interface FilePreviewProps {
  file: TaskDocument;
  onClose: () => void;
  onDownload?: () => void;
  sample?: boolean;
}

export function FilePreview({
  file,
  onClose,
  onDownload,
  sample = false,
}: FilePreviewProps) {
  const [details, setDetails] = useState(false);

  const safe = file.scanStatus === "SAFE";

  const channel = {
    WEB: "Web platforma",
    TELEGRAM: "Telegram",
    TABLET: "Planshet",
  };

  const metadata = [
    ["Yuklagan shaxs", file.uploadedBy],
    ["Fayl hajmi", formatFileSize(file.size)],
    ["Versiya", `v${file.version}`],
    ["Manba", channel[file.channel]],
    [
      "Yuklangan vaqt",
      new Intl.DateTimeFormat("uz-UZ", {
        timeZone: "Asia/Tashkent",
        dateStyle: "short",
        timeStyle: "short",
      }).format(new Date(file.uploadedAt)),
    ],
    [
      "Format",
      file.name.split(".").pop()?.toUpperCase() ?? "—",
    ],
  ];

  return (
    <OfficeDialog
      title="Hujjatni ko'rish"
      extraWide
      onClose={onClose}
      footer={
        <>
          <button
            type="button"
            onClick={onClose}
            className="min-h-11 rounded-[14px] border px-5 text-sm font-medium transition-colors hover:bg-muted"
          >
            Yopish
          </button>

          {safe && file.url && (
            <a
              href={file.url}
              download={sample ? `DEMO-${file.name}` : file.name}
              onClick={onDownload}
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] bg-primary px-5 text-sm font-medium text-white transition-colors hover:bg-primary/90"
            >
              <Download size={17} />
              Yuklab olish
            </a>
          )}
        </>
      }
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-3">
          <FileIcon name={file.name} />

          <div className="min-w-0 flex-1">
            <h3 className="break-all text-sm font-semibold">
              {file.name}
            </h3>

            <p className="mt-1 text-xs text-muted-foreground">
              {formatFileSize(file.size)}
              {" · "}
              v{file.version}
              {" · "}
              {channel[file.channel]}
            </p>
          </div>

          {sample && (
            <OfficeBadge variant="gold">
              Namuna
            </OfficeBadge>
          )}

          <OfficeBadge
            dot
            variant={
              safe
                ? "success"
                : file.scanStatus === "PENDING"
                  ? "warning"
                  : "danger"
            }
          >
            {safe
              ? "Tekshirilgan (demo)"
              : file.scanStatus === "PENDING"
                ? "Kutilmoqda"
                : "Rad etilgan"}
          </OfficeBadge>

          <button
            type="button"
            aria-expanded={details}
            onClick={() => setDetails((value) => !value)}
            className="inline-flex min-h-11 items-center gap-2 rounded-[14px] border px-4 text-sm font-medium text-primary transition-colors hover:bg-accent"
          >
            <Info size={17} />

            Tafsilotlar

            <ChevronDown
              size={16}
              className={`transition-transform duration-200 ${
                details ? "rotate-180" : ""
              }`}
            />
          </button>
        </div>

        {details && (
          <div className="space-y-4 rounded-[18px] border bg-muted/60 p-5">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {metadata.map(([label, value]) => (
                <div key={label}>
                  <p className="text-xs text-muted-foreground">
                    {label}
                  </p>

                  <p className="mt-1 break-words text-sm font-medium">
                    {value}
                  </p>
                </div>
              ))}
            </div>

            <div className="border-t pt-4">
              <p className="flex items-center gap-2 text-xs font-semibold text-primary">
                <ShieldCheck size={16} />
                SHA-256
              </p>

              <p className="mt-2 break-all font-mono text-xs text-muted-foreground">
                {file.checksum || "Mavjud emas"}
              </p>
            </div>
          </div>
        )}

        <DocumentViewer
          key={`${file.id}-${file.version}`}
          file={file}
        />
      </div>
    </OfficeDialog>
  );
}
