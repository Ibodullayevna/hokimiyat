import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { hasAnyPermission, type Permission } from "../../shared/constants/permissions";
import { useSessionStore } from "../../features/auth/session.store";

interface PermissionGuardProps {
  /** Any of these opens the section. */
  anyOf: Permission[];
  children: ReactNode;
}

export function PermissionGuard({ anyOf, children }: PermissionGuardProps) {
  const user = useSessionStore((state) => state.user);

  if (!user || !hasAnyPermission(user, anyOf)) {
    return (
      <section className="mx-auto mt-10 max-w-lg rounded-xl border bg-white p-10 text-center">
        <ShieldAlert size={42} className="mx-auto mb-5 text-amber-600" />

        <h1 className="text-xl font-semibold">Kirish cheklangan</h1>

        <p className="my-4 text-muted-foreground">
          Sizda ushbu bo'limdan foydalanish uchun ruxsat mavjud emas.
        </p>

        <Link
          to="/"
          className="inline-flex min-h-11 items-center rounded-lg bg-primary px-5 font-medium text-white"
        >
          Bosh sahifaga qaytish
        </Link>
      </section>
    );
  }

  return children;
}
