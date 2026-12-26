import { useState } from "react";
import { AlertTriangle, CircleCheck, CircleHelp, CircleX, FileText, Sparkles } from "lucide-react";

import { api } from "../../shared/api/client";
import { useAction } from "../../shared/api/use-api";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { OfficeTextarea } from "../../shared/components/forms/office-textarea";
import { dangerButton, ErrorNote, primaryButton } from "../../shared/components/layout/panel";
import type { Submission, SubmissionAnalysis, SubmissionStatus } from "../../shared/types/domain";
import { formatDate } from "../tasks/task.constants";

const STATUS: Record<SubmissionStatus, { label: string; variant: "info" | "warning" | "success" | "danger" | "neutral" }> = {
  QUEUED: { label: "Navbatda", variant: "info" },
  PROCESSING: { label: "AI tekshirmoqda", variant: "info" },
  MANUAL_REVIEW: { label: "Qo'lda tekshiruvda", variant: "warning" },
  APPROVED: { label: "Tasdiqlandi", variant: "success" },
  REJECTED: { label: "Rad etildi", variant: "danger" },
  CANCELLED: { label: "Bekor qilindi", variant: "neutral" },
};

const CRITERION = {
  met: { icon: CircleCheck, label: "Bajarilgan", color: "text-[#287454]" },
  not_met: { icon: CircleX, label: "Bajarilmagan", color: "text-[#a33e43]" },
  unclear: { icon: CircleHelp, label: "Aniq emas", color: "text-[#846122]" },
};

const RELEVANCE = {
  relevant: { label: "Mos", variant: "success" as const },
  irrelevant: { label: "Mos emas", variant: "danger" as const },
  unclear: { label: "Aniq emas", variant: "neutral" as const },
};

export function SubmissionBadge({ status }: { status: SubmissionStatus }) {
  return (
    <OfficeBadge dot variant={STATUS[status].variant}>
      {STATUS[status].label}
    </OfficeBadge>
  );
}

export function AnalysisDetails({ analysis }: { analysis: SubmissionAnalysis }) {
  const local = analysis.provider === "local";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <Sparkles size={15} className="text-primary" />
        {local ? (
          <span>Tizimning ichki tekshiruvi. AI bu hisobotni baholamagan.</span>
        ) : (
          <span>
            AI tahlili ({analysis.model})
            {analysis.confidence !== null && `, ishonch ko'rsatkichi ${analysis.confidence}%`}
          </span>
        )}
      </div>

      {analysis.summary && <p className="text-sm leading-6">{analysis.summary}</p>}

      {analysis.criteria.length > 0 && (
        <ul className="space-y-2">
          {analysis.criteria.map((item) => {
            const { icon: Icon, label, color } = CRITERION[item.status];
            return (
              <li key={item.number} className="flex gap-3 rounded-[14px] bg-muted p-3">
                <Icon size={18} aria-label={label} className={`mt-0.5 shrink-0 ${color}`} />
                <div className="min-w-0 text-sm">
                  <p className="font-medium">{item.text}</p>
                  <p className="mt-1 text-xs leading-5 text-muted-foreground">
                    {label}. {item.explanation}
                  </p>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      {analysis.files.map((file) => (
        <article key={file.document} className="rounded-[14px] border p-3 text-sm">
          <div className="flex flex-wrap items-center gap-2">
            <FileText size={16} className="shrink-0 text-primary" />
            <span className="min-w-0 break-all font-medium">{file.name}</span>
            {!local && <OfficeBadge variant={RELEVANCE[file.relevance].variant}>{RELEVANCE[file.relevance].label}</OfficeBadge>}
          </div>
          {file.description && <p className="mt-2 leading-6 text-muted-foreground">{file.description}</p>}
          <dl className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted-foreground">
            {file.unit_name && <div>Hujjatdagi nom: {file.unit_name}</div>}
            {file.document_date && <div>Hujjat sanasi: {file.document_date}</div>}
            {file.metadata.taken_at && <div>Olingan vaqti: {formatDate(file.metadata.taken_at)}</div>}
            {file.metadata.location && <div>Joylashuv: {file.metadata.location}</div>}
          </dl>
          {file.flags.map((flag) => (
            <p key={flag.code} className="mt-2 flex gap-2 rounded-[10px] bg-[#f6ecd6] p-2.5 text-xs leading-5 text-[#705118]">
              <AlertTriangle size={15} className="mt-0.5 shrink-0" />
              <span>
                {flag.text}
                {flag.other_number && ` (${flag.other_number})`}
              </span>
            </p>
          ))}
          {file.issues.length > 0 && (
            <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-muted-foreground">
              {file.issues.map((issue) => (
                <li key={issue}>{issue}</li>
              ))}
            </ul>
          )}
        </article>
      ))}
    </div>
  );
}

export function DecideForm({ submissionId, onDone }: { submissionId: string; onDone: () => void }) {
  const [comment, setComment] = useState("");
  const { busy, error, setError, run } = useAction();

  async function decide(decision: "APPROVED" | "REJECTED") {
    if (decision === "REJECTED" && !comment.trim()) {
      setError("Rad etish sababini yozing. Ijrochi shu matnni ko'radi.");
      return;
    }
    if (await run(() => api.post(`/submissions/${submissionId}/decide/`, { decision, comment }))) onDone();
  }

  return (
    <div className="space-y-3 border-t pt-4">
      <OfficeTextarea
        label="Tekshiruvchi izohi"
        value={comment}
        onChange={setComment}
        rows={2}
        placeholder="Rad etilsa, nimani to'g'rilash kerakligini yozing..."
      />
      <ErrorNote text={error} />
      <div className="flex flex-wrap gap-3">
        <button type="button" disabled={busy} onClick={() => void decide("APPROVED")} className={primaryButton}>
          <CircleCheck size={17} />
          Tasdiqlash
        </button>
        <button type="button" disabled={busy} onClick={() => void decide("REJECTED")} className={dangerButton}>
          <CircleX size={17} />
          Rad etish va qaytarish
        </button>
      </div>
    </div>
  );
}

const SOURCES = { AI: "AI", HUMAN: "Tekshiruvchi", SYSTEM: "Tizim" };
const DECISIONS = { APPROVED: "tasdiqladi", REJECTED: "rad etdi", MANUAL_REVIEW: "qo'lda tekshirishga yubordi" };

/** One report: text, analysis, decisions and, for a reviewer, the decision form. */
export function SubmissionCard({
  submission,
  canReview = false,
  onDone,
}: {
  submission: Submission;
  canReview?: boolean;
  onDone?: () => void;
}) {
  return (
    <article className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h3 className="text-sm font-semibold">{submission.number}-hisobot</h3>
        <SubmissionBadge status={submission.status} />
        <span className="text-xs text-muted-foreground">
          {submission.submitted_by_name}, {formatDate(submission.created_at)}
          {submission.channel === "TELEGRAM" && ", Telegram"}
        </span>
      </div>

      {submission.waiting_note && (
        <p className="rounded-[14px] bg-[#e5eef6] p-3 text-sm text-[#365f86]">AI kutilmoqda: {submission.waiting_note}</p>
      )}
      {submission.reason && (
        <p className="rounded-[14px] bg-muted p-3 text-sm leading-6">
          <span className="font-medium">Xulosa: </span>
          {submission.reason}
        </p>
      )}
      {submission.text && (
        <p className="text-sm leading-6 whitespace-pre-wrap text-muted-foreground">{submission.text}</p>
      )}
      {submission.analysis && <AnalysisDetails analysis={submission.analysis} />}

      {submission.decisions.length > 0 && (
        <ul className="space-y-1.5 border-t pt-3 text-xs leading-5 text-muted-foreground">
          {submission.decisions.map((item) => (
            <li key={item.id}>
              {formatDate(item.created_at)}: {SOURCES[item.source]}
              {item.source === "HUMAN" && ` ${item.reviewer_name}`} {DECISIONS[item.decision]}
              {item.source === "HUMAN" && item.comment && `. ${item.comment}`}
            </li>
          ))}
        </ul>
      )}

      {canReview && onDone && <DecideForm submissionId={submission.id} onDone={onDone} />}
    </article>
  );
}
