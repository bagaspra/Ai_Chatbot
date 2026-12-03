"use client";

import { AlertTriangle, BarChart3 } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ChartPayload } from "@/lib/api-types";
import { normalizeChartSpec } from "@/lib/sse-parser.mjs";

const SERIES_COLORS = [
  "#2563eb",
  "#0ea5e9",
  "#10b981",
  "#f59e0b",
  "#ef4444",
  "#8b5cf6",
];

function formatCompactNumber(value: unknown): string {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return String(value ?? "");
  }
  if (Math.abs(value) >= 1_000_000_000) {
    return `${(value / 1_000_000_000).toFixed(1)}M`;
  }
  if (Math.abs(value) >= 1_000_000) {
    return `${(value / 1_000_000).toFixed(1)}Jt`;
  }
  return new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 }).format(value);
}

function formatTooltipNumber(value: unknown): string {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    return String(value ?? "");
  }
  return new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 }).format(value);
}

interface AnalyticsChartProps {
  spec: ChartPayload | unknown;
}

export function AnalyticsChart({ spec }: AnalyticsChartProps) {
  const validated = normalizeChartSpec(spec);

  if (!validated.ok) {
    return (
      <div className="mt-3 flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
        <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span>Grafik dilewati: {validated.reason}</span>
      </div>
    );
  }

  const { chart } = validated;
  const primarySeries = chart.series[0];

  return (
    <figure className="mt-3 rounded-xl border border-border bg-card p-4 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
      <figcaption className="mb-3 flex items-center justify-between gap-2">
        <span className="flex items-center gap-2 text-xs font-semibold text-foreground sm:text-sm">
          <BarChart3 className="h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
          {chart.title}
        </span>
        <span className="rounded bg-muted px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
          {chart.chart_type}
        </span>
      </figcaption>

      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          {chart.chart_type === "bar" ? (
            <BarChart data={chart.data} margin={{ top: 8, right: 16, left: 4, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
              <XAxis
                dataKey={chart.x_key}
                tick={{ fontSize: 11 }}
                tickLine={false}
              />
              <YAxis
                tickFormatter={formatCompactNumber}
                tick={{ fontSize: 11 }}
                tickLine={false}
                width={52}
              />
              <Tooltip
                formatter={(val) => formatTooltipNumber(val)}
                contentStyle={{
                  borderRadius: "0.5rem",
                  fontSize: "12px",
                }}
              />
              <Legend wrapperStyle={{ fontSize: "12px" }} />
              {chart.series.map((series, idx) => (
                <Bar
                  key={series.key}
                  dataKey={series.key}
                  name={series.label}
                  fill={SERIES_COLORS[idx % SERIES_COLORS.length]}
                  radius={[4, 4, 0, 0]}
                />
              ))}
            </BarChart>
          ) : chart.chart_type === "line" ? (
            <LineChart data={chart.data} margin={{ top: 8, right: 16, left: 4, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" opacity={0.25} />
              <XAxis
                dataKey={chart.x_key}
                tick={{ fontSize: 11 }}
                tickLine={false}
              />
              <YAxis
                tickFormatter={formatCompactNumber}
                tick={{ fontSize: 11 }}
                tickLine={false}
                width={52}
              />
              <Tooltip
                formatter={(val) => formatTooltipNumber(val)}
                contentStyle={{
                  borderRadius: "0.5rem",
                  fontSize: "12px",
                }}
              />
              <Legend wrapperStyle={{ fontSize: "12px" }} />
              {chart.series.map((series, idx) => (
                <Line
                  key={series.key}
                  type="monotone"
                  dataKey={series.key}
                  name={series.label}
                  stroke={SERIES_COLORS[idx % SERIES_COLORS.length]}
                  strokeWidth={2.5}
                  dot={{ r: 4 }}
                  activeDot={{ r: 6 }}
                />
              ))}
            </LineChart>
          ) : (
            <PieChart>
              <Tooltip
                formatter={(val) => formatTooltipNumber(val)}
                contentStyle={{
                  borderRadius: "0.5rem",
                  fontSize: "12px",
                }}
              />
              <Legend wrapperStyle={{ fontSize: "12px" }} />
              <Pie
                data={chart.data}
                dataKey={primarySeries.key}
                nameKey={chart.x_key}
                cx="50%"
                cy="50%"
                outerRadius={84}
                innerRadius={42}
                paddingAngle={2}
              >
                {chart.data.map((_, idx) => (
                  <Cell
                    key={`slice-${idx}`}
                    fill={SERIES_COLORS[idx % SERIES_COLORS.length]}
                  />
                ))}
              </Pie>
            </PieChart>
          )}
        </ResponsiveContainer>
      </div>
    </figure>
  );
}
