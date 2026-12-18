import { RotateCcw } from "lucide-react";

interface FilterResetProps {
  onClick: () => void;
  disabled?: boolean;
}

export function FilterReset({ onClick, disabled = false }: FilterResetProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className="group inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-transparent px-4 text-sm font-medium text-muted-foreground transition-all duration-200 hover:border-border hover:bg-muted hover:text-primary disabled:cursor-not-allowed disabled:opacity-50"
    >
      <RotateCcw
        size={16}
        className="transition-transform duration-300 group-hover:-rotate-45"
      />
      Tozalash
    </button>
  );
}
