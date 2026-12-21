import { lazy, Suspense } from "react";
import { OfficeTooltipProvider } from "./shared/components/overlays/office-tooltip";
import { BrowserRouter, Routes, Route, Link } from "react-router-dom";
import { MainLayout } from "./app/layouts/main-layout";
import { ProtectedRoute } from "./app/router/protected-route";
import { RoleGuard } from "./app/router/role-guard";
import { LoginPage } from "./features/auth/login-page";

const AuditPage = lazy(() =>
  import("./features/audit/audit-page").then((module) => ({
    default: module.AuditPage,
  })),
);

const SettingsPage = lazy(() =>
  import("./features/settings/settings-page").then((module) => ({
    default: module.SettingsPage,
  })),
);

const UsersPage = lazy(() =>
  import("./features/users/users-page").then((module) => ({
    default: module.UsersPage,
  })),
);

const GroupsPage = lazy(() =>
  import("./features/groups/groups-page").then((module) => ({
    default: module.GroupsPage,
  })),
);

const AnalyticsPage = lazy(() =>
  import("./features/analytics/analytics-page").then((module) => ({
    default: module.AnalyticsPage,
  })),
);

const MahallasPage = lazy(() =>
  import("./features/mahallas/mahallas-page").then((module) => ({
    default: module.MahallasPage,
  })),
);

const ExtensionsPage = lazy(() =>
  import("./features/extensions/extensions-page").then((module) => ({
    default: module.ExtensionsPage,
  })),
);

const UnclassifiedPage = lazy(() =>
  import("./features/unclassified/unclassified-page").then((module) => ({
    default: module.UnclassifiedPage,
  })),
);

const DocumentsPage = lazy(() =>
  import("./features/documents/documents-page").then((module) => ({
    default: module.DocumentsPage,
  })),
);

const ApprovalsPage = lazy(() =>
  import("./features/approvals/approvals-page").then((module) => ({
    default: module.ApprovalsPage,
  })),
);

const TasksPage = lazy(() =>
  import("./features/tasks/tasks-page").then((module) => ({
    default: module.TasksPage,
  })),
);

const CreateTaskPage = lazy(() =>
  import("./features/tasks/create-task-page").then((module) => ({
    default: module.CreateTaskPage,
  })),
);

const TaskDetailPage = lazy(() =>
  import("./features/tasks/task-detail-page").then((module) => ({
    default: module.TaskDetailPage,
  })),
);

const TelegramApp = lazy(() =>
  import("./features/telegram-app/tg-app").then((module) => ({
    default: module.TelegramApp,
  })),
);

const DashboardPage = lazy(() =>
  import("./features/dashboard/dashboard-page").then((module) => ({
    default: module.DashboardPage,
  })),
);

function App() {
  return (
    <OfficeTooltipProvider>
      <BrowserRouter>
        <Suspense
          fallback={
            <div
              role="status"
              className="flex min-h-[60dvh] flex-col items-center justify-center gap-4"
            >
              <div className="size-11 animate-spin rounded-full border-[3px] border-[#d4dfd7] border-t-[#176b5f]" />
              <p className="text-sm font-medium text-muted-foreground">
                Sahifa yuklanmoqda...
              </p>
            </div>
          }
        >
          <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/tg/*" element={<TelegramApp />} />

          <Route element={<ProtectedRoute />}>
            <Route element={<MainLayout />}>
              <Route index element={<DashboardPage />} />

            <Route
              path="audit"
              element={
                <RoleGuard
                  allowedRoles={["ADMIN", "MAYOR", "FINAL_SIGNER", "DEPUTY"]}
                >
                  <AuditPage />
                </RoleGuard>
              }
            />

            <Route
              path="settings"
              element={
                <RoleGuard allowedRoles={["ADMIN"]}>
                  <SettingsPage />
                </RoleGuard>
              }
            />


            <Route
              path="users"
              element={
                <RoleGuard allowedRoles={["MAYOR", "ADMIN", "FINAL_SIGNER"]}>
                  <UsersPage />
                </RoleGuard>
              }
            />

            <Route
              path="groups"
              element={
                <RoleGuard allowedRoles={["MAYOR", "ADMIN", "FINAL_SIGNER"]}>
                  <GroupsPage />
                </RoleGuard>
              }
            />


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
                    allowedRoles={[
                      "MAYOR",
                      "FINAL_SIGNER",
                      "DEPUTY",
                      "EXECUTOR",
                    ]}
                  >
                    <ExtensionsPage />
                  </RoleGuard>
                }
              />

              <Route
                path="unclassified"
                element={
                  <RoleGuard allowedRoles={["FINAL_SIGNER", "DEPUTY"]}>
                    <UnclassifiedPage />
                  </RoleGuard>
                }
              />

              <Route
                path="documents"
                element={
                  <RoleGuard
                    allowedRoles={[
                      "MAYOR",
                      "FINAL_SIGNER",
                      "DEPUTY",
                      "EXECUTOR",
                    ]}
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
                    allowedRoles={[
                      "MAYOR",
                      "FINAL_SIGNER",
                      "DEPUTY",
                      "EXECUTOR",
                    ]}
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
                    allowedRoles={[
                      "MAYOR",
                      "FINAL_SIGNER",
                      "DEPUTY",
                      "EXECUTOR",
                    ]}
                  >
                    <TaskDetailPage />
                  </RoleGuard>
                }
              />

              

              <Route
                path="*"
                element={
                  <div className="rounded-[22px] border bg-card p-10 text-center">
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
        </Suspense>
      </BrowserRouter>
    </OfficeTooltipProvider>
  );
}

export default App;
