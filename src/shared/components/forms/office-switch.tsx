interface OfficeSwitchProps {
  label: string;
  description?: string;
  checked: boolean;
  onChange: (value: boolean) => void;
  disabled?: boolean;
}

export function OfficeSwitch({
  label,
  description,
  checked,
  onChange,
  disabled = false,
}: OfficeSwitchProps) {
  return (
    <div className="flex items-center justify-between gap-4 rounded-[16px] bg-muted p-4">
      <div>
        <p className="text-sm font-medium">{label}</p>

        {description && (
          <p className="mt-1 text-xs leading-5 text-muted-foreground">
            {description}
          </p>
        )}
      </div>

      <button
        type="button"
        role="switch"
        aria-label={label}
        aria-checked={checked}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={`relative h-7 w-12 shrink-0 rounded-full transition-colors duration-200 ${
          checked ? "bg-primary" : "bg-[#b6c2ba]"
        }`}
      >
        <span
          className={`absolute left-1 top-1 size-5 rounded-full bg-card shadow-sm transition-transform duration-200 ${
            checked ? "translate-x-5" : ""
          }`}
        />
      </button>
    </div>
  );
}
