import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bell, CheckCheck, LoaderCircle } from "lucide-react";

import { toApiError } from "../../../shared/api/client";
import { formatDate } from "../../tasks/task.constants";
import {
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  type TgNotification,
} from "../tg-api";
import { useTgStore } from "../tg.store";

export function TgNotificationsPage() {
  const navigate = useNavigate();
  const unread = useTgStore((state) => state.unread);
  const setUnread = useTgStore((state) => state.setUnread);
  const [items, setItems] = useState<TgNotification[]>([]);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    fetchNotifications(1)
      .then((data) => {
        if (cancelled) return;
        setItems(data.results);
        setHasMore(Boolean(data.next));
      })
      .catch((exception) => {
        if (!cancelled) setError(toApiError(exception).message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function loadMore() {
    setLoading(true);
    try {
      const data = await fetchNotifications(page + 1);
      setItems((current) => [...current, ...data.results]);
      setHasMore(Boolean(data.next));
      setPage(page + 1);
    } catch (exception) {
      setError(toApiError(exception).message);
    } finally {
      setLoading(false);
    }
  }

  async function open(item: TgNotification) {
    if (!item.is_read) {
      setItems((current) => current.map((n) => (n.id === item.id ? { ...n, is_read: true } : n)));
      setUnread(unread - 1);
      void markNotificationRead(item.id).catch(() => undefined);
    }
    if (item.task) navigate(`/tg/tasks/${item.task}`);
  }

  async function readAll() {
    await markAllNotificationsRead();
    setItems((current) => current.map((n) => ({ ...n, is_read: true })));
    setUnread(0);
  }

  return (
    <div className="space-y-3 px-3 pt-3">
      <header className="flex items-center justify-between px-1">
        <h1 className="text-xl font-semibold">Bildirishnomalar</h1>
        {unread > 0 && (
          <button type="button" onClick={() => void readAll()} className="inline-flex items-center gap-1 text-sm text-(--tg-link)">
            <CheckCheck size={16} /> Hammasi o'qildi
          </button>
        )}
      </header>

      {error && <p className="tg-card p-4 text-sm text-(--tg-danger)">{error}</p>}

      <ul className="tg-card divide-y divide-(--tg-separator) overflow-hidden">
        {items.map((item) => (
          <li key={item.id}>
            <button type="button" onClick={() => void open(item)} className="flex w-full gap-3 p-4 text-left active:opacity-70">
              <span className={`mt-1.5 size-2 shrink-0 rounded-full ${item.is_read ? "bg-transparent" : "bg-(--tg-button)"}`} />
              <span className="min-w-0 flex-1">
                <span className={`block text-sm ${item.is_read ? "" : "font-semibold"}`}>{item.title}</span>
                {item.task_number && (
                  <span className="block truncate text-sm">
                    <span className="text-(--tg-accent)">{item.task_number}</span> — {item.task_title}
                  </span>
                )}
                {item.body && <span className="tg-hint mt-0.5 block text-xs whitespace-pre-line">{item.body}</span>}
                <span className="tg-hint mt-1 block text-[11px]">{formatDate(item.created_at)}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>

      {loading && (
        <div className="flex justify-center py-6">
          <LoaderCircle className="animate-spin text-(--tg-accent)" />
        </div>
      )}
      {!loading && !items.length && !error && (
        <div className="tg-card px-6 py-10 text-center">
          <Bell className="mx-auto mb-3 text-(--tg-accent)" />
          <p className="tg-hint text-sm">Hozircha bildirishnomalar yo'q.</p>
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
