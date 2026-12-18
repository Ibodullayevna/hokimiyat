import { CalendarDays } from "lucide-react";

interface DateFieldProps {
  value: string;
  label: string;
  min?: string;
  max?: string;
  onChange: (value: string) => void;
}

function DateField({
  value,
  label,
  min,
  max,
  onChange,
}: DateFieldProps) {
  const formatted = value
    ? value.split("-").reverse().join(".")
    : label;

  return (
    <label className="relative flex min-h-11 min-w-0 items-center gap-2.5 rounded-lg border border-input bg-card px-3.5 transition-all duration-200 hover:border-primary/50 focus-within:border-primary focus-within:ring-3 focus-within:ring-primary/10">
      <CalendarDays
        size={17}
        strokeWidth={1.8}
        className="shrink-0 text-primary"
      />

      <span
        aria-hidden="true"
        className={`truncate text-sm ${
          value ? "text-foreground" : "text-muted-foreground"
        }`}
      >
        {formatted}
      </span>

      <input
        type="date"
        aria-label={label}
        value={value}
        min={min}
        max={max}
        onClick={(event) => {
          const input = event.currentTarget;
          if (typeof input.showPicker === "function") {
            try {
              input.showPicker();
            } catch {
              input.focus();
            }
          }
        }}
        onChange={(event) => {
          if (event.target.validity.valid) {
            onChange(event.target.value);
          }
        }}
        className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
      />
    </label>
  );
}

interface DateRangeFilterProps {
  from: string;
  to: string;
  onFromChange: (value: string) => void;
  onToChange: (value: string) => void;
}

export function DateRangeFilter({
  from,
  to,
  onFromChange,
  onToChange,
}: DateRangeFilterProps) {
  return (
    <div className="grid min-w-0 grid-cols-1 gap-3 sm:grid-cols-2">
      <DateField
        label="Boshlanish sanasi"
        value={from}
        max={to || undefined}
        onChange={onFromChange}
      />

      <DateField
        label="Tugash sanasi"
        value={to}
        min={from || undefined}
        onChange={onToChange}
      />
    </div>
  );
}
