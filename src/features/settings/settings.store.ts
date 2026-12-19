import { create } from "zustand";
import { persist } from "zustand/middleware";

import { useSessionStore } from "../auth/session.store";
import { logAction } from "../audit/audit.store";

export interface PlatformSettings {
  workingDays: number[];
  holidays: string[];
  fileLimit: number;
  reminderEnabled: boolean;
  morningReport: boolean;
  reminderTime: string;
  reportTime: string;
}

export const defaultSettings: PlatformSettings = {
  workingDays: [1, 2, 3, 4, 5],
  holidays: [],
  fileLimit: 100,
  reminderEnabled: true,
  morningReport: true,
  reminderTime: "09:00",
  reportTime: "08:00",
};

interface SettingsState {
  settings: PlatformSettings;
  save: (settings: PlatformSettings) => void;
}

export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({
      settings: defaultSettings,

      save(settings) {
        if (useSessionStore.getState().user?.role !== "ADMIN") {
          throw new Error("Faqat administrator o'zgartira oladi.");
        }

        if (!settings.workingDays.length) {
          throw new Error("Kamida bitta ish kunini tanlang.");
        }

        if (
          !Number.isInteger(settings.fileLimit) ||
          settings.fileLimit < 1 ||
          settings.fileLimit > 100
        ) {
          throw new Error("Fayl hajmi 1–100 MB oralig'ida bo'lishi kerak.");
        }

        if (!settings.reminderTime || !settings.reportTime) {
          throw new Error("Bildirishnoma vaqtini kiriting.");
        }

        set({ settings });

        logAction(
          "SETTINGS",
          "Tizim sozlamalari yangilandi",
          `Ish kunlari: ${settings.workingDays.length}. Fayl chegarasi: ${settings.fileLimit} MB.`,
        );
      },
    }),
    {
      name: "hokimlik-platform-settings-v1",
    },
  ),
);

export function getNextWorkingDate(value: Date): Date {
  const { workingDays, holidays } =
    useSettingsStore.getState().settings;

  const date = new Date(value);

  for (let attempt = 0; attempt < 3660; attempt++) {
    date.setUTCDate(date.getUTCDate() + 1);

    const local = new Date(
      date.getTime() + 5 * 3600000,
    );

    const day = local.getUTCDay();
    const iso = local.toISOString().slice(0, 10);

    if (
      workingDays.includes(day) &&
      !holidays.includes(iso)
    ) {
      return date;
    }
  }

  throw new Error("Keyingi ish kunini aniqlab bo'lmadi.");
}
