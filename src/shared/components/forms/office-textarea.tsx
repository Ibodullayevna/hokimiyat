import { useId } from "react";

interface OfficeTextareaProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  required?: boolean;
  maxLength?: number;
  rows?: number;
  disabled?: boolean;
}

export function OfficeTextarea({
  label,
  value,
  onChange,
  placeholder,
  required = false,
  maxLength = 1000,
  rows = 4,
  disabled = false,
}: OfficeTextareaProps) {
  const id = useId();

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-3">
        <label htmlFor={id} className="text-sm font-medium">
          {label}
          {required && (
            <span className="ml-1 text-destructive">*</span>
          )}
        </label>

        <span className="text-xs tabular-nums text-muted-foreground">
          {value.length}/{maxLength}
        </span>
      </div>

      <textarea
        id={id}
        required={required}
        value={value}
        disabled={disabled}
        rows={rows}
        maxLength={maxLength}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
        className="block min-h-28 w-full resize-y rounded-[16px] border border-input bg-card px-4 py-3 text-sm leading-6 outline-none transition-all duration-200 placeholder:text-muted-foreground/70 hover:border-primary/40 focus:border-primary focus:ring-3 focus:ring-primary/10"
      />
    </div>
  );
}
