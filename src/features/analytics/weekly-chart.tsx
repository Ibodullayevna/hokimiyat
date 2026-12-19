import {
  ResponsiveContainer,
  AreaChart,
  Area,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
} from "recharts";

import type { Task } from "../../shared/types/domain";
import { weeklyMetrics } from "./analytics.utils";

interface WeeklyChartProps {
  tasks: Task[];
  endDate?: string;
}

const series = [
  {
    key: "issued",
    label: "Berilgan",
    color: "#ba9654",
  },
  {
    key: "completed",
    label: "Bajarilgan",
    color: "#258269",
  },
  {
    key: "overdue",
    label: "Kechikkan",
    color: "#c56865",
  },
];

export function WeeklyChart({
  tasks,
  endDate,
}: WeeklyChartProps) {
  const data = weeklyMetrics(tasks, endDate);

  return (
    <section className="min-w-0 rounded-[20px] border bg-card p-5">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold">
            Haftalik ijro dinamikasi
          </h2>

          <p className="mt-1 text-xs text-muted-foreground">
            {data[0].date} — {data[6].date}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-4">
          {series.map((item) => (
            <div
              key={item.key}
              className="flex items-center gap-2 text-xs text-muted-foreground"
            >
              <span
                className="size-2.5 rounded-full"
                style={{ backgroundColor: item.color }}
              />

              {item.label}
            </div>
          ))}
        </div>
      </div>

      <div className="h-[280px] w-full min-w-0">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart
            data={data}
            margin={{
              top: 10,
              right: 12,
              bottom: 4,
              left: -16,
            }}
          >
            <defs>
              {series.map((item) => (
                <linearGradient
                  key={item.key}
                  id={`weekly-${item.key}`}
                  x1="0"
                  y1="0"
                  x2="0"
                  y2="1"
                >
                  <stop
                    offset="0%"
                    stopColor={item.color}
                    stopOpacity={0.2}
                  />

                  <stop
                    offset="100%"
                    stopColor={item.color}
                    stopOpacity={0.01}
                  />
                </linearGradient>
              ))}
            </defs>

            <CartesianGrid
              stroke="#e3e8e3"
              strokeDasharray="4 5"
              vertical={false}
            />

            <XAxis
              dataKey="label"
              axisLine={false}
              tickLine={false}
              tick={{ fill: "#718078", fontSize: 12 }}
              dy={8}
            />

            <YAxis
              allowDecimals={false}
              axisLine={false}
              tickLine={false}
              tick={{ fill: "#718078", fontSize: 12 }}
            />

            <Tooltip
              contentStyle={{
                borderRadius: 16,
                border: "1px solid #dfe5df",
                background: "#fcfbf8",
                boxShadow: "0 8px 28px rgba(23,62,59,.10)",
                padding: "12px 16px",
                fontSize: 13,
              }}
            />

            {series.map((item) => (
              <Area
                key={item.key}
                dataKey={item.key}
                name={item.label}
                type="monotone"
                stroke={item.color}
                strokeWidth={2.5}
                fill={`url(#weekly-${item.key})`}
                animationDuration={500}
                activeDot={{ r: 5 }}
                dot={{
                  r: 3,
                  fill: item.color,
                  strokeWidth: 0,
                }}
              />
            ))}
          </AreaChart>
        </ResponsiveContainer>
      </div>

      <p className="mt-4 text-xs text-muted-foreground">
        Kechikkanlar amaldagi bosqich muddati bo'yicha hisoblangan.
      </p>
    </section>
  );
}
