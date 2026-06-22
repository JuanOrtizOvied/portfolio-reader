"use client";

/**
 * GeographicPie — small pie chart for foco_geografico attribute.
 *
 * Renders when the attribute value contains percentage data in a
 * parseable format (e.g. "Global 60%, EEUU 40%").
 */

import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from "recharts";

// ---------------------------------------------------------------------------
// Color palette — consistent across all fund cards
// ---------------------------------------------------------------------------

const GEO_COLORS = [
  "#1A365D",
  "#2563EB",
  "#0891B2",
  "#7C3AED",
  "#16A34A",
  "#EA580C",
  "#D4A847",
  "#BE185D",
];

// ---------------------------------------------------------------------------
// Parse helper — extracts "Label X%" pairs from a string
// ---------------------------------------------------------------------------

interface PieEntry {
  name: string;
  value: number;
}

export function parsePercentageString(raw: string): PieEntry[] {
  // Match patterns like "Global 60%, EEUU 40%" or "América 50% / Europa 50%"
  const regex = /([A-Za-záéíóúÁÉÍÓÚñÑ\s]+?)\s*(\d+(?:\.\d+)?)\s*%/g;
  const entries: PieEntry[] = [];
  let match: RegExpExecArray | null;

  while ((match = regex.exec(raw)) !== null) {
    const name = match[1].trim();
    const value = parseFloat(match[2]);
    if (name && value > 0) {
      entries.push({ name, value });
    }
  }

  return entries;
}

// ---------------------------------------------------------------------------
// Custom tooltip
// ---------------------------------------------------------------------------

function GeoTooltip({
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

export interface GeographicPieProps {
  value: string;
}

export function GeographicPie({ value }: GeographicPieProps) {
  const data = parsePercentageString(value);
  if (data.length < 2) return null;

  return (
    <div className="flex flex-col items-center gap-1">
      <p className="text-xs font-medium text-[#64748B]">Foco geográfico</p>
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
                key={`geo-${index}`}
                fill={GEO_COLORS[index % GEO_COLORS.length]}
                stroke="white"
                strokeWidth={1}
              />
            ))}
          </Pie>
          <Tooltip content={<GeoTooltip />} />
        </PieChart>
      </ResponsiveContainer>
      <div className="flex flex-wrap justify-center gap-x-2 gap-y-0.5">
        {data.map((entry, index) => (
          <span key={entry.name} className="flex items-center gap-1 text-xs">
            <span
              className="h-2 w-2 rounded-full"
              style={{ backgroundColor: GEO_COLORS[index % GEO_COLORS.length] }}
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
