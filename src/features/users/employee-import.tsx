import { useState } from "react";

import { Download, FileSpreadsheet, LoaderCircle, Upload } from "lucide-react";

import { directions } from "../../shared/api/reference";

import { useAdministrationStore } from "../administration/stores/administration.store";
import type { ManagedEmployee } from "../administration/types/administration.types";

import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";

import { saveBlob } from "../../shared/lib/office-export";

interface ImportRow {
  number: number;
  employee: ManagedEmployee;
  error: string;
}

interface EmployeeImportProps {
  onClose: () => void;
}

const columns = ["F.I.Sh.", "Lavozim", "Yo'nalish", "Mahalla", "Telefon"];

function normalize(value: string) {
  return value
    .trim()
    .toLowerCase()
    .replace(/[‘’ʻʼ]/g, "'");
}

export function EmployeeImport({ onClose }: EmployeeImportProps) {
  const { employees, mahallas, saveEmployee } = useAdministrationStore();

  const [rows, setRows] = useState<ImportRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const invalid = rows.filter((row) => row.error);
  const valid = rows.filter((row) => !row.error);

  async function template() {
    try {
      setError("");
      setLoading(true);

      const { default: ExcelJS } = await import("exceljs");

      const workbook = new ExcelJS.Workbook();

      const sheet = workbook.addWorksheet("Xodimlar");

      sheet.addRow(columns);

      sheet.addRow([
        "Namuna Xodim",
        "Mahalla raisi",
        directions[0]?.name ?? "",
        mahallas[0]?.name ?? "",
        "+998000000004",
      ]);

      sheet.columns.forEach((column) => {
        column.width = 30;
      });

      sheet.getColumn(5).numFmt = "@";

      sheet.getRow(1).height = 32;

      sheet.getRow(1).eachCell((cell) => {
        cell.font = {
          bold: true,
          color: { argb: "FFFCFBF8" },
        };

        cell.fill = {
          type: "pattern",
          pattern: "solid",
          fgColor: { argb: "FF173E3B" },
        };

        cell.alignment = {
          vertical: "middle",
          horizontal: "center",
        };
      });

      const buffer = await workbook.xlsx.writeBuffer();

      saveBlob(
        new Blob([buffer as ArrayBuffer], {
          type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        }),
        "Xodimlar-shabloni.xlsx",
      );
    } catch {
      setError("Shablonni yaratishda xatolik.");
    } finally {
      setLoading(false);
    }
  }

  async function readFile(file: File) {
    setRows([]);
    setError("");
    setSuccess("");

    if (!file.name.toLowerCase().endsWith(".xlsx")) {
      setError("Faqat XLSX fayl tanlang.");
      return;
    }

    if (file.size > 5 * 1024 * 1024) {
      setError("Import fayli 5 MB dan oshmasligi kerak.");
      return;
    }

    setLoading(true);

    try {
      const { default: readXlsxFile } = await import("read-excel-file");

      const data = await readXlsxFile(file);

      if (data.length < 2) {
        throw new Error("Excel faylida xodimlar mavjud emas.");
      }

      if (data.length > 1001) {
        throw new Error("Bir martada 1000 tagacha xodim yuklang.");
      }

      const header = data[0].map((cell) => normalize(String(cell ?? "")));

      if (
        !columns.every((column, index) => normalize(column) === header[index])
      ) {
        throw new Error("Excel ustunlari shablonga mos kelmadi.");
      }

      const phones = new Set(
        employees.map((employee) => employee.phone).filter(Boolean),
      );

      const parsed: ImportRow[] = data.slice(1).map((row, index) => {
        const values = row.map((cell) => String(cell ?? "").trim());

        const [
          fullName = "",
          position = "",
          directionName = "",
          mahallaName = "",
          phoneValue = "",
        ] = values;

        const raw = phoneValue.replace(/[\s()-]/g, "");

        const phone = raw.startsWith("+") ? raw : `+${raw}`;

        const direction = directions.find(
          (item) => normalize(item.name) === normalize(directionName),
        );

        const mahalla = mahallas.find(
          (item) =>
            item.active && normalize(item.name) === normalize(mahallaName),
        );

        const errors: string[] = [];

        if (!fullName) errors.push("F.I.Sh. bo'sh");
        if (!position) errors.push("Lavozim bo'sh");
        if (!direction) errors.push("Yo'nalish topilmadi");

        if (mahallaName && !mahalla) {
          errors.push("Mahalla topilmadi");
        }

        if (!/^\+998\d{9}$/.test(phone)) {
          errors.push("Telefon noto'g'ri");
        } else if (phones.has(phone)) {
          errors.push("Telefon takrorlangan");
        } else {
          phones.add(phone);
        }

        return {
          number: index + 2,
          error: errors.join(", "),
          employee: {
            id: crypto.randomUUID(),
            fullName,
            position,
            phone,
            directionId: direction?.id ?? "",
            mahallaId: mahalla?.id ?? "",
            organizationId: "",
            telegramId: "",
            role: "EXECUTOR",
            extraPermissions: [],
            deniedPermissions: [],
            active: false,
            blocked: false,
          },
        };
      });

      setRows(parsed);
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Excel faylini o'qib bo'lmadi.",
      );
    } finally {
      setLoading(false);
    }
  }

  async function submit() {
    if (!valid.length || invalid.length || loading) return;

    setLoading(true);
    let saved = 0;

    try {
      for (const row of valid) {
        await saveEmployee(row.employee);
        saved++;
      }

      setSuccess(`${valid.length} nafar xodim muvaffaqiyatli qo'shildi.`);

      setRows([]);
    } catch (error) {
      setError(
        `${saved} nafar xodim qo'shildi. ` +
          (error instanceof Error ? error.message : "Import amalga oshmadi."),
      );
      setRows((current) => current.slice(saved));
    } finally {
      setLoading(false);
    }
  }

  return (
    <OfficeDialog
      wide
      title="Xodimlarni import qilish"
      description="Excel shabloni orqali xodimlarni ommaviy qo'shish."
      onClose={onClose}
      footer={
        <>
          <button
            onClick={onClose}
            className="min-h-11 rounded-lg border px-5 text-sm"
          >
            Yopish
          </button>

          <button
            disabled={!valid.length || !!invalid.length || loading}
            onClick={submit}
            className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-primary px-5 text-sm font-medium text-white disabled:opacity-40"
          >
            <Upload size={17} />
            Import qilish ({valid.length})
          </button>
        </>
      }
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-center gap-4 rounded-[18px] border border-[#ccdfd2] bg-[#e9f3ec] p-4">
          <div className="flex size-12 items-center justify-center rounded-[15px] bg-[#d6e9dc] text-primary">
            <FileSpreadsheet size={24} />
          </div>

          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold">Excel shabloni</p>

            <p className="mt-1 text-xs text-muted-foreground">
              Namuna qatorini o'z ma'lumotlaringiz bilan almashtiring.
            </p>
          </div>

          <button
            disabled={loading}
            onClick={template}
            className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-[#c0d7c8] bg-card px-4 text-sm font-medium text-primary"
          >
            <Download size={17} />
            Shablon
          </button>
        </div>

        <label className="flex min-h-44 cursor-pointer flex-col items-center justify-center gap-3 rounded-[20px] border-2 border-dashed border-[#c9d8ce] bg-muted/50 p-5 text-center transition-colors hover:border-primary hover:bg-accent/40">
          {loading ? (
            <LoaderCircle size={30} className="animate-spin text-primary" />
          ) : (
            <Upload size={29} className="text-primary" />
          )}

          <span className="text-sm font-semibold">Excel faylini tanlang</span>

          <span className="text-xs text-muted-foreground">
            XLSX · 5 MB gacha · 1000 qatorgacha
          </span>

          <input
            type="file"
            hidden
            disabled={loading}
            accept=".xlsx"
            onChange={(event) => {
              const file = event.target.files?.[0];

              if (file) void readFile(file);

              event.target.value = "";
            }}
          />
        </label>

        {rows.length > 0 && (
          <>
            <div className="flex flex-wrap gap-3">
              <OfficeBadge variant="neutral">Jami: {rows.length}</OfficeBadge>

              <OfficeBadge variant="success">
                To'g'ri: {valid.length}
              </OfficeBadge>

              <OfficeBadge variant="danger">
                Xatolik: {invalid.length}
              </OfficeBadge>
            </div>

            <div className="max-h-72 overflow-auto rounded-[16px] border">
              <table className="w-full min-w-[580px] text-left text-sm">
                <thead className="sticky top-0 bg-muted text-xs">
                  <tr>
                    {["Qator", "F.I.Sh.", "Telefon", "Holat"].map((label) => (
                      <th key={label} className="px-4 py-3">
                        {label}
                      </th>
                    ))}
                  </tr>
                </thead>

                <tbody className="divide-y">
                  {rows.map((row) => (
                    <tr key={row.number}>
                      <td className="px-4 py-3">{row.number}</td>

                      <td className="px-4 py-3">{row.employee.fullName}</td>

                      <td className="px-4 py-3">{row.employee.phone}</td>

                      <td className="px-4 py-3">
                        <OfficeBadge variant={row.error ? "danger" : "success"}>
                          {row.error || "Tayyor"}
                        </OfficeBadge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {error && (
          <p
            role="alert"
            className="rounded-lg bg-[#f9e7e6] p-4 text-sm text-destructive"
          >
            {error}
          </p>
        )}

        {success && (
          <p
            role="status"
            className="rounded-lg bg-accent p-4 text-sm text-primary"
          >
            {success}
          </p>
        )}
      </div>
    </OfficeDialog>
  );
}
