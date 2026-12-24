import { useState } from "react";
import { Building2, Link2Off, MapPin, Pencil, Plus } from "lucide-react";

import { api } from "../../shared/api/client";
import { useAction, useApi } from "../../shared/api/use-api";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { SearchInput } from "../../shared/components/filters/search-input";
import { ErrorNote, Panel, primaryButton, secondaryButton } from "../../shared/components/layout/panel";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { UnitDialog } from "../organizations/unit-dialog";
import { refreshReference, type CabinetUnit, type StaffMember } from "./cabinet.types";

interface UnitsTabProps {
  kind: "mahalla" | "organization";
  units: CabinetUnit[];
  staff: StaffMember[];
  onChanged: () => void;
}

const TEXT = {
  mahalla: { url: "/mahallas/", title: "Mahallalar", one: "mahalla", icon: MapPin, person: "Mahalla raisi" },
  organization: { url: "/organizations/", title: "Tashkilotlar", one: "tashkilot", icon: Building2, person: "Rahbar" },
};

export function UnitsTab({ kind, units, staff, onChanged }: UnitsTabProps) {
  const text = TEXT[kind];
  const [dialog, setDialog] = useState<"new" | "attach" | CabinetUnit | null>(null);
  const { busy, error, run } = useAction();

  function changed() {
    setDialog(null);
    onChanged();
    refreshReference();
  }

  return (
    <Panel
      flush
      title={text.title}
      description="Umumiy topshiriq har bir mas'ulga alohida yaratiladi, shuning uchun mas'ulni belgilang."
      actions={
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={() => setDialog("attach")} className={secondaryButton}>
            Ro'yxatdan biriktirish
          </button>
          <button type="button" onClick={() => setDialog("new")} className={primaryButton}>
            <Plus size={17} />
            Yangi {text.one}
          </button>
        </div>
      }
    >
      {error && (
        <div className="p-4">
          <ErrorNote text={error} />
        </div>
      )}
      {!units.length ? (
        <EmptyState icon={text.icon} title={`Hali ${text.one} biriktirilmagan`} />
      ) : (
        <ul className="divide-y">
          {units.map((unit) => {
            const person = kind === "mahalla" ? unit.manager_name : unit.head_name;
            return (
              <li key={unit.id} className="flex flex-wrap items-center gap-4 px-5 py-4">
                <div className="min-w-0 flex-1 basis-48">
                  <p className="text-sm font-semibold">{unit.name}</p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {person ? `${text.person}: ${person}` : "Mas'ul belgilanmagan"}
                  </p>
                </div>
                {!person && <OfficeBadge variant="warning">Mas'ul kerak</OfficeBadge>}
                <div className="flex gap-1">
                  <button
                    type="button"
                    aria-label={`${unit.name}: tahrirlash`}
                    onClick={() => setDialog(unit)}
                    className="flex size-11 items-center justify-center rounded-[14px] text-primary hover:bg-accent"
                  >
                    <Pencil size={17} />
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    aria-label={`${unit.name}: kabinetdan ajratish`}
                    title="Kabinetdan ajratish"
                    onClick={async () => {
                      if (await run(() => api.post(`${text.url}${unit.id}/detach/`))) changed();
                    }}
                    className="flex size-11 items-center justify-center rounded-[14px] text-[#a33e43] hover:bg-[#f9e7e6]"
                  >
                    <Link2Off size={17} />
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      {dialog === "attach" && (
        <AttachDialog url={text.url} title={`${text.title}ni biriktirish`} onClose={() => setDialog(null)} onChanged={changed} />
      )}
      {dialog && dialog !== "attach" && (
        <UnitDialog
          kind={kind}
          unit={dialog === "new" ? undefined : dialog}
          people={staff
            .filter((item) => item.can_execute && !item.blocked)
            .map((item) => ({ id: item.id, name: item.full_name }))}
          onClose={() => setDialog(null)}
          onSaved={changed}
        />
      )}
    </Panel>
  );
}

function AttachDialog({
  url,
  title,
  onClose,
  onChanged,
}: {
  url: string;
  title: string;
  onClose: () => void;
  onChanged: () => void;
}) {
  const { data, error: loadError } = useApi<{ id: string; name: string }[]>(`${url}available/`);
  const { busy, error, run } = useAction();
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<string[]>([]);

  const items = (data ?? []).filter((item) => item.name.toLowerCase().includes(search.trim().toLowerCase()));

  return (
    <OfficeDialog
      title={title}
      description="Bitta mahalla yoki tashkilot bir nechta kabinet bilan ishlashi mumkin."
      onClose={onClose}
      footer={
        <button
          type="button"
          disabled={busy || !selected.length}
          className={primaryButton}
          onClick={async () => {
            const saved = await run(async () => {
              for (const id of selected) await api.post(`${url}${id}/attach/`);
            });
            if (saved) onChanged();
          }}
        >
          Biriktirish{selected.length > 0 && ` (${selected.length})`}
        </button>
      }
    >
      <div className="space-y-4">
        <SearchInput value={search} onChange={setSearch} placeholder="Nomini qidirish..." />
        <ErrorNote text={loadError || error} />
        {data && !items.length && <p className="text-sm text-muted-foreground">Biriktirish uchun yozuv yo'q.</p>}
        <div className="max-h-80 space-y-1 overflow-y-auto">
          {items.map((item) => (
            <label key={item.id} className="flex min-h-11 cursor-pointer items-center gap-3 rounded-[12px] px-3 hover:bg-accent">
              <input
                type="checkbox"
                className="size-4 accent-primary"
                checked={selected.includes(item.id)}
                onChange={(event) =>
                  setSelected((current) =>
                    event.target.checked ? [...current, item.id] : current.filter((id) => id !== item.id),
                  )
                }
              />
              <span className="text-sm">{item.name}</span>
            </label>
          ))}
        </div>
      </div>
    </OfficeDialog>
  );
}
