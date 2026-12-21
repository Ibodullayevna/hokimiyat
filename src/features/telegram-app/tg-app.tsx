import { useEffect, useRef } from "react";
import { NavLink, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { Bell, ClipboardList, LoaderCircle, Smartphone, TriangleAlert, UserRound } from "lucide-react";

import "./tg.css";
import { useTgStore } from "./tg.store";
import { startParam, taskIdFromStartParam, webApp } from "./telegram";
import { TgTaskListPage } from "./pages/task-list-page";
import { TgTaskDetailPage } from "./pages/task-detail-page";
import { TgNotificationsPage } from "./pages/notifications-page";
import { TgProfilePage } from "./pages/profile-page";

/** Telegram Mini App served at /tg (BotFather Mini App URL: https://<domain>/tg). */
export function TelegramApp() {
  const status = useTgStore((state) => state.status);
  const error = useTgStore((state) => state.error);
  const init = useTgStore((state) => state.init);

  useEffect(() => {
    const app = webApp();
    app?.ready();
    app?.expand();
    app?.disableVerticalSwipes?.();
    void init();
  }, [init]);

  return (
    <div className="tg-root">
      {status === "loading" && <Centered icon={<LoaderCircle className="animate-spin" size={34} />} title="Yuklanmoqda..." />}
      {status === "outside" && (
        <Centered
          icon={<Smartphone size={34} />}
          title="Telegram orqali oching"
          text="Bu sahifa Telegram bot ichidagi mini ilova. Botni oching va «Ilova» tugmasini bosing."
        />
      )}
      {status === "not_linked" && (
        <Centered
          icon={<UserRound size={34} />}
          title="Hisob bog'lanmagan"
          text="Botga qayting, /start ni bosing va telefon raqamingizni yuboring. Shundan so'ng ilovani qayta oching."
          action={<CloseButton />}
        />
      )}
      {status === "error" && (
        <Centered
          icon={<TriangleAlert size={34} />}
          title="Kirib bo'lmadi"
          text={error}
          action={
            <button type="button" className="tg-btn" onClick={() => void init()}>
              Qayta urinish
            </button>
          }
        />
      )}
      {status === "ready" && <ReadyApp />}
    </div>
  );
}

function ReadyApp() {
  const navigate = useNavigate();
  const handledStart = useRef(false);

  useEffect(() => {
    if (handledStart.current) return;
    handledStart.current = true;
    const taskId = taskIdFromStartParam(startParam());
    if (taskId) navigate(`/tg/tasks/${taskId}`, { replace: true });
  }, [navigate]);

  return (
    <>
      <main className="mx-auto max-w-xl pb-[calc(76px+env(safe-area-inset-bottom))]">
        <Routes>
          <Route index element={<TgTaskListPage />} />
          <Route path="tasks/:taskId" element={<TgTaskDetailPage />} />
          <Route path="notifications" element={<TgNotificationsPage />} />
          <Route path="profile" element={<TgProfilePage />} />
          <Route path="*" element={<Navigate to="/tg" replace />} />
        </Routes>
      </main>
      <BottomNav />
    </>
  );
}

function BottomNav() {
  const unread = useTgStore((state) => state.unread);
  const items = [
    { to: "/tg", end: true, label: "Topshiriqlar", icon: ClipboardList },
    { to: "/tg/notifications", end: false, label: "Xabarlar", icon: Bell, badge: unread },
    { to: "/tg/profile", end: false, label: "Profil", icon: UserRound },
  ];

  return (
    <nav
      className="fixed inset-x-0 bottom-0 z-20 border-t border-(--tg-separator) bg-(--tg-card) pb-[env(safe-area-inset-bottom)]"
      aria-label="Asosiy menyu"
    >
      <div className="mx-auto flex max-w-xl">
        {items.map(({ to, end, label, icon: Icon, badge }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `relative flex flex-1 flex-col items-center gap-1 py-2.5 text-[11px] font-medium ${
                isActive ? "text-(--tg-accent)" : "tg-hint"
              }`
            }
          >
            <Icon size={22} />
            {label}
            {badge ? (
              <span className="absolute top-1.5 left-[calc(50%+6px)] min-w-[18px] rounded-full bg-(--tg-danger) px-1 text-[10px] leading-[18px] text-white">
                {badge > 99 ? "99+" : badge}
              </span>
            ) : null}
          </NavLink>
        ))}
      </div>
    </nav>
  );
}

function CloseButton() {
  const app = webApp();
  if (!app) return null;
  return (
    <button type="button" className="tg-btn" onClick={() => app.close()}>
      Botga qaytish
    </button>
  );
}

function Centered({
  icon,
  title,
  text,
  action,
}: {
  icon: React.ReactNode;
  title: string;
  text?: string;
  action?: React.ReactNode;
}) {
  return (
    <div role="status" className="flex min-h-dvh flex-col items-center justify-center gap-3 px-8 text-center">
      <div className="text-(--tg-accent)">{icon}</div>
      <h1 className="text-lg font-semibold">{title}</h1>
      {text && <p className="tg-hint text-sm leading-6">{text}</p>}
      {action && <div className="mt-3 w-full max-w-xs">{action}</div>}
    </div>
  );
}
