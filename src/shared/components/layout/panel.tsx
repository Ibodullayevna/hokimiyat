import { LoaderCircle } from "lucide-react";
import type { ReactNode } from "react";

export const primaryButton =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] bg-primary px-5 text-sm font-medium text-white transition-all hover:bg-primary/90 active:scale-[0.98] disabled:pointer-events-none disabled:opacity-55";

export const secondaryButton =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] border bg-card px-4 text-sm font-medium text-primary transition-colors hover:bg-accent disabled:pointer-events-none disabled:opacity-55";

export const dangerButton =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] border border-[#eccfcd] bg-card px-4 text-sm font-medium text-[#a33e43] transition-colors hover:bg-[#f9e7e6] disabled:pointer-events-none disabled:opacity-55";

export const selectClass = "min-h-11 w-full rounded-[14px] border bg-card px-3 text-sm";

interface PanelProps {
  title?: string;
  description?: string;
  actions?: ReactNode;
  children: ReactNode;
  /** Tables and lists reach the edges of the card. */
  flush?: boolean;
}

export function Panel({ title, description, actions, children, flush = false }: PanelProps) {
  return (
    <section className="min-w-0 rounded-[20px] border bg-card">
      {title && (
        <header className="flex flex-wrap items-center justify-between gap-3 border-b px-5 py-4">
          <div className="min-w-0">
            <h2 className="text-base font-semibold tracking-tight">{title}</h2>
            {description && <p className="mt-1 text-xs leading-5 text-muted-foreground">{description}</p>}
          </div>
          {actions}
        </header>
      )}
      <div className={flush ? "" : "p-5"}>{children}</div>
    </section>
  );
}

export function LoadingPanel() {
  return (
    <div role="status" className="flex min-h-52 items-center justify-center gap-3 rounded-[20px] border bg-card">
      <LoaderCircle size={22} className="animate-spin text-primary" />
      <span className="text-sm text-muted-foreground">Yuklanmoqda...</span>
    </div>
  );
}

export function ErrorNote({ text }: { text: string }) {
  if (!text) return null;
  return (
    <p role="alert" className="rounded-[14px] bg-[#f9e7e6] p-4 text-sm text-[#a33e43]">
      {text}
    </p>
  );
}

interface TabsProps<T extends string> {
  value: T;
  onChange: (value: T) => void;
  items: { key: T; label: string; count?: number }[];
}

export function Tabs<T extends string>({ value, onChange, items }: TabsProps<T>) {
  return (
    <div role="tablist" className="flex gap-1 overflow-x-auto rounded-[16px] border bg-card p-1.5">
      {items.map((item) => (
        <button
          key={item.key}
          type="button"
          role="tab"
          aria-selected={value === item.key}
          onClick={() => onChange(item.key)}
          className={`min-h-10 shrink-0 rounded-[12px] px-4 text-sm font-medium whitespace-nowrap transition-colors ${
            value === item.key ? "bg-primary text-white" : "text-muted-foreground hover:bg-accent"
          }`}
        >
          {item.label}
          {item.count !== undefined && <span className="ml-2 tabular-nums opacity-75">{item.count}</span>}
        </button>
      ))}
    </div>
  );
}
