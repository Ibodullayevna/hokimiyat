export interface ExportReport {
  title: string;
  columns: string[];
  rows: string[][];
  description?: string;
  qr?: string;
}

export function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");

  anchor.href = url;
  anchor.download = filename;

  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();

  window.setTimeout(() => URL.revokeObjectURL(url), 30000);
}

export async function createReport(
  report: ExportReport,
  format: "xlsx" | "pdf",
): Promise<Blob> {
  const { title, columns, rows, description, qr } = report;

  if (format === "xlsx") {
    const { default: ExcelJS } = await import("exceljs");

    const workbook = new ExcelJS.Workbook();

    workbook.creator = "Hokimlik monitoring tizimi";
    workbook.created = new Date();

    const sheet = workbook.addWorksheet("Hisobot", {
      views: [{ state: "frozen", ySplit: 3 }],
    });

    sheet.addRow([title]);
    sheet.addRow([description ?? ""]);
    sheet.addRow(columns);

    for (const row of rows) {
      sheet.addRow(row);
    }

    sheet.mergeCells(1, 1, 1, columns.length);
    sheet.mergeCells(2, 1, 2, columns.length);

    sheet.columns.forEach((column, index) => {
      column.width = index === 0 ? 36 : 27;
    });

    sheet.autoFilter = {
      from: { row: 3, column: 1 },
      to: { row: 3, column: columns.length },
    };

    sheet.eachRow((row, index) => {
      row.height = index === 1 ? 42 : 34;

      row.eachCell((cell) => {
        const header = index === 1 || index === 3;

        cell.font = {
          name: "Calibri",
          size: index === 1 ? 16 : 11,
          bold: index <= 3,
          color: {
            argb: header ? "FFFCFBF8" : "FF213832",
          },
        };

        cell.alignment = {
          vertical: "middle",
          wrapText: true,
          indent: 1,
        };

        cell.fill = {
          type: "pattern",
          pattern: "solid",
          fgColor: {
            argb: header
              ? "FF153D39"
              : index === 2
                ? "FFF1E7D5"
                : index % 2
                  ? "FFEAF3EE"
                  : "FFFCFBF8",
          },
        };
      });
    });

    const buffer = await workbook.xlsx.writeBuffer();

    return new Blob([buffer as ArrayBuffer], {
      type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    });
  }

  const [{ default: pdfMake }, { default: fonts }] =
    await Promise.all([
      import("pdfmake/build/pdfmake.js"),
      import("pdfmake/build/vfs_fonts.js"),
    ]);

  const document = pdfMake.createPdf(
    {
      pageSize: "A4",
      pageOrientation: columns.length > 5
        ? "landscape"
        : "portrait",

      pageMargins: [28, 36, 28, 40],

      defaultStyle: {
        fontSize: 9,
        color: "#213832",
      },

      footer: (page, pages) => ({
        text: `${page} / ${pages}`,
        alignment: "right",
        margin: [0, 10, 28, 0],
      }),

      content: [
        {
          text: "HOKIMLIK  /  IJRO MONITORINGI",
          color: "#94723b",
          bold: true,
          fontSize: 10,
          margin: [0, 0, 0, 12],
        },

        {
          text: title,
          fontSize: 19,
          bold: true,
          color: "#153d39",
        },

        {
          text: description ?? "",
          margin: [0, 8, 0, 18],
          color: "#64756d",
        },

        {
          table: {
            headerRows: 1,
            widths: columns.map(() => "*"),

            body: [
              columns.map((text) => ({
                text,
                bold: true,
                color: "#fcfbf8",
                fillColor: "#153d39",
                margin: 5,
              })),

              ...rows.map((row, index) =>
                row.map((text) => ({
                  text,
                  margin: 4,
                  fillColor: index % 2
                    ? "#edf4ef"
                    : "#fcfbf8",
                })),
              ),
            ],
          },

          layout: "noBorders",
        },

        ...(qr
          ? [
              {
                qr,
                fit: 95,
                margin: 12,
              },
              "Demo QR-kod. Rasmiy tasdiq emas.",
            ]
          : []),
      ],
    },
    undefined,
    undefined,
    fonts,
  );

  return new Promise<Blob>((resolve) => {
    document.getBlob(resolve);
  });
}

export async function exportReport(
  report: ExportReport,
  format: "xlsx" | "pdf",
  filename: string,
) {
  const blob = await createReport(report, format);

  saveBlob(blob, `${filename}.${format}`);
}
