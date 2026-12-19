import { AnalyticsPage } from "./features/analytics/analytics-page";
import { MahallasPage } from "./features/mahallas/mahallas-page";
import { ExtensionsPage } from "./features/extensions/extensions-page";
import { UnclassifiedPage } from "./features/unclassified/unclassified-page";
import { DocumentsPage } from "./features/documents/documents-page";
import { OfficeTooltipProvider } from "./shared/components/overlays/office-tooltip";
import { ApprovalsPage } from "./features/approvals/approvals-page";
import { TasksPage } from "./features/tasks/tasks-page";
import { CreateTaskPage } from "./features/tasks/create-task-page";
import { TaskDetailPage } from "./features/tasks/task-detail-page";
import { BrowserRouter, Routes, Route, Link } from "react-router-dom";
import { MainLayout } from "./app/layouts/main-layout";
import { ProtectedRoute } from "./app/router/protected-route";
import { RoleGuard } from "./app/router/role-guard";
import { LoginPage } from "./features/auth/login-page";
import { DashboardPage } from "./features/dashboard/dashboard-page";
import type { Role } from "./shared/constants/permissions";

interface ModuleRoute {
  path: string;
  title: string;
  roles: Role[];
}

const modules: ModuleRoute[] = [
  {
    path: "tasks",
    title: "Topshiriqlar",
    roles: ["MAYOR", "FINAL_SIGNER", "DEPUTY", "EXECUTOR"],
  },
  {
    path: "approvals",
    title: "Imzo navbati",
    roles: ["FINAL_SIGNER", "DEPUTY"],
  },
  {
    path: "documents",
    title: "Elektron hujjatlar",
    roles: ["MAYOR", "FINAL_SIGNER", "DEPUTY", "EXECUTOR"],
  },
  {
    path: "extensions",
    title: "Muddatni uzaytirish",
    roles: ["MAYOR", "FINAL_SIGNER", "DEPUTY", "EXECUTOR"],
  },
  {
    path: "unclassified",
    title: "Saralanmagan materiallar",
    roles: ["FINAL_SIGNER", "DEPUTY"],
  },
  {
    path: "analytics",
    title: "Tahlil va hisobotlar",
    roles: ["MAYOR", "FINAL_SIGNER", "DEPUTY"],
  },
  {
    path: "mahallas",
    title: "Mahallalar",
    roles: ["MAYOR", "FINAL_SIGNER", "ADMIN"],
  },
  {
    path: "users",
    title: "Foydalanuvchilar",
    roles: ["ADMIN", "FINAL_SIGNER"],
  },
  {
    path: "groups",
    title: "Telegram guruhlari",
    roles: ["ADMIN", "FINAL_SIGNER"],
  },
  {
    path: "audit",
    title: "Jurnal",
    roles: ["ADMIN", "MAYOR", "FINAL_SIGNER", "DEPUTY"],
  },
  {
    path: "settings",
    title: "Sozlamalar",
    roles: ["ADMIN"],
  },
];

function ModulePage({ title }: { title: string }) {
  return (
    <section>
      <h1 className="text-2xl font-semibold">{title}</h1>
      <div className="mt-6 rounded-xl border bg-white p-10 text-center text-muted-foreground">
        Modul ishlab chiqilmoqda.
      </div>
    </section>
  );
}

function App() {
  return (
    <OfficeTooltipProvider>
      <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />

        <Route element={<ProtectedRoute />}>
          <Route element={<MainLayout />}>
            <Route index element={<DashboardPage />} />

            <Route
              path="analytics"
              element={
                <RoleGuard allowedRoles={["MAYOR", "FINAL_SIGNER", "DEPUTY"]}>
                  <AnalyticsPage />
                </RoleGuard>
              }
            />

            <Route
              path="mahallas"
              element={
                <RoleGuard allowedRoles={["MAYOR", "FINAL_SIGNER", "ADMIN"]}>
                  <MahallasPage />
                </RoleGuard>
              }
            />


            <Route
              path="extensions"
              element={
                <RoleGuard
                  allowedRoles={["MAYOR", "FINAL_SIGNER", "DEPUTY", "EXECUTOR"]}
                >
                  <ExtensionsPage />
                </RoleGuard>
              }
            />

            <Route
              path="unclassified"
              element={
                <RoleGuard
                  allowedRoles={["FINAL_SIGNER", "DEPUTY"]}
                >
                  <UnclassifiedPage />
                </RoleGuard>
              }
            />


            <Route
              path="documents"
              element={
                <RoleGuard
                  allowedRoles={["MAYOR", "FINAL_SIGNER", "DEPUTY", "EXECUTOR"]}
                >
                  <DocumentsPage />
                </RoleGuard>
              }
            />


            <Route
              path="approvals"
              element={
                <RoleGuard allowedRoles={["FINAL_SIGNER", "DEPUTY"]}>
                  <ApprovalsPage />
                </RoleGuard>
              }
            />

            <Route
              path="tasks"
              element={
                <RoleGuard
                  allowedRoles={["MAYOR", "FINAL_SIGNER", "DEPUTY", "EXECUTOR"]}
                >
                  <TasksPage />
                </RoleGuard>
              }
            />

            <Route
              path="tasks/new"
              element={
                <RoleGuard allowedRoles={["MAYOR", "FINAL_SIGNER", "DEPUTY"]}>
                  <CreateTaskPage />
                </RoleGuard>
              }
            />

            <Route
              path="tasks/:taskId"
              element={
                <RoleGuard
                  allowedRoles={["MAYOR", "FINAL_SIGNER", "DEPUTY", "EXECUTOR"]}
                >
                  <TaskDetailPage />
                </RoleGuard>
              }
            />

            {modules
              .filter((item) => !["tasks", "approvals", "documents", "extensions", "unclassified", "analytics", "mahallas"].includes(item.path))
              .map(({ path, title, roles }) => (
                <Route
                  key={path}
                  path={path}
                  element={
                    <RoleGuard allowedRoles={roles}>
                      <ModulePage title={title} />
                    </RoleGuard>
                  }
                />
              ))}

            <Route
              path="*"
              element={
                <div className="rounded-xl border bg-white p-10 text-center">
                  <h1 className="text-2xl font-semibold">Sahifa topilmadi</h1>
                  <Link to="/" className="mt-4 inline-block text-primary">
                    Bosh sahifaga qaytish
                  </Link>
                </div>
              }
            />
          </Route>
        </Route>
      </Routes>
    </BrowserRouter>
    </OfficeTooltipProvider>
  );
}

export default App;





