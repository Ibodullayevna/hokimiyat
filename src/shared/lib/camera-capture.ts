interface CameraCapture {
  taskId: string;
  original: File;
  capturedAt: string;
  location: string;
}

const captures = new WeakMap<File, CameraCapture>();

export function getCameraCapture(file: File) {
  return captures.get(file);
}

function canvasToFile(
  canvas: HTMLCanvasElement,
  name: string,
): Promise<File> {
  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) => {
        if (!blob) {
          reject(new Error("Suratni yaratib bo'lmadi."));
          return;
        }

        resolve(new File([blob], name, { type: "image/jpeg" }));
      },
      "image/jpeg",
      0.94,
    );
  });
}

export async function capturePhoto(
  video: HTMLVideoElement,
  taskId: string,
  taskNumber: string,
  location: string,
) {
  const width = video.videoWidth;
  const height = video.videoHeight;

  if (!width || !height) {
    throw new Error("Kamera hali tayyor emas.");
  }

  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;

  const context = canvas.getContext("2d");

  if (!context) {
    throw new Error("Brauzer suratga olishni qo'llab-quvvatlamaydi.");
  }

  context.drawImage(video, 0, 0, width, height);

  const date = new Date();
  const stamp = date.getTime();

  const original = await canvasToFile(
    canvas,
    `${taskNumber}-original-${stamp}.jpg`,
  );

  const formattedDate = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Tashkent",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).format(date);

  const fontSize = Math.max(
    12,
    Math.round(Math.min(width, height) * 0.029),
  );

  const padding = fontSize;
  const boxHeight = fontSize * 5.8;

  const gradient = context.createLinearGradient(
    0,
    height - boxHeight - padding,
    0,
    height,
  );

  gradient.addColorStop(0, "rgba(10,35,32,0)");
  gradient.addColorStop(1, "rgba(10,35,32,0.94)");

  context.fillStyle = gradient;
  context.fillRect(
    0,
    height - boxHeight - padding,
    width,
    boxHeight + padding,
  );

  context.fillStyle = "#e8c986";
  context.font = `bold ${fontSize * 1.15}px Arial`;

  context.fillText(
    `HOKIMLIK  |  ${taskNumber}`,
    padding,
    height - fontSize * 3.7,
    width - padding * 2,
  );

  context.fillStyle = "#faf9f4";
  context.font = `${fontSize}px Arial`;

  context.fillText(
    `${formattedDate} (UTC+5)`,
    padding,
    height - fontSize * 2.3,
    width - padding * 2,
  );

  context.fillText(
    location,
    padding,
    height - fontSize,
    width - padding * 2,
  );

  const file = await canvasToFile(
    canvas,
    `${taskNumber}-camera-${stamp}.jpg`,
  );

  captures.set(file, {
    taskId,
    original,
    capturedAt: date.toISOString(),
    location,
  });

  return file;
}
