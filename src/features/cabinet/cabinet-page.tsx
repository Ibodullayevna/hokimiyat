import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, Building2, CircleCheck, ClipboardList, FilePlus2, MapPin, MessagesSquare, Users } from "lucide-react";

import { useApi, type Page } from "../../shared/api/use-api";
import { MetricCard } from "../../shared/components/data-display/metric-card";
import { PageHeader } from "../../shared/components/layout/page-header";
import { ErrorNote, LoadingPanel, primaryButton, secondaryButton, Tabs } from "../../shared/components/layout/panel";
import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import { directions } from "../../shared/api/reference";
import { useSessionStore } from "../auth/session.store";
import { ExecutionTable } from "../monitoring/execution-table";
import type { Stats } from "../monitoring/stats.types";
import type { CabinetGroup, CabinetUnit, StaffMember } from "./cabinet.types";
import { GroupsTab } from "./groups-tab";
import { StaffTab } from "./staff-tab";
import { UnitsTab } from "./units-tab";

type Tab = "summary" | "staff" | "mahallas" | "organizations" | "groups";

const ALL = { page_size: 200 };

/** A deputy manages the own cabinet here. The server limits every list and change to it. */
export function CabinetPage() {
  const user = useSessionStore((state) => state.user);
  const navigate = useNavigate();
  const [tab, setTab] = useState<Tab>("summary");

  const staff = useApi<Page<StaffMember>>("/users/", { ...ALL, direction: user?.directionId });
  const mahallas = useApi<Page<CabinetUnit>>("/mahallas/", { ...ALL, directions: user?.directionId });
  const organizations = useApi<Page<CabinetUnit>>("/organizations/", { ...ALL, directions: user?.directionId });
  const groups = useApi<Page<CabinetGroup>>("/groups/", { ...ALL, direction: user?.directionId });
  const stats = useApi<Stats>(
    user && hasPermission(user, PERMISSIONS.VIEW_ANALYTICS) ? "/stats/" : null,
    { direction: user?.directionId, interval: "month" },
  );

  if (!user) return null;
  if (!user.directionId) {
    return <ErrorNote text="Sizga yo'nalish biriktirilmagan. Administratorga murojaat qiling." />;
  }

  const direction = directions.find((item) => item.id === user.directionId);
  const people = staff.data?.results ?? [];
  const error = staff.error || mahallas.error || organizations.error || groups.error || stats.error;
  const ready = staff.data && mahallas.data && organizations.data && groups.data;

  return (
    <section className="space-y-5">
      <PageHeader
        title="Mening kabinetim"
        description={direction ? `${direction.name}: xodimlar, mahallalar, tashkilotlar va guruhlar.` : undefined}
        actions={
          <div className="flex flex-wrap gap-3">
            <button type="button" onClick={() => navigate("/batches")} className={secondaryButton}>
              Umumiy topshiriqlar
            </button>
            <button type="button" onClick={() => navigate("/tasks/new")} className={primaryButton}>
              <FilePlus2 size={18} />
              Yangi topshiriq
            </button>
          </div>
        }
      />

      <Tabs
        value={tab}
        onChange={setTab}
        items={[
          { key: "summary", label: "Umumiy" },
          { key: "staff", label: "Xodimlar", count: staff.data?.count },
          { key: "mahallas", label: "Mahallalar", count: mahallas.data?.count },
          { key: "organizations", label: "Tashkilotlar", count: organizations.data?.count },
          { key: "groups", label: "Telegram guruhlari", count: groups.data?.count },
        ]}
      />

      <ErrorNote text={error} />

      {!ready ? (
        !error && <LoadingPanel />
      ) : (
        <>
          {tab === "summary" && (
            <div className="space-y-5">
              {stats.data && (
                <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
                  <MetricCard
                    label="Topshiriqlar"
                    value={stats.data.totals.total}
                    icon={ClipboardList}
                    color="blue"
                    description={`Ijro ${stats.data.totals.percent}%`}
                    onClick={() => navigate("/tasks")}
                  />
                  <MetricCard
                    label="Bajarilgan"
                    value={stats.data.totals.completed}
                    icon={CircleCheck}
                    onClick={() => navigate("/tasks?filter=COMPLETED")}
                  />
                  <MetricCard
                    label="Tekshiruvda"
                    value={stats.data.totals.in_review}
                    icon={ClipboardList}
                    color="gold"
                    onClick={() => navigate("/ai-review")}
                  />
                  <MetricCard
                    label="Muddati o'tgan"
                    value={stats.data.totals.overdue}
                    icon={AlertTriangle}
                    color="red"
                    onClick={() => navigate("/tasks?filter=overdue")}
                  />
                </div>
              )}
              <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
                <MetricCard label="Xodimlar" value={people.length} icon={Users} color="teal" onClick={() => setTab("staff")} />
                <MetricCard
                  label="Mahallalar"
                  value={mahallas.data?.count ?? 0}
                  icon={MapPin}
                  color="teal"
                  onClick={() => setTab("mahallas")}
                />
                <MetricCard
                  label="Tashkilotlar"
                  value={organizations.data?.count ?? 0}
                  icon={Building2}
                  color="teal"
                  onClick={() => setTab("organizations")}
                />
                <MetricCard
                  label="Telegram guruhlari"
                  value={groups.data?.count ?? 0}
                  icon={MessagesSquare}
                  color="teal"
                  onClick={() => setTab("groups")}
                />
              </div>
              {stats.data && (
                <ExecutionTable title="Xodimlar bo'yicha ijro" subject="Mas'ul xodim" rows={stats.data.by_executor} />
              )}
            </div>
          )}

          {tab === "staff" && (
            <StaffTab
              staff={people}
              mahallas={mahallas.data?.results ?? []}
              organizations={organizations.data?.results ?? []}
              onChanged={() => {
                staff.reload();
                mahallas.reload();
                organizations.reload();
              }}
            />
          )}
          {tab === "mahallas" && (
            <UnitsTab
              key="mahallas"
              kind="mahalla"
              units={mahallas.data?.results ?? []}
              staff={people}
              onChanged={() => {
                mahallas.reload();
                staff.reload();
              }}
            />
          )}
          {tab === "organizations" && (
            <UnitsTab
              key="organizations"
              kind="organization"
              units={organizations.data?.results ?? []}
              staff={people}
              onChanged={() => {
                organizations.reload();
                staff.reload();
              }}
            />
          )}
          {tab === "groups" && (
            <GroupsTab
              groups={groups.data?.results ?? []}
              mahallas={mahallas.data?.results ?? []}
              organizations={organizations.data?.results ?? []}
              onChanged={groups.reload}
            />
          )}
        </>
      )}
    </section>
  );
}
