"use client";

/**
 * AssetClassPie — small pie chart for clase_activo attribute.
 *
 * Renders when the attribute value contains percentage data in a
 * parseable format (e.g. "Renta Variable 70%, Renta Fija 30%").
 */

import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from "recharts";
import { parsePercentageString } from "./geographic-pie";

// ---------------------------------------------------------------------------
// Color palette — distinct from geo palette for visual differentiation
// ---------------------------------------------------------------------------

const ASSET_COLORS = [
  "#D4A847",
  "#EA580C",
  "#16A34A",
  "#7C3AED",
  "#1A365D",
  "#0891B2",
  "#BE185D",
  "#2563EB",
];

// ---------------------------------------------------------------------------
// Custom tooltip
// ---------------------------------------------------------------------------

function AssetTooltip({
  active,
  payload,
}: {
  active?: boolean;
  payload?: Array<{ name?: string; value?: number }>;
}) {
  if (!active || !payload?.length) return null;
  const item = payload[0];
  return (
    <div className="rounded-lg border border-slate-200 bg-white px-2 py-1.5 text-xs shadow">
      <span className="font-medium text-[#1E293B]">{item?.name}</span>
      <span className="ml-2 tabular-nums text-[#64748B]">
        {item?.value?.toFixed(1)}%
      </span>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export interface AssetClassPieProps {
  value: string;
}

export function AssetClassPie({ value }: AssetClassPieProps) {
  const data = parsePercentageString(value);
  if (data.length < 2) return null;

  return (
    <div className="flex flex-col items-center gap-1">
      <p className="text-xs font-medium text-[#64748B]">Clase de activo</p>
      <ResponsiveContainer width={120} height={120}>
        <PieChart>
          <Pie
            data={data}
            cx="50%"
            cy="50%"
            outerRadius={50}
            dataKey="value"
            paddingAngle={2}
            labelLine={false}
          >
            {data.map((_entry, index) => (
              <Cell
                key={`asset-${index}`}
                fill={ASSET_COLORS[index % ASSET_COLORS.length]}
                stroke="white"
                strokeWidth={1}
              />
            ))}
          </Pie>
          <Tooltip content={<AssetTooltip />} />
        </PieChart>
      </ResponsiveContainer>
      <div className="flex flex-wrap justify-center gap-x-2 gap-y-0.5">
        {data.map((entry, index) => (
          <span key={entry.name} className="flex items-center gap-1 text-xs">
            <span
              className="h-2 w-2 rounded-full"
              style={{
                backgroundColor: ASSET_COLORS[index % ASSET_COLORS.length],
              }}
            />
            <span className="text-[#1E293B]">{entry.name}</span>
            <span className="tabular-nums text-[#64748B]">
              {entry.value.toFixed(0)}%
            </span>
          </span>
        ))}
      </div>
    </div>
  );
}
