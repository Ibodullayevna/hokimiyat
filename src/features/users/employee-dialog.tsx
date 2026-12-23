import { useState } from "react";
import { Save } from "lucide-react";

import { useAdministrationStore } from "../administration/stores/administration.store";
import type { ManagedEmployee } from "../administration/types/administration.types";

import {
  ROLE_LABELS,
  type Role,
} from "../../shared/constants/permissions";

import { directions } from "../../shared/api/reference";

import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { OfficeInput } from "../../shared/components/forms/office-input";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { UserAvatar } from "../../shared/components/data-display/user-avatar";

import {
  ACCESS_HINTS,
  ACCESS_LABELS,
  employeeAccess,
  type EmployeeAccess,
} from "./employee-access";

interface EmployeeDialogProps {
  employee?: ManagedEmployee;
  onClose: () => void;
}

export function EmployeeDialog({
  employee,
  onClose,
}: EmployeeDialogProps) {
  const { mahallas, saveEmployee } = useAdministrationStore();

  const [draft, setDraft] = useState<ManagedEmployee>(() =>
    employee ?? {
      id: crypto.randomUUID(),
      fullName: "",
      phone: "",
      position: "",
      role: "EXECUTOR",
      telegramId: "",
      directionId: "",
      mahallaId: "",
      active: false,
      blocked: false,
    },
  );

  const [error, setError] = useState("");

  const update = (values: Partial<ManagedEmployee>) =>
    setDraft((current) => ({ ...current, ...values }));

  async function submit() {
    try {
      if (!draft.fullName.trim() || !draft.position.trim()) {
        throw new Error("F.I.Sh. va lavozimni kiriting.");
      }

      if (!employee && !draft.phone) {
        throw new Error("Telefon raqamini kiriting.");
      }

      if (
        ["DEPUTY", "EXECUTOR"].includes(draft.role) &&
        !draft.directionId
      ) {
        throw new Error("Yo'nalishni tanlang.");
      }

      if (draft.active && !draft.phone) {
        throw new Error("Faol xodim uchun telefon raqami majburiy (SMS orqali kirish).");
      }

      await saveEmployee({
        ...draft,
        fullName: draft.fullName.trim(),
        position: draft.position.trim(),
      });

      onClose();
    } catch (error) {
      setError(
        error instanceof Error ? error.message : "Xatolik yuz berdi.",
      );
    }
  }

  const selectStyle =
    "min-h-11 w-full rounded-[14px] border bg-card px-3 text-sm";

  return (
    <OfficeDialog
      wide
      title={employee ? "Xodimni tahrirlash" : "Yangi xodim"}
      description="Xodim ma'lumotlari va tizimdagi vakolatlari."
      onClose={onClose}
      footer={
        <>
          <button
            onClick={onClose}
            className="min-h-11 rounded-lg border px-5 text-sm font-medium hover:bg-muted"
          >
            Bekor qilish
          </button>

          <button
            onClick={submit}
            className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-primary px-5 text-sm font-medium text-white hover:bg-primary/90"
          >
            <Save size={17} />
            Saqlash
          </button>
        </>
      }
    >
      <div className="space-y-5">
        <div className="flex items-center gap-4 rounded-[18px] bg-muted p-4">
          <UserAvatar
            name={draft.fullName || "Yangi xodim"}
            size="lg"
            active={draft.active}
          />

          <div>
            <p className="font-semibold">
              {draft.fullName || "Yangi xodim"}
            </p>

            <p className="mt-1 text-sm text-muted-foreground">
              {ROLE_LABELS[draft.role]}
            </p>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <OfficeInput
            label="F.I.Sh."
            required
            value={draft.fullName}
            placeholder="Familiya va ism"
            onChange={(event) =>
              update({ fullName: event.target.value })
            }
          />

          <OfficeInput
            label="Telefon raqami"
            type="tel"
            value={draft.phone}
            placeholder="+998901234567"
            disabled={Boolean(employee?.telegramId)}
            onChange={(event) =>
              update({ phone: event.target.value })
            }
          />

          <OfficeInput
            label="Lavozim"
            required
            value={draft.position}
            placeholder="Lavozimni kiriting"
            onChange={(event) =>
              update({ position: event.target.value })
            }
          />

          <div className="space-y-2">
            <label
              htmlFor="employee-role"
              className="block text-sm font-medium"
            >
              Tizimdagi rol
            </label>

            <OfficeSelect
              id="employee-role"
              value={draft.role}
              onChange={(event) => {
                const role = event.target.value as Role;

                update({
                  role,
                  directionId:
                    ["EXECUTOR", "DEPUTY"].includes(role)
                      ? draft.directionId
                      : "",
                  mahallaId:
                    role === "EXECUTOR" ? draft.mahallaId : "",
                });
              }}
              className={selectStyle}
            >
              {Object.entries(ROLE_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </OfficeSelect>
          </div>

          {["EXECUTOR", "DEPUTY"].includes(draft.role) && (
            <div className="space-y-2">
              <label
                htmlFor="employee-direction"
                className="block text-sm font-medium"
              >
                Yo'nalish
              </label>

              <OfficeSelect
                id="employee-direction"
                value={draft.directionId}
                onChange={(event) =>
                  update({ directionId: event.target.value })
                }
                className={selectStyle}
              >
                <option value="">Yo'nalishni tanlang</option>

                {directions.map((item) => (
                  <option value={item.id} key={item.id}>
                    {item.name}
                  </option>
                ))}
              </OfficeSelect>
            </div>
          )}

          {draft.role === "EXECUTOR" && (
            <div className="space-y-2">
              <label
                htmlFor="employee-mahalla"
                className="block text-sm font-medium"
              >
                Mahalla
              </label>

              <OfficeSelect
                id="employee-mahalla"
                value={draft.mahallaId}
                onChange={(event) =>
                  update({ mahallaId: event.target.value })
                }
                className={selectStyle}
              >
                <option value="">Biriktirilmagan</option>

                {mahallas
                  .filter((item) => item.active)
                  .map((item) => (
                    <option value={item.id} key={item.id}>
                      {item.name}
                    </option>
                  ))}
              </OfficeSelect>
            </div>
          )}
        </div>

        <div className="space-y-2">
          <label htmlFor="employee-access" className="block text-sm font-medium">
            Tizimga kirish
          </label>

          <OfficeSelect
            id="employee-access"
            value={employeeAccess(draft)}
            onChange={(event) => {
              const access = event.target.value as EmployeeAccess;

              update({
                active: access === "ACTIVE",
                blocked: access === "BLOCKED",
              });
            }}
            className={selectStyle}
          >
            {Object.entries(ACCESS_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </OfficeSelect>

          <p className="text-xs text-muted-foreground">
            {ACCESS_HINTS[employeeAccess(draft)]}
          </p>
        </div>

        {error && (
          <p
            role="alert"
            className="rounded-[14px] bg-[#f9e7e6] p-4 text-sm text-destructive"
          >
            {error}
          </p>
        )}
      </div>
    </OfficeDialog>
  );
}
