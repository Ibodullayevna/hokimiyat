import { api } from "../../shared/api/client";
import type {
  DocumentRequirement,
  ReviewMode,
  Submission,
  TaskCriterion,
  TaskStatus,
} from "../../shared/types/domain";
import type { Role } from "../../shared/constants/permissions";

export interface TgMe {
  id: string;
  full_name: string;
  role: Role;
  role_name: string;
  position: string;
  direction: number | null;
  direction_name: string | null;
  mahalla_name: string | null;
  phone: string;
  telegram_id: string | null;
  permissions: string[];
}

export interface TgTask {
  id: string;
  number: string;
  title: string;
  status: TaskStatus;
  requirement: DocumentRequirement;
  executor: string;
  executor_name: string;
  creator_name: string;
  direction_name: string;
  mahalla_name: string | null;
  group_name: string | null;
  due_at: string;
  created_at: string;
  completed_at: string | null;
  is_overdue: boolean;
  is_extended: boolean;
  documents_count?: number;
  organization_name: string | null;
  review_mode: ReviewMode;
}

export interface TgDocument {
  id: string;
  name: string;
  mime_type: string;
  size: number;
  version: number;
  uploaded_by_name: string;
  uploaded_at: string;
  channel: "WEB" | "TABLET" | "TELEGRAM";
  live_photo: boolean;
  capture_location: string;
  url: string | null;
  is_current: boolean;
}

export interface TgTimelineEvent {
  id: string;
  actor_name: string;
  action: string;
  reason: string;
  occurred_at: string;
}

export interface TgTaskDetail extends TgTask {
  description: string;
  report_text: string;
  return_reason: string;
  cancellation_reason: string;
  documents: TgDocument[];
  timeline: TgTimelineEvent[];
  criteria: TaskCriterion[];
  submissions: Submission[];
}

export interface TgExtension {
  id: string;
  requested_due_at: string;
  reason: string;
  status: "DEPUTY_REVIEW" | "FINAL_REVIEW" | "APPROVED" | "REJECTED";
  decision_reason: string;
  created_at: string;
}

export interface TgNotification {
  id: number;
  kind: string;
  title: string;
  body: string;
  task: string | null;
  task_number: string | null;
  task_title: string | null;
  created_at: string;
  is_read: boolean;
}

interface Page<T> {
  count: number;
  next: string | null;
  results: T[];
}

export type TaskScope = "own" | "group";
export const ACTIVE_STATUSES: TaskStatus[] = [
  "NEW",
  "IN_PROGRESS",
  "RETURNED",
  "REJECTED",
  "SUBMITTED",
  "AI_PROCESSING",
  "MANUAL_REVIEW",
  "DEPUTY_REVIEW",
  "FINAL_REVIEW",
];

const repeatParams = { paramsSerializer: { indexes: null } } as const;

export async function telegramAuth(initData: string) {
  const { data } = await api.post<{ access: string; refresh: string }>("/auth/telegram/", { init_data: initData });
  return data;
}

export async function fetchMe() {
  const { data } = await api.get<TgMe>("/auth/me/");
  return data;
}

export async function fetchTasks(params: { scope: TaskScope; status?: TaskStatus[]; page?: number; search?: string }) {
  const { data } = await api.get<Page<TgTask>>("/tasks/", {
    ...repeatParams,
    params: {
      scope: params.scope,
      status: params.status,
      page: params.page ?? 1,
      page_size: 30,
      search: params.search || undefined,
      ordering: "due_at",
    },
  });
  return data;
}

export async function countTasks(params: Record<string, unknown>) {
  const { data } = await api.get<Page<TgTask>>("/tasks/", { ...repeatParams, params: { ...params, page_size: 1 } });
  return data.count;
}

export async function fetchTask(id: string) {
  const { data } = await api.get<TgTaskDetail>(`/tasks/${id}/`);
  return data;
}

export async function acceptTask(id: string) {
  const { data } = await api.post<TgTaskDetail>(`/tasks/${id}/accept/`);
  return data;
}

export async function submitReport(id: string, reportText: string) {
  const { data } = await api.post<TgTaskDetail>(`/tasks/${id}/submit/`, { report_text: reportText });
  return data;
}

export interface LiveCaptureInfo {
  original: File;
  capturedAt: string;
  location: string;
}

export async function uploadDocument(
  id: string,
  file: File,
  live?: LiveCaptureInfo,
  onProgress?: (percent: number) => void,
) {
  const form = new FormData();
  form.append("file", file);
  form.append("channel", "TELEGRAM");
  if (live) {
    form.append("live_photo", "true");
    form.append("captured_at", live.capturedAt);
    form.append("capture_location", live.location);
    form.append("original_file", live.original);
  }
  const { data } = await api.post<TgDocument>(`/tasks/${id}/documents/`, form, {
    onUploadProgress: (event) => {
      if (event.total) onProgress?.(Math.round((event.loaded / event.total) * 100));
    },
  });
  return data;
}

export async function fetchExtensions(id: string) {
  const { data } = await api.get<TgExtension[]>(`/tasks/${id}/extension-requests/`);
  return data;
}

export async function requestExtension(taskId: string, requestedDueAt: string, reason: string) {
  const { data } = await api.post<TgExtension>("/extension-requests/", {
    task: taskId,
    requested_due_at: requestedDueAt,
    reason,
  });
  return data;
}

export async function fetchNotifications(page = 1) {
  const { data } = await api.get<Page<TgNotification>>("/notifications/", { params: { page, page_size: 30 } });
  return data;
}

export async function fetchUnreadCount() {
  const { data } = await api.get<{ unread: number }>("/notifications/unread-count/");
  return data.unread;
}

export async function markNotificationRead(id: number) {
  await api.post(`/notifications/${id}/read/`);
}

export async function markAllNotificationsRead() {
  await api.post("/notifications/read-all/");
}
