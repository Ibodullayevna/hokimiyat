import { TASK_STATUS_LABELS, type TaskStatus } from "../../types/domain";

const styles: Record<TaskStatus, string> = {
  NEW: "bg-[#e8ece8] text-[#52655b]",
  IN_PROGRESS: "bg-[#e3eee8] text-[#286f5e]",
  SUBMITTED: "bg-[#e5eef6] text-[#365f86]",
  AI_PROCESSING: "bg-[#e5eef6] text-[#365f86]",
  MANUAL_REVIEW: "bg-[#f6ecd6] text-[#846122]",
  REJECTED: "bg-[#f9e7e6] text-[#a33e43]",
  APPROVED: "bg-[#deeee2] text-[#286747]",
  DEPUTY_REVIEW: "bg-[#f1e7d5] text-[#785823]",
  FINAL_REVIEW: "bg-[#eae7f3] text-[#6e568d]",
  COMPLETED: "bg-[#deeee2] text-[#286747]",
  RETURNED: "bg-[#f4e4d9] text-[#955c36]",
  CANCELLED: "bg-[#e9e9e4] text-[#626b61]",
};

export function StatusBadge({ status }: { status: TaskStatus }) {
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-medium whitespace-nowrap ${styles[status]}`}
    >
      <span className="size-1.5 rounded-full bg-current" />
      {TASK_STATUS_LABELS[status]}
    </span>
  );
}
