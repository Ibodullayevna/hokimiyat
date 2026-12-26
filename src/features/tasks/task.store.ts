import { create } from "zustand";

import { api, fetchAll, toApiError } from "../../shared/api/client";
import { mapTask, type ApiTask } from "../../shared/api/mappers";
import { rememberExecutors } from "../../shared/api/reference";
import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import { getCameraCapture } from "../../shared/lib/camera-capture";
import type {
  DocumentRequirement,
  ReviewMode,
  Task,
  TaskCriterion,
  TaskDocument,
  User,
} from "../../shared/types/domain";

export interface CreateTaskInput {
  title: string;
  description: string;
  directionId: string;
  groupId: string;
  executorId: string;
  mahallaId?: string;
  dueAt: string;
  requirement: DocumentRequirement;
  reviewMode?: ReviewMode;
  isConfidential?: boolean;
  criteria?: Omit<TaskCriterion, "position">[];
  requiresProtocol?: boolean;
  targetQty?: string;
  unit?: string;
}

/** Client-side mirror of the server visibility rule (the server is authoritative). */
export function canViewTask(task: Task, user: User) {
  if (hasPermission(user, PERMISSIONS.VIEW_ALL_TASKS)) return true;
  if (task.executorId === user.id || task.creatorId === user.id) return true;
  if (
    hasPermission(user, PERMISSIONS.VIEW_UNIT_TASKS) &&
    ((user.mahallaId && task.mahallaId === user.mahallaId) ||
      (user.organizationId && task.organizationId === user.organizationId))
  ) {
    return true;
  }
  return (
    hasPermission(user, PERMISSIONS.VIEW_DIRECTION_TASKS) &&
    Boolean(user.directionId) &&
    task.directionId === user.directionId
  );
}

/** Is the task waiting for a signature this user may give? */
export function canSignTask(task: Task, user: User) {
  if (!canViewTask(task, user)) return false;
  if (task.status === "DEPUTY_REVIEW") return hasPermission(user, PERMISSIONS.FIRST_SIGN);
  return task.status === "FINAL_REVIEW" && hasPermission(user, PERMISSIONS.FINAL_SIGN);
}

export function currentDocuments(task: Task): TaskDocument[] {
  const latest = new Map<string, TaskDocument>();

  for (const document of task.documents) {
    const previous = latest.get(document.name);
    if (!previous || previous.version < document.version) {
      latest.set(document.name, document);
    }
  }

  return [...latest.values()];
}

export function currentSignatures(task: Task) {
  return task.signatures.filter(
    (signature) => (signature.round ?? 1) === (task.approvalRound ?? 1),
  );
}

interface TaskState {
  tasks: Task[];
  loaded: boolean;

  load: () => Promise<void>;
  refreshTask: (taskId: string) => Promise<Task>;
  reset: () => void;

  createTask: (input: CreateTaskInput, user: User) => Promise<string>;
  acceptTask: (taskId: string, user: User) => Promise<void>;
  submitTask: (taskId: string, user: User, reportText: string) => Promise<void>;
  uploadDocument: (taskId: string, user: User, file: File) => Promise<void>;
  markDocumentViewed: (taskId: string, documentId: string, user: User) => Promise<void>;
  signTask: (taskId: string, user: User) => Promise<void>;
  bulkSignTasks: (taskIds: string[], user: User) => Promise<void>;
  returnTask: (taskId: string, user: User, reason: string) => Promise<void>;
  cancelTask: (taskId: string, user: User, reason: string) => Promise<void>;
  addComment: (taskId: string, user: User, text: string) => Promise<void>;
  changeDeadline: (taskId: string, user: User, dueAt: string, reason: string) => Promise<void>;
}

export const useTaskStore = create<TaskState>((set, get) => {
  function put(raw: ApiTask): Task {
    const task = mapTask(raw);
    rememberExecutors([task]);
    set((state) => ({
      tasks: state.tasks.some((item) => item.id === task.id)
        ? state.tasks.map((item) => (item.id === task.id ? task : item))
        : [task, ...state.tasks],
    }));
    return task;
  }

  async function action(taskId: string, path: string, body?: unknown) {
    try {
      const { data } = await api.post<ApiTask>(`/tasks/${taskId}/${path}/`, body ?? {});
      put(data);
    } catch (error) {
      throw toApiError(error);
    }
  }

  return {
    tasks: [],
    loaded: false,

    async load() {
      const rows = await fetchAll<ApiTask>("/tasks/", { full: true });
      const tasks = rows.map(mapTask);
      rememberExecutors(tasks);
      set({ tasks, loaded: true });
    },

    async refreshTask(taskId) {
      const { data } = await api.get<ApiTask>(`/tasks/${taskId}/`);
      return put(data);
    },

    reset() {
      set({ tasks: [], loaded: false });
    },

    async createTask(input) {
      try {
        const { data } = await api.post<ApiTask>("/tasks/", {
          title: input.title,
          description: input.description,
          direction: input.directionId,
          executor: input.executorId,
          group: input.groupId || null,
          mahalla: input.mahallaId || null,
          due_at: input.dueAt,
          requirement: input.requirement,
          review_mode: input.reviewMode,
          is_confidential: input.isConfidential ?? false,
          criteria: input.criteria,
          requires_protocol: input.requiresProtocol ?? false,
          target_qty: input.targetQty || null,
          unit: input.unit ?? "",
        });
        return put(data).id;
      } catch (error) {
        throw toApiError(error);
      }
    },

    acceptTask: (taskId) => action(taskId, "accept"),

    submitTask: (taskId, _user, reportText) => action(taskId, "submit", { report_text: reportText }),

    async uploadDocument(taskId, _user, file) {
      const capture = getCameraCapture(file);

      if (capture && capture.taskId !== taskId) {
        throw new Error("Surat boshqa topshiriqqa tegishli.");
      }

      const form = new FormData();
      form.append("file", file);
      if (capture) {
        form.append("live_photo", "true");
        form.append("captured_at", capture.capturedAt);
        form.append("capture_location", capture.location ?? "");
        form.append("original_file", capture.original);
      }

      try {
        await api.post(`/tasks/${taskId}/documents/`, form);
      } catch (error) {
        throw toApiError(error);
      }
      await get().refreshTask(taskId);
    },

    async markDocumentViewed(taskId, documentId, user) {
      const task = get().tasks.find((item) => item.id === taskId);
      const document = task?.documents.find((item) => item.id === documentId);
      if (!task || !document || document.viewedBy.includes(user.id)) return;

      // Optimistic: reviewers open many files in a row.
      set((state) => ({
        tasks: state.tasks.map((item) =>
          item.id !== taskId
            ? item
            : {
                ...item,
                documents: item.documents.map((entry) =>
                  entry.id === documentId
                    ? { ...entry, viewedBy: [...entry.viewedBy, user.id] }
                    : entry,
                ),
              },
        ),
      }));

      try {
        await api.post(`/tasks/${taskId}/documents/${documentId}/view/`);
      } catch {
        await get().refreshTask(taskId).catch(() => undefined);
      }
    },

    signTask: (taskId) => action(taskId, "sign"),

    async bulkSignTasks(taskIds) {
      try {
        await api.post("/tasks/bulk-sign/", { task_ids: taskIds });
      } catch (error) {
        throw toApiError(error);
      }
      await Promise.all(taskIds.map((taskId) => get().refreshTask(taskId)));
    },

    returnTask: (taskId, _user, reason) => action(taskId, "return", { reason }),

    cancelTask: (taskId, _user, reason) => action(taskId, "cancel", { reason }),

    async addComment(taskId, _user, text) {
      try {
        await api.post(`/tasks/${taskId}/comments/`, { text });
      } catch (error) {
        throw toApiError(error);
      }
      await get().refreshTask(taskId);
    },

    changeDeadline: (taskId, _user, dueAt, reason) =>
      action(taskId, "change-deadline", { due_at: dueAt, reason }),
  };
});
