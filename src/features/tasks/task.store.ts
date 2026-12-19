import { getCameraCapture } from "../../shared/lib/camera-capture";
import { getCurrentDelay } from "./task.metrics";
import { create } from "zustand";
import { demoTasks, directions } from "../../mocks/data";
import {
  PERMISSIONS,
  hasPermission,
} from "../../shared/constants/permissions";
import type {
  Task,
  User,
  Signature,
  TaskDocument,
  TaskStatus,
  DocumentRequirement,
} from "../../shared/types/domain";
import { executors } from "./task.constants";

export interface CreateTaskInput {
  title: string;
  description: string;
  directionId: string;
  groupId: string;
  executorId: string;
  mahallaId?: string;
  dueAt: string;
  requirement: DocumentRequirement;
}

const now = () => new Date().toISOString();
const id = () => crypto.randomUUID();

export function canViewTask(task: Task, user: User) {
  if (user.role === "ADMIN") return false;

  if (user.role === "DEPUTY") {
    return task.directionId === user.directionId;
  }

  if (user.role === "EXECUTOR") {
    return task.executorId === user.id;
  }

  return true;
}

function nextWorkingDay() {
  const date = new Date();

  do {
    date.setDate(date.getDate() + 1);
  } while ([0, 6].includes(date.getDay()));

  return date.toISOString();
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

function addEvent(
  task: Task,
  user: User,
  action: string,
  status: TaskStatus = task.status,
  reason?: string,
): Task {
  return {
    ...task,
    status,
    timeline: [
      ...task.timeline,
      {
        id: id(),
        actorName: user.fullName,
        action,
        occurredAt: now(),
        fromStatus: task.status,
        toStatus: status,
        reason,
      },
    ],
  };
}

function hasReport(task: Task) {
  if (task.requirement === "TEXT_ONLY") {
    return Boolean(task.reportText?.trim());
  }

  const documents = currentDocuments(task).filter(
    (document) => document.scanStatus === "SAFE",
  );

  if (task.requirement === "EXCEL") {
    return documents.some((document) =>
      document.name.toLowerCase().endsWith(".xlsx"),
    );
  }

  if (task.requirement === "SIGNED_PDF") {
    return documents.some((document) =>
      document.name.toLowerCase().endsWith(".pdf"),
    );
  }

  if (["PHOTO", "LIVE_PHOTO"].includes(task.requirement)) {
    return documents.some((document) =>
      document.mimeType.startsWith("image/"),
    );
  }

  return documents.length > 0;
}

function seedTimeline(task: Task): Task["timeline"] {
  const executor = executors.find(
    (item) => item.id === task.executorId,
  );

  const stages: TaskStatus[] = [
    "NEW",
    "IN_PROGRESS",
    "DEPUTY_REVIEW",
    "FINAL_REVIEW",
    "COMPLETED",
  ];

  let path = stages.slice(
    0,
    stages.indexOf(task.status) + 1,
  );

  if (task.status === "RETURNED") {
    path = ["NEW", "IN_PROGRESS", "DEPUTY_REVIEW", "RETURNED"];
  }

  if (task.status === "CANCELLED") {
    path = ["NEW", "CANCELLED"];
  }

  const start = Date.parse(task.createdAt);

  const end = Math.max(
    start,
    Math.min(
      Date.now(),
      task.completedAt
        ? Date.parse(task.completedAt)
        : Date.parse(task.stageDueAt) - 86400000,
    ),
  );

  const actions: Record<TaskStatus, string> = {
    NEW: "Topshiriq yaratildi",
    IN_PROGRESS: "Topshiriq qabul qilindi",
    DEPUTY_REVIEW: "Hisobot topshirildi",
    FINAL_REVIEW: "Birinchi imzo qo'yildi",
    COMPLETED: "Yakuniy imzo qo'yildi",
    RETURNED: "Tuzatish uchun qaytarildi",
    CANCELLED: "Topshiriq bekor qilindi",
  };

  const actors: Record<TaskStatus, string> = {
    NEW: "Tuman hokimi",
    IN_PROGRESS: executor?.name ?? "Ijrochi",
    DEPUTY_REVIEW: executor?.name ?? "Ijrochi",
    FINAL_REVIEW: "Yo'nalish rahbari",
    COMPLETED: "Yakuniy imzochi",
    RETURNED: "Yo'nalish rahbari",
    CANCELLED: "Tuman hokimi",
  };

  return path.map((status, index) => ({
    id: `seed-${task.id}-${index}`,
    actorName: actors[status],
    action: actions[status],
    occurredAt: new Date(
      path.length === 1
        ? start
        : start + ((end - start) * index) / (path.length - 1),
    ).toISOString(),
    fromStatus: index > 0 ? path[index - 1] : undefined,
    toStatus: status,
    reason: status === "RETURNED"
      ? "Hisobot ma'lumotlarini aniqlashtirish talab etiladi."
      : undefined,
  }));
}

function seedTasks(): Task[] {
  const reviewSample = demoTasks.find(
    (task) => task.status === "DEPUTY_REVIEW",
  );

  const samples = reviewSample ? [
    ...demoTasks,
    {
      ...reviewSample,
      id: "task-13",
      number: "T-00013",
      title: "Mahallalardagi bandlik ko'rsatkichlarini tekshirish",
      description: "Bandlik bo'yicha yuborilgan hisobotni tekshirish.",
      directionId: "finance",
      executorId: "executor-1",
    },
  ] : demoTasks;

  return samples.map((task, index) => {
    const executor = executors.find(
      (item) => item.id === task.executorId,
    );

    const timeline = seedTimeline(task);

    const submitted = [
      "DEPUTY_REVIEW",
      "FINAL_REVIEW",
      "COMPLETED",
      "RETURNED",
    ].includes(task.status);

    const hash = (index + 1).toString(16).padStart(64, "0");

    const documents: TaskDocument[] = submitted ? [{
      id: `doc-${task.id}`,
      name: task.requirement === "EXCEL"
        ? "Hisobot.xlsx"
        : "Dalolatnoma.pdf",
      mimeType: task.requirement === "EXCEL"
        ? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        : "application/pdf",
      uploadedBy: executor?.name ?? "Demo ijrochi",
      uploadedAt: timeline.find(
        (event) => event.toStatus === "DEPUTY_REVIEW",
      )?.occurredAt ?? task.createdAt,
      size: 124800,
      version: 1,
      channel: "TELEGRAM",
      checksum: hash,
      scanStatus: "SAFE",
      viewedBy: [],
    }] : [];

    const round = task.status === "RETURNED" ? 2 : 1;
    const signatures: Signature[] = [];

    if (["FINAL_REVIEW", "COMPLETED"].includes(task.status)) {
      signatures.push({
        id: `sign-first-${task.id}`,
        signerId: directions.find(
          (direction) => direction.id === task.directionId,
        )!.deputyId,
        signerName: "Yo'nalish rahbari",
        stage: "DEPUTY",
        signedAt: timeline.find(
          (event) => event.toStatus === "FINAL_REVIEW",
        )?.occurredAt ?? task.createdAt,
        documentHashes: [hash],
        round,
      });
    }

    if (task.status === "COMPLETED") {
      signatures.push({
        id: `sign-final-${task.id}`,
        signerId: "final-1",
        signerName: "Yakuniy imzochi",
        stage: "FINAL",
        signedAt: task.completedAt ?? task.createdAt,
        documentHashes: [hash],
        round,
      });
    }

    return {
      ...task,
      mahallaId: executor?.mahallaId,
      approvalRound: round,
      documents,
      signatures,
      returnReason: task.status === "RETURNED"
        ? "Hisobot ma'lumotlarini aniqlashtirish talab etiladi."
        : undefined,
      timeline,
    };
  });
}

interface TaskState {
  tasks: Task[];

  createTask: (input: CreateTaskInput, user: User) => string;

  acceptTask: (taskId: string, user: User) => void;

  submitTask: (
    taskId: string,
    user: User,
    reportText: string,
  ) => void;

  uploadDocument: (
    taskId: string,
    user: User,
    file: File,
  ) => Promise<void>;

  markDocumentViewed: (
    taskId: string,
    documentId: string,
    user: User,
  ) => void;

  signTask: (taskId: string, user: User) => void;

  bulkSignTasks: (
    taskIds: string[],
    user: User,
  ) => void;

  returnTask: (
    taskId: string,
    user: User,
    reason: string,
  ) => void;

  cancelTask: (
    taskId: string,
    user: User,
    reason: string,
  ) => void;

  addComment: (
    taskId: string,
    user: User,
    text: string,
  ) => void;

  changeDeadline: (
    taskId: string,
    user: User,
    dueAt: string,
    reason: string,
  ) => void;
}

export const useTaskStore = create<TaskState>((set, get) => {
  function update(
    taskId: string,
    user: User,
    action: (task: Task) => Task,
  ) {
    const task = get().tasks.find((item) => item.id === taskId);

    if (!task || !canViewTask(task, user)) {
      throw new Error("Topshiriqqa kirish huquqi mavjud emas.");
    }

    let updatedTask = action(task);
    const delay = getCurrentDelay(task);

    if (
      delay &&
      (
        task.status !== updatedTask.status ||
        task.stageDueAt !== updatedTask.stageDueAt
      )
    ) {
      updatedTask = {
        ...updatedTask,
        delays: [...updatedTask.delays, delay],
      };
    }

    set((state) => ({
      tasks: state.tasks.map((item) =>
        item.id === taskId ? updatedTask : item,
      ),
    }));
  }

  return {
    tasks: seedTasks(),

    createTask(input, user) {
      if (!hasPermission(user.role, PERMISSIONS.CREATE_TASK)) {
        throw new Error("Topshiriq yaratishga ruxsat yo'q.");
      }

      if (
        user.role === "DEPUTY" &&
        input.directionId !== user.directionId
      ) {
        throw new Error("Faqat o'z yo'nalishingizga topshiriq bering.");
      }

      if (
        !input.title.trim() ||
        !input.description.trim() ||
        !input.executorId ||
        !input.groupId ||
        !input.directionId
      ) {
        throw new Error("Barcha majburiy maydonlarni to'ldiring.");
      }

      if (
        !Number.isFinite(Date.parse(input.dueAt)) ||
        Date.parse(input.dueAt) <= Date.now()
      ) {
        throw new Error("Kelajakdagi ijro muddatini tanlang.");
      }

      const taskId = id();

      const nextNumber = Math.max(
        0,
        ...get().tasks.map((task) => Number(task.number.replace("T-", ""))),
      ) + 1;

      const task: Task = {
        ...input,
        id: taskId,
        number: `T-${String(nextNumber).padStart(5, "0")}`,
        creatorId: user.id,
        status: "NEW",
        createdAt: now(),
        originalDueAt: input.dueAt,
        stageDueAt: new Date(Date.now() + 86400000).toISOString(),
        approvalRound: 1,
        isMayorTask: user.role === "MAYOR",
        isExtended: false,
        hasDocumentProblem: false,
        documents: [],
        signatures: [],
        comments: [],
        delays: [],
        timeline: [],
      };

      set((state) => ({
        tasks: [
          addEvent(task, user, "Topshiriq yaratildi"),
          ...state.tasks,
        ],
      }));

      return taskId;
    },

    acceptTask(taskId, user) {
      update(taskId, user, (task) => {
        if (user.role !== "EXECUTOR" || task.status !== "NEW") {
          throw new Error("Topshiriqni qabul qilish mumkin emas.");
        }

        return {
          ...addEvent(task, user, "Topshiriq qabul qilindi", "IN_PROGRESS"),
          stageDueAt: task.dueAt,
        };
      });
    },

    submitTask(taskId, user, reportText) {
      update(taskId, user, (task) => {
        if (
          user.role !== "EXECUTOR" ||
          !["IN_PROGRESS", "RETURNED"].includes(task.status)
        ) {
          throw new Error("Hisobotni topshirish mumkin emas.");
        }

        const candidate = {
          ...task,
          reportText: reportText.trim(),
        };

        if (!hasReport(candidate)) {
          throw new Error("Talabga mos hisobot biriktiring.");
        }

        return {
          ...addEvent(candidate, user, "Hisobot topshirildi", "DEPUTY_REVIEW"),
          stageDueAt: nextWorkingDay(),
        };
      });
    },

    async uploadDocument(taskId, user, file) {
      const capture = getCameraCapture(file);

      if (capture && capture.taskId !== taskId) {
        throw new Error("Surat boshqa topshiriqqa tegishli.");
      }
      if (!hasPermission(user.role, PERMISSIONS.SUBMIT_REPORT)) {
        throw new Error("Hujjat yuklashga ruxsat yo'q.");
      }

      const extension = file.name.split(".").pop()?.toLowerCase();

      if (!["pdf", "docx", "xlsx", "jpg", "jpeg", "png", "heic"].includes(extension ?? "")) {
        throw new Error("Ushbu fayl formati ruxsat etilmagan.");
      }

      if (file.size > 100 * 1024 * 1024) {
        throw new Error("Fayl hajmi 100 MB dan oshmasligi kerak.");
      }

      const digest = await crypto.subtle.digest(
        "SHA-256",
        await file.arrayBuffer(),
      );

      const checksum = Array.from(new Uint8Array(digest))
        .map((byte) => byte.toString(16).padStart(2, "0"))
        .join("");

      update(taskId, user, (task) => {
        if (["NEW", "CANCELLED"].includes(task.status)) {
          throw new Error("Bu holatda hujjat yuklab bo'lmaydi.");
        }

        if (task.requirement === "LIVE_PHOTO" && !capture) {
          throw new Error("Ushbu topshiriqqa faqat jonli kamera fotosi qabul qilinadi.");
        }

        const previous = task.documents.filter(
          (document) => document.name === file.name,
        );

        const version = Math.max(
          0,
          ...previous.map((document) => document.version),
        ) + 1;

        const document: TaskDocument = {
          id: id(),
          name: file.name,
          mimeType: file.type,
          size: file.size,
          version,
          uploadedBy: user.fullName,
          uploadedAt: now(),
          channel: "WEB",
          checksum,
          scanStatus: "SAFE",
          viewedBy: [],
          url: URL.createObjectURL(file),
          originalFile: capture?.original,
          capturedAt: capture?.capturedAt,
          captureLocation: capture?.location,
          livePhoto: Boolean(capture),
        };

        const requiresResign = currentSignatures(task).length > 0;

        const updated = {
          ...task,
          documents: [...task.documents, document],
          approvalRound: requiresResign
            ? (task.approvalRound ?? 1) + 1
            : (task.approvalRound ?? 1),
          completedAt: requiresResign ? undefined : task.completedAt,
          stageDueAt: requiresResign
            ? nextWorkingDay()
            : task.stageDueAt,
        };

        return addEvent(
          updated,
          user,
          requiresResign
            ? "Yangi hujjat yuklandi. Qayta imzolash talab qilinadi."
            : "Hujjat yuklandi",
          requiresResign ? "DEPUTY_REVIEW" : task.status,
        );
      });
    },

    markDocumentViewed(taskId, documentId, user) {
      update(taskId, user, (task) => ({
        ...addEvent(task, user, "Hujjat ochib ko'rildi"),
        documents: task.documents.map((document) =>
          document.id === documentId
            ? {
                ...document,
                viewedBy: [...new Set([
                  ...document.viewedBy,
                  user.id,
                ])],
              }
            : document,
        ),
      }));
    },

    signTask(taskId, user) {
      update(taskId, user, (task) => {
        const first =
          user.role === "DEPUTY" &&
          task.status === "DEPUTY_REVIEW";

        const final =
          user.role === "FINAL_SIGNER" &&
          task.status === "FINAL_REVIEW";

        if (!first && !final) {
          throw new Error("Ushbu bosqichda imzolashga ruxsat yo'q.");
        }

        if (!hasReport(task)) {
          throw new Error("Hisobot talabga mos emas.");
        }

        if (
          final &&
          !currentSignatures(task).some(
            (signature) => signature.stage === "DEPUTY",
          )
        ) {
          throw new Error("Zamning birinchi imzosi mavjud emas.");
        }

        const signature: Signature = {
          id: id(),
          signerId: user.id,
          signerName: user.fullName,
          stage: first ? "DEPUTY" : "FINAL",
          signedAt: now(),
          round: task.approvalRound ?? 1,
          documentHashes: currentDocuments(task).map(
            (document) => document.checksum,
          ),
        };

        return {
          ...addEvent(
            task,
            user,
            first ? "Birinchi imzo qo'yildi" : "Yakuniy imzo qo'yildi",
            first ? "FINAL_REVIEW" : "COMPLETED",
          ),
          signatures: [...task.signatures, signature],
          stageDueAt: first ? nextWorkingDay() : now(),
          completedAt: final ? now() : undefined,
        };
      });
    },

    bulkSignTasks(taskIds, user) {
      if (user.role !== "FINAL_SIGNER") {
        throw new Error("Ommaviy imzolashga ruxsat mavjud emas.");
      }

      const uniqueIds = [...new Set(taskIds)];

      if (uniqueIds.length === 0) {
        throw new Error("Topshiriqlarni tanlang.");
      }

      const selectedTasks = uniqueIds.map((taskId) =>
        get().tasks.find((task) => task.id === taskId),
      );

      for (const task of selectedTasks) {
        if (
          !task ||
          task.status !== "FINAL_REVIEW" ||
          !canViewTask(task, user)
        ) {
          throw new Error("Tanlangan topshiriqlardan biri imzolashga tayyor emas.");
        }

        if (!hasReport(task)) {
          throw new Error(`${task.number}: hisobot talabga mos emas.`);
        }

        if (
          !currentSignatures(task).some(
            (signature) => signature.stage === "DEPUTY",
          )
        ) {
          throw new Error(`${task.number}: birinchi imzo mavjud emas.`);
        }

        if (
          !currentDocuments(task).every(
            (document) => document.viewedBy.includes(user.id),
          )
        ) {
          throw new Error(`${task.number}: barcha hujjatlar ko'rilmagan.`);
        }
      }

      const signedAt = now();

      set((state) => ({
        tasks: state.tasks.map((task) => {
          if (!uniqueIds.includes(task.id)) return task;

          const signature: Signature = {
            id: id(),
            signerId: user.id,
            signerName: user.fullName,
            stage: "FINAL",
            signedAt,
            round: task.approvalRound ?? 1,
            documentHashes: currentDocuments(task).map(
              (document) => document.checksum,
            ),
          };

          const delay = getCurrentDelay(task);

          return {
            ...addEvent(
              task,
              user,
              "Ommaviy yakuniy imzolash",
              "COMPLETED",
            ),
            signatures: [...task.signatures, signature],
            completedAt: signedAt,
            stageDueAt: signedAt,
            delays: delay
              ? [...task.delays, delay]
              : task.delays,
          };
        }),
      }));
    },

    returnTask(taskId, user, reason) {
      update(taskId, user, (task) => {
        const allowed =
          (user.role === "DEPUTY" && task.status === "DEPUTY_REVIEW") ||
          (user.role === "FINAL_SIGNER" && task.status === "FINAL_REVIEW");

        if (!allowed || !reason.trim()) {
          throw new Error("Qaytarish sababini kiriting.");
        }

        const dueAt = new Date(Math.max(
          Date.parse(task.originalDueAt),
          Date.parse(task.dueAt),
          Date.parse(nextWorkingDay()),
        )).toISOString();

        return {
          ...addEvent(task, user, "Tuzatish uchun qaytarildi", "RETURNED", reason),
          dueAt,
          stageDueAt: dueAt,
          returnReason: reason,
          approvalRound: (task.approvalRound ?? 1) + 1,
        };
      });
    },

    cancelTask(taskId, user, reason) {
      update(taskId, user, (task) => {
        if (
          !hasPermission(user.role, PERMISSIONS.CANCEL_TASK) ||
          !reason.trim() ||
          task.status === "CANCELLED"
        ) {
          throw new Error("Bekor qilishga ruxsat yoki sabab mavjud emas.");
        }

        return {
          ...addEvent(task, user, "Topshiriq bekor qilindi", "CANCELLED", reason),
          cancellationReason: reason,
        };
      });
    },

    addComment(taskId, user, text) {
      update(taskId, user, (task) => {
        if (
          !hasPermission(user.role, PERMISSIONS.COMMENT) ||
          !text.trim()
        ) {
          throw new Error("Izoh matnini kiriting.");
        }

        return {
          ...addEvent(task, user, "Izoh yozildi"),
          comments: [...task.comments, {
            id: id(),
            authorName: user.fullName,
            text: text.trim(),
            createdAt: now(),
          }],
        };
      });
    },

    changeDeadline(taskId, user, dueAt, reason) {
      update(taskId, user, (task) => {
        if (
          !hasPermission(user.role, PERMISSIONS.CHANGE_DEADLINE) ||
          (user.role === "FINAL_SIGNER" && !reason.trim())
        ) {
          throw new Error("Muddatni o'zgartirishga ruxsat yoki sabab yo'q.");
        }

        if (!Number.isFinite(Date.parse(dueAt))) {
          throw new Error("To'g'ri muddat kiriting.");
        }

        return {
          ...addEvent(task, user, "Ijro muddati o'zgartirildi", task.status, reason),
          dueAt,
          stageDueAt: task.status === "IN_PROGRESS" || task.status === "RETURNED"
            ? dueAt
            : task.stageDueAt,
          isExtended: Date.parse(dueAt) > Date.parse(task.originalDueAt),
        };
      });
    },
  };
});





