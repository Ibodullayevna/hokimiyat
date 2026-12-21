import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, Building2, ChevronRight, MapPin, Phone, Send, UserRound } from "lucide-react";

import { ROLE_LABELS } from "../../../shared/constants/permissions";
import { ACTIVE_STATUSES, countTasks } from "../tg-api";
import { useTgStore } from "../tg.store";
import { webApp } from "../telegram";

interface Stats {
  active: number;
  overdue: number;
  completed: number;
}

export function TgProfilePage() {
  const me = useTgStore((state) => state.me);
  const unread = useTgStore((state) => state.unread);
  const [stats, setStats] = useState<Stats | null>(null);
  const photo = webApp()?.initDataUnsafe.user?.photo_url;

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      countTasks({ scope: "own", status: ACTIVE_STATUSES }),
      countTasks({ scope: "own", overdue: true }),
      countTasks({ scope: "own", status: ["COMPLETED"] }),
    ])
      .then(([active, overdue, completed]) => {
        if (!cancelled) setStats({ active, overdue, completed });
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  if (!me) return null;

  return (
    <div className="space-y-3 px-3 pt-3">
      <section className="tg-card flex flex-col items-center gap-2 p-6 text-center">
        {photo ? (
          <img src={photo} alt="" className="size-20 rounded-full object-cover" />
        ) : (
          <span className="flex size-20 items-center justify-center rounded-full bg-(--tg-button) text-2xl font-semibold text-(--tg-button-text)">
            {me.full_name.slice(0, 1)}
          </span>
        )}
        <h1 className="text-lg font-semibold">{me.full_name}</h1>
        <p className="tg-hint text-sm">{me.position || ROLE_LABELS[me.role]}</p>
      </section>

      <section className="tg-card grid grid-cols-3 divide-x divide-(--tg-separator) py-3 text-center">
        <Stat label="Faol" value={stats?.active} />
        <Stat label="Muddati o'tgan" value={stats?.overdue} danger />
        <Stat label="Bajarilgan" value={stats?.completed} />
      </section>

      <section className="tg-card divide-y divide-(--tg-separator)">
        <Row icon={<UserRound size={18} />} label="Rol" value={ROLE_LABELS[me.role]} />
        {me.direction_name && <Row icon={<Building2 size={18} />} label="Yo'nalish" value={me.direction_name} />}
        {me.mahalla_name && <Row icon={<MapPin size={18} />} label="Mahalla" value={me.mahalla_name} />}
        {me.phone && <Row icon={<Phone size={18} />} label="Telefon" value={me.phone} />}
        <Row icon={<Send size={18} />} label="Telegram" value={me.telegram_id ? "Bog'langan" : "—"} />
      </section>

      <Link to="/tg/notifications" className="tg-card flex items-center gap-3 p-4">
        <Bell size={18} className="text-(--tg-accent)" />
        <span className="flex-1 font-medium">Bildirishnomalar</span>
        {unread > 0 && (
          <span className="rounded-full bg-(--tg-danger) px-2 text-xs leading-5 text-white">{unread}</span>
        )}
        <ChevronRight size={18} className="tg-hint" />
      </Link>

      <p className="tg-hint px-4 text-center text-xs">
        Bildirishnomalar bot orqali ham keladi. Ularni olish uchun botni to'xtatmang.
      </p>
    </div>
  );
}

function Stat({ label, value, danger = false }: { label: string; value?: number; danger?: boolean }) {
  return (
    <div>
      <p className={`text-xl font-semibold ${danger && value ? "text-(--tg-danger)" : ""}`}>{value ?? "—"}</p>
      <p className="tg-hint text-xs">{label}</p>
    </div>
  );
}

function Row({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="flex items-center gap-3 px-4 py-3">
      <span className="text-(--tg-accent)">{icon}</span>
      <span className="tg-hint flex-1 text-sm">{label}</span>
      <span className="text-sm font-medium">{value}</span>
    </div>
  );
}
