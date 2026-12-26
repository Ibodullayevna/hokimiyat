import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { EmptyState } from "../../shared/components/feedback/empty-state";
import type { Stats } from "./stats.types";

export type Interval = "day" | "week" | "month" | "year";

const MONTHS = ["yan", "fev", "mar", "apr", "may", "iyn", "iyl", "avg", "sen", "okt", "noy", "dek"];

function label(value: string, interval: Interval) {
  const [year, month, day] = value.split("-");
  if (interval === "year") return year;
  const name = MONTHS[Number(month) - 1];
  return interval === "month" ? `${name} ${year}` : `${Number(day)}-${name}`;
}

function shift(value: string, interval: Interval) {
  const date = new Date(`${value}T00:00:00Z`);
  if (interval === "day") date.setUTCDate(date.getUTCDate() + 1);
  if (interval === "week") date.setUTCDate(date.getUTCDate() + 7);
  if (interval === "month") date.setUTCMonth(date.getUTCMonth() + 1);
  if (interval === "year") date.setUTCFullYear(date.getUTCFullYear() + 1);
  return date.toISOString().slice(0, 10);
}

/** The API returns only periods with events; a period without them is a real zero. */
function fillGaps(points: Stats["trend"], interval: Interval) {
  if (!points.length) return [];
  const known = new Map(points.map((point) => [point.date, point]));
  const last = points[points.length - 1].date;
  const result: Stats["trend"] = [];
  for (let date = points[0].date; date <= last && result.length < 800; date = shift(date, interval)) {
    result.push(known.get(date) ?? { date, created: 0, completed: 0 });
  }
  return result;
}

export function TrendChart({ points, interval }: { points: Stats["trend"]; interval: Interval }) {
  const data = fillGaps(points, interval).map((point) => ({ ...point, label: label(point.date, interval) }));

  if (!data.length) return <EmptyState title="Tanlangan davrda topshiriq yo'q" />;

  return (
    <div className="h-72">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 4, right: 12, left: -16, bottom: 0 }}>
          <CartesianGrid stroke="#e8ede8" vertical={false} />
          <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#64756d" }} tickLine={false} axisLine={false} minTickGap={24} />
          <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#64756d" }} tickLine={false} axisLine={false} />
          <Tooltip
            contentStyle={{ background: "#fcfbf7", border: "1px solid #dce3dc", borderRadius: 14, color: "#263833" }}
          />
          <Legend
            verticalAlign="top"
            align="left"
            height={34}
            formatter={(value) => <span style={{ color: "#263833", fontSize: 13 }}>{value}</span>}
          />
          <Line
            isAnimationActive={false}
            dataKey="created"
            name="Berilgan"
            stroke="#2f6fa8"
            strokeWidth={2}
            dot={data.length < 15 ? { r: 4, strokeWidth: 0, fill: "#2f6fa8" } : false}
            activeDot={{ r: 5 }}
          />
          <Line
            isAnimationActive={false}
            dataKey="completed"
            name="Bajarilgan"
            stroke="#1f8a5f"
            strokeWidth={2}
            dot={data.length < 15 ? { r: 4, strokeWidth: 0, fill: "#1f8a5f" } : false}
            activeDot={{ r: 5 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
