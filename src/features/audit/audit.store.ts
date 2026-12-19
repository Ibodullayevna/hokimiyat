import { create } from "zustand";

import { api } from "../../shared/api/client";

export type AuditCategory =
  | "TASK"
  | "DOCUMENT"
  | "SIGNATURE"
  | "USER"
  | "GROUP"
  | "MAHALLA"
  | "DELEGATION"
  | "SETTINGS"
  | "AUTH";

export interface AuditEntry {
  id: string;
  actor: string;
  action: string;
  category: AuditCategory;
  occurredAt: string;
  description?: string;
  reference?: string;
  channel: string;
  taskId?: string;
  directionId?: string;
  fromStatus?: string;
  toStatus?: string;
}

interface ApiAuditEntry {
  id: string;
  actor_name: string;
  action: string;
  category: AuditCategory;
  description: string;
  reference: string;
  channel: string;
  task: string | null;
  direction: string | null;
  from_status: string;
  to_status: string;
  occurred_at: string;
}

interface Page {
  next: string | null;
  results: ApiAuditEntry[];
}

/** How many recent journal pages (200 entries each) the client keeps. */
const MAX_PAGES = 5;

interface AuditState {
  entries: AuditEntry[];
  load: () => Promise<void>;
  reset: () => void;
}

export const useAuditStore = create<AuditState>((set) => ({
  entries: [],

  async load() {
    const rows: ApiAuditEntry[] = [];

    for (let page = 1; page <= MAX_PAGES; page++) {
      const { data } = await api.get<Page>("/audit/", { params: { page, page_size: 200 } });
      rows.push(...data.results);
      if (!data.next) break;
    }

    set({
      // Task events are shown from each task's own timeline, so only keep the rest here.
      entries: rows
        .filter((row) => !row.task)
        .map((row) => ({
          id: row.id,
          actor: row.actor_name,
          action: row.action,
          category: row.category,
          occurredAt: row.occurred_at,
          description: row.description || undefined,
          reference: row.reference || undefined,
          channel: row.channel,
          directionId: row.direction ?? undefined,
          fromStatus: row.from_status || undefined,
          toStatus: row.to_status || undefined,
        })),
    });
  },

  reset() {
    set({ entries: [] });
  },
}));
