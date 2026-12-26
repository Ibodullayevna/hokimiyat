import { create } from "zustand";

import { api, fetchAll, toApiError } from "../../shared/api/client";
import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import type { Task, TaskDocument, User } from "../../shared/types/domain";
import { canViewTask, useTaskStore } from "../tasks/task.store";

export interface InboxDocument {
  id: string;
  name: string;
  sender: string;
  group: string;
  directionId: string;
  receivedAt: string;
  mimeType: string;
  size: number;
  checksum: string;
  url?: string;
}

interface ApiInboxDocument {
  id: string;
  name: string;
  mime_type: string;
  size: number;
  checksum: string;
  sender_name: string;
  group_name: string | null;
  direction: string;
  direction_name: string;
  received_at: string;
  url: string | null;
}

function mapInbox(item: ApiInboxDocument): InboxDocument {
  return {
    id: item.id,
    name: item.name,
    sender: item.sender_name,
    group: item.group_name ?? item.direction_name,
    directionId: item.direction,
    receivedAt: item.received_at,
    mimeType: item.mime_type,
    size: item.size,
    checksum: item.checksum,
    url: item.url ?? undefined,
  };
}

export function canReadInbox(item: InboxDocument, user: User) {
  return (
    hasPermission(user, PERMISSIONS.CLASSIFY_DOCUMENTS) &&
    (hasPermission(user, PERMISSIONS.VIEW_ALL_TASKS) || user.directionId === item.directionId)
  );
}

export function canAttachInbox(item: InboxDocument, task: Task, user: User) {
  return (
    canReadInbox(item, user) &&
    canViewTask(task, user) &&
    task.directionId === item.directionId &&
    !["COMPLETED", "CANCELLED"].includes(task.status) &&
    task.requirement !== "LIVE_PHOTO"
  );
}

/** Preview model for the shared file viewers. */
export async function getInboxDocument(item: InboxDocument): Promise<TaskDocument> {
  return {
    id: item.id,
    name: item.name,
    mimeType: item.mimeType,
    size: item.size,
    version: 1,
    uploadedBy: item.sender,
    uploadedAt: item.receivedAt,
    channel: "TELEGRAM",
    checksum: item.checksum,
    scanStatus: "SAFE",
    viewedBy: [],
    url: item.url,
  };
}

interface InboxStore {
  items: InboxDocument[];

  load: () => Promise<void>;
  reset: () => void;
  attach: (id: string, taskId: string, user: User) => Promise<void>;
}

export const useInboxStore = create<InboxStore>((set) => ({
  items: [],

  async load() {
    const rows = await fetchAll<ApiInboxDocument>("/inbox/");
    set({ items: rows.map(mapInbox) });
  },

  reset() {
    set({ items: [] });
  },

  async attach(id, taskId) {
    try {
      await api.post(`/inbox/${id}/attach/`, { task: taskId });
    } catch (error) {
      throw toApiError(error);
    }

    set((state) => ({ items: state.items.filter((entry) => entry.id !== id) }));
    await useTaskStore.getState().refreshTask(taskId);
  },
}));
