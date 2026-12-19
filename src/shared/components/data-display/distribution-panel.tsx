interface DistributionItem {
  key: string;
  label: string;
  value: number;
  color: string;
  background: string;
}

interface DistributionPanelProps {
  title: string;
  items: DistributionItem[];
  selected: string;
  onSelect: (key: string) => void;
  unit?: string;
}

export function DistributionPanel({
  title,
  items,
  selected,
  onSelect,
  unit = "ta",
}: DistributionPanelProps) {
  const total = items.reduce(
    (sum, item) => sum + item.value,
    0,
  );

  return (
    <section className="overflow-hidden rounded-[22px] border bg-card p-5 md:p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold">
            {title}
          </h2>

          <p className="mt-1 text-xs text-muted-foreground">
            Holatlar bo'yicha taqsimot
          </p>
        </div>

        <button
          type="button"
          onClick={() => onSelect("")}
          className={`flex items-center gap-3 rounded-[15px] px-4 py-2.5 transition-colors ${
            !selected
              ? "bg-accent text-primary"
              : "bg-muted text-muted-foreground hover:bg-accent"
          }`}
        >
          <span className="text-xs font-medium">
            Jami
          </span>

          <span className="text-xl font-semibold tabular-nums">
            {total}
          </span>
        </button>
      </div>

      <div className="mt-6 flex h-4 w-full gap-1 overflow-hidden rounded-full bg-muted">
        {items
          .filter((item) => item.value > 0)
          .map((item) => (
            <div
              key={item.key}
              className="h-full rounded-full transition-all duration-500 ease-out"
              style={{
                flex: item.value,
                backgroundColor: item.color,
                opacity:
                  selected && selected !== item.key
                    ? 0.3
                    : 1,
              }}
            />
          ))}
      </div>

      <div className="mt-5 grid grid-cols-2 gap-3 xl:grid-cols-4">
        {items.map((item) => {
          const percent = total
            ? Math.round((item.value / total) * 100)
            : 0;

          const active = selected === item.key;

          return (
            <button
              type="button"
              key={item.key}
              aria-pressed={active}
              onClick={() => onSelect(active ? "" : item.key)}
              className="group flex min-w-0 items-center justify-between gap-3 rounded-[15px] border px-4 py-3.5 text-left transition-all duration-200 hover:-translate-y-0.5"
              style={{
                backgroundColor: active
                  ? item.background
                  : "transparent",
                borderColor: active
                  ? item.color
                  : "#e4e9e3",
              }}
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span
                    className="size-2.5 shrink-0 rounded-full"
                    style={{ backgroundColor: item.color }}
                  />

                  <span className="text-[13px] font-medium">
                    {item.label}
                  </span>
                </div>

                <div className="mt-2 flex items-baseline gap-1.5">
                  <span className="text-2xl font-semibold tracking-tight tabular-nums">
                    {item.value}
                  </span>

                  <span className="text-xs text-muted-foreground">
                    {unit}
                  </span>
                </div>
              </div>

              <span
                className="rounded-full px-2.5 py-1.5 text-xs font-semibold tabular-nums"
                style={{
                  backgroundColor: item.background,
                  color: "#354b41",
                }}
              >
                {percent}%
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
