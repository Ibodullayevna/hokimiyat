import { useEffect, useState } from "react";

import {
  LoaderCircle,
  FileWarning,
  ZoomIn,
  ZoomOut,
  RotateCcw,
  Sheet,
} from "lucide-react";

import type { TaskDocument } from "../../types/domain";

interface DocumentViewerProps {
  file: TaskDocument;
}

type ViewerData =
  | { type: "word"; html: string }
  | { type: "excel"; sheets: string[]; rows: string[][] }
  | { type: "image"; url: string }
  | { type: "pdf"; url: string }
  | { type: "error"; message: string };

function columnName(index: number) {
  let value = index + 1;
  let result = "";

  while (value > 0) {
    value--;
    result = String.fromCharCode(65 + (value % 26)) + result;
    value = Math.floor(value / 26);
  }

  return result;
}

export function DocumentViewer({ file }: DocumentViewerProps) {
  const [zoom, setZoom] = useState(100);
  const [sheet, setSheet] = useState(0);

  const [result, setResult] = useState<{
    key: string;
    data: ViewerData;
  } | null>(null);

  const key = `${file.id}-${file.version}-${sheet}-${file.url}`;

  const data = result?.key === key ? result.data : null;

  useEffect(() => {
    let cancelled = false;
    let generatedUrl: string | undefined;

    function finish(value: ViewerData) {
      if (!cancelled) {
        setResult({ key, data: value });
      }
    }

    async function load() {
      try {
        if (file.scanStatus !== "SAFE") {
          throw new Error("Faylni ochishga ruxsat berilmagan.");
        }

        if (!file.url) {
          throw new Error("Ushbu namuna hujjatga asl fayl biriktirilmagan.");
        }

        const extension = file.name.split(".").pop()?.toLowerCase();

        if (extension === "pdf") {
          finish({
            type: "pdf",
            url: file.url,
          });
          return;
        }

        if (["jpg", "jpeg", "png"].includes(extension ?? "")) {
          finish({
            type: "image",
            url: file.url,
          });
          return;
        }

        const response = await fetch(file.url);

        if (!response.ok) {
          throw new Error("Hujjatni olish imkoni bo'lmadi.");
        }

        const blob = await response.blob();

        if (cancelled) return;

        if (extension === "docx") {
          const { renderAsync } = await import("docx-preview");

          const container = document.createElement("div");

          await renderAsync(blob, container, container, {
            inWrapper: true,
            ignoreWidth: true,
            ignoreHeight: true,
            ignoreFonts: true,
            breakPages: true,
            useBase64URL: true,
            renderHeaders: true,
            renderFooters: true,
            renderAltChunks: false,
          });

          container
            .querySelectorAll("script, iframe, object, embed, form")
            .forEach((element) => element.remove());

          container.querySelectorAll("a").forEach((element) => {
            element.removeAttribute("href");
          });

          const html = `
            <!doctype html>
            <html>
              <head>
                <meta charset="UTF-8">
                <meta
                  http-equiv="Content-Security-Policy"
                  content="default-src 'none'; img-src data: blob:; style-src 'unsafe-inline'; font-src data:; base-uri 'none'; form-action 'none'"
                >
                <style>
                  * { box-sizing: border-box; }

                  body {
                    margin: 0;
                    padding: 0;
                    background: #edf0ec;
                    font-family: 'Segoe UI', sans-serif;
                  }

                  .docx-wrapper {
                    background: #edf0ec !important;
                    padding: 20px !important;
                  }

                  .docx-wrapper > section.docx {
                    width: 100% !important;
                    max-width: 850px;
                    min-height: 400px;
                    margin: 0 auto 20px !important;
                    padding: 40px !important;
                    background: #fcfbf8 !important;
                    border-radius: 12px;
                    box-shadow: 0 3px 14px rgba(20,50,40,.08) !important;
                    overflow-wrap: anywhere;
                  }

                  img {
                    max-width: 100%;
                  }

                  table {
                    max-width: 100%;
                  }

                  @media(max-width: 600px) {
                    .docx-wrapper {
                      padding: 6px !important;
                    }

                    .docx-wrapper > section.docx {
                      padding: 16px !important;
                    }
                  }
                </style>
              </head>
              <body>${container.innerHTML}</body>
            </html>
          `;

          finish({ type: "word", html });
          return;
        }

        if (extension === "xlsx") {
          const { default: readXlsxFile, readSheetNames } =
            await import("read-excel-file");

          const sheets = await readSheetNames(blob);

          if (!sheets.length) {
            throw new Error("Excel faylida varaqlar mavjud emas.");
          }

          const rows = await readXlsxFile(blob, {
            sheet: sheets[sheet] ?? sheets[0],
          });

          finish({
            type: "excel",
            sheets,
            rows: rows.map((row) =>
              row.map((cell) =>
                cell instanceof Date
                  ? cell.toLocaleDateString("uz-UZ")
                  : String(cell ?? ""),
              ),
            ),
          });

          return;
        }

        if (extension === "heic") {
          const { default: convert } = await import("heic2any");

          const converted = await convert({
            blob,
            toType: "image/jpeg",
            quality: 0.9,
          });

          if (cancelled) return;

          generatedUrl = URL.createObjectURL(
            Array.isArray(converted) ? converted[0] : converted,
          );

          finish({
            type: "image",
            url: generatedUrl,
          });

          return;
        }

        throw new Error("Ushbu formatni ko'rish imkoni mavjud emas.");
      } catch (error) {
        finish({
          type: "error",
          message:
            error instanceof Error
              ? error.message
              : "Hujjatni ochishda xatolik yuz berdi.",
        });
      }
    }

    void load();

    return () => {
      cancelled = true;

      if (generatedUrl) {
        URL.revokeObjectURL(generatedUrl);
      }
    };
  }, [file.id, file.name, file.url, file.scanStatus, key, sheet]);

  const control =
    "flex size-10 items-center justify-center rounded-xl text-muted-foreground transition-colors hover:bg-accent hover:text-primary disabled:opacity-30";

  if (!data) {
    return (
      <div className="flex min-h-80 flex-col items-center justify-center gap-4 rounded-[18px] bg-muted">
        <LoaderCircle
          size={32}
          strokeWidth={1.7}
          className="animate-spin text-primary"
        />

        <div className="text-center">
          <p className="text-sm font-semibold">Hujjat ochilmoqda</p>

          <p className="mt-1 text-xs text-muted-foreground">
            Fayl ko'rish uchun tayyorlanmoqda
          </p>
        </div>
      </div>
    );
  }

  if (data.type === "error") {
    return (
      <div className="flex min-h-64 flex-col items-center justify-center gap-4 rounded-[18px] bg-muted p-6 text-center">
        <div className="flex size-16 items-center justify-center rounded-[20px] bg-[#f5e9d6] text-[#996f31]">
          <FileWarning size={29} strokeWidth={1.6} />
        </div>

        <p className="text-sm font-semibold">Hujjatni ochib bo'lmadi</p>

        <p className="max-w-md text-sm text-muted-foreground">{data.message}</p>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-[18px] border bg-[#edf0ec]">
      {data.type !== "pdf" && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b bg-card px-4 py-2">
          <div className="flex min-w-0 items-center gap-2">
            {data.type === "excel" ? (
              <>
                <Sheet size={17} className="text-primary" />

                <span className="text-xs font-medium text-muted-foreground">
                  {data.rows.length} ta qator
                </span>
              </>
            ) : (
              <span className="text-xs font-medium text-muted-foreground">
                {data.type === "word" ? "Word hujjati" : "Rasm"}
              </span>
            )}
          </div>

          <div className="flex items-center gap-1">
            <button
              type="button"
              aria-label="Kichraytirish"
              disabled={zoom <= 50}
              onClick={() => setZoom((value) => value - 10)}
              className={control}
            >
              <ZoomOut size={17} />
            </button>

            <span className="min-w-14 text-center text-xs font-semibold tabular-nums">
              {zoom}%
            </span>

            <button
              type="button"
              aria-label="Kattalashtirish"
              disabled={zoom >= 200}
              onClick={() => setZoom((value) => value + 10)}
              className={control}
            >
              <ZoomIn size={17} />
            </button>

            <div className="mx-1 h-5 border-l" />

            <button
              type="button"
              aria-label="Asl o'lcham"
              onClick={() => setZoom(100)}
              className={control}
            >
              <RotateCcw size={16} />
            </button>
          </div>
        </div>
      )}

      {data.type === "pdf" && (
        <iframe
          src={data.url}
          title={file.name}
          className="h-[62dvh] w-full border-0"
        />
      )}

      {data.type === "word" && (
        <div className="overflow-auto">
          <iframe
            sandbox=""
            title={file.name}
            srcDoc={data.html}
            className="block border-0"
            style={{
              width: `${10000 / zoom}%`,
              height: `${5800 / zoom}dvh`,
              zoom: zoom / 100,
            }}
          />
        </div>
      )}

      {data.type === "image" && (
        <div className="max-h-[60dvh] overflow-auto p-5">
          <img
            src={data.url}
            alt={file.name}
            className="mx-auto block h-auto max-w-none rounded-xl"
            style={{
              width: `${zoom}%`,
            }}
          />
        </div>
      )}

      {data.type === "excel" && (
        <>
          <div className="max-h-[55dvh] overflow-auto">
            <table
              className="min-w-full border-separate border-spacing-0 bg-card text-left"
              style={{ fontSize: `${(13 * zoom) / 100}px` }}
            >
              <thead className="sticky top-0 z-10">
                <tr>
                  <th className="sticky left-0 z-20 min-w-12 border-b border-r bg-[#dbe8df] px-3 py-3 text-center text-primary">
                    #
                  </th>

                  {Array.from({
                    length: data.rows.reduce(
                      (max, row) => Math.max(max, row.length),
                      0,
                    ),
                  }).map((_, index) => (
                    <th
                      key={index}
                      className="min-w-32 border-b border-r bg-[#dbe8df] px-4 py-3 text-center font-semibold text-primary"
                    >
                      {columnName(index)}
                    </th>
                  ))}
                </tr>
              </thead>

              <tbody>
                {data.rows.map((row, rowIndex) => (
                  <tr
                    key={rowIndex}
                    className="transition-colors hover:bg-accent/60"
                  >
                    <td className="sticky left-0 border-b border-r bg-[#edf2ed] px-3 py-2.5 text-center font-medium text-muted-foreground">
                      {rowIndex + 1}
                    </td>

                    {row.map((cell, cellIndex) => (
                      <td
                        key={cellIndex}
                        className="max-w-96 whitespace-pre-wrap break-words border-b border-r px-4 py-2.5"
                      >
                        {cell}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>

            {!data.rows.length && (
              <p className="p-10 text-center text-sm text-muted-foreground">
                Ushbu varaq bo'sh.
              </p>
            )}
          </div>

          <div className="flex gap-2 overflow-x-auto border-t bg-card p-3">
            {data.sheets.map((name, index) => (
              <button
                key={name}
                type="button"
                onClick={() => setSheet(index)}
                className={`flex min-h-10 shrink-0 items-center gap-2 rounded-xl px-4 text-xs font-medium transition-colors ${
                  sheet === index
                    ? "bg-primary text-white"
                    : "bg-muted text-muted-foreground hover:bg-accent"
                }`}
              >
                <Sheet size={14} />
                {name}
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
