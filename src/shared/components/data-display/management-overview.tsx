import {
  ArrowUpRight,
  CheckCircle2,
  CircleDashed,
  type LucideIcon,
} from "lucide-react";

interface CoverageItem {
  key: string;
  label: string;
  missingLabel: string;
  icon: LucideIcon;
  connected: number;
  color: "green" | "gold" | "blue" | "purple";
}

interface ManagementOverviewProps {
  title: string;
  icon: LucideIcon;
  total: number;
  active: number;
  items: CoverageItem[];
  selected: string;
  onSelect: (value: string) => void;
}

const palette = {
  green: {
    background: "#e1efe7",
    foreground: "#287454",
    progress: "#438b70",
  },
  gold: {
    background: "#f5ead4",
    foreground: "#98702e",
    progress: "#c9a45d",
  },
  blue: {
    background: "#e3edf7",
    foreground: "#3c739b",
    progress: "#6399bc",
  },
  purple: {
    background: "#ece6f6",
    foreground: "#7653a3",
    progress: "#9c82c3",
  },
};

export function ManagementOverview({
  title,
  icon: Icon,
  total,
  active,
  items,
  selected,
  onSelect,
}: ManagementOverviewProps) {
  return (
    <div className="grid min-w-0 gap-4 xl:grid-cols-[0.85fr_1.65fr]">
      <section
        className="relative flex min-h-[218px] min-w-0 flex-col justify-between overflow-hidden rounded-[24px] p-6 shadow-[0_8px_28px_rgba(23,62,59,0.10)]"
        style={{
          background:
            "radial-gradient(circle at 95% 5%, #32675b 0%, transparent 55%), linear-gradient(135deg,#123a35,#194b43)",
        }}
      >
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-14 -top-20 size-64 rounded-full border border-[#d9be85]/15"
        />

        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-8 -top-14 size-52 rounded-full border border-[#d9be85]/10"
        />

        <Icon
          aria-hidden="true"
          size={138}
          strokeWidth={0.8}
          className="pointer-events-none absolute -bottom-3 right-4 text-[#dfc28a]/10"
        />

        <div className="relative flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex size-11 items-center justify-center rounded-[15px] border border-[#e6d0a4]/20 bg-[#fcfbf8]/10 text-[#e1c489]">
              <Icon size={23} strokeWidth={1.7} />
            </span>

            <span className="text-sm font-medium text-[#e2eee8]">
              {title}
            </span>
          </div>

          <button
            type="button"
            aria-label="Barchasini ko'rish"
            onClick={() => onSelect("all")}
            className="flex size-10 items-center justify-center rounded-[13px] bg-[#fcfbf8]/10 text-[#e2eee8] transition-colors hover:bg-[#fcfbf8]/20"
          >
            <ArrowUpRight size={19} />
          </button>
        </div>

        <div className="relative my-5 flex items-end gap-3">
          <span className="text-[48px] font-semibold leading-none tracking-tight text-[#fcfbf8] tabular-nums">
            {total}
          </span>

          <span className="pb-1 text-sm text-[#bad2c8]">
            jami
          </span>
        </div>

        <div className="relative flex flex-wrap items-center gap-3 border-t border-[#fcfbf8]/15 pt-4">
          <button
            type="button"
            aria-pressed={selected === "active"}
            onClick={() =>
              onSelect(selected === "active" ? "all" : "active")
            }
            className={`inline-flex items-center gap-2 rounded-full px-3 py-2 text-xs font-medium transition-colors ${
              selected === "active"
                ? "bg-[#e1c489] text-[#173e3b]"
                : "bg-[#fcfbf8]/10 text-[#d8ebe1] hover:bg-[#fcfbf8]/20"
            }`}
          >
            <CheckCircle2 size={15} />
            {active} ta faol
          </button>

          <button
            type="button"
            aria-pressed={selected === "inactive"}
            onClick={() =>
              onSelect(selected === "inactive" ? "all" : "inactive")
            }
            className={`inline-flex items-center gap-2 rounded-full px-3 py-2 text-xs font-medium transition-colors ${
              selected === "inactive"
                ? "bg-[#e1c489] text-[#173e3b]"
                : "bg-[#fcfbf8]/10 text-[#d8ebe1] hover:bg-[#fcfbf8]/20"
            }`}
          >
            <CircleDashed size={15} />
            {total - active} ta nofaol
          </button>
        </div>
      </section>

      <section className="min-w-0 rounded-[22px] border bg-card p-5 md:p-6">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold tracking-tight">
            Biriktirish holati
          </h2>

          {selected !== "all" && (
            <button
              type="button"
              onClick={() => onSelect("all")}
              className="text-xs font-medium text-primary hover:underline"
            >
              Barchasini ko'rish
            </button>
          )}
        </div>

        <div className="space-y-4">
          {items.map((item) => {
            const ItemIcon = item.icon;
            const colors = palette[item.color];

            const percent = total
              ? Math.round((item.connected / total) * 100)
              : 0;

            const missing = total - item.connected;
            const chosen = selected === item.key;

            return (
              <button
                key={item.key}
                type="button"
                aria-pressed={chosen}
                aria-label={`${item.missingLabel}: ${missing}`}
                onClick={() =>
                  onSelect(chosen ? "all" : item.key)
                }
                className={`flex w-full min-w-0 items-center gap-4 rounded-[17px] border p-4 text-left transition-all duration-200 ${
                  chosen
                    ? "border-primary/30 bg-accent/50"
                    : "border-[#e4e9e3] hover:border-primary/25 hover:bg-muted/60"
                }`}
              >
                <span
                  className="flex size-12 shrink-0 items-center justify-center rounded-[15px]"
                  style={{
                    backgroundColor: colors.background,
                    color: colors.foreground,
                  }}
                >
                  <ItemIcon size={23} strokeWidth={1.7} />
                </span>

                <span className="min-w-0 flex-1">
                  <span className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-semibold">
                      {item.label}
                    </span>

                    <span className="text-xs font-medium tabular-nums text-muted-foreground">
                      {item.connected} / {total}
                    </span>
                  </span>

                  <span className="my-2.5 block h-2 overflow-hidden rounded-full bg-[#e6ebe6]">
                    <span
                      className="block h-full rounded-full transition-[width] duration-700 ease-out"
                      style={{
                        width: `${percent}%`,
                        backgroundColor: colors.progress,
                      }}
                    />
                  </span>

                  <span
                    className={`block text-xs ${
                      missing
                        ? "text-[#956b2c]"
                        : "text-primary"
                    }`}
                  >
                    {missing
                      ? `${missing} ta ${item.missingLabel}`
                      : total
                        ? "Barchasi biriktirilgan"
                        : "Ma'lumot mavjud emas"}
                  </span>
                </span>

                <span
                  className="hidden shrink-0 rounded-[13px] px-3 py-2 text-lg font-semibold tabular-nums sm:block"
                  style={{
                    backgroundColor: colors.background,
                    color: colors.foreground,
                  }}
                >
                  {percent}%
                </span>
              </button>
            );
          })}
        </div>
      </section>
    </div>
  );
}
