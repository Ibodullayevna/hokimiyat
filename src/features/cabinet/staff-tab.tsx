import { useState } from "react";
import { Pencil, UserMinus, UserPlus, Users } from "lucide-react";

import { api } from "../../shared/api/client";
import { useAction } from "../../shared/api/use-api";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { UserAvatar } from "../../shared/components/data-display/user-avatar";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { OfficeInput } from "../../shared/components/forms/office-input";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import {
  dangerButton,
  ErrorNote,
  Panel,
  primaryButton,
  secondaryButton,
  selectClass,
} from "../../shared/components/layout/panel";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { PERMISSIONS } from "../../shared/constants/permissions";
import { useSessionStore } from "../auth/session.store";
import { useRolesStore } from "../roles/roles.store";
import { refreshReference, type CabinetUnit, type StaffMember } from "./cabinet.types";

interface StaffTabProps {
  staff: StaffMember[];
  mahallas: CabinetUnit[];
  organizations: CabinetUnit[];
  onChanged: () => void;
}

export function StaffTab({ staff, mahallas, organizations, onChanged }: StaffTabProps) {
  const me = useSessionStore((state) => state.user);
  const [dialog, setDialog] = useState<"new" | "attach" | StaffMember | null>(null);
  const [removing, setRemoving] = useState<StaffMember | null>(null);
  const { busy, error, setError, run } = useAction();

  function changed() {
    setDialog(null);
    setRemoving(null);
    onChanged();
    refreshReference();
  }

  return (
    <Panel
      flush
      title="Kabinet xodimlari"
      description="Topshiriqlar faqat shu ro'yxatdagi xodimlarga beriladi."
      actions={
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={() => setDialog("attach")} className={secondaryButton}>
            Mavjud xodimni biriktirish
          </button>
          <button type="button" onClick={() => setDialog("new")} className={primaryButton}>
            <UserPlus size={17} />
            Yangi xodim
          </button>
        </div>
      }
    >
      {!staff.length ? (
        <EmptyState icon={Users} title="Xodim biriktirilmagan" />
      ) : (
        <ul className="divide-y">
          {staff.map((person) => (
            <li key={person.id} className="flex flex-wrap items-center gap-4 px-5 py-4">
              <UserAvatar name={person.full_name} active={person.active} />
              <div className="min-w-0 flex-1 basis-52">
                <p className="text-sm font-semibold">{person.full_name}</p>
                <p className="mt-1 text-xs leading-5 text-muted-foreground">
                  {[person.position, person.mahalla_name, person.organization_name].filter(Boolean).join(", ")}
                </p>
                <p className="text-xs text-muted-foreground">{person.phone}</p>
              </div>
              <OfficeBadge variant="primary">{person.role_name}</OfficeBadge>
              <OfficeBadge variant={person.telegram_id ? "success" : "neutral"}>
                {person.telegram_id ? "Telegram ulangan" : "Telegram ulanmagan"}
              </OfficeBadge>
              {person.id !== me?.id && (
                <div className="flex gap-1">
                  <button
                    type="button"
                    aria-label={`${person.full_name}: tahrirlash`}
                    onClick={() => setDialog(person)}
                    className="flex size-11 items-center justify-center rounded-[14px] text-primary hover:bg-accent"
                  >
                    <Pencil size={17} />
                  </button>
                  <button
                    type="button"
                    aria-label={`${person.full_name}: kabinetdan ajratish`}
                    onClick={() => {
                      setError("");
                      setRemoving(person);
                    }}
                    className="flex size-11 items-center justify-center rounded-[14px] text-[#a33e43] hover:bg-[#f9e7e6]"
                  >
                    <UserMinus size={17} />
                  </button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}

      {dialog && (
        <StaffDialog
          person={typeof dialog === "string" ? undefined : dialog}
          attach={dialog === "attach"}
          mahallas={mahallas}
          organizations={organizations}
          onClose={() => setDialog(null)}
          onSaved={changed}
        />
      )}

      {removing && (
        <OfficeDialog
          title="Kabinetdan ajratish"
          description={removing.full_name}
          onClose={() => setRemoving(null)}
          footer={
            <button
              type="button"
              disabled={busy}
              className={dangerButton}
              onClick={async () => {
                if (await run(() => api.post(`/users/${removing.id}/detach/`))) changed();
              }}
            >
              Ajratish
            </button>
          }
        >
          <p className="text-sm leading-6 text-muted-foreground">
            Xodim o'chirilmaydi, faqat kabinetingizdan chiqariladi. Avvalgi topshiriqlari va arxivi saqlanadi.
          </p>
          <div className="mt-4">
            <ErrorNote text={error} />
          </div>
        </OfficeDialog>
      )}
    </Panel>
  );
}

interface StaffDialogProps {
  person?: StaffMember;
  attach: boolean;
  mahallas: CabinetUnit[];
  organizations: CabinetUnit[];
  onClose: () => void;
  onSaved: () => void;
}

function StaffDialog({ person, attach, mahallas, organizations, onClose, onSaved }: StaffDialogProps) {
  const { roles, catalogue } = useRolesStore();
  const { busy, error, setError, run } = useAction();
  const [draft, setDraft] = useState({
    full_name: person?.full_name ?? "",
    phone: person?.phone ?? "",
    position: person?.position ?? "",
    role: person?.role ?? "EXECUTOR",
    mahalla: person?.mahalla ?? "",
    organization: person?.organization ?? "",
  });
  const set = (values: Partial<typeof draft>) => setDraft((current) => ({ ...current, ...values }));

  // Management, signing and district-wide roles are given by an administrator only (the server checks it).
  const reserved = new Set(
    catalogue.flatMap((group) => group.permissions.filter((item) => item.sensitive).map((item) => item.code)),
  ).add(PERMISSIONS.VIEW_ALL_TASKS);
  const assignable = roles.filter(
    (role) => role.code === person?.role || !role.permissions.some((code) => reserved.has(code)),
  );

  async function save() {
    if (!attach && !draft.full_name.trim()) return setError("F.I.Sh. kiriting.");
    if (!draft.phone.trim()) return setError("Telefon raqamini kiriting.");
    if (!draft.position.trim()) return setError("Lavozimni kiriting.");

    const values = { ...draft, mahalla: draft.mahalla || null, organization: draft.organization || null };
    const saved = await run(() => {
      if (attach) {
        return api.post("/users/attach/", { phone: draft.phone, role: draft.role, position: draft.position });
      }
      if (!person) return api.post("/users/", { ...values, active: false });
      // An unchanged phone is left out: only an administrator may change it after the first login.
      const { phone, ...rest } = values;
      return api.patch(`/users/${person.id}/`, phone === person.phone ? rest : values);
    });
    if (saved) onSaved();
  }

  return (
    <OfficeDialog
      wide
      title={person ? "Xodimni tahrirlash" : attach ? "Mavjud xodimni biriktirish" : "Yangi xodim"}
      description={
        attach
          ? "Tizimda bor, lekin hech bir kabinetga biriktirilmagan xodim telefon raqami orqali topiladi."
          : "Xodim shu telefon raqami orqali tizimga va Telegram botga kiradi."
      }
      onClose={onClose}
      footer={
        <button type="button" disabled={busy} onClick={() => void save()} className={primaryButton}>
          Saqlash
        </button>
      }
    >
      <div className="grid gap-4 sm:grid-cols-2">
        {!attach && (
          <OfficeInput
            label="F.I.Sh."
            required
            value={draft.full_name}
            onChange={(event) => set({ full_name: event.target.value })}
          />
        )}
        <OfficeInput
          label="Telefon raqami"
          type="tel"
          required
          placeholder="+998901234567"
          value={draft.phone}
          onChange={(event) => set({ phone: event.target.value })}
        />
        <OfficeInput
          label="Lavozim"
          required
          value={draft.position}
          onChange={(event) => set({ position: event.target.value })}
        />
        <Field label="Tizimdagi rol">
          <OfficeSelect
            aria-label="Tizimdagi rol"
            value={draft.role}
            onChange={(event) => set({ role: event.target.value })}
            className={selectClass}
          >
            {assignable.map((role) => (
              <option key={role.code} value={role.code}>
                {role.name}
              </option>
            ))}
          </OfficeSelect>
        </Field>
        {!attach && (
          <>
            <Field label="Mahalla">
              <OfficeSelect
                aria-label="Mahalla"
                value={draft.mahalla}
                onChange={(event) => set({ mahalla: event.target.value })}
                className={selectClass}
              >
                <option value="">Biriktirilmagan</option>
                {mahallas.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </OfficeSelect>
            </Field>
            <Field label="Tashkilot">
              <OfficeSelect
                aria-label="Tashkilot"
                value={draft.organization}
                onChange={(event) => set({ organization: event.target.value })}
                className={selectClass}
              >
                <option value="">Biriktirilmagan</option>
                {organizations.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </OfficeSelect>
            </Field>
          </>
        )}
      </div>
      <div className="mt-4">
        <ErrorNote text={error} />
      </div>
    </OfficeDialog>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="space-y-2">
      <p className="text-sm font-medium">{label}</p>
      {children}
    </div>
  );
}
