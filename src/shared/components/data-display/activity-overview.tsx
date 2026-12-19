import { useState } from "react";
import { CalendarDays, Users, History, ShieldCheck } from "lucide-react";

interface ActivityOverviewProps {
  entries: {
    occurredAt: string;
    actor: string;
  }[];

  selectedDate: string;
  onSelectDate: (date: string) => void;
}

const weekdays = ["Ya", "Du", "Se", "Ch", "Pa", "Ju", "Sh"];

const months = [
  "yanvar",
  "fevral",
  "mart",
  "aprel",
  "may",
  "iyun",
  "iyul",
  "avgust",
  "sentabr",
  "oktabr",
  "noyabr",
  "dekabr",
];

export function ActivityOverview({
  entries,
  selectedDate,
  onSelectDate,
}: ActivityOverviewProps) {
  const [now] = useState(() => Date.now());

  const today = new Date(now + 5 * 3600000).toISOString().slice(0, 10);

  const days = Array.from({ length: 7 }, (_, index) => {
    const date = new Date(now + 5 * 3600000 - (6 - index) * 86400000);

    const iso = date.toISOString().slice(0, 10);

    const count = entries.filter((entry) => {
      const timestamp = Date.parse(entry.occurredAt);

      if (!Number.isFinite(timestamp)) return false;

      return (
        new Date(timestamp + 5 * 3600000).toISOString().slice(0, 10) === iso
      );
    }).length;

    return {
      iso,
      count,
      day: date.getUTCDate(),
      weekday: weekdays[date.getUTCDay()],
      month: months[date.getUTCMonth()],
      today: iso === today,
    };
  });

  const max = Math.max(1, ...days.map((day) => day.count));

  const actors = new Set(entries.map((entry) => entry.actor)).size;

  const todayCount = days[6].count;

  return (
    <section className="overflow-hidden rounded-[22px] border border-[#dfe5df] bg-[#fcfbf8]">
      <div className="grid min-w-0 lg:grid-cols-[0.8fr_1.5fr]">
        <div className="relative flex flex-col justify-center border-b border-[#e2e7df] p-5 md:p-6 lg:border-b-0 lg:border-r">
          <div className="flex items-center gap-2.5">
            <div className="flex size-9 items-center justify-center rounded-[12px] bg-[#e5efe8] text-[#286d55]">
              <History size={18} strokeWidth={1.8} />
            </div>

            <span className="text-sm font-medium text-[#62746b]">
              Jurnal statistikasi
            </span>
          </div>

          <div className="mt-4 flex items-end gap-3">
            <span className="text-[40px] font-semibold leading-none tracking-tight text-[#193c35] tabular-nums">
              {entries.length}
            </span>

            <span className="pb-1 text-sm text-muted-foreground">
              ta harakat
            </span>
          </div>

          <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-3">
            <div className="flex items-center gap-2">
              <CalendarDays
                size={16}
                strokeWidth={1.8}
                className="text-[#a37d3d]"
              />

              <span className="text-xs text-muted-foreground">Bugun</span>

              <span className="text-sm font-semibold">{todayCount}</span>
            </div>

            <div className="flex items-center gap-2">
              <Users size={16} strokeWidth={1.8} className="text-primary" />

              <span className="text-xs text-muted-foreground">
                Foydalanuvchilar
              </span>

              <span className="text-sm font-semibold">{actors}</span>
            </div>
          </div>
        </div>

        <div className="min-w-0 p-5 md:px-7">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-sm font-semibold">Haftalik faollik</h3>

            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <ShieldCheck size={15} className="text-primary" />
              Faqat ko'rish
            </div>
          </div>

          <div className="grid grid-cols-7 gap-1.5 sm:gap-3">
            {days.map((day) => {
              const active = selectedDate === day.iso;

              return (
                <button
                  type="button"
                  key={day.iso}
                  aria-pressed={active}
                  aria-label={`${day.day} ${day.month}, ${day.count} ta harakat`}
                  onClick={() => onSelectDate(active ? "" : day.iso)}
                  className={`group flex min-w-0 flex-col items-center rounded-[14px] px-1 py-2 transition-all duration-200 ${
                    active ? "bg-[#e1eee7]" : "hover:bg-[#f0f3ee]"
                  }`}
                >
                  <span
                    className={`mb-2 text-xs font-semibold tabular-nums ${
                      active ? "text-primary" : "text-[#62746b]"
                    }`}
                  >
                    {day.count}
                  </span>

                  <span className="relative flex h-[68px] w-full max-w-[45px] items-end overflow-hidden rounded-[9px] bg-[#edf1ec]">
                    <span
                      className="block w-full rounded-[9px] transition-all duration-500 ease-out group-hover:brightness-95"
                      style={{
                        height: day.count
                          ? `${Math.max(10, (day.count / max) * 100)}%`
                          : "0%",
                        background: active
                          ? "#176b5f"
                          : day.today
                            ? "#d1af6c"
                            : "#78aa95",
                      }}
                    />
                  </span>

                  <span
                    className={`mt-2 text-xs font-medium ${
                      active ? "text-primary" : "text-muted-foreground"
                    }`}
                  >
                    {day.weekday}
                  </span>

                  <span
                    className={`mt-1 flex size-7 items-center justify-center rounded-full text-xs font-semibold transition-colors ${
                      active
                        ? "bg-primary text-white"
                        : day.today
                          ? "bg-[#f3e7cf] text-[#89642d]"
                          : "text-[#65776d]"
                    }`}
                  >
                    {day.day}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
