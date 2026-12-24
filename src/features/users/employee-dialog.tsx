import { useState } from "react";
import { Save } from "lucide-react";

import { useAdministrationStore } from "../administration/stores/administration.store";
import type { ManagedEmployee } from "../administration/types/administration.types";

import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import { useSessionStore } from "../auth/session.store";
import { PermissionPicker } from "../roles/permission-picker";
import { employeePermissions, useRoleName, useRolesStore } from "../roles/roles.store";

import { directions, organizations } from "../../shared/api/reference";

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
      extraPermissions: [],
      deniedPermissions: [],
      telegramId: "",
      directionId: "",
      mahallaId: "",
      organizationId: "",
      active: false,
      blocked: false,
    },
  );

  const [error, setError] = useState("");
  const [showPermissions, setShowPermissions] = useState(
    Boolean(employee && employee.extraPermissions.length + employee.deniedPermissions.length),
  );

  const user = useSessionStore((state) => state.user);
  const { roles, catalogue } = useRolesStore();
  const roleName = useRoleName();

  const managesRoles = Boolean(user && hasPermission(user, PERMISSIONS.MANAGE_ROLES));
  const isSelf = user?.id === draft.id;

  const sensitive = new Set(
    catalogue.flatMap((group) => group.permissions.filter((item) => item.sensitive).map((item) => item.code)),
  );
  // Roles with management or signing rights may only be assigned by a role manager.
  const assignable = roles.filter(
    (role) =>
      role.code === draft.role || managesRoles || !role.permissions.some((code) => sensitive.has(code)),
  );

  const rolePermissions = roles.find((role) => role.code === draft.role)?.permissions ?? [];
  const permissions = employeePermissions(draft, roles);
  const needsDirection =
    !permissions.includes(PERMISSIONS.VIEW_ALL_TASKS) &&
    (permissions.includes(PERMISSIONS.VIEW_DIRECTION_TASKS) || permissions.includes(PERMISSIONS.ACCEPT_TASK));

  function setPermissions(selected: string[]) {
    update({
      extraPermissions: selected.filter((code) => !rolePermissions.includes(code)),
      deniedPermissions: rolePermissions.filter((code) => !selected.includes(code)),
    });
  }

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
        needsDirection &&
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
              {roleName(draft.role)}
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
              disabled={isSelf}
              onChange={(event) => {
                const role = event.target.value;
                const next = roles.find((item) => item.code === role)?.permissions ?? [];

                // Personal changes stay only where they still differ from the new role.
                update({
                  role,
                  extraPermissions: draft.extraPermissions.filter((code) => !next.includes(code)),
                  deniedPermissions: draft.deniedPermissions.filter((code) => next.includes(code)),
                });
              }}
              className={selectStyle}
            >
              {assignable.map((role) => (
                <option key={role.code} value={role.code}>
                  {role.name}
                </option>
              ))}
            </OfficeSelect>
          </div>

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
                <option value="">{needsDirection ? "Yo'nalishni tanlang" : "Biriktirilmagan"}</option>

                {directions.map((item) => (
                  <option value={item.id} key={item.id}>
                    {item.name}
                  </option>
                ))}
              </OfficeSelect>
            </div>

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

            <div className="space-y-2">
              <label
                htmlFor="employee-organization"
                className="block text-sm font-medium"
              >
                Tashkilot
              </label>

              <OfficeSelect
                id="employee-organization"
                value={draft.organizationId}
                onChange={(event) =>
                  update({ organizationId: event.target.value })
                }
                className={selectStyle}
              >
                <option value="">Biriktirilmagan</option>

                {organizations.map((item) => (
                  <option value={item.id} key={item.id}>
                    {item.name}
                  </option>
                ))}
              </OfficeSelect>
            </div>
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

        {managesRoles && !isSelf && (
          <section className="rounded-[18px] border p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="min-w-0 flex-1">
                <h3 className="text-sm font-semibold">Shaxsiy ruxsatlar</h3>
                <p className="mt-1 text-xs leading-5 text-muted-foreground">
                  Roli o'zgarmagan holda shu xodimga qo'shimcha ruxsat bering yoki borini olib qo'ying.
                  {draft.extraPermissions.length > 0 && ` Qo'shilgan: ${draft.extraPermissions.length}.`}
                  {draft.deniedPermissions.length > 0 && ` Olib qo'yilgan: ${draft.deniedPermissions.length}.`}
                </p>
              </div>

              <button
                type="button"
                aria-expanded={showPermissions}
                onClick={() => setShowPermissions((value) => !value)}
                className="min-h-11 rounded-[14px] border px-4 text-sm font-medium text-primary hover:bg-accent"
              >
                {showPermissions ? "Yashirish" : "Sozlash"}
              </button>
            </div>

            {showPermissions && (
              <div className="mt-4">
                <PermissionPicker value={permissions} base={rolePermissions} onChange={setPermissions} />
              </div>
            )}
          </section>
        )}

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
