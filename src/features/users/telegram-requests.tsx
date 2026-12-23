import { useState } from "react";

import { Check, X, ShieldCheck, ShieldAlert, Send } from "lucide-react";

import {
  useRegistrationStore,
  type TelegramRequest,
} from "./registration.store";

import { useAdministrationStore } from "../administration/stores/administration.store";
import { formatDate } from "../tasks/task.constants";

import { UserAvatar } from "../../shared/components/data-display/user-avatar";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { EmptyState } from "../../shared/components/feedback/empty-state";

export function TelegramRequests() {
  const { requests, approve, reject } = useRegistrationStore();

  const employees = useAdministrationStore((state) => state.employees);

  const [selected, setSelected] = useState<TelegramRequest | null>(null);

  const [action, setAction] = useState<"approve" | "reject">("approve");

  const [error, setError] = useState("");

  const matched = selected
    ? employees.find((employee) => employee.phone === selected.phone)
    : undefined;

  async function confirm() {
    if (!selected) return;

    try {
      if (action === "approve") {
        if (!matched) {
          throw new Error("Telefon raqami mos kelmadi.");
        }

        await approve(selected.id, matched.id);
      } else {
        await reject(selected.id);
      }

      setSelected(null);
    } catch (error) {
      setError(error instanceof Error ? error.message : "Xatolik.");
    }
  }

  if (!requests.length) {
    return <EmptyState icon={Send} title="Telegram arizalari mavjud emas" />;
  }

  return (
    <div className="space-y-4 p-5">
      <div className="flex items-start gap-3 rounded-[16px] bg-[#e8f0f7] p-4">
        <Send size={20} className="mt-0.5 shrink-0 text-[#397ba9]" />

        <div>
          <p className="text-sm font-semibold text-[#315e85]">
            Telegram orqali ro'yxatdan o'tish
          </p>

          <p className="mt-1 text-xs leading-5 text-[#56738b]">
            Faqat xodimlar bazasidagi telefon raqamiga mos kelgan arizalar
            tasdiqlanadi.
          </p>
        </div>
      </div>

      {requests.map((request) => {
        const employee = employees.find((item) => item.phone === request.phone);

        const valid = Boolean(
          employee && !employee.telegramId && request.status === "PENDING",
        );

        return (
          <article
            key={request.id}
            className="grid items-center gap-5 rounded-[20px] border bg-card p-5 transition-all hover:border-primary/25 lg:grid-cols-[1.1fr_1fr_auto]"
          >
            <div className="flex min-w-0 items-center gap-4">
              <UserAvatar name={request.fullName} />

              <div>
                <p className="text-sm font-semibold">{request.fullName}</p>

                <p className="mt-1 text-sm text-muted-foreground">
                  {request.phone}
                </p>

                <p className="mt-1 text-xs text-muted-foreground">
                  {formatDate(request.createdAt)}
                </p>
              </div>
            </div>

            <div>
              {request.status === "PENDING" ? (
                <>
                  <div
                    className={`flex items-center gap-2 text-sm font-medium ${
                      valid ? "text-primary" : "text-[#a16b32]"
                    }`}
                  >
                    {valid ? (
                      <ShieldCheck size={18} />
                    ) : (
                      <ShieldAlert size={18} />
                    )}

                    {valid
                      ? "Telefon raqami mos"
                      : employee?.telegramId
                        ? "Akkaunt avval biriktirilgan"
                        : "Telefon raqami topilmadi"}
                  </div>

                  <p className="mt-2 text-xs text-muted-foreground">
                    {employee?.fullName ?? "Xodimlar bazasida mavjud emas"}
                  </p>
                </>
              ) : (
                <OfficeBadge
                  dot
                  variant={request.status === "APPROVED" ? "success" : "danger"}
                >
                  {request.status === "APPROVED"
                    ? "Tasdiqlangan"
                    : "Rad etilgan"}
                </OfficeBadge>
              )}
            </div>

            {request.status === "PENDING" && (
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => {
                    setError("");
                    setAction("reject");
                    setSelected(request);
                  }}
                  className="inline-flex min-h-11 items-center gap-2 rounded-[14px] border border-[#e7c6c2] px-4 text-sm font-medium text-destructive hover:bg-[#f9e7e6]"
                >
                  <X size={17} />
                  Rad etish
                </button>

                <button
                  disabled={!valid}
                  onClick={() => {
                    setError("");
                    setAction("approve");
                    setSelected(request);
                  }}
                  className="inline-flex min-h-11 items-center gap-2 rounded-[14px] bg-primary px-4 text-sm font-medium text-white hover:bg-primary/90 disabled:opacity-35"
                >
                  <Check size={17} />
                  Tasdiqlash
                </button>
              </div>
            )}
          </article>
        );
      })}

      {selected && (
        <OfficeDialog
          title={
            action === "approve"
              ? "Telegram akkauntini biriktirish"
              : "Arizani rad etish"
          }
          onClose={() => setSelected(null)}
          footer={
            <>
              <button
                onClick={() => setSelected(null)}
                className="min-h-11 rounded-lg border px-5 text-sm"
              >
                Bekor qilish
              </button>

              <button
                onClick={confirm}
                className={`min-h-11 rounded-lg px-5 text-sm font-medium text-white ${
                  action === "approve" ? "bg-primary" : "bg-destructive"
                }`}
              >
                {action === "approve" ? "Tasdiqlash" : "Rad etish"}
              </button>
            </>
          }
        >
          <div className="space-y-4">
            <div className="flex items-center gap-4 rounded-[18px] bg-muted p-4">
              <UserAvatar name={selected.fullName} />

              <div>
                <p className="font-semibold">{selected.fullName}</p>

                <p className="mt-1 text-sm text-muted-foreground">
                  {selected.phone}
                </p>
              </div>
            </div>

            <div className="space-y-3 rounded-[16px] border p-4 text-sm">
              <div className="flex justify-between gap-3">
                <span className="text-muted-foreground">Telegram ID</span>
                <span>{selected.telegramId}</span>
              </div>

              <div className="flex justify-between gap-3">
                <span className="text-muted-foreground">Bazadagi xodim</span>
                <span>{matched?.fullName ?? "—"}</span>
              </div>

              <div className="flex justify-between gap-3">
                <span className="text-muted-foreground">Lavozim</span>
                <span>{matched?.position ?? "—"}</span>
              </div>

              {action === "approve" && matched && !matched.active && (
                <div className="flex justify-between gap-3">
                  <span className="text-muted-foreground">Tizimga kirish</span>
                  <span>
                    {matched.blocked ? "Bloklangan" : "Hali kirmagan"}, tasdiqlansa faollashadi
                  </span>
                </div>
              )}
            </div>

            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
          </div>
        </OfficeDialog>
      )}
    </div>
  );
}
