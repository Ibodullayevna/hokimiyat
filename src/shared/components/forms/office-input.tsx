import { useId, type InputHTMLAttributes } from "react";

interface OfficeInputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
}

export function OfficeInput({
  label,
  error,
  className = "",
  id,
  required,
  ...props
}: OfficeInputProps) {
  const generatedId = useId();
  const inputId = id ?? generatedId;

  return (
    <div className="min-w-0 space-y-2">
      <label htmlFor={inputId} className="block text-sm font-medium">
        {label}

        {required && <span className="ml-1 text-destructive">*</span>}
      </label>

      <input
        {...props}
        id={inputId}
        required={required}
        aria-invalid={!!error}
        className={`min-h-11 w-full rounded-[14px] border bg-card px-4 text-sm outline-none transition-all duration-200 placeholder:text-muted-foreground/65 hover:border-primary/40 focus:border-primary focus:ring-3 focus:ring-primary/10 ${
          error ? "border-destructive" : "border-input"
        } ${className}`}
      />

      {error && <p className="text-xs text-destructive">{error}</p>}
    </div>
  );
}
