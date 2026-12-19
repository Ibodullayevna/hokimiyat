import { useEffect, useRef, useState } from "react";
import {
  Download,
  ShieldCheck,
  CircleAlert,
  FileCheck2,
} from "lucide-react";

import type { TaskDocument } from "../../types/domain";
import { formatFileSize } from "../../lib/format-file-size";
import { DocumentViewer } from "./document-viewer";

interface ReviewDocumentViewerProps {
  file: TaskDocument;
  onReady: (ready: boolean) => void;
}

export function ReviewDocumentViewer({
  file,
  onReady,
}: ReviewDocumentViewerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [opened, setOpened] = useState(false);

  const safe = file.scanStatus === "SAFE";
  const extension = file.name.split(".").pop()?.toUpperCase();

  useEffect(() => {
    const container = containerRef.current;

    if (!container || !safe || !file.url) return;

    const markReady = () => {
      setOpened(true);
      onReady(true);
    };

    const markFailed = () => {
      setOpened(false);
      onReady(false);
    };

    function checkViewer() {
      if (!container) return;

      const table = container.querySelector("table");
      const image = container.querySelector("img");

      if (table) {
        markReady();
        return;
      }

      if (image?.complete && image.naturalWidth > 0) {
        markReady();
        return;
      }

      if (
        !container.querySelector("iframe") &&
        !image &&
        !table
      ) {
        markFailed();
      }
    }

    function handleLoad(event: Event) {
      const target = event.target;

      if (target instanceof HTMLImageElement) {
        if (target.naturalWidth > 0) markReady();
        return;
      }

      if (target instanceof HTMLIFrameElement) {
        markReady();
      }
    }

    const observer = new MutationObserver(checkViewer);

    observer.observe(container, {
      childList: true,
      subtree: true,
    });

    container.addEventListener("load", handleLoad, true);
    container.addEventListener("error", markFailed, true);

    const frame = window.requestAnimationFrame(checkViewer);

    return () => {
      window.cancelAnimationFrame(frame);
      observer.disconnect();
      container.removeEventListener("load", handleLoad, true);
      container.removeEventListener("error", markFailed, true);
    };
  }, [file.id, file.url, file.version, safe, onReady]);

  if (!safe) {
    return (
      <div className="flex min-h-48 flex-col items-center justify-center gap-4 rounded-[22px] bg-[#f7eadf] p-6 text-center">
        <CircleAlert size={32} className="text-[#aa653e]" />

        <p className="font-semibold">
          {file.scanStatus === "PENDING"
            ? "Hujjat tekshirilmoqda"
            : "Hujjatni ochishga ruxsat berilmagan"}
        </p>

        <p className="text-sm text-muted-foreground">
          Xavfsizlik tekshiruvidan o'tgan hujjatlar ochiladi.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-[18px] border bg-[#f1f3ee] p-3 sm:px-4">
        <div className="flex flex-wrap items-center gap-3">
          <span className="inline-flex min-h-10 items-center gap-2 rounded-xl bg-[#dfece4] px-3 text-sm font-semibold text-[#236553]">
            <FileCheck2 size={18} />
            {extension}
          </span>

          <span className="text-sm text-muted-foreground">
            {formatFileSize(file.size)}
          </span>

          <span className="h-4 w-px bg-[#ced8ce]" />

          <span className="text-sm text-muted-foreground">
            {file.version}-versiya
          </span>
        </div>

        {file.url && (
          <a
            href={file.url}
            download={file.name}
            className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-[#d6e0d6] bg-card px-4 text-sm font-medium text-primary transition-all duration-200 hover:bg-[#e1ede5]"
          >
            <Download size={17} />
            Yuklab olish
          </a>
        )}
      </div>

      <div
        ref={containerRef}
        className="min-w-0 overflow-hidden rounded-[20px]"
      >
        <DocumentViewer
          key={`${file.id}-${file.version}`}
          file={file}
        />
      </div>

      {opened && (
        <div className="flex items-center gap-3 rounded-2xl bg-[#e5efe7] px-4 py-3 text-sm text-[#27624f]">
          <ShieldCheck size={19} className="shrink-0" />

          <span>
            Hujjat ochildi. Mazmuni bilan tanishib chiqing.
          </span>
        </div>
      )}
    </div>
  );
}
