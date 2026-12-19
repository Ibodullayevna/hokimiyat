import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  Building2,
  ShieldCheck,
  ArrowRight,
  ArrowLeft,
  FileCheck2,
  LockKeyhole,
  Info,
  Globe2,
  Phone,
  Send,
} from "lucide-react";
import { Navigate } from "react-router-dom";

import { toApiError } from "../../shared/api/client";
import {
  getTelegramInitData,
  useSessionStore,
  type OtpChallenge,
} from "./session.store";

function formatPhoneInput(value: string) {
  const digits = value.replace(/\D/g, "").replace(/^998/, "").slice(0, 9);
  const parts = [digits.slice(0, 2), digits.slice(2, 5), digits.slice(5, 7), digits.slice(7, 9)];
  return parts.filter(Boolean).join(" ");
}

export function LoginPage() {
  const user = useSessionStore((state) => state.user);
  const status = useSessionStore((state) => state.status);
  const requestOtp = useSessionStore((state) => state.requestOtp);
  const verifyOtp = useSessionStore((state) => state.verifyOtp);
  const telegramLogin = useSessionStore((state) => state.telegramLogin);

  const [phone, setPhone] = useState("");
  const [challenge, setChallenge] = useState<OtpChallenge | null>(null);
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [now, setNow] = useState(() => Date.now());
  const [telegram] = useState(() => getTelegramInitData());
  const telegramTried = useRef(false);

  useEffect(() => {
    if (!challenge) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [challenge]);

  useEffect(() => {
    if (!telegram || telegramTried.current || user) return;
    telegramTried.current = true;
    setBusy(true);
    telegramLogin(telegram)
      .catch((exception) => setError(toApiError(exception).message))
      .finally(() => setBusy(false));
  }, [telegram, telegramLogin, user]);

  if (user && status === "ready") {
    return <Navigate to="/" replace />;
  }

  const fullPhone = `+998${phone.replace(/\D/g, "")}`;
  const resendLeft = challenge
    ? Math.max(0, Math.ceil(challenge.resendIn - (now - challenge.requestedAt) / 1000))
    : 0;
  const expiresLeft = challenge
    ? Math.max(0, Math.ceil(challenge.expiresIn - (now - challenge.requestedAt) / 1000))
    : 0;

  async function sendCode(event?: FormEvent) {
    event?.preventDefault();
    if (busy) return;
    setError("");
    setBusy(true);
    try {
      const next = await requestOtp(fullPhone);
      setChallenge(next);
      setNow(Date.now());
      setCode("");
    } catch (exception) {
      setError(toApiError(exception).message);
    } finally {
      setBusy(false);
    }
  }

  async function confirmCode(event: FormEvent) {
    event.preventDefault();
    if (!challenge || busy) return;
    setError("");
    setBusy(true);
    try {
      await verifyOtp(challenge.phone, code);
    } catch (exception) {
      setError(toApiError(exception).message);
      setBusy(false);
    }
  }

  return (
    <main className="min-h-screen bg-background lg:grid lg:grid-cols-[46%_54%]">
      {/* Brand panel */}
      <section className="relative hidden min-h-screen flex-col overflow-hidden bg-sidebar p-12 text-white lg:flex xl:p-16">
        <div
          aria-hidden="true"
          className="absolute inset-0"
          style={{
            background:
              "radial-gradient(ellipse at 100% 100%, rgba(181,139,69,0.24), transparent 60%)",
          }}
        />

        <header className="relative flex items-center gap-4">
          <div className="flex size-14 items-center justify-center rounded-2xl border border-white/15 bg-white/10">
            <Building2 size={30} strokeWidth={1.5} />
          </div>

          <div>
            <p className="text-xl font-semibold tracking-tight">Hokimlik</p>
            <p className="mt-0.5 text-sm text-slate-300">
              Ijro monitoringi tizimi
            </p>
          </div>
        </header>

        <div className="relative my-auto max-w-xl py-16">
          <h1 className="text-4xl font-semibold leading-tight tracking-tight xl:text-5xl">
            Topshiriqdan
            <span className="block text-[#d9bd81]">yakuniy ijrogacha.</span>
          </h1>

          <p className="mt-6 max-w-lg text-base leading-7 text-slate-300">
            Tuman hokimligi topshiriqlari, elektron hujjatlar va ijro intizomini
            yagona axborot tizimida boshqarish.
          </p>

          <div className="mt-10 rounded-2xl border border-white/15 bg-white/5 p-5">
            <div className="flex items-center gap-3 border-b border-white/10 pb-4">
              <FileCheck2 size={21} className="text-[#d9bd81]" />
              <span className="text-sm font-medium">
                Topshiriqning imzo zanjiri
              </span>
            </div>

            <div className="mt-5 flex flex-col gap-3 xl:flex-row xl:items-center">
              {["Ijro", "Zam imzosi", "Yakuniy imzo"].map((step, index) => (
                <div key={step} className="flex items-center gap-3">
                  {index > 0 && (
                    <ArrowRight
                      size={15}
                      className="hidden text-[#d9bd81] xl:block"
                    />
                  )}

                  <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-xs">
                    <span className="size-1.5 rounded-full bg-blue-300" />
                    {step}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        <footer className="relative flex items-center gap-3 border-t border-white/10 pt-6">
          <ShieldCheck size={22} className="text-[#d9bd81]" />

          <div>
            <p className="text-sm font-medium">Xizmat doirasida foydalanish</p>
            <p className="text-xs text-slate-400">
              Faqat vakolatli xodimlar uchun
            </p>
          </div>
        </footer>
      </section>

      {/* Authentication panel */}
      <section className="flex min-h-screen flex-col bg-background p-5 sm:p-10">
        <header className="flex items-center justify-between">
          <div className="flex items-center gap-3 lg:invisible">
            <div className="flex size-10 items-center justify-center rounded-xl bg-sidebar text-white">
              <Building2 size={22} />
            </div>

            <span className="font-semibold">Hokimlik</span>
          </div>

          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <Globe2 size={17} />
            O'zbekcha
          </div>
        </header>

        <div className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-[0_12px_50px_rgba(15,23,42,0.06)] sm:p-10">
            {telegram ? (
              <div className="text-center">
                <div className="mx-auto mb-6 flex size-12 items-center justify-center rounded-xl bg-blue-50 text-primary">
                  <Send size={24} strokeWidth={1.7} />
                </div>
                <h2 className="text-2xl font-semibold tracking-tight">Telegram orqali kirish</h2>
                <p className="mt-3 text-sm leading-6 text-muted-foreground">
                  {busy || status === "loading"
                    ? "Telegram hisobingiz tekshirilmoqda..."
                    : error
                      ? "Kirish amalga oshmadi."
                      : "Profil ochilmoqda..."}
                </p>
                {error && (
                  <button
                    type="button"
                    onClick={() => {
                      setError("");
                      setBusy(true);
                      telegramLogin(telegram)
                        .catch((exception) => setError(toApiError(exception).message))
                        .finally(() => setBusy(false));
                    }}
                    className="mt-6 min-h-12 w-full rounded-lg bg-primary font-medium text-white hover:bg-primary/90"
                  >
                    Qayta urinish
                  </button>
                )}
              </div>
            ) : !challenge ? (
              <>
                <div className="mb-7">
                  <div className="mb-6 flex size-12 items-center justify-center rounded-xl bg-blue-50 text-primary">
                    <LockKeyhole size={24} strokeWidth={1.7} />
                  </div>

                  <h2 className="text-3xl font-semibold tracking-tight">
                    Tizimga kirish
                  </h2>

                  <p className="mt-3 text-sm leading-6 text-muted-foreground">
                    Tizimda ro'yxatdan o'tgan telefon raqamingizni kiriting.
                    Raqamingizga SMS orqali tasdiqlash kodi yuboriladi.
                  </p>
                </div>

                <form onSubmit={sendCode} className="space-y-4">
                  <label htmlFor="phone" className="block text-sm font-medium">
                    Telefon raqami
                  </label>

                  <div className="flex h-13 items-center overflow-hidden rounded-lg border focus-within:ring-2 focus-within:ring-primary/30">
                    <span className="flex h-full items-center gap-2 border-r bg-slate-50 px-3 text-sm font-medium text-slate-600">
                      <Phone size={16} />
                      +998
                    </span>
                    <input
                      id="phone"
                      type="tel"
                      inputMode="numeric"
                      autoComplete="tel-national"
                      required
                      placeholder="90 123 45 67"
                      value={phone}
                      onChange={(event) => setPhone(formatPhoneInput(event.target.value))}
                      className="h-full flex-1 px-3 text-lg tracking-wide outline-none"
                    />
                  </div>

                  <button
                    type="submit"
                    disabled={busy || phone.replace(/\D/g, "").length !== 9}
                    className="flex min-h-13 w-full items-center justify-center gap-3 rounded-lg bg-primary px-5 font-medium text-white transition-colors hover:bg-primary/90 disabled:opacity-60"
                  >
                    {busy ? "Yuborilmoqda..." : "Kod olish"}
                    <ArrowRight size={18} className="ml-auto" />
                  </button>
                </form>

                <div className="mt-5 flex items-start gap-3 rounded-lg bg-slate-50 p-4 text-xs leading-5 text-slate-600">
                  <Info size={17} className="mt-0.5 shrink-0" />
                  <p>
                    Kirish huquqi administrator tomonidan ro'yxatga olingan
                    xodimlarga beriladi. Telegram bot ichidagi ilovadan
                    kirganingizda kod talab qilinmaydi.
                  </p>
                </div>
              </>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => {
                    setChallenge(null);
                    setError("");
                    setCode("");
                  }}
                  className="mb-6 flex min-h-11 items-center gap-2 text-sm text-slate-600 hover:text-primary"
                >
                  <ArrowLeft size={17} />
                  Raqamni o'zgartirish
                </button>

                <div className="mb-5 flex size-12 items-center justify-center rounded-xl bg-blue-50 text-primary">
                  <ShieldCheck size={26} />
                </div>

                <h2 className="text-2xl font-semibold">SMS kodni kiriting</h2>

                <p className="mt-3 text-sm leading-6 text-muted-foreground">
                  Agar raqam tizimda ro'yxatdan o'tgan bo'lsa,{" "}
                  <strong className="text-foreground">{challenge.maskedPhone}</strong>{" "}
                  raqamiga tasdiqlash kodi yuborildi.
                </p>

                <form onSubmit={confirmCode} className="mt-6 space-y-4">
                  <label htmlFor="otp" className="block text-sm font-medium">
                    Tasdiqlash kodi
                  </label>

                  <input
                    id="otp"
                    type="text"
                    inputMode="numeric"
                    value={code}
                    autoComplete="one-time-code"
                    autoFocus
                    maxLength={6}
                    required
                    placeholder="000000"
                    onChange={(event) => setCode(event.target.value.replace(/\D/g, ""))}
                    className="h-14 w-full rounded-lg border text-center text-2xl font-semibold tracking-[0.6em]"
                  />

                  <p className="text-xs text-muted-foreground">
                    {expiresLeft > 0
                      ? `Kod ${Math.floor(expiresLeft / 60)}:${String(expiresLeft % 60).padStart(2, "0")} davomida amal qiladi.`
                      : "Kod muddati tugadi. Yangi kod so'rang."}
                  </p>

                  <button
                    type="submit"
                    disabled={busy || code.length !== 6 || expiresLeft === 0}
                    className="min-h-12 w-full rounded-lg bg-primary font-medium text-white hover:bg-primary/90 disabled:opacity-60"
                  >
                    {busy ? "Tekshirilmoqda..." : "Tasdiqlash"}
                  </button>

                  <button
                    type="button"
                    disabled={busy || resendLeft > 0}
                    onClick={() => void sendCode()}
                    className="min-h-11 w-full rounded-lg border text-sm font-medium hover:bg-slate-50 disabled:opacity-60"
                  >
                    {resendLeft > 0 ? `Qayta yuborish (${resendLeft} s)` : "Kodni qayta yuborish"}
                  </button>
                </form>
              </>
            )}

            {error && (
              <div
                role="alert"
                className="mt-5 rounded-lg border border-red-200 bg-red-50 p-4 text-sm leading-6 text-red-800"
              >
                {error}
              </div>
            )}
          </div>
        </div>

        <footer className="text-center text-xs text-slate-500">
          Tuman hokimligi ijro monitoringi tizimi · {new Date().getFullYear()}
        </footer>
      </section>
    </main>
  );
}
