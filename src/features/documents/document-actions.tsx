import { useState } from "react";

import { Download, History, FileCheck2, LoaderCircle } from "lucide-react";

import type { Task, TaskDocument, User } from "../../shared/types/domain";

import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { OfficeTooltip } from "../../shared/components/overlays/office-tooltip";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { FileIcon } from "../../shared/components/files/file-icon";
import { formatDate } from "../tasks/task.constants";
import { formatFileSize } from "../../shared/lib/format-file-size";

import { downloadDocument, downloadExecutionAct } from "./document-files";

interface DocumentActionsProps {
  task: Task;
  file: TaskDocument;
  user: User;
}

export function DocumentActions({ task, file, user }: DocumentActionsProps) {
  const [historyOpen, setHistoryOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const versions = task.documents
    .filter((item) => item.name === file.name)
    .sort((a, b) => b.version - a.version);

  async function download(item?: TaskDocument) {
    if (loading) return;

    setLoading(true);
    setError("");

    try {
      const logged = item
        ? await downloadDocument(task, item, user)
        : await downloadExecutionAct(task, user);

      if (!logged) {
        setError("Yuklash boshlandi, ammo jurnalga yozilmadi.");
      }
    } catch (error) {
      setError(
        error instanceof Error ? error.message : "Yuklashda xatolik yuz berdi.",
      );
    } finally {
      setLoading(false);
    }
  }

  const button =
    "inline-flex size-11 shrink-0 items-center justify-center rounded-[14px] border bg-card text-primary transition-all duration-200 hover:border-primary/30 hover:bg-accent active:scale-95 disabled:opacity-40";

  return (
    <>
      <OfficeTooltip label="Yuklab olish">
        <button
          type="button"
          aria-label="Yuklab olish"
          disabled={loading || file.scanStatus !== "SAFE"}
          onClick={() => download(file)}
          className={button}
        >
          {loading ? (
            <LoaderCircle size={17} className="animate-spin" />
          ) : (
            <Download size={18} strokeWidth={1.7} />
          )}
        </button>
      </OfficeTooltip>

      <OfficeTooltip label="Versiyalar tarixi">
        <button
          type="button"
          aria-label="Versiyalar tarixi"
          onClick={() => {
            setError("");
            setHistoryOpen(true);
          }}
          className={button}
        >
          <History size={18} strokeWidth={1.7} />
        </button>
      </OfficeTooltip>

      {task.status === "COMPLETED" && (
        <OfficeTooltip label="Ijro dalolatnomasi">
          <button
            type="button"
            aria-label="Ijro dalolatnomasini yuklab olish"
            disabled={loading}
            onClick={() => download()}
            className="inline-flex size-11 shrink-0 items-center justify-center rounded-[14px] border border-[#e7d5af] bg-[#f7f0e2] text-[#906b2f] transition-colors hover:bg-[#efdfbd]"
          >
            <FileCheck2 size={18} strokeWidth={1.7} />
          </button>
        </OfficeTooltip>
      )}

      {error && !historyOpen && (
        <p role="alert" className="w-full text-xs text-destructive">
          {error}
        </p>
      )}

      {historyOpen && (
        <OfficeDialog
          title="Versiyalar tarixi"
          description={task.number}
          onClose={() => setHistoryOpen(false)}
        >
          <div className="space-y-4">
            <div className="flex items-center gap-3 rounded-lg bg-muted p-4">
              <FileIcon name={file.name} />

              <div className="min-w-0">
                <p className="break-all text-sm font-semibold">{file.name}</p>

                <p className="mt-1 text-xs text-muted-foreground">
                  Jami {versions.length} ta versiya
                </p>
              </div>
            </div>

            {versions.map((item, index) => (
              <div
                key={item.id}
                className="flex items-center justify-between gap-3 rounded-[16px] border p-4"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold">
                      Versiya {item.version}
                    </span>

                    {index === 0 && (
                      <OfficeBadge variant="success">Amaldagi</OfficeBadge>
                    )}
                  </div>

                  <p className="mt-2 text-sm">{item.uploadedBy}</p>

                  <p className="mt-1 text-xs text-muted-foreground">
                    {formatDate(item.uploadedAt)}
                  </p>

                  <p className="mt-1 text-xs text-muted-foreground">
                    {item.url ? formatFileSize(item.size) : "Namuna"}
                    {" · "}
                    {item.channel}
                  </p>
                </div>

                <button
                  type="button"
                  aria-label={`${item.version}-versiyani yuklab olish`}
                  disabled={loading || item.scanStatus !== "SAFE"}
                  className={button}
                  onClick={() => download(item)}
                >
                  <Download size={18} />
                </button>
              </div>
            ))}

            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
          </div>
        </OfficeDialog>
      )}
    </>
  );
}
