import { useEffect, useState } from "react";
import {
  Send,
  Settings2,
  Clock3,
  Link2,
  ShieldCheck,
} from "lucide-react";

import { directions } from "../../shared/api/reference";

import { hasPermission, PERMISSIONS } from "../../shared/constants/permissions";
import { useSessionStore } from "../auth/session.store";
import { useAdministrationStore } from "../administration/stores/administration.store";

import type { ManagedGroup } from "../administration/types/administration.types";

import { PageHeader } from "../../shared/components/layout/page-header";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { OfficeSwitch } from "../../shared/components/forms/office-switch";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { SearchInput } from "../../shared/components/filters/search-input";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { ExportButtons } from "../../shared/components/files/export-buttons";
import { formatDuration } from "../../shared/lib/format-duration";

const labels = {
  ACTIVE: "Biriktirilgan",
  PENDING: "Tasdiq kutilmoqda",
  DISABLED: "Nofaol",
};

export function GroupsPage() {
  const user = useSessionStore((state) => state.user);

  const { groups, mahallas, saveGroup } =
    useAdministrationStore();

  const [draft, setDraft] = useState<ManagedGroup | null>(null);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const timer = window.setInterval(
      () => setNow(Date.now()),
      60000,
    );

    return () => window.clearInterval(timer);
  }, []);

  if (!user) return null;

  const admin = hasPermission(user, PERMISSIONS.MANAGE_GROUPS);

  const remaining = (group: ManagedGroup) =>
    Math.max(
      0,
      Math.ceil(
        (Date.parse(group.createdAt) + 86400000 - now) / 60000,
      ),
    );

  const pending = groups.filter(
    (group) => group.status === "PENDING",
  );

  const filtered = groups
    .filter((group) => {
      const text = `${group.name} ${admin ? group.telegramId : ""}`.toLowerCase();

      return (
        text.includes(search.trim().toLowerCase()) &&
        (!status || group.status === status)
      );
    })
    .sort(
      (a, b) =>
        Number(b.status === "PENDING") -
        Number(a.status === "PENDING"),
    );

  async function submit() {
    if (!draft) return;

    try {
      const original = groups.find(
        (group) => group.id === draft.id,
      );

      if (
        original?.status === "PENDING" &&
        remaining(original) === 0 &&
        draft.status === "ACTIVE"
      ) {
        throw new Error("Tasdiqlash uchun ajratilgan muddat tugagan.");
      }

      await saveGroup(draft);
      setDraft(null);
    } catch (error) {
      setError(
        error instanceof Error ? error.message : "Xatolik.",
      );
    }
  }

  const selectStyle =
    "min-h-11 w-full rounded-[14px] border bg-card px-3";

  return (
    <section className="space-y-5">
      <PageHeader
        title={admin ? "Telegram guruhlari" : "Guruhlar monitoringi"}
        description={
          admin
            ? "Ishchi guruhlarni tasdiqlash va hududlarga biriktirish."
            : "Ishchi guruhlar va ularning hududlarga biriktirilish holati."
        }
        actions={
          <ExportButtons
            filename="Telegram-guruhlari"
            report={{
              title: "Telegram guruhlari",
              columns: [
                "Guruh",
                ...(admin ? ["Telegram ID"] : []),
                "Yo'nalish",
                "Mahalla",
                "Holat",
              ],
              rows: filtered.map((group) => [
                group.name,
                ...(admin ? [group.telegramId] : []),
                directions.find(
                  (item) => item.id === group.directionId,
                )?.name ?? "—",
                mahallas.find(
                  (item) => item.id === group.mahallaId,
                )?.name ?? "—",
                labels[group.status],
              ]),
            }}
          />
        }
      />

      {pending.length > 0 && (
        <div className="flex flex-wrap items-center gap-4 rounded-[20px] border border-[#e8d8b4] bg-[#f8efdc] p-5">
          <div className="flex size-12 items-center justify-center rounded-[16px] bg-[#eedbb4] text-[#896326]">
            <Clock3 size={23} />
          </div>

          <div className="min-w-0 flex-1">
            <p className="font-semibold text-[#795821]">
              {pending.length} ta guruh tasdiq kutmoqda
            </p>

            <p className="mt-1 text-sm text-[#927447]">
              Yangi guruhlar 24 soat ichida biriktirilishi kerak.
            </p>
          </div>

          <button
            onClick={() => setStatus("PENDING")}
            className="min-h-11 rounded-[14px] border border-[#ddc48f] px-4 text-sm font-medium text-[#795821] hover:bg-[#f1e2c4]"
          >
            Guruhlarni ko'rish
          </button>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3 rounded-[20px] border bg-card p-4">
        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder={admin ? "Guruh nomi yoki Telegram ID..." : "Guruh nomini qidirish..."}
          className="w-full sm:min-w-56 sm:flex-1"
        />

        <OfficeSelect
          aria-label="Guruh holati"
          value={status}
          onChange={(event) => setStatus(event.target.value)}
          className="min-h-11 rounded-lg border bg-card px-3"
        >
          <option value="">Barcha guruhlar</option>

          {Object.entries(labels).map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </OfficeSelect>
      </div>

      {!filtered.length ? (
        <div className="rounded-[20px] border bg-card">
          <EmptyState
            icon={Send}
            title="Guruhlar topilmadi"
          />
        </div>
      ) : (
        <div className="overflow-hidden rounded-[20px] border bg-card">
          <div className="divide-y">
            {filtered.map((group) => (
              <article
                key={group.id}
                className="grid items-center gap-5 p-5 transition-colors hover:bg-accent/25 md:grid-cols-2 xl:grid-cols-[1.3fr_1fr_1fr_auto]"
              >
                <div className="flex min-w-0 items-center gap-4">
                  <span className="flex size-13 shrink-0 items-center justify-center rounded-[18px] bg-[#e2edf7] text-[#397ba9]">
                    <Send size={23} strokeWidth={1.7} />
                  </span>

                  <div className="min-w-0">
                    <p className="truncate font-semibold">
                      {group.name}
                    </p>

                    {admin && (
                      <p className="mt-1 font-mono text-xs text-muted-foreground">
                        {group.telegramId}
                      </p>
                    )}
                  </div>
                </div>

                <div>
                  <p className="text-sm font-medium">
                    {directions.find(
                      (item) => item.id === group.directionId,
                    )?.name ?? "Yo'nalish tanlanmagan"}
                  </p>

                  <p className="mt-1 text-xs text-muted-foreground">
                    {mahallas.find(
                      (item) => item.id === group.mahallaId,
                    )?.name ?? "Mahalla biriktirilmagan"}
                  </p>
                </div>

                <div>
                  <OfficeBadge
                    dot
                    variant={
                      group.status === "ACTIVE"
                        ? "success"
                        : group.status === "PENDING"
                          ? "warning"
                          : "neutral"
                    }
                  >
                    {labels[group.status]}
                  </OfficeBadge>
                  {group.monitoring && (
                    <p className="mt-2 text-xs text-muted-foreground">AI-monitoring yoqilgan</p>
                  )}

                  {group.status === "PENDING" && (
                    <p className="mt-2 text-xs font-medium text-[#986c2c]">
                      {remaining(group)
                        ? `${formatDuration(remaining(group))} qoldi`
                        : "Tasdiqlash muddati tugagan"}
                    </p>
                  )}
                </div>

                {admin ? (
                  <button
                    onClick={() => {
                      setError("");

                      setDraft({
                        ...group,
                        status: group.status === "PENDING"
                          ? "ACTIVE"
                          : group.status,
                      });
                    }}
                    className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] border px-4 text-sm font-medium transition-colors ${
                      group.status === "PENDING"
                        ? "border-primary bg-primary text-white"
                        : "text-primary hover:bg-accent"
                    }`}
                  >
                    {group.status === "PENDING" ? (
                      <Link2 size={17} />
                    ) : (
                      <Settings2 size={17} />
                    )}

                    {group.status === "PENDING"
                      ? "Biriktirish"
                      : "Sozlash"}
                  </button>
                ) : (
                  <span className="text-xs text-muted-foreground">
                    Faqat ko'rish
                  </span>
                )}
              </article>
            ))}
          </div>
        </div>
      )}

      {draft && admin && (
        <OfficeDialog
          title="Telegram guruhini sozlash"
          description={draft.name}
          onClose={() => setDraft(null)}
          footer={
            <>
              <button
                onClick={() => setDraft(null)}
                className="min-h-11 rounded-lg border px-5 text-sm"
              >
                Bekor qilish
              </button>

              <button
                onClick={submit}
                className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-primary px-5 text-sm font-medium text-white"
              >
                <ShieldCheck size={17} />
                Saqlash
              </button>
            </>
          }
        >
          <div className="space-y-5">
            <div className="flex items-center gap-4 rounded-[16px] bg-muted p-4">
              <Send size={25} className="text-[#397ba9]" />

              <div>
                <p className="text-sm font-semibold">{draft.name}</p>
                <p className="mt-1 text-xs text-muted-foreground">
                  {draft.telegramId}
                </p>
              </div>
            </div>

            <div className="space-y-2">
              <label
                htmlFor="group-direction"
                className="block text-sm font-medium"
              >
                Yo'nalish
              </label>

              <OfficeSelect
                id="group-direction"
                value={draft.directionId}
                onChange={(event) =>
                  setDraft({
                    ...draft,
                    directionId: event.target.value,
                  })
                }
                className={selectStyle}
              >
                <option value="">Yo'nalishni tanlang</option>

                {directions.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </OfficeSelect>
            </div>

            <div className="space-y-2">
              <label
                htmlFor="group-mahalla"
                className="block text-sm font-medium"
              >
                Mahalla
              </label>

              <OfficeSelect
                id="group-mahalla"
                value={draft.mahallaId}
                onChange={(event) =>
                  setDraft({
                    ...draft,
                    mahallaId: event.target.value,
                  })
                }
                className={selectStyle}
              >
                <option value="">Biriktirilmagan</option>

                {mahallas
                  .filter((item) => item.active)
                  .map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
              </OfficeSelect>
            </div>

            <div className="space-y-2">
              <label
                htmlFor="group-status"
                className="block text-sm font-medium"
              >
                Holat
              </label>

              <OfficeSelect
                id="group-status"
                value={draft.status}
                onChange={(event) =>
                  setDraft({
                    ...draft,
                    status: event.target.value as ManagedGroup["status"],
                  })
                }
                className={selectStyle}
              >
                <option value="ACTIVE">Faol</option>
                <option value="DISABLED">Nofaol</option>
              </OfficeSelect>
            </div>

            <OfficeSwitch
              label="AI-monitoring"
              description="Rais rasm va hujjatni shunchaki guruhga tashlaydi: mahalla va topshiriq o'zi aniqlanadi, har kuni reyting yuboriladi."
              checked={draft.monitoring}
              onChange={(monitoring) => setDraft({ ...draft, monitoring })}
            />

            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
          </div>
        </OfficeDialog>
      )}
    </section>
  );
}

