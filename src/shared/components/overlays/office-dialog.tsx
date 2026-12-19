import { useEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";

interface OfficeDialogProps {
  title: string;
  description?: string;
  children: ReactNode;
  footer?: ReactNode;
  onClose: () => void;
  wide?: boolean;
  extraWide?: boolean;
}

export function OfficeDialog({
  title,
  description,
  children,
  footer,
  onClose,
  wide = false,
  extraWide = false,
}: OfficeDialogProps) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current;

    dialog?.showModal();

    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    return () => {
      if (dialog?.open) dialog.close();
      document.body.style.overflow = previous;
    };
  }, []);

  return (
    <dialog
      ref={ref}
      aria-label={title}
      className="task-dialog"
      style={{ maxWidth: extraWide ? 1180 : wide ? 820 : 520, width: extraWide ? "calc(100vw - 32px)" : undefined }}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <div className="flex max-h-[inherit] flex-col overflow-hidden">
        <header className="flex shrink-0 items-start gap-4 border-b p-5 md:p-6">
          <div className="min-w-0 flex-1">
            <h2 className="text-lg font-semibold">{title}</h2>

            {description && (
              <p className="mt-2 text-sm leading-6 text-muted-foreground">
                {description}
              </p>
            )}
          </div>

          <button
            type="button"
            aria-label="Yopish"
            onClick={onClose}
            className="flex size-10 shrink-0 items-center justify-center rounded-lg text-muted-foreground hover:bg-muted"
          >
            <X size={20} />
          </button>
        </header>

        <div className="min-h-0 overflow-y-auto p-5 md:p-6">{children}</div>

        {footer && (
          <footer className="flex shrink-0 flex-wrap justify-end gap-3 border-t bg-card p-5">
            {footer}
          </footer>
        )}
      </div>
    </dialog>
  );
}

