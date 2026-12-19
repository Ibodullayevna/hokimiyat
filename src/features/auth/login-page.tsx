import { OfficeSelect } from "../../shared/components/forms/office-select";
import { useState } from "react";
import {
  Building2,
  Send,
  ShieldCheck,
  ArrowRight,
  ArrowLeft,
  FileCheck2,
  LockKeyhole,
  Info,
  Globe2,
} from "lucide-react";
import { Navigate } from "react-router-dom";
import {
  ROLES,
  ROLE_LABELS,
  type Role,
} from "../../shared/constants/permissions";
import { demoEnabled, useSessionStore } from "./session.store";

export function LoginPage() {
  const user = useSessionStore((state) => state.user);
  const signInDemo = useSessionStore((state) => state.signInDemo);

  const [role, setRole] = useState<Role>(ROLES.MAYOR);
  const [challenge, setChallenge] = useState(false);
  const [code, setCode] = useState("");
  const [notice, setNotice] = useState("");

  if (user) {
    return <Navigate to="/" replace />;
  }

  function startTelegramLogin() {
    const authUrl = import.meta.env.VITE_TELEGRAM_LOGIN_URL;

    if (!authUrl) {
      setNotice(
        "Telegram Login xizmati backend bilan integratsiya qilingach faollashadi.",
      );
      return;
    }

    const url = new URL(authUrl, window.location.origin);

    if (url.protocol !== "https:" && url.origin !== window.location.origin) {
      setNotice("Autentifikatsiya manzili noto'g'ri sozlangan.");
      return;
    }

    window.location.assign(url.href);
  }

  function openDemo() {
    const isTablet = window.matchMedia(
      "(min-width: 768px) and (max-width: 1279px)",
    ).matches;

    if (role === ROLES.ADMIN || isTablet) {
      setChallenge(true);
      setCode("");
      setNotice("");
      return;
    }

    signInDemo(role);
  }

  function verifyDemoCode() {
    if (!demoEnabled) return;

    if (code !== "123456") {
      setNotice("Namoyish kodi noto'g'ri kiritildi.");
      return;
    }

    signInDemo(role);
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
            {!challenge ? (
              <>
                <div className="mb-7">
                  <div className="mb-6 flex size-12 items-center justify-center rounded-xl bg-blue-50 text-primary">
                    <LockKeyhole size={24} strokeWidth={1.7} />
                  </div>

                  <h2 className="text-3xl font-semibold tracking-tight">
                    Tizimga kirish
                  </h2>

                  <p className="mt-3 text-sm leading-6 text-muted-foreground">
                    Tizimga biriktirilgan Telegram akkauntingiz orqali xizmat
                    kabinetingizga kiring.
                  </p>
                </div>

                <button
                  type="button"
                  onClick={startTelegramLogin}
                  className="flex min-h-13 w-full items-center justify-center gap-3 rounded-lg bg-primary px-5 font-medium text-white transition-colors hover:bg-primary/90"
                >
                  <Send size={20} />
                  Telegram orqali kirish
                  <ArrowRight size={18} className="ml-auto" />
                </button>

                <div className="mt-5 flex items-start gap-3 rounded-lg bg-slate-50 p-4 text-xs leading-5 text-slate-600">
                  <Info size={17} className="mt-0.5 shrink-0" />

                  <p>
                    Kirish huquqi administrator tomonidan tasdiqlangan Telegram
                    akkauntlariga beriladi.
                  </p>
                </div>

                {demoEnabled && (
                  <div className="mt-8 border-t pt-6">
                    <h3 className="font-semibold">Namoyish rejimi</h3>

                    <p className="mt-1 text-xs leading-5 text-muted-foreground">
                      Sinov ma'lumotlari bilan tizim imkoniyatlarini ko'rish
                    </p>

                    <label
                      htmlFor="demo-role"
                      className="mt-4 block text-sm font-medium"
                    >
                      Foydalanuvchi roli
                    </label>

                    <OfficeSelect
                      id="demo-role"
                      value={role}
                      onChange={(event) => setRole(event.target.value as Role)}
                      className="mt-2 min-h-12 w-full rounded-lg border bg-white px-3 text-sm"
                    >
                      {Object.values(ROLES).map((item) => (
                        <option key={item} value={item}>
                          {ROLE_LABELS[item]}
                        </option>
                      ))}
                    </OfficeSelect>

                    <button
                      type="button"
                      onClick={openDemo}
                      className="mt-3 flex min-h-12 w-full items-center justify-center gap-2 rounded-lg border bg-slate-50 px-4 font-medium transition-colors hover:bg-slate-100"
                    >
                      Demo kabinetni ochish
                      <ArrowRight size={17} />
                    </button>
                  </div>
                )}
              </>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => {
                    setChallenge(false);
                    setNotice("");
                    setCode("");
                  }}
                  className="mb-6 flex min-h-11 items-center gap-2 text-sm text-slate-600 hover:text-primary"
                >
                  <ArrowLeft size={17} />
                  Orqaga qaytish
                </button>

                <div className="mb-5 flex size-12 items-center justify-center rounded-xl bg-blue-50 text-primary">
                  <ShieldCheck size={26} />
                </div>

                <h2 className="text-2xl font-semibold">
                  Qo'shimcha tasdiqlash
                </h2>

                <p className="mt-3 text-sm leading-6 text-muted-foreground">
                  Telegram bot orqali yuboriladigan bir martalik tasdiqlash
                  kodi.
                </p>

                <div className="mt-5 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
                  Demo tasdiqlash kodi: <strong>123456</strong>. Haqiqiy
                  Telegram xabari yuborilmagan.
                </div>

                <form
                  onSubmit={(event) => {
                    event.preventDefault();
                    verifyDemoCode();
                  }}
                  className="mt-6 space-y-4"
                >
                  <label htmlFor="otp" className="block text-sm font-medium">
                    Tasdiqlash kodi
                  </label>

                  <input
                    id="otp"
                    type="text"
                    inputMode="numeric"
                    value={code}
                    autoComplete="one-time-code"
                    maxLength={6}
                    required
                    placeholder="000000"
                    onChange={(event) =>
                      setCode(event.target.value.replace(/\D/g, ""))
                    }
                    className="h-14 w-full rounded-lg border text-center text-2xl font-semibold tracking-[0.6em]"
                  />

                  <button
                    type="submit"
                    disabled={code.length !== 6}
                    className="min-h-12 w-full rounded-lg bg-primary font-medium text-white hover:bg-primary/90"
                  >
                    Tasdiqlash
                  </button>
                </form>
              </>
            )}

            {notice && (
              <div
                role="status"
                className="mt-5 rounded-lg border border-blue-100 bg-blue-50 p-4 text-sm leading-6 text-blue-800"
              >
                {notice}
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



