import { EXECUTION_STATUSES } from "../../shared/types/domain";
import { ExtensionCard } from "./extension-card";
import { useState } from "react";


import {
  CalendarClock,
  Check,
  Plus,
  X,
} from "lucide-react";

import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import { useSessionStore } from "../auth/session.store";
import { useTaskStore, canViewTask } from "../tasks/task.store";
import { formatDate } from "../tasks/task.constants";

import { useExtensionStore, type ExtensionRequest } from "./extension.store";

import { PageHeader } from "../../shared/components/layout/page-header";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";

import { OfficeSelect } from "../../shared/components/forms/office-select";
import { OfficeTextarea } from "../../shared/components/forms/office-textarea";
import { SearchInput } from "../../shared/components/filters/search-input";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { Pagination } from "../../shared/components/navigation/pagination";
import { ExportButtons } from "../../shared/components/files/export-buttons";

const labels = {
  DEPUTY_REVIEW: "O'rinbosar ko'rigida",
  FINAL_REVIEW: "Yakuniy qaror kutilmoqda",
  APPROVED: "Tasdiqlangan",
  REJECTED: "Rad etilgan",
};



type Action = "create" | "opinion" | "approve" | "reject";

const actionTitles = {
  create: "Muddatni uzaytirish",
  opinion: "Fikr bildirish",
  approve: "So'rovni tasdiqlash",
  reject: "So'rovni rad etish",
};

export function ExtensionsPage() {
  const user = useSessionStore((state) => state.user);
  const tasks = useTaskStore((state) => state.tasks);

  const { requests, createRequest, addOpinion, decide } = useExtensionStore();

  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [page, setPage] = useState(1);

  const [action, setAction] = useState<Action | null>(null);
  const [selected, setSelected] = useState<ExtensionRequest | null>(null);

  const [taskId, setTaskId] = useState("");
  const [date, setDate] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  if (!user) return null;

  const visibleTasks = tasks.filter((task) => canViewTask(task, user));

  const available = visibleTasks.filter(
    (task) =>
      EXECUTION_STATUSES.includes(task.status) &&
      (task.executorId === user.id || hasPermission(user, PERMISSIONS.REVIEW_EXTENSION)) &&
      !requests.some(
        (request) =>
          request.taskId === task.id &&
          ["DEPUTY_REVIEW", "FINAL_REVIEW"].includes(request.status),
      ),
  );

  const visible = requests.flatMap((request) => {
    const task = visibleTasks.find((item) => item.id === request.taskId);

    return task ? [{ request, task }] : [];
  });

  const filtered = visible.filter(({ request, task }) => {
    const text = [task.number, task.title, request.reason, request.requestedBy]
      .join(" ")
      .toLowerCase();

    return (
      text.includes(search.trim().toLowerCase()) &&
      (filter === "all" || request.status === filter)
    );
  });

  const pageSize = 8;
  const current = Math.min(
    page,
    Math.max(1, Math.ceil(filtered.length / pageSize)),
  );

  const rows = filtered.slice((current - 1) * pageSize, current * pageSize);

  const chosenTask = visibleTasks.find((task) => task.id === taskId);

  function open(type: Action, request?: ExtensionRequest) {
    setSelected(request ?? null);
    setTaskId(request?.taskId ?? "");
    setDate("");
    setReason("");
    setError("");
    setMessage("");
    setAction(type);
  }

  async function submit() {
    if (!user || !action) return;

    try {
      if (action === "create") {
        if (!taskId || !date) {
          throw new Error("Topshiriq va yangi muddatni tanlang.");
        }

        await createRequest(
          taskId,
          user,
          new Date(`${date}:00+05:00`).toISOString(),
          reason,
        );

        setMessage("So'rov muvaffaqiyatli yuborildi.");
      } else if (selected) {
        if (action === "opinion") {
          await addOpinion(selected.id, user, reason);

          setMessage("Fikringiz yakuniy imzolovchiga yuborildi.");
        } else {
          await decide(selected.id, user, action === "approve", reason);

          setMessage(
            action === "approve"
              ? "Topshiriq muddati uzaytirildi."
              : "So'rov rad etildi.",
          );
        }
      }

      setAction(null);
      setFilter("all");
      setSearch("");
      setPage(1);
    } catch (error) {
      setError(error instanceof Error ? error.message : "Xatolik yuz berdi.");
    }
  }

  const primary =
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] bg-primary px-5 text-sm font-medium text-white transition-all hover:bg-primary/90 active:scale-[0.98]";

  const secondary =
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] border px-4 text-sm font-medium transition-colors hover:bg-muted";

  return (
    <section className="space-y-5">
      <PageHeader
        title="Muddat so'rovlari"
        description="Ijro muddatlarini uzaytirish va kelishish jarayoni."
        actions={
          hasPermission(user, PERMISSIONS.REQUEST_EXTENSION) && (
            <button
              type="button"
              className={primary}
              onClick={() => open("create")}
            >
              <Plus size={18} />
              Yangi so'rov
            </button>
          )
        }
      />

      {message && (
        <div
          role="status"
          className="flex items-center gap-3 rounded-[16px] border border-[#c9dfd1] bg-[#e8f3eb] p-4 text-sm text-[#276347]"
        >
          <Check size={18} />
          {message}

          <button
            className="ml-auto"
            onClick={() => setMessage("")}
            aria-label="Yopish"
          >
            <X size={17} />
          </button>
        </div>
      )}

      <div className="overflow-hidden rounded-[20px] border bg-card">
        <div className="flex gap-1 overflow-x-auto border-b px-4 pt-2">
          {[["all", "Barchasi"], ...Object.entries(labels)].map(
            ([value, label]) => {
              const count = visible.filter(
                ({ request }) => value === "all" || request.status === value,
              ).length;

              return (
                <button
                  key={value}
                  onClick={() => {
                    setFilter(value);
                    setPage(1);
                  }}
                  className={`flex min-h-12 shrink-0 items-center gap-2 border-b-2 px-4 text-sm font-medium transition-colors ${
                    filter === value
                      ? "border-primary text-primary"
                      : "border-transparent text-muted-foreground hover:text-primary"
                  }`}
                >
                  {label}

                  <span className="rounded-full bg-muted px-2 py-0.5 text-xs">
                    {count}
                  </span>
                </button>
              );
            },
          )}
        </div>

        <div className="flex flex-wrap items-center gap-3 p-4">
          <SearchInput
            value={search}
            onChange={(value) => {
              setSearch(value);
              setPage(1);
            }}
            placeholder="Topshiriq, ijrochi yoki sabab..."
            className="w-full sm:min-w-64 sm:flex-1"
          />

          <ExportButtons
            filename="Muddat-sorovlari"
            report={{
              title: "Muddat so'rovlari",
              description: `Jami ${filtered.length} ta so'rov`,
              columns: [
                "Topshiriq",
                "Ijrochi",
                "Eski muddat",
                "Yangi muddat",
                "Sabab",
                "Holat",
              ],

              rows: filtered.map(({ task, request }) => [
                `${task.number} · ${task.title}`,
                request.requestedBy,
                formatDate(request.originalDueAt),
                formatDate(request.requestedDueAt),
                request.reason,
                labels[request.status],
              ]),
            }}
          />
        </div>
      </div>

      {!rows.length ? (
        <div className="rounded-[20px] border bg-card">
          <EmptyState
            icon={CalendarClock}
            title="So'rovlar mavjud emas"
            description="Tanlangan holat bo'yicha muddat so'rovlari topilmadi."
          />
        </div>
      ) : (
        <div className="space-y-4">
          {rows.map(({ request, task }) => (
            <ExtensionCard
              key={request.id}
              task={task}
              request={request}
              user={user}
              onAction={open}
            />
          ))}
        </div>
      )}

      {filtered.length > pageSize && (
        <div className="overflow-hidden rounded-[18px] border bg-card">
          <Pagination
            page={current}
            pageSize={pageSize}
            total={filtered.length}
            onChange={setPage}
          />
        </div>
      )}

      {action && (
        <OfficeDialog
          title={actionTitles[action]}
          onClose={() => setAction(null)}
          footer={
            <>
              <button className={secondary} onClick={() => setAction(null)}>
                Bekor qilish
              </button>

              <button
                className={
                  action === "reject"
                    ? "min-h-11 rounded-[14px] bg-destructive px-5 text-sm font-medium text-white"
                    : primary
                }
                onClick={submit}
              >
                {action === "create"
                  ? "So'rov yuborish"
                  : action === "opinion"
                    ? "Yuborish"
                    : action === "approve"
                      ? "Tasdiqlash"
                      : "Rad etish"}
              </button>
            </>
          }
        >
          <div className="space-y-5">
            {action === "create" && (
              <div>
                <label
                  htmlFor="extension-task"
                  className="mb-2 block text-sm font-medium"
                >
                  Topshiriq
                </label>

                <OfficeSelect
                  id="extension-task"
                  value={taskId}
                  onChange={(event) => {
                    setTaskId(event.target.value);
                    setDate("");
                  }}
                  className="min-h-11 w-full rounded-lg border bg-card px-3"
                >
                  <option value="">Topshiriqni tanlang</option>

                  {available.map((task) => (
                    <option value={task.id} key={task.id}>
                      {`${task.number} · ${task.title}`}
                    </option>
                  ))}
                </OfficeSelect>

                {!available.length && (
                  <p className="mt-2 text-xs text-muted-foreground">
                    Yangi so'rov uchun mos topshiriq yo'q.
                  </p>
                )}
              </div>
            )}

            {chosenTask && (
              <div className="rounded-[16px] bg-muted p-4">
                <p className="text-sm font-semibold">{chosenTask.title}</p>

                <p className="mt-2 text-xs text-muted-foreground">
                  Amaldagi muddat
                </p>

                <p className="mt-1 text-sm font-medium">
                  {formatDate(chosenTask.dueAt)}
                </p>

                {selected && (
                  <>
                    <p className="mt-3 text-xs text-muted-foreground">
                      So'ralgan muddat
                    </p>

                    <p className="mt-1 text-sm font-semibold text-primary">
                      {formatDate(selected.requestedDueAt)}
                    </p>
                  </>
                )}
              </div>
            )}

            {action === "create" && (
              <div>
                <label
                  htmlFor="extension-date"
                  className="mb-2 block text-sm font-medium"
                >
                  Yangi muddat
                </label>

                <input
                  id="extension-date"
                  type="datetime-local"
                  value={date}
                  onChange={(event) => setDate(event.target.value)}
                  className="min-h-12 w-full rounded-[14px] border bg-card px-4 text-sm outline-none focus:border-primary focus:ring-3 focus:ring-primary/10"
                />

                <p className="mt-2 text-xs text-muted-foreground">
                  Toshkent vaqti
                </p>
              </div>
            )}

            <OfficeTextarea
              required
              label={
                action === "opinion"
                  ? "Sizning fikringiz"
                  : action === "create"
                    ? "Uzaytirish sababi"
                    : "Qaror sababi"
              }
              value={reason}
              onChange={setReason}
              placeholder="Batafsil ma'lumot kiriting..."
            />

            {error && (
              <p
                role="alert"
                className="rounded-lg bg-[#f9e7e6] p-4 text-sm text-destructive"
              >
                {error}
              </p>
            )}
          </div>
        </OfficeDialog>
      )}
    </section>
  );
}

