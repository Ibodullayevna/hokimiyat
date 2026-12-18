import type {
  Task,
  TaskDocument,
  User,
} from "../../shared/types/domain";

import {
  createReport,
  saveBlob,
} from "../../shared/lib/office-export";

import { formatDate } from "../tasks/task.constants";
import { currentDocuments } from "../tasks/task.store";

const samples = new Map<string, Promise<Blob>>();

async function createSample(
  task: Task,
  file: TaskDocument,
): Promise<Blob> {
  const extension = file.name.split(".").pop()?.toLowerCase();

  const title = `DEMO · ${task.number} · ${task.title}`;

  const rows = [
    ["Hujjat nomi", file.name],
    ["Topshiriq raqami", task.number],
    ["Topshiriq", task.title],
    ["Ijro mazmuni", task.description],
    ["Yuklagan shaxs", file.uploadedBy],
    ["Yuklangan vaqt", formatDate(file.uploadedAt)],
    ["Versiya", `v${file.version}`],
    ["Manba", file.channel],
    ["Ijro muddati", formatDate(task.dueAt)],
  ];

  if (extension === "pdf" || extension === "xlsx") {
    return createReport(
      {
        title,
        columns: ["Ma'lumot", "Qiymat"],
        rows,
        description: "Namuna hujjat. Rasmiy kuchga ega emas.",
      },
      extension,
    );
  }

  if (extension === "docx") {
    const {
      Document,
      Paragraph,
      Packer,
      HeadingLevel,
    } = await import("docx");

    const document = new Document({
      sections: [
        {
          children: [
            new Paragraph({
              text: title,
              heading: HeadingLevel.HEADING_1,
            }),

            ...rows.map(
              ([label, value]) =>
                new Paragraph({
                  text: `${label}: ${value}`,
                  spacing: {
                    after: 220,
                  },
                }),
            ),

            new Paragraph({
              text: "Namuna hujjat. Rasmiy kuchga ega emas.",
            }),
          ],
        },
      ],
    });

    return Packer.toBlob(document);
  }

  if (["jpg", "jpeg", "png"].includes(extension ?? "")) {
    const canvas = document.createElement("canvas");

    canvas.width = 1200;
    canvas.height = 650;

    const context = canvas.getContext("2d");

    if (!context) throw new Error("Rasm yaratilmadi.");

    context.fillStyle = "#153d39";
    context.fillRect(0, 0, 1200, 650);

    context.fillStyle = "#d4b574";
    context.font = "bold 32px Segoe UI";

    context.fillText("NAMUNA HUJJAT", 65, 105);

    context.fillStyle = "#fcfbf8";
    context.font = "28px Segoe UI";

    [
      task.number,
      task.title,
      file.name,
      file.uploadedBy,
      formatDate(file.uploadedAt),
    ].forEach((text, index) => {
      context.fillText(text, 65, 210 + index * 70, 1050);
    });

    return new Promise<Blob>((resolve, reject) => {
      canvas.toBlob(
        (blob) => {
          if (blob) resolve(blob);
          else reject(new Error("Rasm yaratilmadi."));
        },
        extension === "png" ? "image/png" : "image/jpeg",
      );
    });
  }

  throw new Error("Ushbu format uchun asl fayl kerak.");
}

export async function getDocumentBlob(
  task: Task,
  file: TaskDocument,
): Promise<Blob> {
  if (file.scanStatus !== "SAFE") {
    throw new Error("Hujjatni yuklab olishga ruxsat berilmagan.");
  }

  if (file.url) {
    const response = await fetch(file.url);

    if (!response.ok) {
      throw new Error("Hujjatni olishda xatolik yuz berdi.");
    }

    return response.blob();
  }

  const key = `${task.id}-${file.id}-${file.version}`;

  if (!samples.has(key)) {
    samples.set(key, createSample(task, file));
  }

  return samples.get(key)!;
}

export function recordDownload(
  user: User,
  task: Task,
  filename: string,
) {
  const key = `office-downloads-${user.id}`;

  try {
    const previous = JSON.parse(
      sessionStorage.getItem(key) ?? "[]",
    );

    const event = {
      id: crypto.randomUUID(),
      actor: user.fullName,
      taskId: task.id,
      taskNumber: task.number,
      filename,
      action: "Hujjatni yuklab olish boshlandi",
      occurredAt: new Date().toISOString(),
    };

    sessionStorage.setItem(
      key,
      JSON.stringify([event, ...previous].slice(0, 200)),
    );

    return true;
  } catch {
    return false;
  }
}

export async function downloadDocument(
  task: Task,
  file: TaskDocument,
  user: User,
) {
  const blob = await getDocumentBlob(task, file);

  const filename =
    `${file.url ? "" : "DEMO-"}${task.number}-v${file.version}-${file.name}`;

  saveBlob(blob, filename);

  return recordDownload(user, task, filename);
}

export async function downloadExecutionAct(
  task: Task,
  user: User,
) {
  if (task.status !== "COMPLETED") {
    throw new Error("Topshiriq hali yakunlanmagan.");
  }

  if (task.actUrl) {
    const response = await fetch(task.actUrl);

    if (!response.ok) {
      throw new Error("Dalolatnomani olish imkoni bo'lmadi.");
    }

    const filename = `Dalolatnoma-${task.number}.pdf`;

    saveBlob(await response.blob(), filename);

    return recordDownload(user, task, filename);
  }

  const signatures = task.signatures.filter(
    (signature) =>
      (signature.round ?? 1) === (task.approvalRound ?? 1),
  );

  const approved =
    signatures.some((item) => item.stage === "DEPUTY") &&
    signatures.some((item) => item.stage === "FINAL");

  if (!approved) {
    throw new Error("Ikkala imzo ham mavjud bo'lishi kerak.");
  }

  const rows = [
    ["Topshiriq raqami", task.number],
    ["Topshiriq mazmuni", task.title],
    ["Ijrochi ID", task.executorId],
    ["Berilgan sana", formatDate(task.createdAt)],
    ["Ijro muddati", formatDate(task.dueAt)],
    [
      "Bajarilgan sana",
      task.completedAt ? formatDate(task.completedAt) : "—",
    ],

    ...currentDocuments(task).map((file) => [
      `${file.name} — v${file.version}`,
      (file.checksum || "—").replace(/(.{24})/g, "$1\n"),
    ]),

    ...signatures.map((signature) => [
      signature.stage === "DEPUTY"
        ? "Birinchi imzo"
        : "Yakuniy imzo",

      `${signature.signerName} · ${formatDate(signature.signedAt)}`,
    ]),
  ];

  const blob = await createReport(
    {
      title: `DEMO · Ijro dalolatnomasi · ${task.number}`,
      columns: ["Ma'lumot", "Qiymat"],
      rows,
      description:
        "Demo dalolatnoma. Raqamli imzolar va hujjat izlari namuna ma'lumotlaridir.",
      qr: `DEMO ${task.number}`,
    },
    "pdf",
  );

  const filename = `DEMO-Dalolatnoma-${task.number}.pdf`;

  saveBlob(blob, filename);

  return recordDownload(user, task, filename);
}
