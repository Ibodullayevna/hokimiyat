import { Copy, Lock } from "lucide-react";

import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { useRolesStore } from "./roles.store";

interface PermissionPickerProps {
  /** Currently enabled permission codes. */
  value: string[];
  onChange: (value: string[]) => void;
  /** The employee's role permissions: differences from them are labelled. */
  base?: string[];
  /** Code of the role being edited, to lock permissions it must keep. */
  roleCode?: string;
}

export function PermissionPicker({ value, onChange, base, roleCode }: PermissionPickerProps) {
  const { catalogue, roles } = useRolesStore();

  const isLocked = (lockedFor: string[]) => Boolean(roleCode && lockedFor.includes(roleCode));

  /** Keep locked permissions on, whatever is chosen. */
  function commit(next: Iterable<string>) {
    const selected = new Set(next);
    const codes = catalogue.flatMap((group) =>
      group.permissions.filter((item) => selected.has(item.code) || isLocked(item.locked_for)),
    );
    onChange(codes.map((item) => item.code));
  }

  function toggle(codes: string[], enabled: boolean) {
    commit(enabled ? [...value, ...codes] : value.filter((code) => !codes.includes(code)));
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted-foreground">
          Yoqilgan: <span className="font-semibold text-foreground tabular-nums">{value.length}</span>
        </p>

        <div className="flex items-center gap-2">
          <Copy size={16} className="shrink-0 text-muted-foreground" />
          <OfficeSelect
            aria-label="Rol ruxsatlaridan nusxa olish"
            value=""
            onChange={(event) => {
              const source = roles.find((role) => role.code === event.target.value);
              if (source) commit(source.permissions);
            }}
            className="min-h-11 rounded-[14px] border bg-card px-3 text-sm"
          >
            <option value="">Boshqa roldan nusxa olish</option>
            {roles
              .filter((role) => role.code !== roleCode)
              .map((role) => (
                <option key={role.code} value={role.code}>
                  {role.name}
                </option>
              ))}
          </OfficeSelect>
        </div>
      </div>

      {catalogue.map((group) => {
        const codes = group.permissions.map((item) => item.code);
        const all = codes.every((code) => value.includes(code));

        return (
          <fieldset key={group.group} className="overflow-hidden rounded-[18px] border">
            <legend className="sr-only">{group.group}</legend>

            <div className="flex items-center justify-between gap-3 bg-muted px-4 py-3">
              <p className="text-sm font-semibold">{group.group}</p>

              <button
                type="button"
                onClick={() => toggle(codes, !all)}
                className="min-h-8 rounded-lg px-2 text-xs font-medium text-primary hover:underline"
              >
                {all ? "Hammasini o'chirish" : "Hammasini yoqish"}
              </button>
            </div>

            <div className="grid gap-px bg-border sm:grid-cols-2">
              {group.permissions.map((item) => {
                const checked = value.includes(item.code);
                const locked = isLocked(item.locked_for);
                const inBase = base?.includes(item.code);

                return (
                  <label
                    key={item.code}
                    className={`flex items-start gap-3 bg-card p-4 transition-colors ${
                      locked ? "" : "cursor-pointer hover:bg-accent/40"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={locked}
                      onChange={(event) => toggle([item.code], event.target.checked)}
                      className="mt-0.5 size-4.5 shrink-0 accent-primary"
                    />

                    <span className="min-w-0">
                      <span className="flex flex-wrap items-center gap-2 text-sm font-medium">
                        {item.label}
                        {locked && <Lock size={13} className="text-muted-foreground" aria-label="O'chirib bo'lmaydi" />}
                        {base && checked && !inBase && <OfficeBadge variant="success">Qo'shimcha</OfficeBadge>}
                        {base && !checked && inBase && <OfficeBadge variant="danger">Olib qo'yilgan</OfficeBadge>}
                      </span>

                      <span className="mt-1 block text-xs leading-5 text-muted-foreground">{item.description}</span>
                    </span>
                  </label>
                );
              })}
            </div>

          </fieldset>
        );
      })}
    </div>
  );
}
