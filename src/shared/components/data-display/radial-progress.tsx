interface RadialProgressProps {
  value: number;
  size?: number;
  strokeWidth?: number;
}

export function RadialProgress({
  value,
  size = 144,
  strokeWidth = 11,
}: RadialProgressProps) {
  const percent = Math.min(100, Math.max(0, value));

  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;

  return (
    <div
      role="progressbar"
      aria-label="Bajarilish darajasi"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={percent}
      className="relative flex shrink-0 items-center justify-center"
      style={{
        width: size,
        height: size,
      }}
    >
      <svg
        width={size}
        height={size}
        className="-rotate-90"
        aria-hidden="true"
      >
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="rgba(240,245,235,0.13)"
          strokeWidth={strokeWidth}
        />

        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="#dfbf80"
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={
            circumference - (percent / 100) * circumference
          }
          className="transition-[stroke-dashoffset] duration-700 ease-out"
        />
      </svg>

      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-[29px] font-semibold tracking-tight text-[#fcfbf8]">
          {percent}%
        </span>

        <span className="mt-0.5 text-[11px] text-[#b9d3c8]">
          Bajarildi
        </span>
      </div>
    </div>
  );
}
