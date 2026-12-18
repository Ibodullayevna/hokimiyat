import type { Direction, Task, TaskStatus, User } from "../shared/types/domain";
import type { Role } from "../shared/constants/permissions";

export const directions: Direction[] = [
  { id: "finance", name: "Moliya va iqtisodiyot", deputyId: "deputy-1" },
  { id: "investment", name: "Investitsiyalar", deputyId: "deputy-2" },
  { id: "social", name: "Ijtimoiy soha", deputyId: "deputy-3" },
  { id: "agriculture", name: "Qishloq xo'jaligi", deputyId: "deputy-4" },
  { id: "family", name: "Oila va xotin-qizlar", deputyId: "deputy-5" },
  { id: "mahalla", name: "Mahallalar uyushmasi", deputyId: "deputy-6" },
];

export const demoUsers: Record<Role, User> = {
  MAYOR: {
    id: "mayor-1",
    fullName: "Tuman hokimi",
    role: "MAYOR",
    position: "Tuman hokimi",
    active: true,
  },
  FINAL_SIGNER: {
    id: "final-1",
    fullName: "Yakuniy imzochi",
    role: "FINAL_SIGNER",
    position: "Tashkiliy ishlar bo'yicha o'rinbosar",
    active: true,
  },
  DEPUTY: {
    id: "deputy-1",
    fullName: "Moliya yo'nalishi rahbari",
    role: "DEPUTY",
    position: "Hokim o'rinbosari",
    directionId: "finance",
    active: true,
  },
  EXECUTOR: {
    id: "executor-1",
    fullName: "Mahalla mas'ul xodimi",
    role: "EXECUTOR",
    position: "Ijrochi",
    directionId: "finance",
    active: true,
  },
  ADMIN: {
    id: "admin-1",
    fullName: "Tizim administratori",
    role: "ADMIN",
    position: "IT mutaxassisi",
    active: true,
  },
};

const titles = [
  "Aholi bandligi bo'yicha hisobot tayyorlash",
  "Investitsiya loyihalarini inventarizatsiya qilish",
  "Maktablardagi infratuzilmani o'rganish",
  "Sug'orish tizimlari holatini tekshirish",
  "Ijtimoiy yordam oluvchilar ro'yxatini yangilash",
  "Mahalla obodonlashtirish ishlarini nazorat qilish",
  "Tadbirkorlik subyektlari bilan ishlash",
  "Hududiy investitsiya dasturini yangilash",
  "Tibbiyot muassasalari hisobotini shakllantirish",
  "Qishloq xo'jaligi ko'rsatkichlarini jamlash",
  "Oilalarni qo'llab-quvvatlash bo'yicha tahlil",
  "Mahallalarning kunlik hisobotlarini yig'ish",
];

const statuses: TaskStatus[] = [
  "IN_PROGRESS",
  "DEPUTY_REVIEW",
  "COMPLETED",
  "FINAL_REVIEW",
  "RETURNED",
  "COMPLETED",
  "NEW",
  "DEPUTY_REVIEW",
  "FINAL_REVIEW",
  "COMPLETED",
  "IN_PROGRESS",
  "COMPLETED",
];

function offsetDate(days: number) {
  return new Date(
    Date.now() + days * 24 * 60 * 60 * 1000,
  ).toISOString();
}

export const demoTasks: Task[] = titles.map((title, index) => {
  const status = statuses[index];
  const direction = directions[index % directions.length];
  const dueAt = offsetDate(index % 4 - 1);
  const delayed = [0, 1, 3, 7].includes(index);

  return {
    id: `task-${index + 1}`,
    number: `T-${String(index + 1).padStart(5, "0")}`,
    title,
    description: `${title}. Natijalar tegishli hujjatlar bilan taqdim etilsin.`,
    creatorId: "mayor-1",
    executorId: `executor-${index % 6 + 1}`,
    directionId: direction.id,
    status,
    requirement: index % 2 === 0 ? "EXCEL" : "SIGNED_PDF",
    createdAt: offsetDate(-6 + index % 6),
    dueAt,
    originalDueAt: dueAt,
    stageDueAt: offsetDate(delayed ? -1 : 1),
    completedAt: status === "COMPLETED"
      ? offsetDate(index % 3 - 2)
      : undefined,
    isMayorTask: index % 3 === 0,
    isExtended: index === 10,
    hasDocumentProblem: index === 4,
    documents: [],
    signatures: [],
    timeline: [],
    comments: [],
    delays: delayed ? [{
      stage: status === "DEPUTY_REVIEW"
        ? "DEPUTY"
        : status === "FINAL_REVIEW"
          ? "FINAL"
          : "EXECUTION",
      responsibleId: status === "DEPUTY_REVIEW"
        ? direction.deputyId
        : status === "FINAL_REVIEW"
          ? "final-1"
          : `executor-${index % 6 + 1}`,
      responsibleName: status === "DEPUTY_REVIEW"
        ? direction.name + " rahbari"
        : status === "FINAL_REVIEW"
          ? "Yakuniy imzochi"
          : "Ijrochi",
      minutes: (index % 3 + 1) * 1440,
    }] : [],
  };
});