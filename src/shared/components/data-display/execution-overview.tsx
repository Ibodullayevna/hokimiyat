import {
  ArrowUpRight,
  CircleCheck,
  Clock3,
  PenLine,
  TriangleAlert,
  ClipboardList,
} from "lucide-react";

import { RadialProgress } from "./radial-progress";

interface ExecutionOverviewProps {
  metrics: {
    total: number;
    completed: number;
    execution: number;
    signing: number;
    overdue: number;
    completionRate: number;
  };

  onSelect?: (filter: string) => void;
}

export function ExecutionOverview({
  metrics,
  onSelect,
}: ExecutionOverviewProps) {
  const items = [
    {
      label: "Bajarilgan",
      value: metrics.completed,
      icon: CircleCheck,
      filter: "COMPLETED",
      background: "#e2f1e8",
      color: "#287a57",
      progress: "#4b9a78",
      surface: "#f8fbf7",
    },
    {
      label: "Imzo jarayonida",
      value: metrics.signing,
      icon: PenLine,
      filter: "signing",
      background: "#ece6f6",
      color: "#7653a3",
      progress: "#9b80c2",
      surface: "#faf9fc",
    },
    {
      label: "Ijro jarayonida",
      value: metrics.execution,
      icon: Clock3,
      filter: "execution",
      background: "#e1edf7",
      color: "#3b739b",
      progress: "#699cc4",
      surface: "#f7fafc",
    },
    {
      label: "Kechikkan",
      value: metrics.overdue,
      icon: TriangleAlert,
      filter: "overdue",
      background: "#f8e4e2",
      color: "#b24e50",
      progress: "#d58680",
      surface: "#fcf8f6",
    },
  ];

  return (
    <div className="grid min-w-0 gap-4 xl:grid-cols-[1.05fr_1.65fr]">
      <section
        className="relative flex min-h-[245px] min-w-0 flex-col justify-between overflow-hidden rounded-[24px] p-6 shadow-[0_8px_25px_rgba(20,65,55,0.12)]"
        style={{
          background:
            "radial-gradient(circle at 95% 10%, #31665a 0%, transparent 54%), linear-gradient(135deg, #123934 0%, #194b42 100%)",
        }}
      >
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-24 -top-28 size-80 rounded-full border border-[#d9bf86]/15"
        />

        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-16 -top-20 size-64 rounded-full border border-[#d9bf86]/10"
        />

        <div className="relative flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex size-10 items-center justify-center rounded-[14px] border border-[#d6c297]/20 bg-[#fcfbf8]/10 text-[#e1c489]">
              <ClipboardList size={21} strokeWidth={1.7} />
            </div>

            <span className="text-sm font-medium text-[#e4eee7]">
              Umumiy ijro holati
            </span>
          </div>

          {onSelect && (
            <button
              type="button"
              aria-label="Barcha topshiriqlarni ochish"
              onClick={() => onSelect("all")}
              className="flex size-10 items-center justify-center rounded-[13px] bg-[#fcfbf8]/10 text-[#e8eee9] transition-colors hover:bg-[#fcfbf8]/20"
            >
              <ArrowUpRight size={19} />
            </button>
          )}
        </div>

        <div className="relative my-4 flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-[46px] font-semibold leading-none tracking-tight text-[#fcfbf8] tabular-nums">
              {metrics.total}
            </p>

            <p className="mt-2 text-sm text-[#bdd4ca]">
              Jami topshiriqlar
            </p>
          </div>

          <RadialProgress
            value={metrics.completionRate}
            size={128}
            strokeWidth={10}
          />
        </div>

        <div className="relative border-t border-[#fcfbf8]/15 pt-4">
          <div className="flex items-center justify-between gap-3 text-xs">
            <span className="flex items-center gap-2 text-[#d5e4dc]">
              <span className="size-2 rounded-full bg-[#dfbf80]" />
              Bajarilgan
            </span>

            <span className="font-semibold tabular-nums text-[#e4c88c]">
              {metrics.completed} / {metrics.total}
            </span>
          </div>
        </div>
      </section>

      <div className="grid min-w-0 grid-cols-1 gap-4 sm:grid-cols-2">
        {items.map((item) => {
          const Icon = item.icon;

          const percent = metrics.total
            ? Math.round((item.value / metrics.total) * 100)
            : 0;

          const content = (
            <>
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span
                    className="flex size-10 shrink-0 items-center justify-center rounded-[14px] transition-transform duration-200 group-hover:scale-105"
                    style={{
                      backgroundColor: item.background,
                      color: item.color,
                    }}
                  >
                    <Icon size={20} strokeWidth={1.8} />
                  </span>

                  <span className="text-[13px] font-medium text-[#52655d]">
                    {item.label}
                  </span>
                </div>

                {onSelect && (
                  <ArrowUpRight
                    size={17}
                    className="shrink-0 text-muted-foreground transition-transform duration-200 group-hover:-translate-y-0.5 group-hover:translate-x-0.5"
                  />
                )}
              </div>

              <div className="mt-3 flex items-end justify-between gap-3">
                <span className="text-[29px] font-semibold leading-none tracking-tight text-foreground tabular-nums">
                  {item.value}
                </span>

                <span
                  className="rounded-full px-2.5 py-1 text-xs font-semibold tabular-nums"
                  style={{
                    backgroundColor: item.background,
                    color: item.color,
                  }}
                >
                  {percent}%
                </span>
              </div>

              <div className="mt-3.5 h-[5px] overflow-hidden rounded-full bg-[#e6eae5]">
                <div
                  className="h-full rounded-full transition-[width] duration-700"
                  style={{
                    width: `${percent}%`,
                    backgroundColor: item.progress,
                  }}
                />
              </div>
            </>
          );

          const style =
            "group flex min-w-0 flex-col justify-between rounded-[20px] border p-5 text-left transition-all duration-200";

          return onSelect ? (
            <button
              key={item.filter}
              type="button"
              onClick={() => onSelect(item.filter)}
              className={`${style} hover:-translate-y-0.5 hover:border-primary/25 hover:shadow-[0_6px_20px_rgba(23,62,59,0.07)]`}
              style={{ backgroundColor: item.surface }}
            >
              {content}
            </button>
          ) : (
            <div
              key={item.filter}
              className={style}
              style={{ backgroundColor: item.surface }}
            >
              {content}
            </div>
          );
        })}
      </div>
    </div>
  );
}
