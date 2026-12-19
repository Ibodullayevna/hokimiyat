import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useSessionStore } from "../../features/auth/session.store";

export function FullScreenLoader({ label }: { label: string }) {
  return (
    <div role="status" className="flex min-h-dvh flex-col items-center justify-center gap-4">
      <div className="size-11 animate-spin rounded-full border-[3px] border-[#d4dfd7] border-t-[#176b5f]" />
      <p className="text-sm font-medium text-muted-foreground">{label}</p>
    </div>
  );
}

export function ProtectedRoute() {
  const user = useSessionStore((state) => state.user);
  const status = useSessionStore((state) => state.status);
  const loadError = useSessionStore((state) => state.loadError);
  const reload = useSessionStore((state) => state.reload);
  const signOut = useSessionStore((state) => state.signOut);
  const location = useLocation();

  if (status === "restoring" || status === "loading") {
    return <FullScreenLoader label="Ma'lumotlar yuklanmoqda..." />;
  }

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  if (loadError) {
    return (
      <section className="mx-auto mt-20 max-w-lg rounded-xl border bg-white p-10 text-center">
        <h1 className="text-xl font-semibold">Ma'lumotlarni yuklab bo'lmadi</h1>
        <p className="my-4 text-sm text-muted-foreground">{loadError}</p>
        <div className="flex justify-center gap-3">
          <button
            onClick={() => void reload()}
            className="min-h-11 rounded-lg bg-primary px-5 text-sm font-medium text-white"
          >
            Qayta urinish
          </button>
          <button onClick={signOut} className="min-h-11 rounded-lg border px-5 text-sm">
            Chiqish
          </button>
        </div>
      </section>
    );
  }

  return <Outlet />;
}
