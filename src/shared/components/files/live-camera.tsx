import { useEffect, useRef, useState } from "react";
import {
  Camera,
  SwitchCamera,
  RefreshCw,
  MapPin,
  LoaderCircle,
  ShieldCheck,
  CircleAlert,
  Check,
} from "lucide-react";

import { capturePhoto } from "../../lib/camera-capture";

interface LiveCameraProps {
  taskId: string;
  taskNumber: string;
  onChange: (file: File | null) => void;
  disabled?: boolean;
}

export function LiveCamera({
  taskId,
  taskNumber,
  onChange,
  disabled = false,
}: LiveCameraProps) {
  const videoRef = useRef<HTMLVideoElement>(null);

  const [started, setStarted] = useState(false);
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [facing, setFacing] = useState<"user" | "environment">("environment");
  const [preview, setPreview] = useState("");
  const [error, setError] = useState("");
  const [location, setLocation] = useState("");
  const [locating, setLocating] = useState(false);

  useEffect(() => {
    if (!started || preview) return;

    let cancelled = false;
    let stream: MediaStream | undefined;

    async function connect() {
      try {
        if (!navigator.mediaDevices?.getUserMedia) {
          throw new Error("Kamera uchun HTTPS yoki localhost orqali kiring.");
        }

        stream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: { ideal: facing },
            width: { ideal: 1920 },
            height: { ideal: 1080 },
          },
          audio: false,
        });

        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }

        const video = videoRef.current;

        if (video) {
          video.srcObject = stream;
          await video.play();

          if (!cancelled) setReady(true);
        }
      } catch (exception) {
        if (cancelled) return;

        stream?.getTracks().forEach((track) => track.stop());

        setStarted(false);
        setReady(false);

        setError(
          exception instanceof DOMException &&
            exception.name === "NotAllowedError"
            ? "Kameraga ruxsat berilmadi. Brauzer sozlamalarini tekshiring."
            : exception instanceof DOMException &&
                exception.name === "NotFoundError"
              ? "Qurilmada kamera topilmadi."
              : exception instanceof Error
                ? exception.message
                : "Kamerani ishga tushirib bo'lmadi.",
        );
      }
    }

    void connect();

    return () => {
      cancelled = true;
      stream?.getTracks().forEach((track) => track.stop());
    };
  }, [started, facing, preview]);

  useEffect(() => {
    return () => {
      if (preview) URL.revokeObjectURL(preview);
    };
  }, [preview]);

  function requestLocation() {
    if (!navigator.geolocation) {
      setError("Geolokatsiya qo'llab-quvvatlanmaydi.");
      return;
    }

    setLocating(true);
    setError("");

    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLocation(
          `${position.coords.latitude.toFixed(5)}, ${position.coords.longitude.toFixed(5)}`,
        );
        setLocating(false);
      },
      () => {
        setLocating(false);
        setError(
          "Joylashuv aniqlanmadi. Joylashuvsiz davom etishingiz mumkin.",
        );
      },
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 0,
      },
    );
  }

  async function takePhoto() {
    if (!videoRef.current || !ready || busy) return;

    setBusy(true);
    setError("");

    try {
      const file = await capturePhoto(
        videoRef.current,
        taskId,
        taskNumber,
        location || "Joylashuv ko'rsatilmagan",
      );

      setPreview(URL.createObjectURL(file));
      setReady(false);
      setStarted(false);
      onChange(file);
    } catch (exception) {
      setError(
        exception instanceof Error
          ? exception.message
          : "Surat olishda xatolik yuz berdi.",
      );
    } finally {
      setBusy(false);
    }
  }

  function retake() {
    setPreview("");
    setReady(false);
    setError("");
    setLocation("");
    onChange(null);
    setStarted(true);
  }

  return (
    <div className="space-y-3">
      <div className="relative overflow-hidden rounded-[22px] bg-[#143834] shadow-sm">
        {!started && !preview && (
          <div className="flex min-h-60 flex-col items-center justify-center px-5 py-8 text-center">
            <div className="mb-5 flex size-20 items-center justify-center rounded-full border border-[#d7b978]/30 bg-[#d7b978]/10 ring-8 ring-[#d7b978]/5">
              <Camera size={34} strokeWidth={1.6} className="text-[#e2c483]" />
            </div>

            <h3 className="text-lg font-semibold text-[#f9f8f2]">
              Jonli suratga olish
            </h3>

            <p className="mt-2 max-w-xs text-sm leading-6 text-[#bbd0ca]">
              Suratga sana, vaqt va topshiriq raqami avtomatik qo'shiladi.
            </p>

            <button
              type="button"
              disabled={disabled}
              onClick={() => {
                setError("");
                setStarted(true);
              }}
              className="mt-5 inline-flex min-h-12 items-center gap-2 rounded-2xl bg-[#d8b978] px-6 text-sm font-semibold text-[#173d38] transition-all hover:bg-[#e2c789] active:scale-95"
            >
              <Camera size={19} />
              Kamerani ochish
            </button>
          </div>
        )}

        {started && !preview && (
          <div className="relative">
            <video
              ref={videoRef}
              autoPlay
              muted
              playsInline
              className="max-h-[48dvh] min-h-56 w-full bg-[#102c29] object-contain"
            />

            <div className="pointer-events-none absolute inset-5">
              {[
                "top-0 left-0 border-t-2 border-l-2 rounded-tl-2xl",
                "top-0 right-0 border-t-2 border-r-2 rounded-tr-2xl",
                "bottom-0 left-0 border-b-2 border-l-2 rounded-bl-2xl",
                "bottom-0 right-0 border-b-2 border-r-2 rounded-br-2xl",
              ].map((position) => (
                <span
                  key={position}
                  className={`absolute size-8 border-[#e0c183] ${position}`}
                />
              ))}
            </div>

            <div className="absolute top-7 left-7 flex items-center gap-2 rounded-full bg-[#112d2a]/80 px-3 py-1.5 text-xs font-medium text-[#f7f6ed]">
              <span className="size-2 animate-pulse rounded-full bg-[#e68b7b]" />
              {taskNumber}
            </div>

            {!ready && (
              <div className="absolute inset-0 flex items-center justify-center">
                <LoaderCircle
                  size={32}
                  className="animate-spin text-[#e2c483]"
                />
              </div>
            )}

            <div className="flex items-center justify-evenly gap-4 bg-[#143834] px-5 py-4">
              <button
                type="button"
                aria-label="Joylashuvni aniqlash"
                disabled={locating || busy || disabled}
                onClick={requestLocation}
                className="flex size-12 items-center justify-center rounded-full bg-[#ffffff14] text-[#e2c483] transition-colors hover:bg-[#ffffff25]"
              >
                {locating ? (
                  <LoaderCircle size={22} className="animate-spin" />
                ) : (
                  <MapPin size={22} />
                )}
              </button>

              <button
                type="button"
                aria-label="Suratga olish"
                disabled={!ready || busy || locating || disabled}
                onClick={takePhoto}
                className="flex size-[68px] items-center justify-center rounded-full border-[3px] border-[#ead09b] p-1 transition-transform active:scale-90 disabled:opacity-50"
              >
                <span className="flex size-full items-center justify-center rounded-full bg-[#f8f6ec] text-[#194c43]">
                  {busy ? (
                    <LoaderCircle size={24} className="animate-spin" />
                  ) : (
                    <Camera size={25} />
                  )}
                </span>
              </button>

              <button
                type="button"
                aria-label="Kamerani almashtirish"
                disabled={busy || disabled}
                onClick={() => {
                  setReady(false);
                  setError("");
                  setFacing((value) =>
                    value === "user" ? "environment" : "user",
                  );
                }}
                className="flex size-12 items-center justify-center rounded-full bg-[#ffffff14] text-[#f8f6ec] transition-colors hover:bg-[#ffffff25]"
              >
                <SwitchCamera size={23} />
              </button>
            </div>
          </div>
        )}

        {preview && (
          <div>
            <img
              src={preview}
              alt="Olingan surat"
              className="max-h-[48dvh] w-full object-contain"
            />

            <div className="flex flex-wrap items-center justify-between gap-3 p-4">
              <span className="inline-flex items-center gap-2 text-sm font-medium text-[#d2e7db]">
                <Check size={18} />
                Surat tayyor
              </span>

              <button
                type="button"
                disabled={disabled}
                onClick={retake}
                className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-[#ffffff15] px-4 text-sm text-[#f6f4ec] transition-colors hover:bg-[#ffffff25]"
              >
                <RefreshCw size={16} />
                Qayta olish
              </button>
            </div>
          </div>
        )}
      </div>

      {started && (
        <p className="flex items-center gap-2 text-xs text-muted-foreground">
          <MapPin size={15} className="shrink-0" />
          {location || "Joylashuvni qo'shish uchun xarita belgisini bosing."}
        </p>
      )}

      {preview && (
        <div className="flex items-center gap-3 rounded-2xl bg-[#e5efe7] p-3 text-sm text-[#28634f]">
          <ShieldCheck size={19} className="shrink-0" />
          Asl surat va suv belgili nusxa tayyorlandi.
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-2xl bg-[#f9e8e5] p-4 text-sm text-[#a34541]"
        >
          <CircleAlert size={18} className="shrink-0" />
          {error}
        </div>
      )}
    </div>
  );
}
