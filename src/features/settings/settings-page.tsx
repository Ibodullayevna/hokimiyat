import { useState } from "react";

import {
  Bell,
  CalendarDays,
  CheckCircle2,
  FileCog,
  Plus,
  RotateCcw,
  Save,
  ShieldCheck,
  Trash2,
} from "lucide-react";

import {
  useSettingsStore,
  defaultSettings,
} from "./settings.store";

import { PageHeader } from "../../shared/components/layout/page-header";
import { OfficeInput } from "../../shared/components/forms/office-input";
import { OfficeSwitch } from "../../shared/components/forms/office-switch";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";

const navigation = [
  {
    id: "calendar",
    label: "Ish kalendari",
    icon: CalendarDays,
  },
  {
    id: "files",
    label: "Hujjatlar",
    icon: FileCog,
  },
  {
    id: "notifications",
    label: "Bildirishnomalar",
    icon: Bell,
  },
  {
    id: "security",
    label: "Xavfsizlik",
    icon: ShieldCheck,
  },
];

const weekdays = [
  { id: 1, short: "Du", name: "Dushanba" },
  { id: 2, short: "Se", name: "Seshanba" },
  { id: 3, short: "Ch", name: "Chorshanba" },
  { id: 4, short: "Pa", name: "Payshanba" },
  { id: 5, short: "Ju", name: "Juma" },
  { id: 6, short: "Sh", name: "Shanba" },
  { id: 0, short: "Ya", name: "Yakshanba" },
];

export function SettingsPage() {
  const { settings, save } = useSettingsStore();

  const [tab, setTab] = useState("calendar");
  const [draft, setDraft] = useState(settings);
  const [holiday, setHoliday] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);

  const changed =
    JSON.stringify(settings) !== JSON.stringify(draft);

  async function submit() {
    try {
      await save(draft);
      setError("");
      setSuccess(true);
    } catch (error) {
      setSuccess(false);

      setError(
        error instanceof Error
          ? error.message
          : "Xatolik yuz berdi.",
      );
    }
  }

  function toggleDay(day: number) {
    setDraft((current) => ({
      ...current,
      workingDays: current.workingDays.includes(day)
        ? current.workingDays.filter((item) => item !== day)
        : [...current.workingDays, day],
    }));

    setSuccess(false);
  }

  function addHoliday() {
    if (!holiday) return;

    if (draft.holidays.includes(holiday)) {
      setError("Bu sana avval qo'shilgan.");
      return;
    }

    setDraft({
      ...draft,
      holidays: [...draft.holidays, holiday].sort(),
    });

    setHoliday("");
    setError("");
    setSuccess(false);
  }

  return (
    <section className="space-y-5">
      <PageHeader
        title="Tizim sozlamalari"
        description="Platformaning asosiy ish parametrlarini boshqarish."
        actions={
          <button
            onClick={submit}
            disabled={!changed}
            className="inline-flex min-h-11 items-center gap-2 rounded-[14px] bg-primary px-5 text-sm font-medium text-white transition-colors hover:bg-primary/90 disabled:opacity-45"
          >
            <Save size={17} />
            Saqlash
          </button>
        }
      />

      {success && !changed && (
        <div role="status" className="flex items-center gap-3 rounded-[16px] border border-[#c6dfd0] bg-[#e6f3eb] p-4 text-sm text-primary">
          <CheckCircle2 size={18} />
          Sozlamalar ushbu qurilmada saqlandi.
        </div>
      )}

      {error && (
        <div role="alert" className="rounded-[16px] bg-[#f9e7e6] p-4 text-sm text-destructive">
          {error}
        </div>
      )}

      <div className="grid items-start gap-5 lg:grid-cols-[260px_minmax(0,1fr)]">
        <aside className="space-y-4">
          <div className="rounded-[20px] border bg-card p-3">
            <p className="px-3 pb-3 pt-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-muted-foreground">
              Kategoriyalar
            </p>

            <div className="space-y-1">
              {navigation.map((item) => {
                const Icon = item.icon;

                return (
                  <button
                    key={item.id}
                    onClick={() => setTab(item.id)}
                    aria-pressed={tab === item.id}
                    className={`flex min-h-12 w-full items-center gap-3 rounded-[14px] px-4 text-left text-sm font-medium transition-all duration-200 ${
                      tab === item.id
                        ? "bg-[#173e3b] text-[#f8f7ef]"
                        : "text-muted-foreground hover:bg-muted hover:text-primary"
                    }`}
                  >
                    <Icon
                      size={19}
                      strokeWidth={1.7}
                      className={
                        tab === item.id
                          ? "text-[#dfbf80]"
                          : ""
                      }
                    />

                    {item.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="rounded-[20px] border bg-card p-5">
            <p className="text-xs text-muted-foreground">
              Vaqt mintaqasi
            </p>

            <p className="mt-2 text-sm font-semibold">
              Asia/Tashkent
            </p>

            <p className="mt-1 text-xs text-muted-foreground">
              UTC +05:00
            </p>
          </div>
        </aside>

        <div className="min-w-0 overflow-hidden rounded-[22px] border bg-card">
          <div className="p-5 md:p-7">
            {tab === "calendar" && (
              <div className="space-y-7">
                <div>
                  <h2 className="text-lg font-semibold">
                    Ish kunlari
                  </h2>

                  <p className="mt-2 text-sm text-muted-foreground">
                    Imzolash muddatlarini hisoblash uchun ish kunlarini belgilang.
                  </p>
                </div>

                <div className="grid grid-cols-4 gap-3 md:grid-cols-7">
                  {weekdays.map((day) => {
                    const active = draft.workingDays.includes(day.id);

                    return (
                      <button
                        key={day.id}
                        type="button"
                        aria-label={day.name}
                        aria-pressed={active}
                        onClick={() => toggleDay(day.id)}
                        className={`flex min-h-24 flex-col items-center justify-center gap-3 rounded-[18px] border transition-all duration-200 ${
                          active
                            ? "border-[#bdd9ca] bg-[#e4f0e8] text-primary"
                            : "border-border bg-muted/50 text-muted-foreground"
                        }`}
                      >
                        <span className="text-lg font-semibold">
                          {day.short}
                        </span>

                        <span className="text-[11px] font-medium">
                          {active ? "Ish kuni" : "Dam olish"}
                        </span>
                      </button>
                    );
                  })}
                </div>

                <div className="border-t pt-6">
                  <h3 className="font-semibold">
                    Bayram va dam olish kunlari
                  </h3>

                  <div className="mt-4 flex flex-wrap items-end gap-3">
                    <div className="max-w-72 flex-1">
                      <OfficeInput
                        type="date"
                        label="Sana"
                        value={holiday}
                        onChange={(event) =>
                          setHoliday(event.target.value)
                        }
                      />
                    </div>

                    <button
                      onClick={addHoliday}
                      disabled={!holiday}
                      className="inline-flex min-h-11 items-center gap-2 rounded-[14px] bg-accent px-5 text-sm font-medium text-primary hover:bg-[#d7e8df] disabled:opacity-50"
                    >
                      <Plus size={17} />
                      Qo'shish
                    </button>
                  </div>

                  <div className="mt-5 space-y-2">
                    {!draft.holidays.length && (
                      <p className="rounded-[15px] bg-muted p-4 text-sm text-muted-foreground">
                        Qo'shimcha dam olish kunlari belgilanmagan.
                      </p>
                    )}

                    {draft.holidays.map((date) => (
                      <div
                        key={date}
                        className="flex items-center justify-between rounded-[14px] border px-4 py-2"
                      >
                        <span className="flex items-center gap-3 text-sm">
                          <CalendarDays
                            size={17}
                            className="text-primary"
                          />
                          {date.split("-").reverse().join(".")}
                        </span>

                        <button
                          aria-label="Sanani olib tashlash"
                          onClick={() =>
                            setDraft({
                              ...draft,
                              holidays: draft.holidays.filter(
                                (item) => item !== date,
                              ),
                            })
                          }
                          className="flex size-10 items-center justify-center rounded-xl text-destructive hover:bg-[#f9e7e6]"
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {tab === "files" && (
              <div className="space-y-6">
                <div>
                  <h2 className="text-lg font-semibold">
                    Hujjatlar va fayllar
                  </h2>

                  <p className="mt-2 text-sm text-muted-foreground">
                    Veb-platformaga yuklanadigan fayllar chegarasi.
                  </p>
                </div>

                <div className="rounded-[20px] bg-muted p-6">
                  <div className="flex items-center justify-between gap-4">
                    <span className="text-sm font-medium">
                      Maksimal fayl hajmi
                    </span>

                    <span className="text-2xl font-semibold text-primary">
                      {draft.fileLimit} MB
                    </span>
                  </div>

                  <input
                    type="range"
                    aria-label="Fayl hajmi"
                    min={1}
                    max={100}
                    value={draft.fileLimit}
                    onChange={(event) =>
                      setDraft({
                        ...draft,
                        fileLimit: Number(event.target.value),
                      })
                    }
                    className="mt-6 w-full cursor-pointer accent-[#176b5f]"
                  />

                  <div className="mt-2 flex justify-between text-xs text-muted-foreground">
                    <span>1 MB</span>
                    <span>100 MB</span>
                  </div>
                </div>

                <div>
                  <p className="mb-3 text-sm font-medium">
                    Ruxsat etilgan formatlar
                  </p>

                  <div className="flex flex-wrap gap-2">
                    {["PDF", "DOCX", "XLSX", "JPG", "PNG", "HEIC"].map(
                      (format) => (
                        <OfficeBadge key={format} variant="primary">
                          {format}
                        </OfficeBadge>
                      ),
                    )}
                  </div>
                </div>

                <div className="flex items-center justify-between rounded-[16px] border p-4">
                  <span className="text-sm">Telegram chegarasi</span>
                  <OfficeBadge variant="gold">20 MB</OfficeBadge>
                </div>
              </div>
            )}

            {tab === "notifications" && (
              <div className="space-y-6">
                <div>
                  <h2 className="text-lg font-semibold">
                    Bildirishnomalar
                  </h2>

                  <p className="mt-2 text-sm text-muted-foreground">
                    Telegram bot orqali yuboriladigan xabarlar jadvali.
                  </p>
                </div>

                <OfficeSwitch
                  label="Ertalabki hisobot"
                  description="Hokimga kunlik monitoring ma'lumotlari."
                  checked={draft.morningReport}
                  onChange={(value) =>
                    setDraft({ ...draft, morningReport: value })
                  }
                />

                <OfficeInput
                  label="Hisobot yuborish vaqti"
                  type="time"
                  disabled={!draft.morningReport}
                  value={draft.reportTime}
                  onChange={(event) =>
                    setDraft({
                      ...draft,
                      reportTime: event.target.value,
                    })
                  }
                />

                <OfficeSwitch
                  label="Topshiriq eslatmalari"
                  description="Mas'ul ijrochilarga muddat eslatmalari."
                  checked={draft.reminderEnabled}
                  onChange={(value) =>
                    setDraft({ ...draft, reminderEnabled: value })
                  }
                />

                <OfficeInput
                  label="Eslatma yuborish vaqti"
                  type="time"
                  disabled={!draft.reminderEnabled}
                  value={draft.reminderTime}
                  onChange={(event) =>
                    setDraft({
                      ...draft,
                      reminderTime: event.target.value,
                    })
                  }
                />

                <OfficeSwitch
                  label="Guruhga kunlik reyting"
                  description="AI-monitoring yoqilgan guruhlarga mahallalar ijro reytingi."
                  checked={draft.groupRating}
                  onChange={(value) =>
                    setDraft({ ...draft, groupRating: value })
                  }
                />

                <OfficeInput
                  label="Reyting yuborish vaqti"
                  type="time"
                  disabled={!draft.groupRating}
                  value={draft.ratingTime}
                  onChange={(event) =>
                    setDraft({
                      ...draft,
                      ratingTime: event.target.value,
                    })
                  }
                />

                <p className="text-xs text-muted-foreground">
                  Xabar yuborish uchun Telegram bot integratsiyasi talab qilinadi.
                </p>
              </div>
            )}

            {tab === "security" && (
              <div className="space-y-5">
                <div>
                  <h2 className="text-lg font-semibold">
                    Xavfsizlik talablari
                  </h2>

                  <p className="mt-2 text-sm leading-6 text-muted-foreground">
                    Texnik topshiriqda belgilangan server siyosatlari.
                  </p>
                </div>

                {[
                  ["Administrator sessiyasi", "7 kun"],
                  ["Foydalanuvchi sessiyasi", "30 kun"],
                  ["Administrator tasdiqlashi", "Telegram OTP"],
                  ["Fayllarni tekshirish", "ClamAV"],
                  ["Raqamli iz", "SHA-256"],
                  ["Zaxira nusxalari", "30 kun"],
                  ["Harakatlar jurnali", "Faqat qo'shish"],
                ].map(([label, value]) => (
                  <div
                    key={label}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-[16px] border p-4"
                  >
                    <span className="flex items-center gap-3 text-sm">
                      <ShieldCheck size={18} className="text-primary" />
                      {label}
                    </span>

                    <OfficeBadge variant="neutral">
                      {value}
                    </OfficeBadge>
                  </div>
                ))}

                <p className="rounded-lg bg-[#f6ecd6] p-4 text-sm text-[#846122]">
                  Ushbu parametrlar backend orqali amalga oshiriladi.
                </p>
              </div>
            )}
          </div>

          <footer className="flex flex-wrap items-center justify-between gap-3 border-t bg-muted/40 p-5">
            <button
              onClick={() => {
                setDraft(defaultSettings);
                setError("");
                setSuccess(false);
              }}
              className="inline-flex min-h-11 items-center gap-2 rounded-lg px-3 text-sm text-muted-foreground hover:bg-muted"
            >
              <RotateCcw size={16} />
              Standart qiymatlar
            </button>

            {changed && (
              <OfficeBadge variant="gold">
                Saqlanmagan o'zgarishlar
              </OfficeBadge>
            )}
          </footer>
        </div>
      </div>
    </section>
  );
}
