import { PageHeader } from "../../shared/components/layout/page-header";
import { SearchInput } from "../../shared/components/filters/search-input";
import { DateRangeFilter } from "../../shared/components/filters/date-range-filter";
import { FilterReset } from "../../shared/components/filters/filter-reset";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { formatDuration } from "../../shared/lib/format-duration";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { CreateTaskDialog } from "./create-task-dialog";
import { useState } from "react";
import {
  Plus,
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  AlertCircle,
} from "lucide-react";
import { Link, useSearchParams, useNavigate } from "react-router-dom";
import { useSessionStore } from "../auth/session.store";
import { useTaskStore, canViewTask } from "./task.store";
import { getCurrentDelay } from "./task.metrics";
import { directions } from "../../shared/api/reference";
import { executors, mahallas, formatDate } from "./task.constants";
import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import { EXECUTION_STATUSES, REVIEW_STATUSES, TASK_STATUS_LABELS, type TaskStatus } from "../../shared/types/domain";
import { StatusBadge } from "../../shared/components/data-display/status-badge";

export function TasksPage() {
  const user = useSessionStore((state) => state.user);
  const tasks = useTaskStore((state) => state.tasks);

  const navigate = useNavigate();
  const [createOpen, setCreateOpen] = useState(false);
  const [params, setParams] = useSearchParams();
  const filter = params.get("filter") ?? "all";

  const [search, setSearch] = useState("");
  const [direction, setDirection] = useState("");
  const [mahalla, setMahalla] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [page, setPage] = useState(1);

  if (!user) return null;

  const visible = tasks.filter((task) => canViewTask(task, user));

  const filtered = visible
    .filter((task) => {
      const query = search.trim().toLowerCase();

      if (
        query &&
        !`${task.number} ${task.title} ${task.description}`
          .toLowerCase()
          .includes(query)
      )
        return false;

      if (direction && task.directionId !== direction) return false;
      if (mahalla && task.mahallaId !== mahalla) return false;

      const createdDate = new Date(Date.parse(task.createdAt) + 5 * 3600000)
        .toISOString()
        .slice(0, 10);

      if (dateFrom && createdDate < dateFrom) return false;
      if (dateTo && createdDate > dateTo) return false;

      if (filter === "all") return true;
      if (filter === "overdue") return Boolean(getCurrentDelay(task));
      if (filter === "documents") return task.hasDocumentProblem;

      if (filter === "execution") {
        return ["NEW", ...EXECUTION_STATUSES].includes(task.status);
      }

      if (filter === "review") return REVIEW_STATUSES.includes(task.status);

      if (filter === "signing") {
        return ["DEPUTY_REVIEW", "FINAL_REVIEW"].includes(task.status);
      }

      return task.status === filter;
    })
    .sort(
      (a, b) =>
        Number(b.isMayorTask) - Number(a.isMayorTask) ||
        Date.parse(b.createdAt) - Date.parse(a.createdAt),
    );

  const pageSize = 10;
  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const currentPage = Math.min(page, totalPages);

  const rows = filtered.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize,
  );

  function changeFilter(value: string) {
    setParams(value === "all" ? {} : { filter: value });
    setPage(1);
  }

  function resetFilters() {
    setSearch("");
    setDirection("");
    setMahalla("");
    setDateFrom("");
    setDateTo("");
    changeFilter("all");
  }

  const counts = {
    all: visible.length,
    execution: visible.filter((task) =>
      ["NEW", ...EXECUTION_STATUSES].includes(task.status),
    ).length,
    signing: visible.filter((task) =>
      ["DEPUTY_REVIEW", "FINAL_REVIEW"].includes(task.status),
    ).length,
    review: visible.filter((task) => REVIEW_STATUSES.includes(task.status)).length,
    COMPLETED: visible.filter((task) => task.status === "COMPLETED").length,
    overdue: visible.filter((task) => Boolean(getCurrentDelay(task))).length,
  };

  const tabs = [
    { value: "all", label: "Barchasi", count: counts.all },
    { value: "execution", label: "Ijroda", count: counts.execution },
    { value: "review", label: "Tekshiruvda", count: counts.review },
    { value: "signing", label: "Imzoda", count: counts.signing },
    { value: "COMPLETED", label: "Bajarilgan", count: counts.COMPLETED },
    { value: "overdue", label: "Kechikkan", count: counts.overdue },
  ];

  return (
    <section className="space-y-5">
      {createOpen && (
        <CreateTaskDialog
          onClose={() => setCreateOpen(false)}
          onCreated={(taskId) => {
            setCreateOpen(false);
            navigate(`/tasks/${taskId}`);
          }}
        />
      )}
            <PageHeader
        title="Topshiriqlar reyestri"
        description="Topshiriqlar ijrosi, muddatlari va imzo holatlarini boshqarish."
        actions={
          hasPermission(user, PERMISSIONS.CREATE_TASK) && (
            <button
              type="button"
              onClick={() => setCreateOpen(true)}
              className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-primary px-5 text-sm font-medium text-white shadow-sm transition-all duration-200 hover:bg-primary/90 active:scale-[0.98]"
            >
              <Plus size={18} />
              Yangi topshiriq
            </button>
          )
        }
      />

      <div className="rounded-xl border bg-white">
        <div className="flex gap-1 overflow-x-auto border-b px-4 pt-2">
          {tabs.map((tab) => (
            <button
              key={tab.value}
              onClick={() => changeFilter(tab.value)}
              className={`flex min-h-12 shrink-0 items-center gap-2 border-b-2 px-4 text-sm font-medium ${
                filter === tab.value
                  ? "border-primary text-primary"
                  : "border-transparent text-slate-500 hover:text-slate-900"
              }`}
            >
              {tab.label}

              <span className="rounded-full bg-muted px-2 py-0.5 text-xs">
                {tab.count}
              </span>
            </button>
          ))}
        </div>

        <div className="space-y-3 p-4">
          <div className="flex flex-wrap items-center gap-3">
            <SearchInput
              value={search}
              label="Topshiriqlarni qidirish"
              placeholder="Raqam yoki topshiriq matni..."
              className="w-full sm:min-w-56 sm:flex-1"
              onChange={(value) => {
                setSearch(value);
                setPage(1);
              }}
            />

            <OfficeSelect
              aria-label="Holat"
              value={filter}
              onChange={(event) => changeFilter(event.target.value)}
              className="min-h-11 rounded-lg border bg-white px-3"
            >
              <option value="all">Barcha holatlar</option>
              <option value="execution">Ijrodagilar</option>
              <option value="signing">Imzodagilar</option>
              <option value="overdue">Kechikkanlar</option>
              <option value="documents">Hujjat muammosi</option>
              {Object.entries(TASK_STATUS_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </OfficeSelect>

            {hasPermission(user, PERMISSIONS.VIEW_ALL_TASKS) && (
              <OfficeSelect
                aria-label="Yo'nalish"
                value={direction}
                onChange={(event) => {
                  setDirection(event.target.value);
                  setPage(1);
                }}
                className="min-h-11 rounded-lg border bg-white px-3"
              >
                <option value="">Barcha yo'nalishlar</option>
                {directions.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </OfficeSelect>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <DateRangeFilter
              from={dateFrom}
              to={dateTo}
              onFromChange={(value) => {
                setDateFrom(value);
                setPage(1);
              }}
              onToChange={(value) => {
                setDateTo(value);
                setPage(1);
              }}
            />

            <OfficeSelect
              aria-label="Mahalla"
              value={mahalla}
              onChange={(event) => {
                setMahalla(event.target.value);
                setPage(1);
              }}
              className="min-h-11 rounded-lg border bg-white px-3"
            >
              <option value="">Barcha mahallalar</option>
              {mahallas.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </OfficeSelect>

            <FilterReset onClick={resetFilters} />
          </div>
        </div>

        <div className="overflow-x-auto border-t">
          <table className="w-full min-w-262.5 text-left text-sm">
            <thead className="bg-muted/70 text-xs text-muted-foreground">
              <tr>
                {[
                  "Topshiriq",
                  "Yo'nalish / Ijrochi",
                  "Ijro muddati",
                  "Holat",
                  "Kechikish",
                  "",
                ].map((heading, index) => (
                  <th key={index} className="px-5 py-4 font-medium">
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>

            <tbody className="divide-y">
              {rows.map((task) => {
                const delay = getCurrentDelay(task);

                return (
                  <tr
                    key={task.id}
                    className="transition-colors hover:bg-slate-50"
                  >
                    <td className="max-w-sm px-5 py-4">
                      <Link
                        to={`/tasks/${task.id}`}
                        className="font-medium text-primary hover:underline"
                      >
                        {task.number}
                      </Link>

                      <p className="mt-1 font-medium leading-5 text-foreground">
                        {task.title}
                      </p>

                      <div className="mt-2 flex flex-wrap gap-2 text-xs">
                        {task.isMayorTask && (
                          <OfficeBadge variant="gold">Hokim topshirig'i</OfficeBadge>
                        )}

                        {task.isExtended && (
                          <OfficeBadge variant="warning">Muddat uzaytirilgan</OfficeBadge>
                        )}

                        {task.hasDocumentProblem && (
                          <OfficeBadge variant="danger">Hujjat muammosi</OfficeBadge>
                        )}
                      </div>
                    </td>

                    <td className="px-5 py-4">
                      <p className="font-medium">
                        {
                          directions.find(
                            (item) => item.id === task.directionId,
                          )?.name
                        }
                      </p>

                      <p className="mt-1 max-w-52 text-xs text-muted-foreground">
                        {
                          executors.find((item) => item.id === task.executorId)
                            ?.name
                        }
                      </p>
                    </td>

                    <td className="whitespace-nowrap px-5 py-4 text-slate-600">
                      {formatDate(task.dueAt)}
                    </td>

                    <td className="px-5 py-4">
                      <StatusBadge status={task.status as TaskStatus} />
                    </td>

                    <td className="px-5 py-4">
                      {delay ? (
                        <div>
                          <span className="flex items-center gap-1 font-medium text-red-600">
                            <AlertCircle size={15} />
                            {formatDuration(delay.minutes)}
                          </span>

                          <p className="mt-1 max-w-40 text-xs text-slate-500">
                            {delay.responsibleName}
                          </p>
                        </div>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>

                    <td className="px-5 py-4">
                      <Link
                        to={`/tasks/${task.id}`}
                        aria-label={`${task.number} tafsilotlarini ochish`}
                        className="flex size-11 items-center justify-center rounded-lg border text-primary hover:bg-blue-50"
                      >
                        <ArrowUpRight size={18} />
                      </Link>
                    </td>
                  </tr>
                );
              })}

              {rows.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-5 py-16 text-center">
                    <ClipboardList
                      size={38}
                      className="mx-auto mb-4 text-slate-300"
                    />

                    <p className="font-semibold">Topshiriqlar topilmadi</p>

                    <p className="mt-1 text-sm text-muted-foreground">
                      Qidiruv yoki filtrlarni o'zgartirib ko'ring.
                    </p>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <footer className="flex flex-wrap items-center justify-between gap-3 border-t p-4">
          <span className="text-sm text-muted-foreground">
            Jami {filtered.length} ta topshiriq
          </span>

          <div className="flex items-center gap-3">
            <button
              aria-label="Oldingi sahifa"
              disabled={currentPage === 1}
              onClick={() => setPage(currentPage - 1)}
              className="flex size-11 items-center justify-center rounded-lg border"
            >
              <ChevronLeft size={18} />
            </button>

            <span className="text-sm tabular-nums">
              {currentPage} / {totalPages}
            </span>

            <button
              aria-label="Keyingi sahifa"
              disabled={currentPage === totalPages}
              onClick={() => setPage(currentPage + 1)}
              className="flex size-11 items-center justify-center rounded-lg border"
            >
              <ChevronRight size={18} />
            </button>
          </div>
        </footer>
      </div>
    </section>
  );
}




