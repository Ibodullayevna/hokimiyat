import { Search, X } from "lucide-react";

interface SearchInputProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  label?: string;
  className?: string;
}

export function SearchInput({
  value,
  onChange,
  placeholder = "Qidirish...",
  label = "Qidirish",
  className = "",
}: SearchInputProps) {
  return (
    <div className={`relative min-w-0 ${className}`}>
      <Search
        size={18}
        strokeWidth={1.8}
        className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-muted-foreground"
      />

      <input
        type="text"
        aria-label={label}
        value={value}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
        className="min-h-11 w-full rounded-lg border border-input bg-card pl-10 pr-11 text-sm outline-none transition-all duration-200 placeholder:text-muted-foreground/70 hover:border-primary/40 focus:border-primary focus:ring-3 focus:ring-primary/10"
      />

      {value && (
        <button
          type="button"
          aria-label="Qidiruvni tozalash"
          onClick={() => onChange("")}
          className="absolute right-1 top-1/2 flex size-9 -translate-y-1/2 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-accent hover:text-primary"
        >
          <X size={16} />
        </button>
      )}
    </div>
  );
}
