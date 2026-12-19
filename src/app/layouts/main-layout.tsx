import "../../shared/styles/layout.css";
import { OfficeTooltip } from "../../shared/components/overlays/office-tooltip";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { useEffect, useRef, useState } from "react";
import {
  Building2,
  LayoutDashboard,
  ClipboardList,
  FileText,
  PenLine,
  Users,
  Layers,
  History,
  Settings,
  Menu,
  X,
  CalendarClock,
  ChartNoAxesCombined,
  FolderOpen,
  MapPin,
  PanelLeftClose,
  PanelLeftOpen,
  ChevronRight,
  ChevronDown,
  LogOut,
  type LucideIcon,
} from "lucide-react";
import {
  NavLink,
  Link,
  Outlet,
  useLocation,
  useNavigate,
} from "react-router-dom";

import {
  demoEnabled,
  useSessionStore,
} from "../../features/auth/session.store";
import { useTaskStore, canViewTask } from "../../features/tasks/task.store";
import {
  ROLES,
  ROLE_LABELS,
  type Role,
} from "../../shared/constants/permissions";
import { cn } from "../../shared/lib/utils";

interface NavigationItem {
  to: string;
  label: string;
  icon: LucideIcon;
  roles: Role[];
}

interface NavigationGroup {
  title: string;
  items: NavigationItem[];
}

const navigationGroups: NavigationGroup[] = [
  {
    title: "Ish maydoni",
    items: [
      {
        to: "/",
        label: "Bosh sahifa",
        icon: LayoutDashboard,
        roles: Object.values(ROLES),
      },
      {
        to: "/tasks",
        label: "Topshiriqlar",
        icon: ClipboardList,
        roles: ["MAYOR", "FINAL_SIGNER", "DEPUTY", "EXECUTOR"],
      },
      {
        to: "/approvals",
        label: "Imzo navbati",
        icon: PenLine,
        roles: ["FINAL_SIGNER", "DEPUTY"],
      },
      {
        to: "/documents",
        label: "Elektron hujjatlar",
        icon: FileText,
        roles: ["MAYOR", "FINAL_SIGNER", "DEPUTY", "EXECUTOR"],
      },
      {
        to: "/extensions",
        label: "Muddat so'rovlari",
        icon: CalendarClock,
        roles: ["MAYOR", "FINAL_SIGNER", "DEPUTY", "EXECUTOR"],
      },
      {
        to: "/unclassified",
        label: "Saralanmagan",
        icon: FolderOpen,
        roles: ["FINAL_SIGNER", "DEPUTY"],
      },
    ],
  },
  {
    title: "Monitoring",
    items: [
      {
        to: "/analytics",
        label: "Tahlil va hisobotlar",
        icon: ChartNoAxesCombined,
        roles: ["MAYOR", "FINAL_SIGNER", "DEPUTY"],
      },
      {
        to: "/mahallas",
        label: "Mahallalar",
        icon: MapPin,
        roles: ["MAYOR", "FINAL_SIGNER", "ADMIN"],
      },
      {
        to: "/audit",
        label: "Harakatlar jurnali",
        icon: History,
        roles: ["MAYOR", "FINAL_SIGNER", "DEPUTY", "ADMIN"],
      },
    ],
  },
  {
    title: "Tashkiliy tuzilma",
    items: [
      {
        to: "/users",
        label: "Foydalanuvchilar",
        icon: Users,
        roles: ["MAYOR", "ADMIN", "FINAL_SIGNER"],
      },
      {
        to: "/groups",
        label: "Telegram guruhlari",
        icon: Layers,
        roles: ["MAYOR", "ADMIN", "FINAL_SIGNER"],
      },
      {
        to: "/settings",
        label: "Sozlamalar",
        icon: Settings,
        roles: ["ADMIN"],
      },
    ],
  },
];

function getCollapsedPreference() {
  try {
    return localStorage.getItem("hokimlik-sidebar-collapsed") === "true";
  } catch {
    return false;
  }
}

export function MainLayout() {
  const user = useSessionStore((state) => state.user);
  const signOut = useSessionStore((state) => state.signOut);
  const switchRole = useSessionStore((state) => state.switchRole);

  const tasks = useTaskStore((state) => state.tasks);

  const navigate = useNavigate();
  const location = useLocation();

  const [collapsed, setCollapsed] = useState(getCollapsedPreference);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);

  const profileRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    try {
      localStorage.setItem("hokimlik-sidebar-collapsed", String(collapsed));
    } catch {
      // Sidebar holatini saqlash ixtiyoriy.
    }
  }, [collapsed]);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setMobileOpen(false);
        setProfileOpen(false);
      }
    }

    function handlePointerDown(event: PointerEvent) {
      if (
        event.target instanceof Element &&
        event.target.closest("[data-office-select-content]")
      ) {
        return;
      }
      if (
        profileRef.current &&
        !profileRef.current.contains(event.target as Node)
      ) {
        setProfileOpen(false);
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    window.addEventListener("pointerdown", handlePointerDown);

    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("pointerdown", handlePointerDown);
    };
  }, []);

  if (!user) return null;

  const visibleTasks = tasks.filter((task) => canViewTask(task, user));

  const activeTaskCount = visibleTasks.filter(
    (task) => !["COMPLETED", "CANCELLED"].includes(task.status),
  ).length;

  const approvalCount = visibleTasks.filter((task) =>
    user.role === "FINAL_SIGNER"
      ? task.status === "FINAL_REVIEW"
      : user.role === "DEPUTY" && task.status === "DEPUTY_REVIEW",
  ).length;

  const initial = user.fullName.trim().charAt(0).toUpperCase();

  const path = location.pathname;

  const routeItem = navigationGroups
    .flatMap((group) => group.items)
    .find((item) =>
      item.to === "/"
        ? path === "/"
        : path === item.to || path.startsWith(`${item.to}/`),
    );

  const pageName =
    path.startsWith("/tasks/") && path !== "/tasks/new"
      ? "Topshiriq tafsilotlari"
      : user.role === "MAYOR" && path === "/users"
        ? "Xodimlar faoliyati"
        : user.role === "MAYOR" && path === "/groups"
          ? "Guruhlar monitoringi"
          : (routeItem?.label ?? "Ish kabineti");

  return (
    <div className="office-shell bg-background" data-collapsed={collapsed}>
      {mobileOpen && (
        <button
          type="button"
          aria-label="Navigatsiyani yopish"
          onClick={() => setMobileOpen(false)}
          className="fixed inset-0 z-40 bg-[#142e2b]/50 backdrop-blur-[2px] lg:hidden"
        />
      )}

      {/* Sidebar */}
      <aside
        aria-label="Asosiy navigatsiya"
        className={cn(
          "office-sidebar z-50 flex flex-col overflow-hidden border border-white/10 bg-sidebar text-sidebar-foreground",
          "transition-[transform,width] duration-200 ease-in-out",
          mobileOpen
            ? "visible translate-x-0"
            : "invisible -translate-x-full lg:visible lg:translate-x-0",
          
        )}
      >
        {/* Identity */}
        <div className="sidebar-brand flex shrink-0 items-center px-4">
          <Link
            to="/"
            onClick={() => setMobileOpen(false)}
            className="flex min-w-0 items-center gap-3"
          >
            <div className="flex size-11 shrink-0 items-center justify-center rounded-[16px] border border-white/10 bg-white/10 text-[#d0b273]">
              <Building2 size={27} strokeWidth={1.65} />
            </div>

            <div className={cn("min-w-0", collapsed && "lg:hidden")}>
              <p className="text-lg font-semibold tracking-tight">Hokimlik</p>

              <p className="mt-0.5 text-[11px] text-sidebar-muted">
                Ijro monitoringi tizimi
              </p>
            </div>
          </Link>

          <button
            onClick={() => setMobileOpen(false)}
            aria-label="Yopish"
            className="ml-auto flex size-10 items-center justify-center rounded-xl hover:bg-white/10 lg:hidden"
          >
            <X size={21} />
          </button>
        </div>

        <div className="mx-4 border-b border-white/10" />

        {/* Grouped navigation */}
        <nav className="sidebar-scroll min-h-0 flex-1 overflow-y-auto px-3 py-3">
          {navigationGroups.map((group) => {
            const items = group.items.filter((item) =>
              item.roles.includes(user.role),
            );

            if (!items.length) return null;

            return (
              <section key={group.title} className="sidebar-nav-group">
                <p
                  className={cn(
                    "sidebar-nav-label px-3 text-[10px] font-semibold uppercase tracking-[0.13em] text-sidebar-muted",
                    collapsed && "lg:hidden",
                  )}
                >
                  {group.title}
                </p>

                <div className="sidebar-nav-items flex flex-col">
                  {items.map(({ to, label: originalLabel, icon: Icon }) => {
                    const label =
                      user.role === "MAYOR" && to === "/users"
                        ? "Xodimlar faoliyati"
                        : user.role === "MAYOR" && to === "/groups"
                          ? "Guruhlar monitoringi"
                          : originalLabel;
                    const count =
                      to === "/tasks"
                        ? activeTaskCount
                        : to === "/approvals"
                          ? approvalCount
                          : 0;

                    return (
                      <OfficeTooltip
                        key={to}
                        label={label}
                        icon={<Icon size={15} strokeWidth={1.8} />}
                        side="right"
                        enabled={collapsed}
                      >
                      <NavLink
                        to={to}
                        end={to === "/"}
                        aria-label={label}
                        
                        onClick={() => setMobileOpen(false)}
                        className={({ isActive }) =>
                          cn(
                            "sidebar-link group relative flex items-center gap-3 rounded-[14px] text-[13px] font-medium",
                            "transition-colors duration-150",
                            isActive
                              ? "bg-[#d0b273] text-[#173e3b] shadow-sm"
                              : "text-[#d6e4df] hover:bg-white/8 hover:text-sidebar-foreground",
                            collapsed && "lg:justify-center lg:px-0",
                          )
                        }
                      >
                        <Icon
                          size={20}
                          strokeWidth={1.8}
                          className="shrink-0"
                        />

                        <span
                          className={cn(
                            "min-w-0 flex-1",
                            collapsed && "lg:hidden",
                          )}
                        >
                          {label}
                        </span>

                        {count > 0 && (
                          <span
                            className={cn(
                              "rounded-full bg-black/8 px-2 py-1 text-[10px] font-semibold tabular-nums",
                              collapsed && "lg:hidden",
                            )}
                          >
                            {count}
                          </span>
                        )}
                      </NavLink>
                      </OfficeTooltip>
                    );
                  })}
                </div>
              </section>
            );
          })}
        </nav>

        {/* Sidebar footer */}
        <footer className="border-t border-white/10 p-3">
          <div
            className={cn(
              "flex items-center gap-3",
              collapsed && "lg:justify-center",
            )}
          >
            <div className="flex size-10 shrink-0 items-center justify-center rounded-full border border-white/10 bg-[#345650] font-semibold text-[#d0b273]">
              {initial}
            </div>

            <div className={cn("min-w-0 flex-1", collapsed && "lg:hidden")}>
              <p className="truncate text-sm font-medium">{user.fullName}</p>

              <p className="mt-1 text-xs text-sidebar-muted">
                {ROLE_LABELS[user.role]}
              </p>
            </div>
          </div>
        </footer>
      </aside>

      {/* Workspace */}
      <div
        className={cn(
          "office-workspace",
          
        )}
      >
        <header className="office-header z-30 flex items-center justify-between gap-3 border bg-card">
          <div className="flex min-w-0 items-center gap-3">

            <OfficeTooltip
              label={collapsed ? "Sidebarni ochish" : "Sidebarni yig'ish"}
              side="bottom"
            >
              <button
              type="button"
              onClick={() => setCollapsed((value) => !value)}
              aria-label={collapsed
                ? "Sidebarni ochish"
                : "Sidebarni yig'ish"}
              
              className="hidden size-11 shrink-0 items-center justify-center rounded-[14px] border border-[#d5e3db] bg-accent text-primary transition-colors hover:bg-[#d6e8dd] lg:flex"
            >
              {collapsed
                ? <PanelLeftOpen size={22} strokeWidth={1.7} />
                : <PanelLeftClose size={22} strokeWidth={1.7} />}
            </button>
            </OfficeTooltip>
            <button
              onClick={() => setMobileOpen(true)}
              aria-label="Menyuni ochish"
              className="flex size-11 shrink-0 items-center justify-center rounded-xl hover:bg-muted lg:hidden"
            >
              <Menu size={23} />
            </button>

            <div className="min-w-0">
              <div className="hidden items-center gap-2 text-[11px] text-muted-foreground sm:flex">
                <Link to="/" className="hover:text-primary">
                  Ish kabineti
                </Link>

                {path !== "/" && <ChevronRight size={13} />}

                {path !== "/" && <span>{routeItem?.label ?? "Sahifa"}</span>}
              </div>

              <p className="truncate text-sm font-semibold sm:mt-1">
                {pageName}
              </p>
            </div>
          </div>

          {/* Account menu */}
          <div className="flex shrink-0 items-center gap-3">
            {demoEnabled && (
              <span className="hidden rounded-full bg-gold-soft px-3 py-1.5 text-[11px] font-medium text-gold-foreground sm:inline">
                Demo rejimi
              </span>
            )}

            <div ref={profileRef} className="relative">
              <button
                onClick={() => setProfileOpen((value) => !value)}
                aria-expanded={profileOpen}
                aria-label="Profil menyusi"
                className="flex min-h-12 items-center gap-3 rounded-[14px] border bg-card px-2.5 py-1.5 transition-colors hover:bg-muted"
              >
                <div className="flex size-9 shrink-0 items-center justify-center rounded-full bg-accent font-semibold text-primary">
                  {initial}
                </div>

                <div className="hidden max-w-44 text-left md:block">
                  <p className="truncate text-xs font-semibold">
                    {user.fullName}
                  </p>

                  <p className="mt-0.5 text-[10px] text-muted-foreground">
                    {ROLE_LABELS[user.role]}
                  </p>
                </div>

                <ChevronDown
                  size={17}
                  className={cn(
                    "text-muted-foreground transition-transform",
                    profileOpen && "rotate-180",
                  )}
                />
              </button>

              {profileOpen && (
                <section className="absolute right-0 top-full z-50 mt-3 w-[270px] overflow-hidden rounded-2xl border bg-card shadow-[0_12px_40px_rgba(23,62,59,0.14)]">
                  <div className="border-b p-4">
                    <p className="font-semibold">{user.fullName}</p>

                    <p className="mt-1 text-xs text-muted-foreground">
                      {ROLE_LABELS[user.role]}
                    </p>
                  </div>

                  {demoEnabled && (
                    <div className="border-b p-4">
                      <label
                        htmlFor="profile-demo-role"
                        className="mb-2 block text-xs font-medium text-muted-foreground"
                      >
                        Demo foydalanuvchi roli
                      </label>

                      <OfficeSelect
                        id="profile-demo-role"
                        value={user.role}
                        onChange={(event) => {
                          switchRole(event.target.value as Role);
                          setProfileOpen(false);
                          setMobileOpen(false);
                          navigate("/");
                        }}
                        className="min-h-11 w-full rounded-xl border bg-card px-3 text-sm"
                      >
                        {Object.values(ROLES).map((role) => (
                          <option key={role} value={role}>
                            {ROLE_LABELS[role]}
                          </option>
                        ))}
                      </OfficeSelect>
                    </div>
                  )}

                  <div className="p-2">
                    <button
                      onClick={() => {
                        signOut();
                        setProfileOpen(false);
                        navigate("/login", { replace: true });
                      }}
                      className="flex min-h-11 w-full items-center gap-3 rounded-xl px-3 text-sm font-medium text-destructive hover:bg-[#f4e0e0]"
                    >
                      <LogOut size={18} />
                      Tizimdan chiqish
                    </button>
                  </div>
                </section>
              )}
            </div>
          </div>
        </header>

        <main key={`${user.id}-${location.pathname}`} className="office-main">
          <Outlet />
        </main>
      </div>
    </div>
  );
}











