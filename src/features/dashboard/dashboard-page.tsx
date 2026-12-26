import { useState } from "react";
import { AdminDashboard } from "./components/admin-dashboard";
import {
  ClipboardList,
  CircleCheck,
  Timer,
  AlertTriangle,
  FileWarning,
  PenLine,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";
import { Link } from "react-router-dom";
import { hasAnyPermission, hasPermission, PERMISSIONS, SECTION_ACCESS } from "../../shared/constants/permissions";
import { useSessionStore } from "../auth/session.store";
import { directions } from "../../shared/api/reference";
import { canViewTask, useTaskStore } from "../tasks/task.store";
import { getCurrentDelay } from "../tasks/task.metrics";
import { EXECUTION_STATUSES } from "../../shared/types/domain";
import { Tabs } from "../../shared/components/layout/panel";
import { MonitoringPage } from "../monitoring/monitoring-page";
import { StatusBadge } from "../../shared/components/data-display/status-badge";

function formatOfficeDate() {
  const months = [
    "yanvar",
    "fevral",
    "mart",
    "aprel",
    "may",
    "iyun",
    "iyul",
    "avgust",
    "sentabr",
    "oktabr",
    "noyabr",
    "dekabr",
  ];

  const date = new Date(Date.now() + 5 * 3600000);

  return `${date.getUTCDate()}-${months[date.getUTCMonth()]}, ${date.getUTCFullYear()}`;
}
export function DashboardPage() {
  const user = useSessionStore((state) => state.user);
  const [tab, setTab] = useState<"summary" | "tasks">("summary");

  if (!user || !hasPermission(user, PERMISSIONS.VIEW_ANALYTICS)) return <TaskDashboard />;

  return (
    <div className="space-y-5">
      <Tabs
        value={tab}
        onChange={setTab}
        items={[
          { key: "summary", label: "Umumiy ijro" },
          { key: "tasks", label: "Imzo va kechikishlar" },
        ]}
      />
      {tab === "summary" ? <MonitoringPage /> : <TaskDashboard />}
    </div>
  );
}

function TaskDashboard() {
  const user = useSessionStore((state) => state.user);
  const allTasks = useTaskStore((state) => state.tasks);

  if (!user) return null;

  if (user.role === "ADMIN" || !hasAnyPermission(user, SECTION_ACCESS.tasks)) {
    return <AdminDashboard />;
  }

  const seesAll = hasPermission(user, PERMISSIONS.VIEW_ALL_TASKS);
  const seesDirection = hasPermission(user, PERMISSIONS.VIEW_DIRECTION_TASKS);
  const tasks = allTasks.filter((task) => canViewTask(task, user));

  const completed = tasks.filter((t) => t.status === "COMPLETED");
  const signing = tasks.filter((t) =>
    ["DEPUTY_REVIEW", "FINAL_REVIEW"].includes(t.status),
  );
  const overdue = tasks.filter(
    (t) =>
      Boolean(getCurrentDelay(t)) &&
      !["COMPLETED", "CANCELLED"].includes(t.status),
  );

  const stats = [
    {
      label: "Jami topshiriqlar",
      value: tasks.length,
      icon: ClipboardList,
      color: "bg-[#eae7f3] text-[#796095]",
      filter: "all",
    },
    {
      label: "Bajarilgan",
      value: completed.length,
      icon: CircleCheck,
      color: "bg-[#e3eee8] text-[#348265]",
      filter: "COMPLETED",
    },
    {
      label: "Ijroda",
      value: tasks.filter((t) =>
        ["NEW", ...EXECUTION_STATUSES].includes(t.status),
      ).length,
      icon: Timer,
      color: "bg-[#e0e8f0] text-[#496883]",
      filter: "execution",
    },
    {
      label: "Imzo kutilmoqda",
      value: signing.length,
      icon: PenLine,
      color: "bg-gold-soft text-gold-foreground",
      filter: "signing",
    },
    {
      label: "Kechikkan",
      value: overdue.length,
      icon: AlertTriangle,
      color: "bg-[#f4e0e0] text-destructive",
      filter: "overdue",
    },
    {
      label: "Hujjat muammosi",
      value: tasks.filter((t) => t.hasDocumentProblem).length,
      icon: FileWarning,
      color: "bg-[#f4e5d9] text-[#a77b35]",
      filter: "documents",
    },
  ];

  const chartData = directions
    .filter((d) => seesAll || !seesDirection || d.id === user.directionId)
    .map((d) => ({
      name: d.name,
      total: tasks.filter((t) => t.directionId === d.id).length,
      completed: completed.filter((t) => t.directionId === d.id).length,
      overdue: overdue.filter((t) => t.directionId === d.id).length,
    }));

  const attention = [
    ...overdue,
    ...tasks.filter((t) => t.hasDocumentProblem && !overdue.includes(t)),
  ].sort((a, b) => Number(b.isMayorTask) - Number(a.isMayorTask));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight md:text-3xl">
            {!seesAll && !seesDirection
              ? "Mening topshiriqlarim"
              : "Ijro monitoringi"}
          </h1>
          <p className="mt-1 text-muted-foreground">
            Topshiriqlar holati va ijro intizomi
          </p>
        </div>

        <div className="rounded-lg border bg-white px-4 py-3 text-sm text-slate-600">
          {formatOfficeDate()}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 xl:grid-cols-3 2xl:grid-cols-6">
        {stats.map(({ label, value, icon: Icon, color, filter }) => (
          <Link
            key={label}
            to={`/tasks?filter=${filter}`}
            className="rounded-xl border bg-white p-4 transition-colors hover:border-primary/40"
          >
            <div
              className={`mb-4 flex size-10 items-center justify-center rounded-lg ${color}`}
            >
              <Icon size={23} strokeWidth={1.8} />
            </div>
            <p className="text-xs font-medium text-muted-foreground">{label}</p>
            <p className="mt-1 text-3xl font-semibold tabular-nums">{value}</p>
          </Link>
        ))}
      </div>

      <div className="grid gap-5 xl:grid-cols-3">
        <section className="rounded-xl border bg-white p-5 xl:col-span-2">
          <h2 className="text-base font-semibold">
            Yo'nalishlar bo'yicha ijro
          </h2>
          <div className="mt-6 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" allowDecimals={false} />
                <YAxis
                  type="category"
                  dataKey="name"
                  width={150}
                  tick={{ fontSize: 11 }}
                />
                <Tooltip
                  cursor={{ fill: "#e3eee8" }}
                  contentStyle={{
                    background: "#fcfbf7",
                    border: "1px solid #dce3dc",
                    borderRadius: 16,
                    color: "#263833",
                  }}
                />
                <Legend verticalAlign="top" height={36} iconType="circle" />
                <Bar dataKey="total" name="Jami" fill="#B8A171" radius={4} />
                <Bar
                  dataKey="completed"
                  name="Bajarildi"
                  fill="#348265"
                  radius={4}
                />
                <Bar
                  dataKey="overdue"
                  name="Kechikkan"
                  fill="#B86B6C"
                  radius={4}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="rounded-xl border bg-white p-5">
          <h2 className="text-base font-semibold">Imzo kutayotganlar</h2>

          <div className="mt-5 space-y-3">
            <div className="flex items-center justify-between rounded-lg bg-violet-50 p-3">
              <span className="font-medium text-violet-800">
                Yakuniy imzochi
              </span>
              <span className="text-xl font-semibold text-violet-800">
                {tasks.filter((t) => t.status === "FINAL_REVIEW").length}
              </span>
            </div>

            {chartData.map((direction) => {
              const count = signing.filter(
                (t) =>
                  t.status === "DEPUTY_REVIEW" &&
                  directions.find((d) => d.id === t.directionId)?.name ===
                    direction.name,
              ).length;
              return (
                <div
                  key={direction.name}
                  className="flex justify-between gap-3 border-b py-2 text-sm"
                >
                  <span className="text-slate-600">{direction.name}</span>
                  <span className="font-semibold">{count}</span>
                </div>
              );
            })}
          </div>
        </section>
      </div>

      <section className="rounded-xl border bg-white">
        <div className="flex items-center justify-between gap-3 border-b p-5">
          <h2 className="font-semibold">
            E'tibor talab qiladigan topshiriqlar
          </h2>
          <Link
            to="/tasks?filter=overdue"
            className="text-sm font-medium text-primary"
          >
            Barchasini ko'rish
          </Link>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[650px] text-left text-sm">
            <thead className="bg-slate-50 text-xs text-muted-foreground">
              <tr>
                <th className="px-5 py-3 font-medium">Raqam</th>
                <th className="px-5 py-3 font-medium">Topshiriq</th>
                <th className="px-5 py-3 font-medium">Holat</th>
                <th className="px-5 py-3 font-medium">Mas'ul</th>
              </tr>
            </thead>
            <tbody>
              {attention.map((task) => (
                <tr key={task.id} className="border-t hover:bg-slate-50">
                  <td className="px-5 py-4 font-medium text-primary">
                    {task.number}
                  </td>
                  <td className="px-5 py-4">{task.title}</td>
                  <td className="px-5 py-4">
                    <StatusBadge status={task.status} />
                  </td>
                  <td className="px-5 py-4 text-slate-600">
                    {getCurrentDelay(task)?.responsibleName ?? "Ijrochi"}
                  </td>
                </tr>
              ))}
              {attention.length === 0 && (
                <tr>
                  <td
                    colSpan={4}
                    className="p-8 text-center text-muted-foreground"
                  >
                    E'tibor talab qiluvchi topshiriqlar yo'q.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

