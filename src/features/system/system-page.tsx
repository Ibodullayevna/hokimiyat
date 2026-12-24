import { useCallback, useEffect, useState } from "react";
import { Clock3, CloudUpload, LoaderCircle, Power, RefreshCw, Tag, type LucideIcon } from "lucide-react";

import { api, toApiError } from "../../shared/api/client";
import { OfficeBadge } from "../../shared/components/data-display/office-badge";
import { PageHeader } from "../../shared/components/layout/page-header";
import { formatDuration } from "../../shared/lib/format-duration";

interface Deployment {
  id: number;
  version: string;
  commit: string;
  built_at: string | null;
  deployed_at: string;
}

interface SystemInfo {
  version: string;
  commit: string;
  built_at: string | null;
  deployed_at: string | null;
  started_at: string;
  uptime_seconds: number;
  server_time: string;
  timezone: string;
  environment: string;
  python_version: string;
  django_version: string;
  database: string;
  database_version: string;
  counts: { users: number; directions: number; tasks: number; documents: number };
  deployments: Deployment[];
}

const formatter = new Intl.DateTimeFormat("ru-RU", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  timeZone: "Asia/Tashkent",
});

/** 24.12.2026 13:05:09 */
const formatTime = (value: string | number | null) =>
  value === null ? "—" : formatter.format(new Date(value)).replace(",", "");

export function SystemPage() {
  const [info, setInfo] = useState<SystemInfo | null>(null);
  const [error, setError] = useState("");
  /** Server clock minus this device's clock. */
  const [offset, setOffset] = useState(0);
  const [now, setNow] = useState(() => Date.now());

  const load = useCallback(
    () =>
      api
        .get<SystemInfo>("/system/info/")
        .then(({ data }) => {
          setInfo(data);
          setOffset(Date.parse(data.server_time) - Date.now());
          setNow(Date.now());
          setError("");
        })
        .catch((exception: unknown) => setError(toApiError(exception).message)),
    [],
  );

  useEffect(() => {
    void load();
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [load]);

  const serverNow = now + offset;

  return (
    <section className="space-y-5">
      <PageHeader
        title="Tizim ma'lumotlari"
        description="Versiya, serverga yuklangan vaqt va server holati. Vaqtlar Toshkent bo'yicha."
        actions={
          <button
            type="button"
            onClick={() => void load()}
            className="inline-flex min-h-11 items-center gap-2 rounded-[14px] border bg-card px-4 text-sm font-medium text-primary hover:bg-accent"
          >
            <RefreshCw size={17} />
            Yangilash
          </button>
        }
      />

      {error && (
        <p role="alert" className="rounded-[16px] bg-[#f9e7e6] p-4 text-sm text-destructive">
          {error}
        </p>
      )}

      {!info && !error && (
        <div role="status" aria-label="Yuklanmoqda" className="flex justify-center p-12">
          <LoaderCircle className="animate-spin text-primary" />
        </div>
      )}

      {info && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Fact icon={Tag} label="Versiya" value={`v${info.version}`} hint={info.commit && `Kommit: ${info.commit}`} />
            <Fact
              icon={CloudUpload}
              label="Serverga yuklangan"
              value={formatTime(info.deployed_at)}
              hint={info.deployed_at ? "" : "Yuklash hali qayd etilmagan"}
            />
            <Fact
              icon={Power}
              label="Server ishga tushgan"
              value={formatTime(info.started_at)}
              hint={`${formatDuration(Math.max(0, Math.floor((serverNow - Date.parse(info.started_at)) / 60000)))} ishlamoqda`}
            />
            <Fact icon={Clock3} label="Server vaqti" value={formatTime(serverNow)} hint={info.timezone} />
          </div>

          <div className="grid items-start gap-5 xl:grid-cols-2">
            <Panel title="Texnik ma'lumotlar">
              <dl className="divide-y">
                <Row label="Muhit">
                  <OfficeBadge variant={info.environment === "production" ? "success" : "warning"}>
                    {info.environment === "production" ? "Ishchi server" : "Sinov (development)"}
                  </OfficeBadge>
                </Row>
                <Row label="Backend yig'ilgan">{formatTime(info.built_at)}</Row>
                <Row label="Frontend">
                  v{__APP_VERSION__} · {formatTime(__BUILD_TIME__)}
                </Row>
                <Row label="Ma'lumotlar bazasi">
                  {info.database} {info.database_version}
                </Row>
                <Row label="Python / Django">
                  {info.python_version} / {info.django_version}
                </Row>
                <Row label="Xodimlar">{info.counts.users}</Row>
                <Row label="Yo'nalishlar">{info.counts.directions}</Row>
                <Row label="Topshiriqlar">{info.counts.tasks}</Row>
                <Row label="Hujjatlar">{info.counts.documents}</Row>
              </dl>
            </Panel>

            <Panel title="Oxirgi yuklashlar">
              {info.deployments.length ? (
                <ul className="divide-y">
                  {info.deployments.map((item, index) => (
                    <li key={item.id} className="flex flex-wrap items-center gap-3 px-5 py-4 text-sm">
                      <span className="font-semibold">v{item.version}</span>
                      {item.commit && <code className="text-xs text-muted-foreground">{item.commit}</code>}
                      {index === 0 && <OfficeBadge variant="success">Joriy</OfficeBadge>}
                      <span className="ml-auto text-muted-foreground tabular-nums">{formatTime(item.deployed_at)}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="p-5 text-sm text-muted-foreground">Yuklashlar hali qayd etilmagan.</p>
              )}
            </Panel>
          </div>
        </>
      )}
    </section>
  );
}

function Fact({ icon: Icon, label, value, hint }: { icon: LucideIcon; label: string; value: string; hint?: string }) {
  return (
    <article className="rounded-[20px] border bg-card p-5">
      <p className="flex items-center gap-2 text-xs text-muted-foreground">
        <Icon size={16} className="text-primary" />
        {label}
      </p>
      <p className="mt-3 text-lg font-semibold tabular-nums">{value}</p>
      {hint && <p className="mt-1 text-xs text-muted-foreground">{hint}</p>}
    </article>
  );
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="overflow-hidden rounded-[20px] border bg-card">
      <h2 className="border-b px-5 py-4 font-semibold">{title}</h2>
      {children}
    </section>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 px-5 py-3.5 text-sm">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="text-right font-medium tabular-nums">{children}</dd>
    </div>
  );
}
