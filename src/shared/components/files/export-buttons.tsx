import { useState } from "react";
import * as DropdownMenu from "@radix-ui/react-dropdown-menu";

import {
  Download,
  FileSpreadsheet,
  FileText,
  LoaderCircle,
  ChevronDown,
  ArrowDownToLine,
} from "lucide-react";

import {
  exportReport,
  type ExportReport,
} from "../../lib/office-export";

interface ExportButtonsProps {
  report: ExportReport;
  filename: string;
}

const formats = [
  {
    format: "xlsx",
    title: "Excel",
    description: "Elektron jadval (.xlsx)",
    icon: FileSpreadsheet,
    style: "bg-[#e2f1e8] text-[#287454]",
  },
  {
    format: "pdf",
    title: "PDF",
    description: "Chop etish uchun (.pdf)",
    icon: FileText,
    style: "bg-[#f9e7e6] text-[#b44e54]",
  },
] as const;

export function ExportButtons({
  report,
  filename,
}: ExportButtonsProps) {
  const [loading, setLoading] =
    useState<"xlsx" | "pdf" | null>(null);

  const [error, setError] = useState("");

  async function download(format: "xlsx" | "pdf") {
    if (loading) return;

    setLoading(format);
    setError("");

    try {
      await exportReport(report, format, filename);
    } catch {
      setError("Eksport amalga oshmadi.");
    } finally {
      setLoading(null);
    }
  }

  return (
    <div className="relative">
      <DropdownMenu.Root>
        <DropdownMenu.Trigger asChild>
          <button
            type="button"
            disabled={!!loading || !report.rows.length}
            className="group inline-flex min-h-11 items-center justify-center gap-2.5 rounded-[14px] border border-[#d7e1d9] bg-card px-4 text-sm font-medium text-primary shadow-[0_2px_4px_rgba(23,62,59,0.025)] outline-none transition-all duration-200 hover:border-primary/40 hover:bg-accent data-[state=open]:border-primary/40 data-[state=open]:bg-accent disabled:opacity-45"
          >
            {loading ? (
              <LoaderCircle
                size={18}
                className="animate-spin"
              />
            ) : (
              <Download size={18} strokeWidth={1.8} />
            )}

            {loading ? "Tayyorlanmoqda" : "Eksport"}

            <ChevronDown
              size={16}
              strokeWidth={1.8}
              className="transition-transform duration-200 group-data-[state=open]:rotate-180"
            />
          </button>
        </DropdownMenu.Trigger>

        <DropdownMenu.Portal>
          <DropdownMenu.Content
            align="end"
            sideOffset={9}
            collisionPadding={12}
            className="office-export-menu z-[100] w-[265px] rounded-[20px] border bg-card p-2 shadow-[0_12px_40px_rgba(23,62,59,0.14)] outline-none"
          >
            <DropdownMenu.Label className="flex items-center justify-between px-3 py-3">
              <span className="text-xs font-semibold text-muted-foreground">
                Eksport formati
              </span>

              <span className="rounded-full bg-muted px-2.5 py-1 text-xs font-medium text-primary">
                {report.rows.length} ta
              </span>
            </DropdownMenu.Label>

            <DropdownMenu.Separator className="mx-2 mb-2 h-px bg-border" />

            {formats.map((item) => {
              const Icon = item.icon;

              return (
                <DropdownMenu.Item
                  key={item.format}
                  onSelect={() => {
                    void download(item.format);
                  }}
                  className="group flex cursor-pointer items-center gap-3 rounded-[14px] px-3 py-3 outline-none transition-colors data-[highlighted]:bg-muted"
                >
                  <span
                    className={`flex size-11 shrink-0 items-center justify-center rounded-[14px] ${item.style}`}
                  >
                    <Icon size={21} strokeWidth={1.7} />
                  </span>

                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-semibold">
                      {item.title}
                    </span>

                    <span className="mt-1 block text-xs text-muted-foreground">
                      {item.description}
                    </span>
                  </span>

                  <ArrowDownToLine
                    size={16}
                    className="text-muted-foreground transition-colors group-hover:text-primary"
                  />
                </DropdownMenu.Item>
              );
            })}
          </DropdownMenu.Content>
        </DropdownMenu.Portal>
      </DropdownMenu.Root>

      {error && (
        <p role="alert" className="mt-2 text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
