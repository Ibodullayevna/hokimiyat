import type { LucideIcon } from "lucide-react";
import { ArrowUpRight } from "lucide-react";

const colors = {
  green: "bg-[#e2f0e7] text-[#287454]",
  gold: "bg-[#f5ead4] text-[#99712e]",
  red: "bg-[#f9e7e6] text-[#b44e54]",
  blue: "bg-[#e5eef8] text-[#416fa6]",
  purple: "bg-[#eee8f7] text-[#7654a4]",
  teal: "bg-[#deeeeb] text-[#176b5f]",
};

interface MetricCardProps {
  label: string;
  value: string | number;
  icon: LucideIcon;
  color?: keyof typeof colors;
  description?: string;
  onClick?: () => void;
}

export function MetricCard({
  label,
  value,
  icon: Icon,
  color = "green",
  description,
  onClick,
}: MetricCardProps) {
  const content = (
    <>
      <div className="flex items-center justify-between gap-3">
        <div
          className={`flex size-11 shrink-0 items-center justify-center rounded-[15px] ${colors[color]}`}
        >
          <Icon size={22} strokeWidth={1.8} />
        </div>

        {onClick && (
          <ArrowUpRight
            size={17}
            className="text-muted-foreground transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5"
          />
        )}
      </div>

      <p className="mt-4 text-[13px] font-medium text-muted-foreground">
        {label}
      </p>

      <p className="mt-1.5 text-[28px] font-semibold leading-tight tracking-tight tabular-nums">
        {value}
      </p>

      {description && (
        <p className="mt-2 text-xs leading-5 text-muted-foreground">
          {description}
        </p>
      )}
    </>
  );

  const style =
    "group min-w-0 rounded-[20px] border bg-card p-5 text-left transition-all duration-200";

  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        className={`${style} flex flex-col items-stretch justify-start hover:-translate-y-0.5 hover:border-primary/30 hover:shadow-[0_6px_20px_rgba(23,62,59,0.07)]`}
      >
        {content}
      </button>
    );
  }

  return <div className={style}>{content}</div>;
}
