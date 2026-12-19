import { ActivityOverview } from "../../shared/components/data-display/activity-overview";
import { useState } from "react";

import {
  Building2,
  ClipboardList,
  FileText,
  History,
  KeyRound,
  PenLine,
  Send,
  Settings2,
  ShieldCheck,
  UserRound,
  ChevronRight,
} from "lucide-react";

import { Link } from "react-router-dom";

import { useSessionStore } from "../auth/session.store";
import { useTaskStore } from "../tasks/task.store";

import {
  useAuditStore,
  type AuditCategory,
  type AuditEntry,
} from "./audit.store";

import { formatDate } from "../tasks/task.constants";
import { tashkentDate } from "../analytics/analytics.utils";

import { PageHeader } from "../../shared/components/layout/page-header";
import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { SearchInput } from "../../shared/components/filters/search-input";
import { DateRangeFilter } from "../../shared/components/filters/date-range-filter";
import { FilterReset } from "../../shared/components/filters/filter-reset";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { ExportButtons } from "../../shared/components/files/export-buttons";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { Pagination } from "../../shared/components/navigation/pagination";

const categories = {
  TASK: {
    label: "Topshiriqlar",
    icon: ClipboardList,
    style: "bg-[#e3edf7] text-[#416f9c]",
  },

  DOCUMENT: {
    label: "Hujjatlar",
    icon: FileText,
    style: "bg-[#e1efe7] text-[#287454]",
  },

  SIGNATURE: {
    label: "Imzolar",
    icon: PenLine,
    style: "bg-[#eee7f6] text-[#7753a2]",
  },

  USER: {
    label: "Xodimlar",
    icon: UserRound,
    style: "bg-[#e2edf7] text-[#3a759e]",
  },

  GROUP: {
    label: "Telegram",
    icon: Send,
    style: "bg-[#e3eff8] text-[#4285b5]",
  },

  MAHALLA: {
    label: "Mahallalar",
    icon: Building2,
    style: "bg-[#f3e8d3] text-[#906b31]",
  },

  DELEGATION: {
    label: "Vakolatlar",
    icon: ShieldCheck,
    style: "bg-[#f0e8f7] text-[#7854a0]",
  },

  SETTINGS: {
    label: "Sozlamalar",
    icon: Settings2,
    style: "bg-[#e8edeb] text-[#536b60]",
  },

  AUTH: {
    label: "Kirish va chiqish",
    icon: KeyRound,
    style: "bg-[#f5ead5] text-[#95702f]",
  },
};

function getCategory(action: string): AuditCategory {
  const text = action.toLowerCase();

  if (text.includes("imzo")) return "SIGNATURE";

  if (
    text.includes("hujjat") ||
    text.includes("fayl") ||
    text.includes("hisobot")
  ) {
    return "DOCUMENT";
  }

  return "TASK";
}

export function AuditPage() {
  const user = useSessionStore((state) => state.user);
  const tasks = useTaskStore((state) => state.tasks);

  const entries = useAuditStore((state) => state.entries);

  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [channel, setChannel] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [page, setPage] = useState(1);

  const [selected, setSelected] =
    useState<AuditEntry | null>(null);

  if (!user) return null;

  const admin = user.role === "ADMIN";
  const deputy = user.role === "DEPUTY";

  const taskEvents: AuditEntry[] = tasks
    .filter(
      (task) =>
        !deputy ||
        task.directionId === user.directionId,
    )
    .flatMap((task) =>
      task.timeline.map((event) => ({
        id: `${task.id}-${event.id}`,
        actor: event.actorName,
        action: event.action,
        category: getCategory(event.action),
        occurredAt: event.occurredAt,
        description: admin
          ? undefined
          : event.reason || task.title,
        reference: task.number,
        taskId: admin ? undefined : task.id,
        directionId: task.directionId,
        fromStatus: event.fromStatus,
        toStatus: event.toStatus,
        channel: "UNKNOWN",
      })),
    );

  const all = [
    ...taskEvents,
    ...entries.filter(
      (entry) =>
        !deputy ||
        (
          !!entry.directionId &&
          entry.directionId === user.directionId
        ),
    ),
  ].sort(
    (a, b) =>
      Date.parse(b.occurredAt) -
      Date.parse(a.occurredAt),
  );

  const filtered = all.filter((entry) => {
    const text = [
      entry.actor,
      entry.action,
      entry.reference,
      entry.description,
    ].join(" ").toLowerCase();

    const date = tashkentDate(entry.occurredAt);

    if (!text.includes(search.trim().toLowerCase())) return false;
    if (category && entry.category !== category) return false;
    if (channel && entry.channel !== channel) return false;
    if (from && date < from) return false;
    if (to && date > to) return false;

    return true;
  });

  const pageSize = 15;

  const current = Math.min(
    page,
    Math.max(1, Math.ceil(filtered.length / pageSize)),
  );

  const rows = filtered.slice(
    (current - 1) * pageSize,
    current * pageSize,
  );

  

  const today = tashkentDate(new Date());

  

  function reset() {
    setSearch("");
    setCategory("");
    setChannel("");
    setFrom("");
    setTo("");
    setPage(1);
  }

  function channelName(value: string) {
    if (value === "WEB") return "Web";
    if (value === "TELEGRAM") return "Telegram";
    if (value === "TABLET") return "Planshet";

    return "Ko'rsatilmagan";
  }

  return (
    <section className="space-y-5">
      <PageHeader
        title="Harakatlar jurnali"
        description="Tizimdagi amallar va o'zgarishlar tarixi."
        actions={
          <ExportButtons
            filename="Harakatlar-jurnali"
            report={{
              title: "Harakatlar jurnali",
              description:
                `Davr: ${from || "Barchasi"} — ${to || "Barchasi"}`,
              columns: [
                "Vaqt",
                "Foydalanuvchi",
                "Amal",
                "Kategoriya",
                "Kanal",
                "Raqam",
              ],

              rows: filtered.map((entry) => [
                formatDate(entry.occurredAt),
                entry.actor,
                entry.action,
                categories[entry.category].label,
                channelName(entry.channel),
                entry.reference ?? "—",
              ]),
            }}
          />
        }
      />

      <ActivityOverview
        entries={all.filter((entry) => {
          if (category && entry.category !== category) {
            return false;
          }

          if (channel && entry.channel !== channel) {
            return false;
          }

          const text = [
            entry.actor,
            entry.action,
            entry.reference,
            entry.description,
          ].join(" ").toLowerCase();

          return text.includes(search.trim().toLowerCase());
        })}
        selectedDate={from && from === to ? from : ""}
        onSelectDate={(date) => {
          setFrom(date);
          setTo(date);
          setPage(1);
        }}
      />

      <div className="space-y-3 rounded-[20px] border bg-card p-4">
        <div className="flex flex-wrap items-center gap-3">
          <SearchInput
            value={search}
            placeholder="Foydalanuvchi, amal yoki topshiriq raqami..."
            className="w-full sm:min-w-60 sm:flex-1"
            onChange={(value) => {
              setSearch(value);
              setPage(1);
            }}
          />

          <OfficeSelect
            aria-label="Amal turi"
            value={category}
            onChange={(event) => {
              setCategory(event.target.value);
              setPage(1);
            }}
            className="min-h-11 rounded-lg border bg-card px-3"
          >
            <option value="">Barcha amallar</option>

            {Object.entries(categories).map(([key, item]) => (
              <option key={key} value={key}>
                {item.label}
              </option>
            ))}
          </OfficeSelect>

          <OfficeSelect
            aria-label="Kanal"
            value={channel}
            onChange={(event) => {
              setChannel(event.target.value);
              setPage(1);
            }}
            className="min-h-11 rounded-lg border bg-card px-3"
          >
            <option value="">Barcha kanallar</option>
            <option value="WEB">Web</option>
            <option value="TELEGRAM">Telegram</option>
            <option value="TABLET">Planshet</option>
            <option value="UNKNOWN">Ko'rsatilmagan</option>
          </OfficeSelect>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <DateRangeFilter
            from={from}
            to={to}
            onFromChange={(value) => {
              setFrom(value);
              setPage(1);
            }}
            onToChange={(value) => {
              setTo(value);
              setPage(1);
            }}
          />

          <FilterReset onClick={reset} />
        </div>
      </div>

      <div className="overflow-hidden rounded-[20px] border bg-card">
        <div className="flex items-center justify-between border-b px-5 py-4">
          <h2 className="font-semibold">
            Harakatlar tarixi
          </h2>

          <OfficeBadge variant="neutral">
            {filtered.length} ta qayd
          </OfficeBadge>
        </div>

        {!rows.length ? (
          <EmptyState
            icon={History}
            title="Harakatlar topilmadi"
            description="Tanlangan filtrlarni o'zgartirib ko'ring."
          />
        ) : (
          <div className="px-4 md:px-6">
            {rows.map((entry, index) => {
              const config = categories[entry.category];
              const Icon = config.icon;

              const previous = rows[index - 1];

              const showDate =
                !previous ||
                tashkentDate(previous.occurredAt) !==
                  tashkentDate(entry.occurredAt);

              return (
                <div key={entry.id}>
                  {showDate && (
                    <div className="flex items-center gap-4 pb-2 pt-5">
                      <span className="rounded-full bg-muted px-3 py-1.5 text-xs font-medium text-muted-foreground">
                        {tashkentDate(entry.occurredAt) === today
                          ? "Bugun"
                          : tashkentDate(entry.occurredAt)
                              .split("-")
                              .reverse()
                              .join(".")}
                      </span>

                      <div className="h-px flex-1 bg-border" />
                    </div>
                  )}

                  <button
                    type="button"
                    onClick={() => setSelected(entry)}
                    className="group relative flex w-full items-center gap-4 rounded-[16px] px-2 py-4 text-left transition-colors hover:bg-muted/70"
                  >
                    {index < rows.length - 1 && (
                      <span className="absolute bottom-0 left-[29px] top-0 w-px bg-border" />
                    )}

                    <span
                      className={`relative z-10 flex size-11 shrink-0 items-center justify-center rounded-[15px] ${config.style}`}
                    >
                      <Icon size={20} strokeWidth={1.7} />
                    </span>

                    <span className="min-w-0 flex-1">
                      <span className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold">
                          {entry.action}
                        </span>

                        {entry.reference && (
                          <OfficeBadge variant="primary">
                            {entry.reference}
                          </OfficeBadge>
                        )}
                      </span>

                      <span className="mt-1.5 block text-xs text-muted-foreground">
                        {entry.actor}
                        {" · "}
                        {channelName(entry.channel)}
                      </span>
                    </span>

                    <span className="hidden text-xs text-muted-foreground md:block">
                      {config.label}
                    </span>

                    <span className="text-xs font-medium tabular-nums text-muted-foreground md:min-w-36 md:text-right">
                      {formatDate(entry.occurredAt)}
                    </span>

                    <ChevronRight
                      size={17}
                      className="shrink-0 text-muted-foreground transition-transform group-hover:translate-x-1"
                    />
                  </button>
                </div>
              );
            })}
          </div>
        )}

        {filtered.length > pageSize && (
          <Pagination
            page={current}
            pageSize={pageSize}
            total={filtered.length}
            onChange={setPage}
          />
        )}
      </div>

      {selected && (
        <OfficeDialog
          title="Harakat tafsilotlari"
          onClose={() => setSelected(null)}
          footer={
            <>
              <button
                onClick={() => setSelected(null)}
                className="min-h-11 rounded-lg border px-5 text-sm hover:bg-muted"
              >
                Yopish
              </button>

              {selected.taskId && (
                <Link
                  to={`/tasks/${selected.taskId}`}
                  className="inline-flex min-h-11 items-center rounded-lg bg-primary px-5 text-sm font-medium text-white"
                >
                  Topshiriqni ochish
                </Link>
              )}
            </>
          }
        >
          <div className="space-y-5">
            <div className="rounded-[17px] bg-accent p-5">
              <p className="text-xs text-primary">
                {categories[selected.category].label}
              </p>

              <h3 className="mt-2 font-semibold">
                {selected.action}
              </h3>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              {[
                ["Foydalanuvchi", selected.actor],
                ["Vaqt", formatDate(selected.occurredAt)],
                ["Kanal", channelName(selected.channel)],
                ["Topshiriq", selected.reference ?? "—"],
              ].map(([label, value]) => (
                <div key={label}>
                  <p className="text-xs text-muted-foreground">
                    {label}
                  </p>

                  <p className="mt-1 text-sm font-medium">
                    {value}
                  </p>
                </div>
              ))}
            </div>

            {selected.description && (
              <div className="rounded-lg border p-4">
                <p className="text-xs text-muted-foreground">
                  Qo'shimcha ma'lumot
                </p>

                <p className="mt-2 break-words text-sm leading-6">
                  {selected.description}
                </p>
              </div>
            )}

            <div className="rounded-lg bg-muted p-4">
              <p className="text-xs text-muted-foreground">
                Yozuv identifikatori
              </p>

              <p className="mt-2 break-all font-mono text-xs">
                {selected.id}
              </p>
            </div>
          </div>
        </OfficeDialog>
      )}
    </section>
  );
}

