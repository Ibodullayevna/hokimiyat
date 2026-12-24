import { useState } from "react";
import { KeyRound, Pencil, Plus, Save, Trash2, Users } from "lucide-react";

import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { OfficeInput } from "../../shared/components/forms/office-input";
import { PageHeader } from "../../shared/components/layout/page-header";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { PermissionPicker } from "./permission-picker";
import { useRolesStore, type AccessRole, type RoleDraft } from "./roles.store";

const primary =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] bg-primary px-5 text-sm font-medium text-white transition-all hover:bg-primary/90 disabled:opacity-50";

const errorText = (error: unknown) => (error instanceof Error ? error.message : "Xatolik yuz berdi.");

export function RolesPage() {
  const { roles, catalogue } = useRolesStore();
  const [editing, setEditing] = useState<AccessRole | "new" | null>(null);
  const [deleting, setDeleting] = useState<AccessRole | null>(null);

  const labels = new Map(
    catalogue.flatMap((group) => group.permissions.map((item) => [item.code, item.label] as const)),
  );

  return (
    <section className="space-y-5">
      <PageHeader
        title="Rollar va ruxsatlar"
        description="Rolga berilgan ruxsatlar shu roldagi barcha xodimlarga darhol qo'llanadi. Bitta xodimga alohida ruxsatni «Foydalanuvchilar» bo'limida bering."
        actions={
          <button type="button" className={primary} onClick={() => setEditing("new")}>
            <Plus size={18} />
            Yangi rol
          </button>
        }
      />

      <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-3">
        {roles.map((role) => (
          <article key={role.id} className="flex flex-col rounded-[20px] border bg-card p-5">
            <div className="flex items-start gap-3">
              <div className="flex size-11 shrink-0 items-center justify-center rounded-[14px] bg-accent text-primary">
                <KeyRound size={20} strokeWidth={1.7} />
              </div>

              <div className="min-w-0 flex-1">
                <h2 className="break-words font-semibold">{role.name}</h2>
                <p className="mt-1 text-xs leading-5 text-muted-foreground">{role.description || "Izoh kiritilmagan"}</p>
              </div>

              {role.isSystem && <OfficeBadge>Tizim roli</OfficeBadge>}
            </div>

            <div className="mt-4 flex flex-wrap gap-1.5">
              {role.permissions.slice(0, 5).map((code) => (
                <OfficeBadge key={code} variant="primary">
                  {labels.get(code) ?? code}
                </OfficeBadge>
              ))}
              {role.permissions.length > 5 && <OfficeBadge>yana {role.permissions.length - 5} ta</OfficeBadge>}
              {!role.permissions.length && <OfficeBadge variant="warning">Ruxsat berilmagan</OfficeBadge>}
            </div>

            <div className="mt-auto flex items-center gap-2 pt-5">
              <p className="mr-auto inline-flex items-center gap-1.5 text-xs text-muted-foreground">
                <Users size={15} />
                {role.usersCount} ta xodim
              </p>

              {!role.isSystem && (
                <button
                  type="button"
                  aria-label={`${role.name} rolini o'chirish`}
                  onClick={() => setDeleting(role)}
                  className="flex size-11 items-center justify-center rounded-[14px] border text-destructive transition-colors hover:bg-[#f9e7e6]"
                >
                  <Trash2 size={17} />
                </button>
              )}

              <button
                type="button"
                aria-label={`${role.name} rolini tahrirlash`}
                onClick={() => setEditing(role)}
                className="inline-flex min-h-11 items-center gap-2 rounded-[14px] border px-4 text-sm font-medium text-primary transition-colors hover:bg-accent"
              >
                <Pencil size={16} />
                Tahrirlash
              </button>
            </div>
          </article>
        ))}
      </div>

      {editing && <RoleDialog role={editing === "new" ? undefined : editing} onClose={() => setEditing(null)} />}
      {deleting && <DeleteRoleDialog role={deleting} onClose={() => setDeleting(null)} />}
    </section>
  );
}

function RoleDialog({ role, onClose }: { role?: AccessRole; onClose: () => void }) {
  const saveRole = useRolesStore((state) => state.saveRole);
  const [draft, setDraft] = useState<RoleDraft>({
    id: role?.id,
    name: role?.name ?? "",
    description: role?.description ?? "",
    permissions: role?.permissions ?? [],
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true);
    try {
      await saveRole(draft);
      onClose();
    } catch (exception) {
      setError(errorText(exception));
      setBusy(false);
    }
  }

  return (
    <OfficeDialog
      wide
      title={role ? "Rolni tahrirlash" : "Yangi rol"}
      description={
        role?.usersCount ? `O'zgarishlar shu roldagi ${role.usersCount} ta xodimga darhol ta'sir qiladi.` : undefined
      }
      onClose={onClose}
      footer={
        <>
          {error && (
            <p role="alert" className="mr-auto self-center text-sm text-destructive">
              {error}
            </p>
          )}
          <button type="button" onClick={onClose} className="min-h-11 rounded-[14px] border px-5 text-sm font-medium">
            Bekor qilish
          </button>
          <button type="button" disabled={busy} onClick={() => void submit()} className={primary}>
            <Save size={17} />
            Saqlash
          </button>
        </>
      }
    >
      <div className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <OfficeInput
            label="Rol nomi"
            required
            maxLength={100}
            value={draft.name}
            placeholder="Masalan: Bo'lim boshlig'i"
            onChange={(event) => setDraft({ ...draft, name: event.target.value })}
          />
          <OfficeInput
            label="Izoh"
            maxLength={255}
            value={draft.description}
            placeholder="Bu rol nima uchun kerak"
            onChange={(event) => setDraft({ ...draft, description: event.target.value })}
          />
        </div>

        <PermissionPicker
          roleCode={role?.code}
          value={draft.permissions}
          onChange={(permissions) => setDraft({ ...draft, permissions })}
        />
      </div>
    </OfficeDialog>
  );
}

function DeleteRoleDialog({ role, onClose }: { role: AccessRole; onClose: () => void }) {
  const deleteRole = useRolesStore((state) => state.deleteRole);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  return (
    <OfficeDialog
      title="Rolni o'chirish"
      onClose={onClose}
      footer={
        <>
          <button type="button" onClick={onClose} className="min-h-11 rounded-[14px] border px-5 text-sm font-medium">
            Bekor qilish
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={async () => {
              setBusy(true);
              try {
                await deleteRole(role.id);
                onClose();
              } catch (exception) {
                setError(errorText(exception));
                setBusy(false);
              }
            }}
            className="min-h-11 rounded-[14px] bg-destructive px-5 text-sm font-medium text-white disabled:opacity-50"
          >
            O'chirish
          </button>
        </>
      }
    >
      <p className="text-sm leading-6">
        <span className="font-semibold">{role.name}</span> roli butunlay o'chiriladi. Rol xodimlarga berilgan bo'lsa,
        avval ularga boshqa rol tanlang.
      </p>
      {error && (
        <p role="alert" className="mt-4 text-sm text-destructive">
          {error}
        </p>
      )}
    </OfficeDialog>
  );
}
