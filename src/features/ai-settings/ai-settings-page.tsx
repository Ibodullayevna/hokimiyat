import { useState } from "react";
import { CircleCheck, Coins, ListChecks, Sparkles, TriangleAlert } from "lucide-react";

import { api } from "../../shared/api/client";
import { useAction, useApi } from "../../shared/api/use-api";
import { MetricCard } from "../../shared/components/data-display/metric-card";
import { OfficeInput } from "../../shared/components/forms/office-input";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { OfficeSwitch } from "../../shared/components/forms/office-switch";
import { PageHeader } from "../../shared/components/layout/page-header";
import { ErrorNote, LoadingPanel, Panel, primaryButton, selectClass } from "../../shared/components/layout/panel";
import { formatDate } from "../tasks/task.constants";

interface Settings {
  enabled: boolean;
  external_processing_allowed: boolean;
  provider: string;
  model: string;
  review_model: string;
  auto_approve: boolean;
  auto_reject: boolean;
  min_confidence: number;
  monthly_budget_usd: string;
  max_files: number;
  auto_submit_minutes: number;
}

interface SettingsResponse extends Settings {
  engine: { provider: string; model: string; review_model: string };
  not_ready_reason: string;
  providers: {
    code: string;
    label: string;
    key_env: string;
    key_set: boolean;
    default_model: string;
    models: string[];
  }[];
}

interface Usage {
  checks: number;
  failed: number;
  from_cache: number;
  cost_usd: string;
  budget_usd: string;
  queue: number;
  queue_note: string;
  oldest_waiting: string | null;
  by_model: { model: string; checks: number; cost: string; input_tokens: number; output_tokens: number }[];
}

export function AiSettingsPage() {
  const { data, error, reload } = useApi<SettingsResponse>("/ai/settings/");
  const usage = useApi<Usage>("/ai/usage/");

  return (
    <section className="space-y-5">
      <PageHeader title="AI sozlamalari" description="Hisobotlarni sun'iy intellekt yordamida tekshirish va uning xarajati." />
      <ErrorNote text={error || usage.error} />
      {!data && !error && <LoadingPanel />}

      {data && (
        <>
          <div
            className={`flex items-start gap-3 rounded-[16px] p-4 text-sm leading-6 ${
              data.not_ready_reason ? "bg-[#f6ecd6] text-[#705118]" : "bg-[#deeee2] text-[#286747]"
            }`}
          >
            {data.not_ready_reason ? (
              <TriangleAlert size={19} className="mt-0.5 shrink-0" />
            ) : (
              <CircleCheck size={19} className="mt-0.5 shrink-0" />
            )}
            {data.not_ready_reason ? (
              <p>
                AI hozir ishlamayapti: {data.not_ready_reason} Hisobotlar tekshiruvchi xodimga yuboriladi, AI natijasi
                ko'rsatilmaydi.
              </p>
            ) : (
              <p>AI ishlashga tayyor. Asosiy model: {data.engine.model}.</p>
            )}
          </div>

          {usage.data && (
            <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
              <MetricCard
                label="Shu oydagi xarajat"
                value={`$${Number(usage.data.cost_usd).toFixed(2)}`}
                icon={Coins}
                color="gold"
                description={`Oylik chegara: $${Number(usage.data.budget_usd).toFixed(0)}`}
              />
              <MetricCard label="Tekshirilgan hisobotlar" value={usage.data.checks} icon={Sparkles} color="teal" />
              <MetricCard label="Muvaffaqiyatsiz so'rovlar" value={usage.data.failed} icon={TriangleAlert} color="red" />
              <MetricCard
                label="Navbatda"
                value={usage.data.queue}
                icon={ListChecks}
                color="blue"
                description={
                  usage.data.queue_note ||
                  (usage.data.oldest_waiting ? `Eng eskisi: ${formatDate(usage.data.oldest_waiting)}` : undefined)
                }
              />
            </div>
          )}

          <SettingsForm
            key={JSON.stringify(data)}
            settings={data}
            onSaved={() => {
              reload();
              usage.reload();
            }}
          />

          {usage.data && usage.data.by_model.length > 0 && (
            <Panel flush title="Modellar bo'yicha sarf" description="Joriy oy.">
              <div className="overflow-x-auto">
                <table className="w-full min-w-[560px] text-left text-sm">
                  <thead className="text-xs text-muted-foreground">
                    <tr>
                      <th className="px-5 py-3 font-medium">Model</th>
                      <th className="px-3 py-3 text-right font-medium">Tekshiruv</th>
                      <th className="px-3 py-3 text-right font-medium">Kirish tokeni</th>
                      <th className="px-3 py-3 text-right font-medium">Chiqish tokeni</th>
                      <th className="px-5 py-3 text-right font-medium">Narxi</th>
                    </tr>
                  </thead>
                  <tbody>
                    {usage.data.by_model.map((row) => (
                      <tr key={row.model} className="border-t tabular-nums">
                        <td className="px-5 py-3 font-medium">{row.model}</td>
                        <td className="px-3 py-3 text-right">{row.checks}</td>
                        <td className="px-3 py-3 text-right">{row.input_tokens.toLocaleString("ru-RU")}</td>
                        <td className="px-3 py-3 text-right">{row.output_tokens.toLocaleString("ru-RU")}</td>
                        <td className="px-5 py-3 text-right">${Number(row.cost).toFixed(4)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>
          )}
        </>
      )}
    </section>
  );
}

function SettingsForm({ settings, onSaved }: { settings: SettingsResponse; onSaved: () => void }) {
  const [draft, setDraft] = useState<Settings>(() => ({
    enabled: settings.enabled,
    external_processing_allowed: settings.external_processing_allowed,
    provider: settings.provider,
    model: settings.model,
    review_model: settings.review_model,
    auto_approve: settings.auto_approve,
    auto_reject: settings.auto_reject,
    min_confidence: settings.min_confidence,
    monthly_budget_usd: settings.monthly_budget_usd,
    max_files: settings.max_files,
    auto_submit_minutes: settings.auto_submit_minutes,
  }));
  const { busy, error, run } = useAction();
  const set = (values: Partial<Settings>) => setDraft((current) => ({ ...current, ...values }));

  const active = draft.provider || settings.engine.provider;
  const models = settings.providers.find((item) => item.code === active)?.models ?? [];
  const everyModel = settings.providers.flatMap((item) => item.models);

  return (
    <div className="grid items-start gap-5 xl:grid-cols-2">
      <Panel title="Ishga tushirish">
        <div className="space-y-3">
          <OfficeSwitch
            label="AI tekshiruvi yoqilgan"
            description="Yoqilganda yangi topshiriqlar odatda AI tekshiruvi bilan yaratiladi."
            checked={draft.enabled}
            onChange={(enabled) => set({ enabled })}
          />
          <OfficeSwitch
            label="Tashqi AI xizmatiga yuborishga ruxsat"
            description="Tashkilotning ma'lumotlarni qayta ishlash qoidalari ruxsat bergandan keyingina yoqing. Maxfiy topshiriqlar baribir yuborilmaydi."
            checked={draft.external_processing_allowed}
            onChange={(external_processing_allowed) => set({ external_processing_allowed })}
          />
          <OfficeSwitch
            label="AI o'zi tasdiqlashi mumkin"
            description="O'chirilsa, AI faqat xulosa beradi, qarorni tekshiruvchi qabul qiladi."
            checked={draft.auto_approve}
            onChange={(auto_approve) => set({ auto_approve })}
          />
          <OfficeSwitch
            label="AI o'zi rad etishi mumkin"
            description="O'chirilsa, mos kelmagan hisobot ham tekshiruvchiga yuboriladi."
            checked={draft.auto_reject}
            onChange={(auto_reject) => set({ auto_reject })}
          />
        </div>
      </Panel>

      <Panel
        title="Provayder va cheklovlar"
        description="API kalit bu yerda kiritilmaydi. Uni serverdagi .env fayliga yozasiz."
      >
        <div className="space-y-4">
          <ul className="space-y-2">
            {settings.providers.map((item) => (
              <li key={item.code} className="flex flex-wrap items-center justify-between gap-2 rounded-[14px] bg-muted px-4 py-3 text-sm">
                <span className="font-medium">{item.label}</span>
                <span className={item.key_set ? "text-[#286747]" : "text-muted-foreground"}>
                  {item.key_set ? "Kalit kiritilgan" : `Kalit yo'q (${item.key_env})`}
                </span>
              </li>
            ))}
          </ul>
          <div className="grid gap-4 sm:grid-cols-2">
            <Choice
              label="Provayder"
              value={draft.provider}
              empty={`.env bo'yicha (${settings.providers.find((item) => item.code === settings.engine.provider)?.label ?? "tanlanmagan"})`}
              options={settings.providers.map((item) => [item.code, item.label])}
              onChange={(provider) => set({ provider, model: "", review_model: "" })}
            />
            <Choice
              label="Asosiy model"
              value={draft.model}
              empty="Provayderning standart modeli"
              options={models.map((item) => [item, item])}
              onChange={(model) => set({ model })}
            />
            <Choice
              label="Shubhali holatlar uchun model"
              value={draft.review_model}
              empty="Tanlanmagan"
              options={everyModel.map((item) => [item, item])}
              onChange={(review_model) => set({ review_model })}
            />
            <OfficeInput
              label="Eng kam ishonch, %"
              type="number"
              min={0}
              max={100}
              value={draft.min_confidence}
              onChange={(event) => set({ min_confidence: Number(event.target.value) })}
            />
            <OfficeInput
              label="Oylik chegara, AQSH dollari"
              type="number"
              min={0}
              step="1"
              value={draft.monthly_budget_usd}
              onChange={(event) => set({ monthly_budget_usd: event.target.value })}
            />
            <OfficeInput
              label="Bitta hisobotda ko'pi bilan fayl"
              type="number"
              min={1}
              value={draft.max_files}
              onChange={(event) => set({ max_files: Number(event.target.value) })}
            />
            <OfficeInput
              label="Avtomatik yuborish, daqiqa"
              type="number"
              min={0}
              value={draft.auto_submit_minutes}
              onChange={(event) => set({ auto_submit_minutes: Number(event.target.value) })}
            />
          </div>
          <p className="text-xs leading-5 text-muted-foreground">
            Avtomatik yuborish: Telegramga tashlangan fayllardan keyin shuncha vaqt o'tsa, hisobot o'zi tekshirishga
            yuboriladi. 0 bo'lsa, ijrochi tugmani bosadi. Oylik chegara tugasa, hisobotlar tekshiruvchiga yuboriladi.
          </p>
          <ErrorNote text={error} />
          <button
            type="button"
            disabled={busy}
            className={primaryButton}
            onClick={async () => {
              if (await run(() => api.patch("/ai/settings/", draft))) onSaved();
            }}
          >
            Saqlash
          </button>
        </div>
      </Panel>
    </div>
  );
}

function Choice({
  label,
  value,
  empty,
  options,
  onChange,
}: {
  label: string;
  value: string;
  empty: string;
  options: [string, string][];
  onChange: (value: string) => void;
}) {
  return (
    <div className="space-y-2">
      <p className="text-sm font-medium">{label}</p>
      <OfficeSelect
        aria-label={label}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={selectClass}
      >
        <option value="">{empty}</option>
        {options.map(([code, text]) => (
          <option key={code} value={code}>
            {text}
          </option>
        ))}
      </OfficeSelect>
    </div>
  );
}
