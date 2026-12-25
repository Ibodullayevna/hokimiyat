import { useState } from "react";
import { Archive, Link2Off, MessagesSquare, Pencil, Plus } from "lucide-react";

import { api } from "../../shared/api/client";
import { useAction, useApi, type Page } from "../../shared/api/use-api";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { OfficeInput } from "../../shared/components/forms/office-input";
import { OfficeSwitch } from "../../shared/components/forms/office-switch";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { ErrorNote, Panel, primaryButton, selectClass } from "../../shared/components/layout/panel";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { useSessionStore } from "../auth/session.store";
import { refreshReference, type CabinetGroup, type CabinetUnit } from "./cabinet.types";

interface GroupsTabProps {
  groups: CabinetGroup[];
  mahallas: CabinetUnit[];
  organizations: CabinetUnit[];
  onChanged: () => void;
}

export function GroupsTab({ groups, mahallas, organizations, onChanged }: GroupsTabProps) {
  const user = useSessionStore((state) => state.user);
  const [dialog, setDialog] = useState<"new" | CabinetGroup | null>(null);
  const { busy, error, run } = useAction();
  const directions = useApi<Page<{ id: string; archive_group: string | null }>>("/directions/");
  const archiveGroup = directions.data?.results.find((item) => item.id === user?.directionId)?.archive_group ?? "";

  function changed() {
    setDialog(null);
    onChanged();
    refreshReference();
  }

  return (
    <div className="space-y-5">
      <Panel
        flush
        title="Telegram guruhlari"
        description="Mahalla guruhi belgilansa, bot yuborilgan rasmni shu mahalla topshirig'iga bog'laydi."
        actions={
          <button type="button" onClick={() => setDialog("new")} className={primaryButton}>
            <Plus size={17} />
            Guruhni biriktirish
          </button>
        }
      >
        {error && (
          <div className="p-4">
            <ErrorNote text={error} />
          </div>
        )}
        {!groups.length ? (
          <EmptyState icon={MessagesSquare} title="Guruh biriktirilmagan" />
        ) : (
          <ul className="divide-y">
            {groups.map((group) => (
              <li key={group.id} className="flex flex-wrap items-center gap-4 px-5 py-4">
                <div className="min-w-0 flex-1 basis-48">
                  <p className="text-sm font-semibold">{group.name}</p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {group.mahalla_name ?? group.organization_name ?? "Umumiy guruh"}, ID {group.telegram_id}
                  </p>
                </div>
                {group.monitoring && <OfficeBadge variant="info">AI-monitoring</OfficeBadge>}
                {group.id === archiveGroup && <OfficeBadge variant="gold">Arxiv guruhi</OfficeBadge>}
                <OfficeBadge dot variant={group.status === "ACTIVE" ? "success" : "neutral"}>
                  {group.status === "ACTIVE" ? "Faol" : "Bot ulanmagan"}
                </OfficeBadge>
                <div className="flex gap-1">
                  <button
                    type="button"
                    aria-label={`${group.name}: tahrirlash`}
                    onClick={() => setDialog(group)}
                    className="flex size-11 items-center justify-center rounded-[14px] text-primary hover:bg-accent"
                  >
                    <Pencil size={17} />
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    aria-label={`${group.name}: kabinetdan ajratish`}
                    title="Kabinetdan ajratish"
                    onClick={async () => {
                      const released = { direction: null, mahalla: null, organization: null };
                      if (await run(() => api.patch(`/groups/${group.id}/`, released))) changed();
                    }}
                    className="flex size-11 items-center justify-center rounded-[14px] text-[#a33e43] hover:bg-[#f9e7e6]"
                  >
                    <Link2Off size={17} />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>

      <Panel title="Arxiv guruhi" description="Tasdiqlangan ishlarning rasm va hujjatlari shu guruhga ham yuboriladi.">
        <div className="flex max-w-xl items-center gap-3">
          <Archive size={20} className="shrink-0 text-primary" />
          <OfficeSelect
            aria-label="Arxiv guruhi"
            value={archiveGroup}
            disabled={busy || !directions.data}
            className={selectClass}
            onChange={async (event) => {
              const group = event.target.value || null;
              if (await run(() => api.post("/directions/archive-group/", { group }))) directions.reload();
            }}
          >
            <option value="">Tanlanmagan, faqat tizim arxivi</option>
            {groups.map((group) => (
              <option key={group.id} value={group.id}>
                {group.name}
              </option>
            ))}
          </OfficeSelect>
        </div>
      </Panel>

      {dialog && (
        <GroupDialog
          group={dialog === "new" ? undefined : dialog}
          mahallas={mahallas}
          organizations={organizations}
          onClose={() => setDialog(null)}
          onSaved={changed}
        />
      )}
    </div>
  );
}

function GroupDialog({
  group,
  mahallas,
  organizations,
  onClose,
  onSaved,
}: Omit<GroupsTabProps, "groups" | "onChanged"> & { group?: CabinetGroup; onClose: () => void; onSaved: () => void }) {
  const [telegramId, setTelegramId] = useState(group?.telegram_id ?? "");
  // One choice: a group belongs to a mahalla, to an organization or to the whole cabinet.
  const [unit, setUnit] = useState(
    group?.mahalla ? `mahalla:${group.mahalla}` : group?.organization ? `organization:${group.organization}` : "",
  );
  const [monitoring, setMonitoring] = useState(group?.monitoring ?? false);
  const { busy, error, setError, run } = useAction();

  async function save() {
    if (!telegramId.trim()) return setError("Guruh ID raqamini kiriting.");
    const [kind, id] = unit.split(":");
    const values = {
      mahalla: kind === "mahalla" ? id : null,
      organization: kind === "organization" ? id : null,
      monitoring,
    };
    const saved = await run(() =>
      group ? api.patch(`/groups/${group.id}/`, values) : api.post("/groups/claim/", { telegram_id: telegramId, ...values }),
    );
    if (saved) onSaved();
  }

  return (
    <OfficeDialog
      title={group ? group.name : "Guruhni kabinetga biriktirish"}
      onClose={onClose}
      footer={
        <button type="button" disabled={busy} onClick={() => void save()} className={primaryButton}>
          Saqlash
        </button>
      }
    >
      <div className="space-y-4">
        {!group && (
          <>
            <ol className="list-decimal space-y-1.5 rounded-[14px] bg-muted p-4 pl-9 text-sm leading-6">
              <li>Botni Telegram guruhiga qo'shing va administrator qiling.</li>
              <li>
                Guruhda <code className="font-semibold">/id</code> deb yozing.
              </li>
              <li>Bot ko'rsatgan raqamni quyiga kiriting.</li>
            </ol>
            <OfficeInput
              label="Guruh ID raqami"
              required
              placeholder="-1001234567890"
              value={telegramId}
              onChange={(event) => setTelegramId(event.target.value)}
            />
          </>
        )}
        <div className="space-y-2">
          <p className="text-sm font-medium">Guruh kimniki</p>
          <OfficeSelect
            aria-label="Guruh kimniki"
            value={unit}
            onChange={(event) => setUnit(event.target.value)}
            className={selectClass}
          >
            <option value="">Kabinetning umumiy guruhi</option>
            {mahallas.map((item) => (
              <option key={item.id} value={`mahalla:${item.id}`}>
                {item.name}
              </option>
            ))}
            {organizations.map((item) => (
              <option key={item.id} value={`organization:${item.id}`}>
                {item.name}
              </option>
            ))}
          </OfficeSelect>
        </div>
        <OfficeSwitch
          label="AI-monitoring"
          description="Rais rasm va hujjatni shunchaki guruhga tashlaydi: mahalla va topshiriq o'zi aniqlanadi, har kuni reyting yuboriladi."
          checked={monitoring}
          onChange={setMonitoring}
        />
        <ErrorNote text={error} />
      </div>
    </OfficeDialog>
  );
}
