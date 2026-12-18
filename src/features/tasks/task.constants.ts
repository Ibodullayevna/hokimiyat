import { directions } from "../../mocks/data";

export const mahallas = [
  { id: "m-1", name: "Navbahor" },
  { id: "m-2", name: "Yangiobod" },
  { id: "m-3", name: "Mustaqillik" },
  { id: "m-4", name: "Do'stlik" },
  { id: "m-5", name: "Bunyodkor" },
  { id: "m-6", name: "Tinchlik" },
];

export const executors = directions.map((direction, index) => ({
  id: `executor-${index + 1}`,
  name: `${mahallas[index].name} mahallasi mas'ul xodimi`,
  directionId: direction.id,
  mahallaId: mahallas[index].id,
}));

export const groups = directions.flatMap((direction, index) => [
  {
    id: `group-${index + 1}-1`,
    name: `${direction.name} — 1-guruh`,
    directionId: direction.id,
  },
  {
    id: `group-${index + 1}-2`,
    name: `${direction.name} — 2-guruh`,
    directionId: direction.id,
  },
]);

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
