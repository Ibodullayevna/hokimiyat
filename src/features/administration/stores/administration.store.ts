import { create } from "zustand";

import { mahallas } from "../../tasks/task.constants";
import { directions } from "../../../mocks/data";
import { useSessionStore } from "../../auth/session.store";

import type {
  ManagedEmployee,
  ManagedGroup,
  ManagedMahalla,
} from "../types/administration.types";

const names = [
  "Akmal Karimov",
  "Dilshod Rahimov",
  "Madina Ismoilova",
  "Javohir Nazarov",
  "Zilola Ahmedova",
  "Sardor Ergashev",
];

const initialEmployees: ManagedEmployee[] = mahallas.map(
  (mahalla, index) => ({
    id: `executor-${index + 1}`,
    fullName: names[index] ?? `Xodim ${index + 1}`,
    position: "Mahalla mas'ul xodimi",
    phone: index === 2 ? "+998000000001" : "", telegramId: index === 2 ? "" : `demo-${index + 1}`,
    directionId: directions[index % directions.length].id,
    mahallaId: mahalla.id,
    role: "EXECUTOR",
    active: index !== 2,
  }),
);

const managementEmployees: ManagedEmployee[] = [
  {
    id: "mayor-1",
    fullName: "Tuman hokimi",
    position: "Tuman hokimi",
    role: "MAYOR",
    phone: "",
    telegramId: "demo-mayor",
    directionId: "",
    mahallaId: "",
    active: true,
  },
  {
    id: "final-1",
    fullName: "Davlat aka",
    position: "Yakuniy imzolovchi",
    role: "FINAL_SIGNER",
    phone: "",
    telegramId: "demo-final",
    directionId: "",
    mahallaId: "",
    active: true,
  },
  {
    id: "admin-1",
    fullName: "Tizim administratori",
    position: "IT mutaxassisi",
    role: "ADMIN",
    phone: "",
    telegramId: "demo-admin",
    directionId: "",
    mahallaId: "",
    active: true,
  },

  ...directions.map((direction, index) => ({
    id: direction.deputyId,
    fullName: `${direction.name} rahbari`,
    position: "Hokim o'rinbosari",
    role: "DEPUTY" as const,
    phone: "",
    telegramId: `demo-deputy-${index + 1}`,
    directionId: direction.id,
    mahallaId: "",
    active: true,
  })),
];

const initialMahallas: ManagedMahalla[] = mahallas.map(
  (mahalla, index) => ({
    id: mahalla.id,
    name: mahalla.name,
    active: true,
    managerId: index === 4 ? "" : initialEmployees[index].id,
    createdAt: new Date().toISOString(),
  }),
);

const initialGroups: ManagedGroup[] = mahallas.map(
  (mahalla, index) => ({
    id: `telegram-group-${index + 1}`,
    name: `${mahalla.name} MFY`,
    telegramId: `-10090000000${index + 1}`,
    directionId: directions[index % directions.length].id,
    mahallaId: index === 3 ? "" : mahalla.id,
    status: index === 3 ? "PENDING" : "ACTIVE",
    createdAt: new Date(
      Date.now() - (index + 1) * 3600000,
    ).toISOString(),
  }),
);

interface AdministrationState {
  mahallas: ManagedMahalla[];
  employees: ManagedEmployee[];
  groups: ManagedGroup[];

  saveMahalla: (item: ManagedMahalla) => void;
  saveEmployee: (item: ManagedEmployee) => void;
  saveGroup: (item: ManagedGroup) => void;
}

function requireAdmin() {
  if (useSessionStore.getState().user?.role !== "ADMIN") {
    throw new Error("Ushbu amal faqat administrator uchun.");
  }
}

function upsert<T extends { id: string }>(
  list: T[],
  item: T,
): T[] {
  return list.some((entry) => entry.id === item.id)
    ? list.map((entry) => entry.id === item.id ? item : entry)
    : [item, ...list];
}

export const useAdministrationStore =
  create<AdministrationState>((set, get) => ({
    mahallas: initialMahallas,
    employees: [...managementEmployees, ...initialEmployees],
    groups: initialGroups,

    saveMahalla(item) {
      requireAdmin();

      if (!item.name.trim()) {
        throw new Error("Mahalla nomini kiriting.");
      }

      if (
        get().mahallas.some(
          (entry) =>
            entry.id !== item.id &&
            entry.name.trim().toLowerCase() ===
              item.name.trim().toLowerCase(),
        )
      ) {
        throw new Error("Bu mahalla avval qo'shilgan.");
      }

      if (
        item.managerId &&
        !get().employees.some(
          (employee) =>
            employee.id === item.managerId &&
            employee.active,
        )
      ) {
        throw new Error("Faol mas'ul xodimni tanlang.");
      }

      set((state) => ({
        mahallas: upsert(
          state.mahallas.map((entry) =>
            item.managerId &&
            entry.managerId === item.managerId &&
            entry.id !== item.id
              ? { ...entry, managerId: "" }
              : entry,
          ),
          { ...item, name: item.name.trim() },
        ),

        employees: state.employees.map((employee) =>
          employee.id === item.managerId
            ? { ...employee, mahallaId: item.id }
            : employee,
        ),
      }));
    },

    saveEmployee(item) {
      requireAdmin();

      if (!item.fullName.trim() || !item.position.trim()) {
        throw new Error("F.I.Sh. va lavozimni kiriting.");
      }

      if (item.phone && !/^\+998\d{9}$/.test(item.phone)) {
        throw new Error("Telefon raqami noto'g'ri.");
      }

      if (
        item.phone &&
        get().employees.some(
          (entry) =>
            entry.id !== item.id &&
            entry.phone === item.phone,
        )
      ) {
        throw new Error("Bu telefon raqami mavjud.");
      }

      if (
        item.telegramId &&
        get().employees.some(
          (entry) =>
            entry.id !== item.id &&
            entry.telegramId === item.telegramId,
        )
      ) {
        throw new Error("Telegram ID boshqa xodimga biriktirilgan.");
      }

      set((state) => ({
        employees: upsert(state.employees, item),

        mahallas: state.mahallas.map((mahalla) =>
          mahalla.managerId === item.id &&
          (!item.active || mahalla.id !== item.mahallaId)
            ? { ...mahalla, managerId: "" }
            : mahalla,
        ),
      }));
    },

    saveGroup(item) {
      requireAdmin();

      if (!item.name.trim()) {
        throw new Error("Guruh nomini kiriting.");
      }

      if (
        item.status === "ACTIVE" &&
        !item.directionId &&
        !item.mahallaId
      ) {
        throw new Error("Yo'nalish yoki mahallani tanlang.");
      }

      if (
        item.mahallaId &&
        !get().mahallas.some(
          (mahalla) =>
            mahalla.id === item.mahallaId && mahalla.active,
        )
      ) {
        throw new Error("Faol mahallani tanlang.");
      }

      set((state) => ({
        groups: upsert(state.groups, item),
      }));
    },
  }));



