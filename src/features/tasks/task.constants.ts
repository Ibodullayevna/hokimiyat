export { executors, groups, mahallas } from "../../shared/api/reference";

export const requirementLabels = {
  EXCEL: "Excel ro'yxati",
  SIGNED_PDF: "Imzoli PDF dalolatnoma",
  PHOTO: "Joydan foto",
  LIVE_PHOTO: "Faqat jonli foto",
  DOCUMENT: "Hujjat",
  TEXT_ONLY: "Hujjat shart emas",
} as const;

export function formatDate(value: string) {
  return new Intl.DateTimeFormat("uz-UZ", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Asia/Tashkent",
  }).format(new Date(value));
}
