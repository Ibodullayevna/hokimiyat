import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Camera, ChevronRight, Clock3, LoaderCircle, Search, Users } from "lucide-react";

import { StatusBadge } from "../../../shared/components/data-display/status-badge";
import { toApiError } from "../../../shared/api/client";
import { requirementLabels, formatDate } from "../../tasks/task.constants";
import { ACTIVE_STATUSES, fetchTasks, type TaskScope, type TgTask } from "../tg-api";
import { useTgStore } from "../tg.store";
import { haptic } from "../telegram";
import type { TaskStatus } from "../../../shared/types/domain";

type Filter = "active" | "done" | "all";

const FILTER_STATUSES: Record<Filter, TaskStatus[] | undefined> = {
  active: ACTIVE_STATUSES,
  done: ["COMPLETED", "CANCELLED"],
  all: undefined,
};

export function TgTaskListPage() {
  const me = useTgStore((state) => state.me);
  const [scope, setScope] = useState<TaskScope>("own");
  const [filter, setFilter] = useState<Filter>("active");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [tasks, setTasks] = useState<TgTask[]>([]);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [loadedKey, setLoadedKey] = useState("");
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");

  const key = `${scope}|${filter}|${query}`;
  const loading = loadedKey !== key || loadingMore;

  useEffect(() => {
    let cancelled = false;
    fetchTasks({ scope, status: FILTER_STATUSES[filter], page: 1, search: query })
      .then((data) => {
        if (cancelled) return;
        setTasks(data.results);
        setHasMore(Boolean(data.next));
        setPage(1);
        setError("");
      })
      .catch((exception) => {
        if (cancelled) return;
        setTasks([]);
        setError(toApiError(exception).message);
      })
      .finally(() => {
        if (!cancelled) setLoadedKey(`${scope}|${filter}|${query}`);
      });
    return () => {
      cancelled = true;
    };
  }, [scope, filter, query]);

  async function loadMore() {
    setLoadingMore(true);
    try {
      const data = await fetchTasks({ scope, status: FILTER_STATUSES[filter], page: page + 1, search: query });
      setTasks((current) => [...current, ...data.results]);
      setHasMore(Boolean(data.next));
      setPage(page + 1);
    } catch (exception) {
      setError(toApiError(exception).message);
    } finally {
      setLoadingMore(false);
    }
  }

  useEffect(() => {
    const timer = setTimeout(() => setQuery(search.trim()), 350);
    return () => clearTimeout(timer);
  }, [search]);

  return (
    <div className="space-y-3 px-3 pt-3">
      <header className="px-1">
        <p className="tg-hint text-sm">Assalomu alaykum,</p>
        <h1 className="text-xl font-semibold">{me?.full_name}</h1>
      </header>

      <div className="tg-card grid grid-cols-2 gap-1 p-1">
        {(
          [
            ["own", "Mening topshiriqlarim"],
            ["group", "Guruh topshiriqlari"],
          ] as const
        ).map(([value, label]) => (
          <button
            key={value}
            type="button"
            onClick={() => {
              haptic("light");
              setScope(value);
            }}
            className={`rounded-xl px-2 py-2 text-sm font-medium ${
              scope === value ? "bg-(--tg-button) text-(--tg-button-text)" : "tg-hint"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="flex gap-2 overflow-x-auto">
        {(
          [
            ["active", "Faol"],
            ["done", "Yakunlangan"],
            ["all", "Hammasi"],
          ] as const
        ).map(([value, label]) => (
          <button
            key={value}
            type="button"
            onClick={() => setFilter(value)}
            className={`shrink-0 rounded-full px-4 py-1.5 text-sm ${
              filter === value ? "bg-(--tg-button) text-(--tg-button-text)" : "tg-card"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <label className="relative block">
        <Search size={17} className="tg-hint absolute top-1/2 left-3 -translate-y-1/2" />
        <input
          type="search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Raqam yoki nom bo'yicha qidirish"
          className="!bg-(--tg-card) !pl-9"
        />
      </label>

      {error && <p className="tg-card p-4 text-sm text-(--tg-danger)">{error}</p>}

      <ul className={`space-y-2 ${loadedKey !== key ? "opacity-50" : ""}`}>
        {tasks.map((task) => (
          <li key={task.id}>
            <TaskCard task={task} />
          </li>
        ))}
      </ul>

      {loading && (
        <div className="flex justify-center py-6">
          <LoaderCircle className="animate-spin text-(--tg-accent)" />
        </div>
      )}

      {!loading && !error && tasks.length === 0 && (
        <div className="tg-card px-6 py-10 text-center">
          {scope === "group" ? <Users className="mx-auto mb-3 text-(--tg-accent)" /> : null}
          <p className="font-medium">Topshiriqlar yo'q</p>
          <p className="tg-hint mt-1 text-sm">
            {scope === "group"
              ? "Siz a'zo bo'lgan Telegram guruhlariga yuborilgan topshiriqlar shu yerda chiqadi."
              : "Yangi topshiriq berilganda bot sizga xabar yuboradi."}
          </p>
        </div>
      )}

      {hasMore && !loading && (
        <button type="button" className="tg-btn tg-btn-secondary" onClick={() => void loadMore()}>
          Yana yuklash
        </button>
      )}
    </div>
  );
}

function TaskCard({ task }: { task: TgTask }) {
  return (
    <Link to={`/tg/tasks/${task.id}`} className="tg-card flex items-center gap-3 p-4 active:opacity-70">
      <div className="min-w-0 flex-1 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-semibold text-(--tg-accent)">{task.number}</span>
          <StatusBadge status={task.status} />
        </div>
        <p className="line-clamp-2 font-medium leading-snug">{task.title}</p>
        <div className="tg-hint flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
          <span className={`inline-flex items-center gap-1 ${task.is_overdue ? "font-semibold text-(--tg-danger)" : ""}`}>
            {task.is_overdue ? <AlertTriangle size={13} /> : <Clock3 size={13} />}
            {formatDate(task.due_at)}
          </span>
          <span className="inline-flex items-center gap-1">
            {task.requirement === "LIVE_PHOTO" && <Camera size={13} />}
            {requirementLabels[task.requirement]}
          </span>
          {task.group_name && <span>· {task.group_name}</span>}
        </div>
      </div>
      <ChevronRight size={18} className="tg-hint shrink-0" />
    </Link>
  );
}
