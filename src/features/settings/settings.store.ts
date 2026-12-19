import { create } from "zustand";

import { api, toApiError } from "../../shared/api/client";
import { useSessionStore } from "../auth/session.store";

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
  load: () => Promise<void>;
  save: (settings: PlatformSettings) => Promise<void>;
}

interface ApiSettings {
  working_days: number[];
  holidays: string[];
  file_limit_mb: number;
  reminder_enabled: boolean;
  morning_report: boolean;
  reminder_time: string;
  report_time: string;
}

// Frontend uses JS weekdays (0 = Sunday), the API uses ISO weekdays (7 = Sunday).
const toIsoDay = (day: number) => (day === 0 ? 7 : day);
const fromIsoDay = (day: number) => (day === 7 ? 0 : day);

const fromApi = (item: ApiSettings): PlatformSettings => ({
  workingDays: item.working_days.map(fromIsoDay).sort(),
  holidays: item.holidays,
  fileLimit: item.file_limit_mb,
  reminderEnabled: item.reminder_enabled,
  morningReport: item.morning_report,
  reminderTime: item.reminder_time.slice(0, 5),
  reportTime: item.report_time.slice(0, 5),
});

export const useSettingsStore = create<SettingsState>()((set) => ({
  settings: defaultSettings,

  async load() {
    const { data } = await api.get<ApiSettings>("/settings/");
    set({ settings: fromApi(data) });
  },

  async save(settings) {
    if (useSessionStore.getState().user?.role !== "ADMIN") {
      throw new Error("Faqat administrator o'zgartira oladi.");
    }
    if (!settings.workingDays.length) {
      throw new Error("Kamida bitta ish kunini tanlang.");
    }
    if (!Number.isInteger(settings.fileLimit) || settings.fileLimit < 1 || settings.fileLimit > 100) {
      throw new Error("Fayl hajmi 1–100 MB oralig'ida bo'lishi kerak.");
    }
    if (!settings.reminderTime || !settings.reportTime) {
      throw new Error("Bildirishnoma vaqtini kiriting.");
    }

    try {
      const { data } = await api.put<ApiSettings>("/settings/", {
        working_days: settings.workingDays.map(toIsoDay),
        holidays: settings.holidays,
        file_limit_mb: settings.fileLimit,
        reminder_enabled: settings.reminderEnabled,
        morning_report: settings.morningReport,
        reminder_time: settings.reminderTime,
        report_time: settings.reportTime,
      });
      set({ settings: fromApi(data) });
    } catch (error) {
      throw toApiError(error);
    }
  },
}));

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
