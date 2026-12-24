import { useCallback, useEffect, useState } from "react";
import { LoaderCircle, Network, Pencil, Plus, Save, Trash2 } from "lucide-react";

import { api, fetchAll, toApiError } from "../../shared/api/client";
import { loadReference } from "../../shared/api/reference";
import { PERMISSIONS } from "../../shared/constants/permissions";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { SearchInput } from "../../shared/components/filters/search-input";
import { OfficeInput } from "../../shared/components/forms/office-input";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { PageHeader } from "../../shared/components/layout/page-header";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { useAdministrationStore } from "../administration/stores/administration.store";
import { employeeHasAny } from "../roles/roles.store";

interface DirectionRow {
  id: string;
  code: string;
  name: string;
  deputy: string | null;
  deputy_name: string | null;
  employees_count: number;
  groups_count: number;
  tasks_count: number;
}

const primary =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] bg-primary px-5 text-sm font-medium text-white transition-all hover:bg-primary/90 disabled:opacity-50";

export function DirectionsPage() {
  const [rows, setRows] = useState<DirectionRow[] | null>(null);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [editing, setEditing] = useState<DirectionRow | "new" | null>(null);
  const [deleting, setDeleting] = useState<DirectionRow | null>(null);

  const load = useCallback(
    () =>
      fetchAll<DirectionRow>("/directions/")
        .then((items) => {
          setRows(items);
          setError("");
        })
        .catch((exception: unknown) => setError(toApiError(exception).message)),
    [],
  );

  useEffect(() => {
    void load();
  }, [load]);

  /** Other pages read directions and employees from shared lists: refresh those too. */
  async function changed() {
    await Promise.all([
      load(),
      loadReference(true).catch(() => undefined),
      useAdministrationStore.getState().load({ employees: true }).catch(() => undefined),
    ]);
  }

  const query = search.trim().toLowerCase();
  const visible = (rows ?? []).filter((row) => `${row.name} ${row.deputy_name ?? ""}`.toLowerCase().includes(query));

  return (
    <section className="space-y-5">
      <PageHeader
        title="Yo'nalishlar"
        description="Hokimiyat ish yo'nalishlari va ularning rahbarlari."
        actions={
          <button type="button" className={primary} onClick={() => setEditing("new")}>
            <Plus size={18} />
            Yo'nalish qo'shish
          </button>
        }
      />

      <div className="overflow-hidden rounded-[20px] border bg-card">
        <div className="border-b p-4">
          <SearchInput value={search} onChange={setSearch} placeholder="Yo'nalish yoki rahbar..." className="w-full" />
        </div>

        {error && (
          <p role="alert" className="p-5 text-sm text-destructive">
            {error}
          </p>
        )}

        {!rows && !error && (
          <div role="status" aria-label="Yuklanmoqda" className="flex justify-center p-12">
            <LoaderCircle className="animate-spin text-primary" />
          </div>
        )}

        {rows && !visible.length && (
          <EmptyState icon={Network} title={query ? "Yo'nalish topilmadi" : "Yo'nalishlar hali qo'shilmagan"} />
        )}

        {visible.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead className="border-b bg-muted/70 text-xs text-muted-foreground">
                <tr>
                  {["Yo'nalish", "Rahbar", "Xodimlar", "Guruhlar", "Topshiriqlar", "Amallar"].map((label) => (
                    <th key={label} className="px-5 py-4 font-medium">
                      {label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y">
                {visible.map((row) => (
                  <tr key={row.id} className="transition-colors hover:bg-accent/30">
                    <td className="px-5 py-4 font-semibold">{row.name}</td>
                    <td className="px-5 py-4 text-muted-foreground">{row.deputy_name ?? "Belgilanmagan"}</td>
                    <td className="px-5 py-4 tabular-nums">{row.employees_count}</td>
                    <td className="px-5 py-4 tabular-nums">{row.groups_count}</td>
                    <td className="px-5 py-4 tabular-nums">{row.tasks_count}</td>
                    <td className="px-5 py-4">
                      <div className="flex gap-2">
                        <button
                          type="button"
                          aria-label={`${row.name} yo'nalishini tahrirlash`}
                          onClick={() => setEditing(row)}
                          className="flex size-11 items-center justify-center rounded-[14px] border text-primary transition-colors hover:bg-accent"
                        >
                          <Pencil size={17} />
                        </button>
                        <button
                          type="button"
                          aria-label={`${row.name} yo'nalishini o'chirish`}
                          onClick={() => setDeleting(row)}
                          className="flex size-11 items-center justify-center rounded-[14px] border text-destructive transition-colors hover:bg-[#f9e7e6]"
                        >
                          <Trash2 size={17} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {editing && (
        <DirectionDialog
          direction={editing === "new" ? undefined : editing}
          onClose={() => setEditing(null)}
          onSaved={changed}
        />
      )}
      {deleting && <DeleteDialog direction={deleting} onClose={() => setDeleting(null)} onDeleted={changed} />}
    </section>
  );
}

function DirectionDialog({
  direction,
  onClose,
  onSaved,
}: {
  direction?: DirectionRow;
  onClose: () => void;
  onSaved: () => Promise<void>;
}) {
  const employees = useAdministrationStore((state) => state.employees);
  const [name, setName] = useState(direction?.name ?? "");
  const [deputy, setDeputy] = useState(direction?.deputy ?? "");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  // The same rule as on the server: may sign first and works in this direction (or sees all).
  const candidates = employees.filter(
    (item) =>
      item.id === direction?.deputy ||
      (!item.blocked &&
        employeeHasAny(item, [PERMISSIONS.FIRST_SIGN]) &&
        (!item.directionId ||
          item.directionId === direction?.id ||
          employeeHasAny(item, [PERMISSIONS.VIEW_ALL_TASKS]))),
  );

  async function submit() {
    if (!name.trim()) {
      setError("Yo'nalish nomini kiriting.");
      return;
    }
    setBusy(true);
    try {
      const body = { name: name.trim(), deputy: deputy || null };
      if (direction) await api.patch(`/directions/${direction.id}/`, body);
      else await api.post("/directions/", body);
      await onSaved();
      onClose();
    } catch (exception) {
      setError(toApiError(exception).message);
      setBusy(false);
    }
  }

  return (
    <OfficeDialog
      title={direction ? "Yo'nalishni tahrirlash" : "Yangi yo'nalish"}
      onClose={onClose}
      footer={
        <>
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
        <OfficeInput
          label="Yo'nalish nomi"
          required
          maxLength={255}
          value={name}
          placeholder="Masalan: Qurilish va kommunikatsiya"
          onChange={(event) => setName(event.target.value)}
        />

        <div className="space-y-2">
          <label htmlFor="direction-deputy" className="block text-sm font-medium">
            Rahbar
          </label>
          <OfficeSelect
            id="direction-deputy"
            value={deputy}
            onChange={(event) => setDeputy(event.target.value)}
            className="min-h-11 w-full rounded-[14px] border bg-card px-3 text-sm"
          >
            <option value="">Belgilanmagan</option>
            {candidates.map((item) => (
              <option key={item.id} value={item.id}>
                {item.fullName}
              </option>
            ))}
          </OfficeSelect>
          <p className="text-xs leading-5 text-muted-foreground">
            Birinchi imzo ruxsati bor va boshqa yo'nalishga biriktirilmagan xodimlar ko'rsatiladi.
          </p>
        </div>

        {error && (
          <p role="alert" className="rounded-[14px] bg-[#f9e7e6] p-4 text-sm text-destructive">
            {error}
          </p>
        )}
      </div>
    </OfficeDialog>
  );
}

function DeleteDialog({
  direction,
  onClose,
  onDeleted,
}: {
  direction: DirectionRow;
  onClose: () => void;
  onDeleted: () => Promise<void>;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const inUse = direction.tasks_count > 0;

  return (
    <OfficeDialog
      title="Yo'nalishni o'chirish"
      onClose={onClose}
      footer={
        <>
          <button type="button" onClick={onClose} className="min-h-11 rounded-[14px] border px-5 text-sm font-medium">
            {inUse ? "Yopish" : "Bekor qilish"}
          </button>
          {!inUse && (
            <button
              type="button"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                try {
                  await api.delete(`/directions/${direction.id}/`);
                  await onDeleted();
                  onClose();
                } catch (exception) {
                  setError(toApiError(exception).message);
                  setBusy(false);
                }
              }}
              className="min-h-11 rounded-[14px] bg-destructive px-5 text-sm font-medium text-white disabled:opacity-50"
            >
              O'chirish
            </button>
          )}
        </>
      }
    >
      <p className="text-sm leading-6">
        {inUse ? (
          <>
            <span className="font-semibold">{direction.name}</span> yo'nalishida {direction.tasks_count} ta topshiriq bor,
            shuning uchun uni o'chirib bo'lmaydi.
          </>
        ) : (
          <>
            <span className="font-semibold">{direction.name}</span> butunlay o'chiriladi.
            {direction.employees_count + direction.groups_count > 0 &&
              ` ${direction.employees_count} ta xodim va ${direction.groups_count} ta Telegram guruh yo'nalishsiz qoladi.`}
          </>
        )}
      </p>
      {error && (
        <p role="alert" className="mt-4 text-sm text-destructive">
          {error}
        </p>
      )}
    </OfficeDialog>
  );
}
