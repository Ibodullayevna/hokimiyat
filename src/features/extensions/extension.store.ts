import { create } from "zustand";
import type { User, Task } from "../../shared/types/domain";
import { useTaskStore, canViewTask } from "../tasks/task.store";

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

interface ExtensionStore {
  requests: ExtensionRequest[];

  createRequest: (
    taskId: string,
    user: User,
    date: string,
    reason: string,
  ) => void;

  addOpinion: (
    id: string,
    user: User,
    opinion: string,
  ) => void;

  decide: (
    id: string,
    user: User,
    approved: boolean,
    reason: string,
  ) => void;
}

function getTask(taskId: string, user: User): Task {
  const task = useTaskStore
    .getState()
    .tasks.find((item) => item.id === taskId);

  if (!task || !canViewTask(task, user)) {
    throw new Error("Topshiriqqa kirish huquqi mavjud emas.");
  }

  return task;
}

function addHistory(
  taskId: string,
  user: User,
  action: string,
  reason: string,
) {
  useTaskStore.setState((state) => ({
    tasks: state.tasks.map((task) =>
      task.id === taskId
        ? {
            ...task,
            timeline: [
              ...task.timeline,
              {
                id: crypto.randomUUID(),
                actorName: user.fullName,
                action,
                reason,
                occurredAt: new Date().toISOString(),
              },
            ],
          }
        : task,
    ),
  }));
}

function seedRequests(): ExtensionRequest[] {
  const tasks = useTaskStore.getState().tasks.filter(
    (task) =>
      ["IN_PROGRESS", "RETURNED"].includes(task.status),
  );

  return tasks.slice(0, 2).map((task, index) => ({
    id: crypto.randomUUID(),
    taskId: task.id,
    requestedBy: "Mas'ul ijrochi",
    requestedById: task.executorId,
    createdAt: new Date(
      Date.now() - (index + 2) * 3600000,
    ).toISOString(),

    originalDueAt: task.dueAt,

    requestedDueAt: new Date(
      Math.max(Date.parse(task.dueAt), Date.now()) +
        (index + 2) * 86400000,
    ).toISOString(),

    reason: index === 0
      ? "Tegishli tashkilotlardan qo'shimcha ma'lumot olinishi kutilmoqda."
      : "Hududiy o'rganish natijalarini umumlashtirish uchun qo'shimcha vaqt zarur.",

    status: index === 0
      ? "DEPUTY_REVIEW"
      : "FINAL_REVIEW",

    ...(index === 1
      ? {
          deputyName: "Yo'nalish rahbari",
          deputyOpinion:
            "Sabab asosli. Muddatni uzaytirishni tavsiya qilaman.",
          deputyAt: new Date(Date.now() - 3600000).toISOString(),
        }
      : {}),
  }));
}

export const useExtensionStore = create<ExtensionStore>(
  (set, get) => ({
    requests: seedRequests(),

    createRequest(taskId, user, date, reason) {
      const task = getTask(taskId, user);

      if (!["EXECUTOR", "DEPUTY"].includes(user.role)) {
        throw new Error("So'rov yuborish huquqi mavjud emas.");
      }

      if (!["IN_PROGRESS", "RETURNED"].includes(task.status)) {
        throw new Error("Faqat ijrodagi topshiriq uchun so'rov yuboriladi.");
      }

      if (!reason.trim()) {
        throw new Error("Sababni kiriting.");
      }

      if (
        !Number.isFinite(Date.parse(date)) ||
        Date.parse(date) <= Math.max(Date.parse(task.dueAt), Date.now())
      ) {
        throw new Error("Yangi muddat amaldagi muddatdan keyin bo'lishi kerak.");
      }

      const existing = get().requests.some(
        (item) =>
          item.taskId === taskId &&
          ["DEPUTY_REVIEW", "FINAL_REVIEW"].includes(item.status),
      );

      if (existing) {
        throw new Error("Ushbu topshiriq bo'yicha faol so'rov mavjud.");
      }

      const request: ExtensionRequest = {
        id: crypto.randomUUID(),
        taskId,
        requestedBy: user.fullName,
        requestedById: user.id,
        createdAt: new Date().toISOString(),
        originalDueAt: task.dueAt,
        requestedDueAt: date,
        reason: reason.trim(),

        status:
          user.role === "DEPUTY"
            ? "FINAL_REVIEW"
            : "DEPUTY_REVIEW",

        ...(user.role === "DEPUTY"
          ? {
              deputyName: user.fullName,
              deputyOpinion: reason.trim(),
              deputyAt: new Date().toISOString(),
            }
          : {}),
      };

      set((state) => ({
        requests: [request, ...state.requests],
      }));

      addHistory(
        taskId,
        user,
        "Muddatni uzaytirish so'rovi yuborildi",
        reason,
      );
    },

    addOpinion(id, user, opinion) {
      const request = get().requests.find((item) => item.id === id);

      if (
        !request ||
        request.status !== "DEPUTY_REVIEW" ||
        user.role !== "DEPUTY"
      ) {
        throw new Error("Ushbu amal uchun ruxsat mavjud emas.");
      }

      getTask(request.taskId, user);

      if (!opinion.trim()) {
        throw new Error("Fikringizni kiriting.");
      }

      set((state) => ({
        requests: state.requests.map((item) =>
          item.id === id
            ? {
                ...item,
                status: "FINAL_REVIEW",
                deputyName: user.fullName,
                deputyOpinion: opinion.trim(),
                deputyAt: new Date().toISOString(),
              }
            : item,
        ),
      }));

      addHistory(
        request.taskId,
        user,
        "Muddat so'rovi bo'yicha fikr bildirildi",
        opinion,
      );
    },

    decide(id, user, approved, reason) {
      const request = get().requests.find((item) => item.id === id);

      if (
        !request ||
        request.status !== "FINAL_REVIEW" ||
        user.role !== "FINAL_SIGNER"
      ) {
        throw new Error("Qaror qabul qilish huquqi mavjud emas.");
      }

      if (!reason.trim()) {
        throw new Error("Qaror sababini kiriting.");
      }

      const task = getTask(request.taskId, user);

      if (approved) {
        if (!["IN_PROGRESS", "RETURNED"].includes(task.status)) {
          throw new Error("Topshiriq holati o'zgargan.");
        }

        if (task.dueAt !== request.originalDueAt) {
          throw new Error("Amaldagi muddat o'zgargan. So'rovni qayta ko'rib chiqing.");
        }

        if (Date.parse(request.requestedDueAt) <= Date.now()) {
          throw new Error("So'ralgan muddat o'tib ketgan.");
        }

        useTaskStore.setState((state) => ({
          tasks: state.tasks.map((item) => {
            if (item.id !== task.id) return item;

            const minutes = Math.floor(
              (Date.now() - Date.parse(item.stageDueAt)) / 60000,
            );

            return {
              ...item,
              dueAt: request.requestedDueAt,
              stageDueAt: request.requestedDueAt,
              isExtended: true,
              delays:
                minutes > 0
                  ? [
                      ...item.delays,
                      {
                        stage: "EXECUTION" as const,
                        responsibleId: item.executorId,
                        responsibleName: request.requestedBy,
                        minutes,
                      },
                    ]
                  : item.delays,
            };
          }),
        }));
      }

      set((state) => ({
        requests: state.requests.map((item) =>
          item.id === id
            ? {
                ...item,
                status: approved ? "APPROVED" : "REJECTED",
                decisionBy: user.fullName,
                decisionAt: new Date().toISOString(),
                decisionReason: reason.trim(),
              }
            : item,
        ),
      }));

      addHistory(
        request.taskId,
        user,
        approved
          ? "Ijro muddati uzaytirildi"
          : "Muddat so'rovi rad etildi",
        approved
          ? `${request.originalDueAt} → ${request.requestedDueAt}. ${reason}`
          : reason,
      );
    },
  }),
);
