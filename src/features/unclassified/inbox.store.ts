import { create } from "zustand";

import { directions } from "../../mocks/data";

import type {
  TaskDocument,
  User,
  Task,
} from "../../shared/types/domain";

import { useTaskStore, canViewTask } from "../tasks/task.store";
import { createReport } from "../../shared/lib/office-export";

export interface InboxDocument {
  id: string;
  name: string;
  sender: string;
  group: string;
  directionId: string;
  receivedAt: string;
}

const filenames = [
  "Moliyaviy_hisobot.xlsx",
  "Investitsiya_loyihalari.pdf",
  "Ijtimoiy_soha.xlsx",
  "Sugorish_tizimi.pdf",
  "Oilalar_royxati.xlsx",
  "Mahalla_hisoboti.pdf",
  "Qo'shimcha_malumot.pdf",
  "Oylik_natijalar.xlsx",
];

const ages = [31, 8, 27, 4, 16, 42, 2, 11];

const initial: InboxDocument[] = filenames.map((name, index) => {
  const direction = directions[index % directions.length];

  return {
    id: `inbox-${index + 1}`,
    name,
    sender: `Mas'ul xodim ${index + 1}`,
    group: `${direction.name} · Ishchi guruh`,
    directionId: direction.id,
    receivedAt: new Date(
      Date.now() - ages[index] * 3600000,
    ).toISOString(),
  };
});

const cache = new Map<string, Promise<TaskDocument>>();

export function canReadInbox(
  item: InboxDocument,
  user: User,
) {
  return (
    user.role === "FINAL_SIGNER" ||
    (
      user.role === "DEPUTY" &&
      user.directionId === item.directionId
    )
  );
}

export function canAttachInbox(
  item: InboxDocument,
  task: Task,
  user: User,
) {
  return (
    canReadInbox(item, user) &&
    canViewTask(task, user) &&
    task.directionId === item.directionId &&
    !["COMPLETED", "CANCELLED"].includes(task.status) &&
    task.requirement !== "LIVE_PHOTO"
  );
}

export function getInboxDocument(item: InboxDocument) {
  const cached = cache.get(item.id);

  if (cached) return cached;

  const promise = (async (): Promise<TaskDocument> => {
    const format = item.name.endsWith(".xlsx")
      ? "xlsx"
      : "pdf";

    const blob = await createReport(
      {
        title: item.name,
        description: "Telegram orqali kelgan namuna hujjat.",
        columns: ["Ma'lumot", "Qiymat"],
        rows: [
          ["Yuboruvchi", item.sender],
          ["Telegram guruhi", item.group],
          ["Yo'nalish", item.directionId],
          ["Qabul qilingan vaqt", item.receivedAt],
          ["Hujjat", item.name],
        ],
      },
      format,
    );

    const buffer = await blob.arrayBuffer();

    const hash = await crypto.subtle.digest("SHA-256", buffer);

    const checksum = Array.from(new Uint8Array(hash))
      .map((value) => value.toString(16).padStart(2, "0"))
      .join("");

    return {
      id: item.id,
      name: item.name,
      mimeType: blob.type,
      size: blob.size,
      version: 1,
      uploadedBy: item.sender,
      uploadedAt: item.receivedAt,
      channel: "TELEGRAM",
      checksum,
      scanStatus: "SAFE",
      viewedBy: [],
      url: URL.createObjectURL(blob),
    };
  })();

  cache.set(item.id, promise);

  return promise;
}

interface InboxStore {
  items: InboxDocument[];

  attach: (
    id: string,
    taskId: string,
    user: User,
  ) => Promise<void>;
}

export const useInboxStore = create<InboxStore>((set, get) => ({
  items: initial,

  async attach(id, taskId, user) {
    const item = get().items.find((entry) => entry.id === id);

    if (!item || !canReadInbox(item, user)) {
      throw new Error("Hujjat topilmadi yoki ruxsat mavjud emas.");
    }

    const file = await getInboxDocument(item);

    const task = useTaskStore
      .getState()
      .tasks.find((entry) => entry.id === taskId);

    if (
      !task ||
      !canAttachInbox(item, task, user) ||
      !get().items.some((entry) => entry.id === id)
    ) {
      throw new Error("Topshiriqqa biriktirish imkoni mavjud emas.");
    }

    const version = Math.max(
      0,
      ...task.documents
        .filter((entry) => entry.name === file.name)
        .map((entry) => entry.version),
    ) + 1;

    const signed = task.signatures.some(
      (signature) =>
        (signature.round ?? 1) === (task.approvalRound ?? 1),
    );

    const nextWorkingDay = new Date();

    do {
      nextWorkingDay.setUTCDate(nextWorkingDay.getUTCDate() + 1);
    } while (
      [0, 6].includes(
        new Date(nextWorkingDay.getTime() + 5 * 3600000)
          .getUTCDay(),
      )
    );

    useTaskStore.setState((state) => ({
      tasks: state.tasks.map((entry) =>
        entry.id !== taskId
          ? entry
          : {
              ...entry,

              documents: [
                ...entry.documents,
                {
                  ...file,
                  version,
                },
              ],

              ...(signed
                ? {
                    approvalRound: (entry.approvalRound ?? 1) + 1,
                    status: "DEPUTY_REVIEW" as const,
                    stageDueAt: nextWorkingDay.toISOString(),
                  }
                : {}),

              timeline: [
                ...entry.timeline,
                {
                  id: crypto.randomUUID(),
                  actorName: user.fullName,
                  occurredAt: new Date().toISOString(),
                  action: signed
                    ? "Telegram hujjati biriktirildi. Qayta imzo talab qilinadi."
                    : "Telegram hujjati biriktirildi",
                  reason: `${item.name} · ${item.group}`,
                },
              ],
            },
      ),
    }));

    set((state) => ({
      items: state.items.filter((entry) => entry.id !== id),
    }));
  },
}));
