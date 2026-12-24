import { useState } from "react";
import { Link } from "react-router-dom";

import {
  ArrowRight,
  ArrowUpRight,
  CalendarClock,
  Check,
  ChevronDown,
  MessageSquareText,
  X,
} from "lucide-react";

import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import type { Task, User } from "../../shared/types/domain";

import type { ExtensionRequest } from "./extension.store";

import { formatDate } from "../tasks/task.constants";
import { formatDuration } from "../../shared/lib/format-duration";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { WorkflowProgress } from "../../shared/components/data-display/workflow-progress";

type Action = "opinion" | "approve" | "reject";

interface ExtensionCardProps {
  task: Task;
  request: ExtensionRequest;
  user: User;
  onAction: (action: Action, request: ExtensionRequest) => void;
}

const labels = {
  DEPUTY_REVIEW: "O'rinbosar ko'rigida",
  FINAL_REVIEW: "Yakuniy qaror kutilmoqda",
  APPROVED: "Tasdiqlangan",
  REJECTED: "Rad etilgan",
};

const variants = {
  DEPUTY_REVIEW: "warning",
  FINAL_REVIEW: "purple",
  APPROVED: "success",
  REJECTED: "danger",
} as const;

export function ExtensionCard({
  task,
  request,
  user,
  onAction,
}: ExtensionCardProps) {
  const [expanded, setExpanded] = useState(false);

  const difference = Math.max(
    0,
    Math.round(
      (Date.parse(request.requestedDueAt) - Date.parse(request.originalDueAt)) /
        60000,
    ),
  );

  const finished =
    request.status === "APPROVED" || request.status === "REJECTED";

  const primary =
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] bg-primary px-4 text-sm font-medium text-white transition-all duration-200 hover:bg-primary/90 active:scale-[0.98]";

  return (
    <article className="overflow-hidden rounded-[20px] border bg-card transition-all duration-200 hover:border-primary/25 hover:shadow-[0_5px_16px_rgba(23,62,59,0.04)]">
      <div className="p-5">
        <div className="grid items-center gap-5 xl:grid-cols-[1.3fr_1.2fr_auto]">
          <div className="flex min-w-0 items-start gap-4">
            <div className="flex size-12 shrink-0 items-center justify-center rounded-[16px] bg-accent text-primary">
              <CalendarClock size={23} strokeWidth={1.7} />
            </div>

            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-3">
                <Link
                  to={`/tasks/${task.id}`}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline"
                >
                  {task.number}
                  <ArrowUpRight size={14} />
                </Link>

                <OfficeBadge dot variant={variants[request.status]}>
                  {labels[request.status]}
                </OfficeBadge>
              </div>

              <h3 className="mt-2 text-[15px] font-semibold leading-6">
                {task.title}
              </h3>

              <p className="mt-1.5 text-xs text-muted-foreground">
                {request.requestedBy}
                {" · "}
                {formatDate(request.createdAt)}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-[16px] bg-[#f0f3ee] px-4 py-4">
            <div>
              <p className="text-xs text-muted-foreground">Avvalgi muddat</p>

              <p className="mt-1.5 text-sm font-medium">
                {formatDate(request.originalDueAt)}
              </p>
            </div>

            <ArrowRight size={19} strokeWidth={1.8} className="text-primary" />

            <div>
              <p className="text-xs text-muted-foreground">So'ralgan muddat</p>

              <p className="mt-1.5 text-sm font-semibold text-primary">
                {formatDate(request.requestedDueAt)}
              </p>
            </div>

            <OfficeBadge variant="gold">
              +{formatDuration(difference)}
            </OfficeBadge>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {hasPermission(user, PERMISSIONS.REVIEW_EXTENSION) && request.status === "DEPUTY_REVIEW" && (
              <button
                type="button"
                className={primary}
                onClick={() => onAction("opinion", request)}
              >
                <MessageSquareText size={17} />
                Fikr bildirish
              </button>
            )}

            {hasPermission(user, PERMISSIONS.APPROVE_EXTENSION) &&
              request.status === "FINAL_REVIEW" && (
                <>
                  <button
                    type="button"
                    className="inline-flex min-h-11 items-center gap-2 rounded-[14px] border border-[#e8c5c2] px-4 text-sm font-medium text-destructive transition-colors hover:bg-[#f9e7e6]"
                    onClick={() => onAction("reject", request)}
                  >
                    <X size={17} />
                    Rad etish
                  </button>

                  <button
                    type="button"
                    className={primary}
                    onClick={() => onAction("approve", request)}
                  >
                    <Check size={17} />
                    Tasdiqlash
                  </button>
                </>
              )}

            <button
              type="button"
              aria-expanded={expanded}
              onClick={() => setExpanded((value) => !value)}
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] border px-4 text-sm font-medium text-primary transition-colors hover:bg-accent"
            >
              Tafsilotlar
              <ChevronDown
                size={16}
                className={`transition-transform duration-200 ${
                  expanded ? "rotate-180" : ""
                }`}
              />
            </button>
          </div>
        </div>

        <div className="mt-4 flex items-start gap-3 border-t pt-4">
          <MessageSquareText
            size={17}
            strokeWidth={1.7}
            className="mt-0.5 shrink-0 text-muted-foreground"
          />

          <p className="break-words text-sm leading-6 text-muted-foreground">
            <span className="font-medium text-foreground">So'rov sababi: </span>
            {request.reason}
          </p>
        </div>
      </div>

      <div
        className={`grid transition-[grid-template-rows,opacity] duration-300 ease-in-out ${
          expanded ? "grid-rows-[1fr] opacity-100" : "grid-rows-[0fr] opacity-0"
        }`}
        aria-hidden={!expanded}
      >
        <div className="min-h-0 overflow-hidden">
          <div className="space-y-6 border-t bg-[#f5f6f2] p-5">
            <WorkflowProgress
              steps={[
                {
                  label: "So'rov yuborildi",
                  description: formatDate(request.createdAt),
                  status: "completed",
                },

                {
                  label: "O'rinbosar fikri",
                  description: request.deputyAt
                    ? formatDate(request.deputyAt)
                    : "Kutilmoqda",
                  status: request.deputyOpinion ? "completed" : "current",
                },

                {
                  label: "Yakuniy qaror",
                  description: request.decisionAt
                    ? formatDate(request.decisionAt)
                    : "Kutilmoqda",
                  status:
                    request.status === "REJECTED"
                      ? "rejected"
                      : finished
                        ? "completed"
                        : request.status === "FINAL_REVIEW"
                          ? "current"
                          : "pending",
                },
              ]}
            />

            {(request.deputyOpinion || request.decisionReason) && (
              <div className="grid gap-4 md:grid-cols-2">
                {request.deputyOpinion && (
                  <div className="rounded-[16px] border border-[#e8ddc4] bg-[#f7f0e2] p-4">
                    <p className="text-xs font-semibold text-[#86642e]">
                      {request.deputyName}
                    </p>

                    <p className="mt-2 break-words text-sm leading-6">
                      {request.deputyOpinion}
                    </p>
                  </div>
                )}

                {request.decisionReason && (
                  <div className="rounded-[16px] border bg-card p-4">
                    <p className="text-xs font-semibold text-primary">
                      {request.decisionBy}
                    </p>

                    <p className="mt-2 break-words text-sm leading-6">
                      {request.decisionReason}
                    </p>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </article>
  );
}
