import { create } from "zustand";

import { api, fetchAll, toApiError } from "../../shared/api/client";
import type { User } from "../../shared/types/domain";
import { useTaskStore } from "../tasks/task.store";

export type ExtensionStatus =
  | "DEPUTY_REVIEW"
  | "FINAL_REVIEW"
  | "APPROVED"
  | "REJECTED";

export interface ExtensionRequest {
  id: string;
  taskId: string;
  requestedBy: string;
  requestedById: string;
  createdAt: string;
  originalDueAt: string;
  requestedDueAt: string;
  reason: string;
  status: ExtensionStatus;
  deputyName?: string;
  deputyOpinion?: string;
  deputyAt?: string;
  decisionBy?: string;
  decisionReason?: string;
  decisionAt?: string;
}

interface ApiExtension {
  id: string;
  task: string;
  requested_by: string;
  requested_by_name: string;
  original_due_at: string;
  requested_due_at: string;
  reason: string;
  status: ExtensionStatus;
  deputy_name: string;
  deputy_opinion: string;
  deputy_at: string | null;
  decision_by_name: string;
  decision_reason: string;
  decision_at: string | null;
  created_at: string;
}

function mapExtension(item: ApiExtension): ExtensionRequest {
  return {
    id: item.id,
    taskId: item.task,
    requestedBy: item.requested_by_name,
    requestedById: item.requested_by,
    createdAt: item.created_at,
    originalDueAt: item.original_due_at,
    requestedDueAt: item.requested_due_at,
    reason: item.reason,
    status: item.status,
    deputyName: item.deputy_name || undefined,
    deputyOpinion: item.deputy_opinion || undefined,
    deputyAt: item.deputy_at ?? undefined,
    decisionBy: item.decision_by_name || undefined,
    decisionReason: item.decision_reason || undefined,
    decisionAt: item.decision_at ?? undefined,
  };
}

interface ExtensionStore {
  requests: ExtensionRequest[];

  load: () => Promise<void>;
  reset: () => void;

  createRequest: (taskId: string, user: User, date: string, reason: string) => Promise<void>;
  addOpinion: (id: string, user: User, opinion: string) => Promise<void>;
  decide: (id: string, user: User, approved: boolean, reason: string) => Promise<void>;
}

export const useExtensionStore = create<ExtensionStore>((set) => {
  function put(item: ApiExtension) {
    const request = mapExtension(item);
    set((state) => ({
      requests: state.requests.some((entry) => entry.id === request.id)
        ? state.requests.map((entry) => (entry.id === request.id ? request : entry))
        : [request, ...state.requests],
    }));
    return request;
  }

  async function post(path: string, body: unknown) {
    try {
      const { data } = await api.post<ApiExtension>(path, body);
      return put(data);
    } catch (error) {
      throw toApiError(error);
    }
  }

  return {
    requests: [],

    async load() {
      const rows = await fetchAll<ApiExtension>("/extension-requests/");
      set({ requests: rows.map(mapExtension) });
    },

    reset() {
      set({ requests: [] });
    },

    async createRequest(taskId, _user, date, reason) {
      await post("/extension-requests/", { task: taskId, requested_due_at: date, reason });
      await useTaskStore.getState().refreshTask(taskId);
    },

    async addOpinion(id, _user, opinion) {
      const request = await post(`/extension-requests/${id}/opinion/`, { opinion });
      await useTaskStore.getState().refreshTask(request.taskId);
    },

    async decide(id, _user, approved, reason) {
      const request = await post(`/extension-requests/${id}/decide/`, { approved, reason });
      await useTaskStore.getState().refreshTask(request.taskId);
    },
  };
});
