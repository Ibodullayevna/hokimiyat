import { useState } from "react";
import { Check, Download, FileText, RefreshCw, X } from "lucide-react";

import { api } from "../../shared/api/client";
import { useAction, useApi } from "../../shared/api/use-api";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { ProgressBar } from "../../shared/components/data-display/progress-bar";
import { OfficeInput } from "../../shared/components/forms/office-input";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { ErrorNote, Panel, primaryButton, secondaryButton, selectClass } from "../../shared/components/layout/panel";
import type { Task } from "../../shared/types/domain";
import type { TaskMonitoring, TaskProtocol } from "../monitoring/monitoring.types";
import { formatDate } from "./task.constants";

const WAITING = ["QUEUED", "RUNNING"];

/** Percent, confirmed quantity, protocols and the final PDF of one task. */
export function TaskProgressPanel({ task }: { task: Task }) {
  // A change of the task (new file, decision) loads the panel again.
  const { data, error, reload } = useApi<TaskMonitoring>(`/tasks/${task.id}/monitoring/`, {
    v: `${task.status}-${task.documents.length}`,
  });
  const { busy, error: actionError, run } = useAction();
  const [quantity, setQuantity] = useState("");
  const [document, setDocument] = useState("");

  if (!data) return error ? <ErrorNote text={error} /> : null;

  const post = async (path: string, body: object = {}) => {
    const done = await run(() => api.post(`/tasks/${task.id}/${path}/`, body));
    if (done) reload();
    return done;
  };
  const measured = task.targetQty !== null || Boolean(data.quantity_text);
  const linked = new Set(data.protocols.flatMap((item) => item.files.map((file) => file.name)));
  const candidates = task.documents.filter((item) => !linked.has(item.name));

  return (
    <Panel title="Ijro foizi">
      <div className="space-y-5">
        <div>
          <p className="mb-3 text-3xl font-semibold tabular-nums">{data.percent}%</p>
          <ProgressBar value={data.percent} label="Ijro foizi" showValue={false} />
        </div>

        {measured && (
          <div className="space-y-3 border-t pt-4">
            <div>
              <p className="text-xs text-muted-foreground">Bajarilgan hajm</p>
              <p className="mt-1 text-sm font-medium">
                {data.quantity_text || `Hali ma'lum emas, maqsad ${Number(task.targetQty)} ${task.unit}`}
              </p>
            </div>
            {data.can_confirm && (
              <form
                className="flex items-end gap-2"
                onSubmit={async (event) => {
                  event.preventDefault();
                  if (await post("confirm-quantity", { quantity })) setQuantity("");
                }}
              >
                <div className="min-w-0 flex-1">
                  <OfficeInput
                    label={`Hajmni tasdiqlash${task.unit ? ` (${task.unit})` : ""}`}
                    type="number"
                    min={0}
                    step="0.01"
                    required
                    value={quantity}
                    onChange={(event) => setQuantity(event.target.value)}
                  />
                </div>
                <button type="submit" disabled={busy} className={primaryButton}>
                  Saqlash
                </button>
              </form>
            )}
          </div>
        )}

        {(task.requiresProtocol || data.protocols.length > 0) && (
          <div className="space-y-3 border-t pt-4">
            <div className="flex items-center justify-between gap-3">
              <p className="text-sm font-semibold">Bayonnoma</p>
              {task.requiresProtocol && (
                <OfficeBadge variant={data.protocol_problem ? "warning" : "success"}>
                  {data.protocol_problem ? "Kutilmoqda" : "Bor"}
                </OfficeBadge>
              )}
            </div>
            {data.protocol_problem && (
              <p className="text-xs leading-5 text-muted-foreground">{data.protocol_problem}</p>
            )}
            {data.protocols.map((item) => (
              <ProtocolCard
                key={item.id}
                protocol={item}
                canConfirm={data.can_confirm}
                busy={busy}
                onDecide={(confirmed) => void post("protocol-decision", { protocol: item.id, confirmed })}
              />
            ))}
            {data.can_confirm && data.protocol_problem && candidates.length > 0 && (
              <div className="space-y-2">
                <OfficeSelect
                  aria-label="Bayonnoma fayli"
                  value={document}
                  onChange={(event) => setDocument(event.target.value)}
                  className={selectClass}
                >
                  <option value="">Fayllardan bayonnomani tanlang</option>
                  {candidates.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </OfficeSelect>
                {document && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={async () => {
                      if (await post("protocol", { document })) setDocument("");
                    }}
                    className={`${secondaryButton} w-full`}
                  >
                    Bayonnoma sifatida tasdiqlash
                  </button>
                )}
              </div>
            )}
          </div>
        )}

        {["COMPLETED", "CANCELLED"].includes(task.status) && (
          <div className="space-y-3 border-t pt-4">
            <p className="text-sm font-semibold">Yakuniy PDF</p>
            {data.portfolio?.url && (
              <a href={data.portfolio.url} target="_blank" rel="noreferrer" className={`${primaryButton} w-full`}>
                <Download size={17} />
                PDF ni ochish ({data.portfolio.pages} bet)
              </a>
            )}
            <div className="flex items-center justify-between gap-3">
              <p className="text-xs leading-5 text-muted-foreground">
                {data.portfolio
                  ? data.portfolio.built_at && data.portfolio.status === "DONE"
                    ? `Tayyorlangan: ${formatDate(data.portfolio.built_at)}`
                    : `Holati: ${data.portfolio.status_label}`
                  : "Hali tayyorlanmagan"}
              </p>
              <button
                type="button"
                disabled={busy}
                aria-label={data.portfolio && WAITING.includes(data.portfolio.status) ? "Holatni yangilash" : "Qayta tayyorlash"}
                title={data.portfolio && WAITING.includes(data.portfolio.status) ? "Holatni yangilash" : "Qayta tayyorlash"}
                onClick={() =>
                  data.portfolio && WAITING.includes(data.portfolio.status) ? reload() : void post("portfolio")
                }
                className="flex size-11 shrink-0 items-center justify-center rounded-[14px] text-primary hover:bg-accent"
              >
                <RefreshCw size={17} />
              </button>
            </div>
          </div>
        )}

        <ErrorNote text={actionError} />
      </div>
    </Panel>
  );
}

interface ProtocolCardProps {
  protocol: TaskProtocol;
  canConfirm: boolean;
  busy: boolean;
  onDecide: (confirmed: boolean) => void;
}

function ProtocolCard({ protocol, canConfirm, busy, onDecide }: ProtocolCardProps) {
  const waiting = WAITING.includes(protocol.status);
  const title = [protocol.number && `№${protocol.number}`, protocol.date].filter(Boolean).join(", ");
  const status = protocol.confirmed ? "Tasdiqlangan" : waiting ? "O'qilmoqda" : "Tasdiqlanmagan";

  return (
    <article className="space-y-3 rounded-[14px] bg-muted p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-medium">{title || "Bayonnoma"}</p>
        <OfficeBadge variant={protocol.confirmed ? "success" : waiting ? "info" : "warning"}>{status}</OfficeBadge>
      </div>
      {protocol.summary && <p className="text-xs leading-5">{protocol.summary}</p>}
      {protocol.items
        .filter((item) => item.text !== protocol.summary)
        .map((item, index) => (
          <p key={index} className="border-l-2 border-primary/30 pl-3 text-xs leading-5">
            {item.text}
            {item.quantity !== null && ` (${Number(item.quantity)} ${item.unit})`}
            {item.linked_by_label && (
              <span className="block text-muted-foreground">Bog'lagan: {item.linked_by_label}</span>
            )}
          </p>
        ))}
      {!protocol.confirmed && protocol.note && (
        <p className="text-xs leading-5 text-muted-foreground">{protocol.note}</p>
      )}
      {protocol.files.map((file) => (
        <a
          key={file.url}
          href={file.url}
          target="_blank"
          rel="noreferrer"
          className="flex min-h-9 items-center gap-2 text-xs font-medium break-all text-primary hover:underline"
        >
          <FileText size={15} className="shrink-0" />
          {file.name}
        </a>
      ))}
      {canConfirm && !waiting && (
        <div className="flex flex-wrap gap-2">
          {!protocol.confirmed && (
            <button type="button" disabled={busy} onClick={() => onDecide(true)} className={`${secondaryButton} flex-1`}>
              <Check size={16} />
              Tasdiqlash
            </button>
          )}
          {(protocol.confirmed || protocol.status !== "REJECTED") && (
            <button type="button" disabled={busy} onClick={() => onDecide(false)} className={`${secondaryButton} flex-1`}>
              <X size={16} />
              Rad etish
            </button>
          )}
        </div>
      )}
    </article>
  );
}
