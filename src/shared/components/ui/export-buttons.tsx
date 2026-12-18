import { useState } from "react";
import { FileSpreadsheet, FileText, LoaderCircle } from "lucide-react";

import { exportReport, type ExportReport } from "../../lib/office-export";

interface ExportButtonsProps {
  report: ExportReport;
  filename: string;
}

export function ExportButtons({ report, filename }: ExportButtonsProps) {
  const [loading, setLoading] = useState<"xlsx" | "pdf" | null>(null);

  const [error, setError] = useState("");

  async function download(format: "xlsx" | "pdf") {
    if (loading) return;

    setLoading(format);
    setError("");

    try {
      await exportReport(report, format, filename);
    } catch (error) {
      console.error(error);
      setError("Eksport amalga oshmadi.");
    } finally {
      setLoading(null);
    }
  }

  const button =
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] border bg-card px-4 text-sm font-medium transition-all duration-200 active:scale-[0.97] disabled:opacity-50";

  return (
    <div className="flex flex-wrap items-center gap-2">
      <button
        type="button"
        disabled={!!loading || !report.rows.length}
        onClick={() => download("xlsx")}
        className={`${button} text-[#28734f] hover:border-[#a8cdb6] hover:bg-[#e8f3eb]`}
      >
        {loading === "xlsx" ? (
          <LoaderCircle size={17} className="animate-spin" />
        ) : (
          <FileSpreadsheet size={18} strokeWidth={1.7} />
        )}
        Excel
      </button>

      <button
        type="button"
        disabled={!!loading || !report.rows.length}
        onClick={() => download("pdf")}
        className={`${button} text-[#ac4d48] hover:border-[#e4bcb7] hover:bg-[#faece9]`}
      >
        {loading === "pdf" ? (
          <LoaderCircle size={17} className="animate-spin" />
        ) : (
          <FileText size={18} strokeWidth={1.7} />
        )}
        PDF
      </button>

      {error && (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
