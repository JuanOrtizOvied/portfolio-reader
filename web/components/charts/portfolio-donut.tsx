"use client";

import {
  PieChart,
  Pie,
  Cell,
  Tooltip,
  ResponsiveContainer,
  Label,
} from "recharts";
import type { PortfolioFund } from "@/components/portfolio/portfolio-context";

// ---------------------------------------------------------------------------
// Color palette for fund segments
// ---------------------------------------------------------------------------

const SEGMENT_COLORS = [
  "#1A365D", // Deep blue — primary
  "#D4A847", // Gold — accent
  "#2563EB", // Mid blue
  "#16A34A", // Green
  "#7C3AED", // Purple
  "#EA580C", // Orange
  "#0891B2", // Cyan
  "#BE185D", // Pink
];

function getSegmentColor(index: number): string {
  return SEGMENT_COLORS[index % SEGMENT_COLORS.length];
}

// ---------------------------------------------------------------------------
// Formatters
// ---------------------------------------------------------------------------

function formatAmount(amount: number, currency: "PEN" | "USD"): string {
  const symbol = currency === "PEN" ? "S/ " : "$ ";
  return `${symbol}${amount.toLocaleString("es-PE", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  })}`;
}

// ---------------------------------------------------------------------------
// Custom tooltip
// ---------------------------------------------------------------------------

type TooltipEntry = {
  fund: PortfolioFund;
};

const CustomTooltip = ({ active, payload }: { active?: boolean; payload?: Array<{ payload?: TooltipEntry }> }) => {
  if (!active || !payload?.length) return null;
  const entry = payload[0]?.payload as TooltipEntry | undefined;
  if (!entry) return null;
  const { fund } = entry;

  return (
    <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 shadow-lg text-sm">
      <p className="font-semibold text-[#1E293B]">{fund.name}</p>
      <p className="text-[#D4A847] tabular-nums">
        {formatAmount(fund.amount, fund.currency)}
      </p>
      <p className="text-[#64748B] tabular-nums">{fund.percentage.toFixed(1)}%</p>
    </div>
  );
};

// ---------------------------------------------------------------------------
// Center label — rendered via Recharts <Label> inside <Pie>
// ---------------------------------------------------------------------------

type CenterLabelProps = {
  viewBox?: { cx?: number; cy?: number };
  totalFormatted: string;
  symbol: string;
};

function CenterLabel({ viewBox, totalFormatted, symbol }: CenterLabelProps) {
  const cx = viewBox?.cx ?? 0;
  const cy = viewBox?.cy ?? 0;
  return (
    <g>
      <text
        x={cx}
        y={cy - 8}
        textAnchor="middle"
        fill="#64748B"
        fontSize={11}
        fontFamily="Inter, sans-serif"
      >
        {symbol}
      </text>
      <text
        x={cx}
        y={cy + 10}
        textAnchor="middle"
        fill="#1E293B"
        fontSize={13}
        fontWeight={600}
        fontFamily="Inter, sans-serif"
      >
        {totalFormatted}
      </text>
    </g>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export type PortfolioDonutProps = {
  funds: PortfolioFund[];
};

export function PortfolioDonut({ funds }: PortfolioDonutProps) {
  if (!funds.length) return null;

  const data = funds.map((fund) => ({
    name: fund.name,
    value: fund.amount,
    fund,
  }));

  const currency = funds[0]?.currency ?? "PEN";
  const totalAmount = funds.reduce((sum, f) => sum + f.amount, 0);
  const symbol = currency === "PEN" ? "S/" : "$";
  const totalFormatted = totalAmount.toLocaleString("es-PE", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  });

  return (
    <ResponsiveContainer width="100%" height={200}>
      <PieChart>
        <Pie
          data={data}
          cx="50%"
          cy="50%"
          innerRadius={58}
          outerRadius={86}
          dataKey="value"
          paddingAngle={2}
          labelLine={false}
        >
          {data.map((_entry, index) => (
            <Cell
              key={`cell-${index}`}
              fill={getSegmentColor(index)}
              stroke="white"
              strokeWidth={1}
            />
          ))}
          {/* Single label centered in the donut hole */}
          <Label
            content={
              <CenterLabel
                totalFormatted={totalFormatted}
                symbol={symbol}
              />
            }
            position="center"
          />
        </Pie>
        <Tooltip content={<CustomTooltip />} cursor={false} />
      </PieChart>
    </ResponsiveContainer>
  );
}
