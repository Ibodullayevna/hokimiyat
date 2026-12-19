import { ManagementOverview } from "../../shared/components/data-display/management-overview";
import { useState } from "react";

import {
  Building2,
  MapPin,
  Pencil,
  Plus,
  Send,
  UserRound,
  Users,
} from "lucide-react";

import { useAdministrationStore } from "../administration/stores/administration.store";

import type {
  ManagedMahalla,
} from "../administration/types/administration.types";

import { PageHeader } from "../../shared/components/layout/page-header";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { SearchInput } from "../../shared/components/filters/search-input";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { OfficeInput } from "../../shared/components/forms/office-input";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { ExportButtons } from "../../shared/components/files/export-buttons";

export function AdminMahallasPage() {
  const {
    mahallas,
    employees,
    groups,
    saveMahalla,
    saveGroup,
  } = useAdministrationStore();

  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");

  const [draft, setDraft] = useState<ManagedMahalla | null>(null);
  const [detailId, setDetailId] = useState("");
  const [groupId, setGroupId] = useState("");
  const [error, setError] = useState("");

  const rows = mahallas.map((mahalla) => ({
    ...mahalla,

    manager: employees.find(
      (employee) => employee.id === mahalla.managerId,
    ),

    members: employees.filter(
      (employee) => employee.mahallaId === mahalla.id,
    ),

    linkedGroups: groups.filter(
      (group) =>
        group.mahallaId === mahalla.id &&
        group.status === "ACTIVE",
    ),
  }));

  const filtered = rows.filter((item) => {
    const text = [
      item.name,
      item.manager?.fullName ?? "",
      ...item.linkedGroups.map((group) => group.name),
    ].join(" ").toLowerCase();

    if (!text.includes(search.trim().toLowerCase())) return false;

    if (filter === "active") return item.active;
    if (filter === "inactive") return !item.active;
    if (filter === "manager") return !item.manager;
    if (filter === "group") return !item.linkedGroups.length;

    return true;
  });

  const selected = rows.find((item) => item.id === detailId);

  function openEditor(item?: ManagedMahalla) {
    setError("");

    setDraft(
      item
        ? {
            id: item.id,
            name: item.name,
            active: item.active,
            managerId: item.managerId,
            createdAt: item.createdAt,
          }
        : {
            id: crypto.randomUUID(),
            name: "",
            managerId: "",
            active: true,
            createdAt: new Date().toISOString(),
          },
    );

    setGroupId("");
  }

  async function submit() {
    if (!draft) return;

    try {
      const group = groups.find((item) => item.id === groupId);

      if (group && !draft.active) {
        throw new Error("Nofaol mahallaga guruh biriktirib bo'lmaydi.");
      }

      const mahallaId = await saveMahalla(draft);

      if (group) {
        await saveGroup({
          ...group,
          mahallaId,
          status: "ACTIVE",
        });
      }

      setDraft(null);
      setSearch("");
      setFilter("all");
    } catch (error) {
      setError(
        error instanceof Error ? error.message : "Xatolik yuz berdi.",
      );
    }
  }

  const primary =
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] bg-primary px-5 text-sm font-medium text-white transition-all hover:bg-primary/90 active:scale-[0.98]";

  const secondary =
    "inline-flex min-h-11 items-center justify-center gap-2 rounded-[14px] border px-4 text-sm font-medium transition-colors hover:bg-accent";

  const selectStyle =
    "min-h-11 w-full rounded-[14px] border bg-card px-3 text-sm";

  return (
    <section className="space-y-5">
      <PageHeader
        title="Mahallalarni boshqarish"
        description="Mahallalar, mas'ul xodimlar va Telegram guruhlari."
        actions={
          <button
            type="button"
            onClick={() => openEditor()}
            className={primary}
          >
            <Plus size={18} />
            Mahalla qo'shish
          </button>
        }
      />

      <ManagementOverview
        title="Mahallalar"
        icon={Building2}
        total={rows.length}
        active={rows.filter((item) => item.active).length}
        selected={filter}
        onSelect={setFilter}
        items={[
          {
            key: "group",
            label: "Telegram guruhlari",
            missingLabel: "guruh biriktirilmagan",
            icon: Send,
            connected: rows.filter(
              (item) => item.linkedGroups.length > 0,
            ).length,
            color: "blue",
          },
          {
            key: "manager",
            label: "Mas'ul xodimlar",
            missingLabel: "mas'ul biriktirilmagan",
            icon: UserRound,
            connected: rows.filter(
              (item) => Boolean(item.manager),
            ).length,
            color: "gold",
          },
        ]}
      />

      <div className="flex flex-wrap items-center gap-3 rounded-[20px] border bg-card p-4">
        <SearchInput
          value={search}
          onChange={setSearch}
          placeholder="Mahalla, mas'ul xodim yoki guruh..."
          className="w-full sm:min-w-56 sm:flex-1"
        />

        <OfficeSelect
          value={filter}
          aria-label="Mahalla holati"
          onChange={(event) => setFilter(event.target.value)}
          className="min-h-11 rounded-[14px] border bg-card px-3 text-sm"
        >
          <option value="all">Barcha mahallalar</option>
          <option value="active">Faol</option>
          <option value="inactive">Nofaol</option>
          <option value="manager">Mas'ul biriktirilmagan</option>
          <option value="group">Guruh biriktirilmagan</option>
        </OfficeSelect>

        <ExportButtons
          filename="Mahallalar"
          report={{
            title: "Mahallalar ro'yxati",
            columns: [
              "Mahalla",
              "Mas'ul xodim",
              "Xodimlar",
              "Telegram guruhlari",
              "Holat",
            ],
            rows: filtered.map((item) => [
              item.name,
              item.manager?.fullName ?? "Biriktirilmagan",
              String(item.members.length),
              item.linkedGroups.map((group) => group.name).join(", "),
              item.active ? "Faol" : "Nofaol",
            ]),
          }}
        />
      </div>

      {!filtered.length ? (
        <div className="rounded-[20px] border bg-card">
          <EmptyState
            icon={MapPin}
            title="Mahalla topilmadi"
            description="Qidiruv yoki filtrlarni o'zgartiring."
          />
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-3">
          {filtered.map((item) => (
            <article
              key={item.id}
              className="flex min-w-0 flex-col rounded-[20px] border bg-card p-5 transition-all duration-200 hover:border-primary/30 hover:shadow-[0_6px_22px_rgba(23,62,59,0.06)]"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex size-12 shrink-0 items-center justify-center rounded-[16px] bg-accent text-primary">
                    <MapPin size={23} strokeWidth={1.7} />
                  </div>

                  <div className="min-w-0">
                    <h3 className="break-words text-base font-semibold">
                      {item.name}
                    </h3>

                    <p className="mt-1 text-xs text-muted-foreground">
                      Mahalla fuqarolar yig'ini
                    </p>
                  </div>
                </div>

                <OfficeBadge
                  dot
                  variant={item.active ? "success" : "neutral"}
                >
                  {item.active ? "Faol" : "Nofaol"}
                </OfficeBadge>
              </div>

              <div className="my-5 space-y-4 rounded-[16px] bg-[#f1f4ef] p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="flex items-center gap-2 text-xs text-muted-foreground">
                    <UserRound size={16} />
                    Mas'ul xodim
                  </span>

                  <span className="text-sm font-medium">
                    {item.manager?.fullName ?? "Biriktirilmagan"}
                  </span>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="flex items-center gap-2 text-xs text-muted-foreground">
                    <Users size={16} />
                    Xodimlar
                  </span>

                  <span className="text-sm font-medium">
                    {item.members.length} nafar
                  </span>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="flex items-center gap-2 text-xs text-muted-foreground">
                    <Send size={16} />
                    Telegram guruhi
                  </span>

                  <OfficeBadge
                    variant={item.linkedGroups.length ? "success" : "warning"}
                  >
                    {item.linkedGroups.length
                      ? `${item.linkedGroups.length} ta guruh`
                      : "Biriktirilmagan"}
                  </OfficeBadge>
                </div>
              </div>

              <div className="mt-auto flex gap-3">
                <button
                  type="button"
                  className={`${secondary} flex-1`}
                  onClick={() => setDetailId(item.id)}
                >
                  Batafsil
                </button>

                <button
                  type="button"
                  className={`${primary} flex-1`}
                  onClick={() => openEditor(item)}
                >
                  <Pencil size={16} />
                  Tahrirlash
                </button>
              </div>
            </article>
          ))}
        </div>
      )}

      {draft && (
        <OfficeDialog
          title={
            mahallas.some((item) => item.id === draft.id)
              ? "Mahallani tahrirlash"
              : "Yangi mahalla"
          }
          description="Mahalla ma'lumotlari va mas'ul xodimni belgilang."
          onClose={() => setDraft(null)}
          footer={
            <>
              <button
                className={secondary}
                onClick={() => setDraft(null)}
              >
                Bekor qilish
              </button>

              <button className={primary} onClick={submit}>
                Saqlash
              </button>
            </>
          }
        >
          <div className="space-y-5">
            <OfficeInput
              label="Mahalla nomi"
              required
              value={draft.name}
              placeholder="Mahalla nomini kiriting"
              onChange={(event) =>
                setDraft({ ...draft, name: event.target.value })
              }
            />

            <div className="space-y-2">
              <label
                htmlFor="manager"
                className="block text-sm font-medium"
              >
                Mas'ul xodim
              </label>

              <OfficeSelect
                id="manager"
                value={draft.managerId}
                onChange={(event) =>
                  setDraft({
                    ...draft,
                    managerId: event.target.value,
                  })
                }
                className={selectStyle}
              >
                <option value="">Biriktirilmagan</option>

                {employees
                  .filter((employee) => employee.active)
                  .map((employee) => (
                    <option key={employee.id} value={employee.id}>
                      {employee.fullName}
                    </option>
                  ))}
              </OfficeSelect>

              {draft.managerId &&
                employees.some(
                  (employee) =>
                    employee.id === draft.managerId &&
                    employee.mahallaId &&
                    employee.mahallaId !== draft.id,
                ) && (
                  <p className="text-xs text-[#946d2c]">
                    Xodim saqlanganda oldingi mahallasidan ko'chiriladi.
                  </p>
                )}
            </div>

            <div className="space-y-2">
              <label
                htmlFor="mahalla-group"
                className="block text-sm font-medium"
              >
                Telegram guruhi biriktirish
              </label>

              <OfficeSelect
                id="mahalla-group"
                value={groupId}
                onChange={(event) => setGroupId(event.target.value)}
                className={selectStyle}
              >
                <option value="">Guruh qo'shmaslik</option>

                {groups
                  .filter(
                    (group) =>
                      !group.mahallaId &&
                      group.status !== "DISABLED",
                  )
                  .map((group) => (
                    <option key={group.id} value={group.id}>
                      {group.name}
                    </option>
                  ))}
              </OfficeSelect>
            </div>

            <div className="flex items-center justify-between gap-4 rounded-[16px] bg-muted p-4">
              <div>
                <p className="text-sm font-medium">Mahalla holati</p>

                <p className="mt-1 text-xs text-muted-foreground">
                  {draft.active ? "Faol" : "Nofaol"}
                </p>
              </div>

              <button
                type="button"
                role="switch"
                aria-label="Mahalla holati"
                aria-checked={draft.active}
                onClick={() =>
                  setDraft({ ...draft, active: !draft.active })
                }
                className={`relative h-7 w-12 rounded-full transition-colors ${
                  draft.active ? "bg-primary" : "bg-[#b5c1ba]"
                }`}
              >
                <span
                  className={`absolute left-1 top-1 size-5 rounded-full bg-card shadow-sm transition-transform ${
                    draft.active ? "translate-x-5" : ""
                  }`}
                />
              </button>
            </div>

            {error && (
              <p
                role="alert"
                className="rounded-lg bg-[#f9e7e6] p-4 text-sm text-destructive"
              >
                {error}
              </p>
            )}
          </div>
        </OfficeDialog>
      )}

      {selected && (
        <OfficeDialog
          title={`${selected.name} MFY`}
          description="Mahallaga biriktirilgan xodimlar va guruhlar."
          onClose={() => setDetailId("")}
          footer={
            <button
              className={primary}
              onClick={() => {
                setDetailId("");
                openEditor(selected);
              }}
            >
              <Pencil size={16} />
              Tahrirlash
            </button>
          }
        >
          <div className="space-y-5">
            <div>
              <h3 className="mb-3 text-sm font-semibold">
                Xodimlar ({selected.members.length})
              </h3>

              {!selected.members.length && (
                <p className="text-sm text-muted-foreground">
                  Xodimlar biriktirilmagan.
                </p>
              )}

              <div className="space-y-2">
                {selected.members.map((employee) => (
                  <div
                    key={employee.id}
                    className="flex items-center gap-3 rounded-[16px] border p-4"
                  >
                    <div className="flex size-10 shrink-0 items-center justify-center rounded-full bg-accent font-semibold text-primary">
                      {employee.fullName.charAt(0)}
                    </div>

                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium">
                        {employee.fullName}
                      </p>

                      <p className="mt-1 text-xs text-muted-foreground">
                        {employee.position}
                      </p>
                    </div>

                    {employee.id === selected.managerId && (
                      <OfficeBadge variant="gold">
                        Mas'ul
                      </OfficeBadge>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <div>
              <h3 className="mb-3 text-sm font-semibold">
                Telegram guruhlari
              </h3>

              {!selected.linkedGroups.length && (
                <p className="text-sm text-muted-foreground">
                  Guruh biriktirilmagan.
                </p>
              )}

              {selected.linkedGroups.map((group) => (
                <div
                  key={group.id}
                  className="flex items-center gap-3 rounded-[16px] bg-muted p-4"
                >
                  <Send size={20} className="text-[#4786ad]" />

                  <span className="flex-1 text-sm font-medium">
                    {group.name}
                  </span>

                  <OfficeBadge variant="success">
                    Faol
                  </OfficeBadge>
                </div>
              ))}
            </div>
          </div>
        </OfficeDialog>
      )}
    </section>
  );
}

