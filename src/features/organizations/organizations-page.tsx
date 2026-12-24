import { useState } from "react";
import { Building2, Pencil, Plus } from "lucide-react";

import { directions, executors } from "../../shared/api/reference";
import { useApi, type Page } from "../../shared/api/use-api";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { EmptyState } from "../../shared/components/feedback/empty-state";
import { SearchInput } from "../../shared/components/filters/search-input";
import { PageHeader } from "../../shared/components/layout/page-header";
import { ErrorNote, LoadingPanel, Panel, primaryButton } from "../../shared/components/layout/panel";
import { Pagination } from "../../shared/components/navigation/pagination";
import type { CabinetUnit } from "../cabinet/cabinet.types";
import { UnitDialog } from "./unit-dialog";

const PAGE_SIZE = 20;

export function OrganizationsPage() {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [dialog, setDialog] = useState<"new" | CabinetUnit | null>(null);
  const { data, error, loading, reload } = useApi<Page<CabinetUnit>>("/organizations/", {
    search: search.trim(),
    page,
    page_size: PAGE_SIZE,
  });

  return (
    <section className="space-y-5">
      <PageHeader
        title="Tashkilotlar"
        description="Maktab, poliklinika va boshqa tashkilotlar, ularning rahbarlari va kabinetlari."
        actions={
          <button type="button" onClick={() => setDialog("new")} className={primaryButton}>
            <Plus size={18} />
            Yangi tashkilot
          </button>
        }
      />
      <SearchInput
        value={search}
        onChange={(value) => {
          setSearch(value);
          setPage(1);
        }}
        placeholder="Tashkilot nomi..."
      />
      <ErrorNote text={error} />
      {!data && loading && <LoadingPanel />}
      {data && (
        <Panel flush>
          {!data.results.length && <EmptyState icon={Building2} title="Tashkilot topilmadi" />}
          <ul className="divide-y">
            {data.results.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center gap-4 px-5 py-4">
                <div className="min-w-0 flex-1 basis-52">
                  <p className="text-sm font-semibold">{item.name}</p>
                  <p className="mt-1 text-xs leading-5 text-muted-foreground">
                    {item.head_name ? `Rahbar: ${item.head_name}` : "Rahbar belgilanmagan"}
                    {item.directions.length > 0 &&
                      `. ${directions
                        .filter((direction) => item.directions.includes(direction.id))
                        .map((direction) => direction.name)
                        .join(", ")}`}
                  </p>
                </div>
                <OfficeBadge dot variant={item.active ? "success" : "neutral"}>
                  {item.active ? "Faol" : "Faol emas"}
                </OfficeBadge>
                <button
                  type="button"
                  aria-label={`${item.name}: tahrirlash`}
                  onClick={() => setDialog(item)}
                  className="flex size-11 items-center justify-center rounded-[14px] text-primary hover:bg-accent"
                >
                  <Pencil size={17} />
                </button>
              </li>
            ))}
          </ul>
          <Pagination total={data.count} page={page} pageSize={PAGE_SIZE} onChange={setPage} />
        </Panel>
      )}
      {dialog && (
        <UnitDialog
          chooseDirections
          kind="organization"
          unit={dialog === "new" ? undefined : dialog}
          people={executors}
          onClose={() => setDialog(null)}
          onSaved={() => {
            setDialog(null);
            reload();
          }}
        />
      )}
    </section>
  );
}
