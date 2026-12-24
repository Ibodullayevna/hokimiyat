import { useState } from "react";

import { api } from "../../shared/api/client";
import { directions as allDirections } from "../../shared/api/reference";
import { useAction } from "../../shared/api/use-api";
import { OfficeInput } from "../../shared/components/forms/office-input";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { OfficeSwitch } from "../../shared/components/forms/office-switch";
import { ErrorNote, primaryButton, selectClass } from "../../shared/components/layout/panel";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import type { CabinetUnit } from "../cabinet/cabinet.types";

interface UnitDialogProps {
  kind: "mahalla" | "organization";
  unit?: CabinetUnit;
  people: { id: string; name: string }[];
  /** An administrator also chooses the cabinets; a cabinet manager works in the own one. */
  chooseDirections?: boolean;
  onClose: () => void;
  onSaved: () => void;
}

export function UnitDialog({ kind, unit, people, chooseDirections = false, onClose, onSaved }: UnitDialogProps) {
  const mahalla = kind === "mahalla";
  const field = mahalla ? "manager" : "head";
  const current = unit?.[field] ?? "";
  const currentName = (mahalla ? unit?.manager_name : unit?.head_name) ?? "";

  const [name, setName] = useState(unit?.name ?? "");
  const [person, setPerson] = useState(current);
  const [active, setActive] = useState(unit?.active ?? true);
  const [directions, setDirections] = useState(unit?.directions ?? []);
  const { busy, error, setError, run } = useAction();

  const options =
    current && !people.some((item) => item.id === current) ? [{ id: current, name: currentName }, ...people] : people;

  async function save() {
    if (!name.trim()) return setError("Nomini kiriting.");
    const values = {
      name: name.trim(),
      [field]: person || null,
      active,
      ...(chooseDirections && { directions }),
    };
    const url = mahalla ? "/mahallas/" : "/organizations/";
    if (await run(() => (unit ? api.patch(`${url}${unit.id}/`, values) : api.post(url, values)))) onSaved();
  }

  return (
    <OfficeDialog
      title={unit ? unit.name : mahalla ? "Yangi mahalla" : "Yangi tashkilot"}
      onClose={onClose}
      footer={
        <button type="button" disabled={busy} onClick={() => void save()} className={primaryButton}>
          Saqlash
        </button>
      }
    >
      <div className="space-y-4">
        <OfficeInput label="Nomi" required value={name} onChange={(event) => setName(event.target.value)} />
        <div className="space-y-2">
          <p className="text-sm font-medium">{mahalla ? "Mahalla raisi (mas'ul)" : "Rahbar (mas'ul)"}</p>
          <OfficeSelect
            aria-label="Mas'ul"
            value={person}
            onChange={(event) => setPerson(event.target.value)}
            className={selectClass}
          >
            <option value="">Belgilanmagan</option>
            {options.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </OfficeSelect>
        </div>
        {chooseDirections && (
          <fieldset className="space-y-1">
            <legend className="mb-2 text-sm font-medium">Qaysi kabinetlar ishlaydi</legend>
            {allDirections.map((item) => (
              <label key={item.id} className="flex min-h-11 cursor-pointer items-center gap-3 rounded-[12px] px-3 hover:bg-accent">
                <input
                  type="checkbox"
                  className="size-4 accent-primary"
                  checked={directions.includes(item.id)}
                  onChange={(event) =>
                    setDirections((value) =>
                      event.target.checked ? [...value, item.id] : value.filter((id) => id !== item.id),
                    )
                  }
                />
                <span className="text-sm">{item.name}</span>
              </label>
            ))}
          </fieldset>
        )}
        <OfficeSwitch
          label="Faol"
          description="Faol bo'lmaganlarga yangi topshiriq berilmaydi."
          checked={active}
          onChange={setActive}
        />
        <ErrorNote text={error} />
      </div>
    </OfficeDialog>
  );
}
