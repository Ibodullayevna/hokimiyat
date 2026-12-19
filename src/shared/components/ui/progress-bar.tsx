interface ProgressBarProps {
  value: number;
  label?: string;
  showValue?: boolean;
}

export function ProgressBar({
  value,
  label = "Bajarilish darajasi",
  showValue = true,
}: ProgressBarProps) {
  const percent = Math.min(100, Math.max(0, value));

  const color =
    percent >= 85
      ? "bg-[#358469]"
      : percent >= 60
        ? "bg-[#c5a15d]"
        : "bg-[#bf6866]";

  return (
    <div className="flex min-w-28 items-center gap-3">
      <div
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
        className="h-2 flex-1 overflow-hidden rounded-full bg-[#e8ede8]"
      >
        <div
          className={`h-full rounded-full transition-[width] duration-500 ${color}`}
          style={{ width: `${percent}%` }}
        />
      </div>

      {showValue && (
        <span className="min-w-10 text-right text-xs font-semibold tabular-nums">
          {percent}%
        </span>
      )}
    </div>
  );
}
