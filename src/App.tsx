import { lazy, Suspense } from "react";
import { OfficeTooltipProvider } from "./shared/components/overlays/office-tooltip";
import { BrowserRouter, Routes, Route, Link } from "react-router-dom";
import { MainLayout } from "./app/layouts/main-layout";
import { ProtectedRoute } from "./app/router/protected-route";
import { PermissionGuard } from "./app/router/permission-guard";
import { SECTION_ACCESS } from "./shared/constants/permissions";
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

const RolesPage = lazy(() =>
  import("./features/roles/roles-page").then((module) => ({
    default: module.RolesPage,
  })),
);

const DirectionsPage = lazy(() =>
  import("./features/directions/directions-page").then((module) => ({
    default: module.DirectionsPage,
  })),
);

const SystemPage = lazy(() =>
  import("./features/system/system-page").then((module) => ({
    default: module.SystemPage,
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

const BatchesPage = lazy(() =>
  import("./features/batches/batches-page").then((module) => ({
    default: module.BatchesPage,
  })),
);

const BatchDetailPage = lazy(() =>
  import("./features/batches/batch-detail-page").then((module) => ({
    default: module.BatchDetailPage,
  })),
);

const ReviewPage = lazy(() =>
  import("./features/review/review-page").then((module) => ({
    default: module.ReviewPage,
  })),
);

const ArchivePage = lazy(() =>
  import("./features/archive/archive-page").then((module) => ({
    default: module.ArchivePage,
  })),
);

const ReportsPage = lazy(() =>
  import("./features/reports/reports-page").then((module) => ({
    default: module.ReportsPage,
  })),
);

const CabinetPage = lazy(() =>
  import("./features/cabinet/cabinet-page").then((module) => ({
    default: module.CabinetPage,
  })),
);

const OrganizationsPage = lazy(() =>
  import("./features/organizations/organizations-page").then((module) => ({
    default: module.OrganizationsPage,
  })),
);

const AiSettingsPage = lazy(() =>
  import("./features/ai-settings/ai-settings-page").then((module) => ({
    default: module.AiSettingsPage,
  })),
);

const TelegramApp = lazy(() =>
  import("./features/telegram-app/tg-app").then((module) => ({
    default: module.TelegramApp,
  })),
);

const RatingPage = lazy(() =>
  import("./features/monitoring/rating-page").then((module) => ({
    default: module.RatingPage,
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
                <PermissionGuard anyOf={SECTION_ACCESS.audit}>
                  <AuditPage />
                </PermissionGuard>
              }
            />

            <Route
              path="settings"
              element={
                <PermissionGuard anyOf={SECTION_ACCESS.settings}>
                  <SettingsPage />
                </PermissionGuard>
              }
            />

            <Route
              path="roles"
              element={
                <PermissionGuard anyOf={SECTION_ACCESS.roles}>
                  <RolesPage />
                </PermissionGuard>
              }
            />

            <Route
              path="directions"
              element={
                <PermissionGuard anyOf={SECTION_ACCESS.directions}>
                  <DirectionsPage />
                </PermissionGuard>
              }
            />

            <Route
              path="system"
              element={
                <PermissionGuard anyOf={SECTION_ACCESS.system}>
                  <SystemPage />
                </PermissionGuard>
              }
            />

            <Route
              path="users"
              element={
                <PermissionGuard anyOf={SECTION_ACCESS.users}>
                  <UsersPage />
                </PermissionGuard>
              }
            />

            <Route
              path="groups"
              element={
                <PermissionGuard anyOf={SECTION_ACCESS.groups}>
                  <GroupsPage />
                </PermissionGuard>
              }
            />


              <Route
                path="analytics"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.analytics}>
                    <AnalyticsPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="rating"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.rating}>
                    <RatingPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="mahallas"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.mahallas}>
                    <MahallasPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="extensions"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.extensions}>
                    <ExtensionsPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="unclassified"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.unclassified}>
                    <UnclassifiedPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="documents"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.documents}>
                    <DocumentsPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="approvals"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.approvals}>
                    <ApprovalsPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="tasks"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.tasks}>
                    <TasksPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="tasks/new"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.createTask}>
                    <CreateTaskPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="tasks/:taskId"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.tasks}>
                    <TaskDetailPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="batches"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.batches}>
                    <BatchesPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="batches/:batchId"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.batches}>
                    <BatchDetailPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="ai-review"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.review}>
                    <ReviewPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="archive"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.archive}>
                    <ArchivePage />
                  </PermissionGuard>
                }
              />

              <Route
                path="reports"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.reports}>
                    <ReportsPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="cabinet"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.cabinet}>
                    <CabinetPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="organizations"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.organizations}>
                    <OrganizationsPage />
                  </PermissionGuard>
                }
              />

              <Route
                path="ai-settings"
                element={
                  <PermissionGuard anyOf={SECTION_ACCESS.ai}>
                    <AiSettingsPage />
                  </PermissionGuard>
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
