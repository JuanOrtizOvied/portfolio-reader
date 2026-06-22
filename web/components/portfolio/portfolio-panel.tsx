"use client";

import { usePortfolio } from "@/components/portfolio/portfolio-context";
import { PortfolioDonut } from "@/components/charts/portfolio-donut";
import type { PortfolioFund, InvestigationStatus } from "@/components/portfolio/portfolio-context";

// ---------------------------------------------------------------------------
// Formatters
// ---------------------------------------------------------------------------

function formatMoney(amount: number, currency: "PEN" | "USD"): string {
  const locale = "es-PE";
  const symbol = currency === "PEN" ? "S/ " : "$ ";
  const formatted = amount.toLocaleString(locale, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  });
  return `${symbol}${formatted}`;
}

// ---------------------------------------------------------------------------
// Status badge
// ---------------------------------------------------------------------------

type BadgeVariant = "amber" | "blue" | "green";

function StatusBadge({
  variant,
  label,
}: {
  variant: BadgeVariant;
  label: string;
}) {
  const variantClasses: Record<BadgeVariant, string> = {
    amber:
      "bg-amber-50 text-amber-700 border-amber-200",
    blue: "bg-blue-50 text-blue-700 border-blue-200",
    green: "bg-green-50 text-green-700 border-green-200",
  };

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${variantClasses[variant]}`}
    >
      {label}
    </span>
  );
}

function PortfolioStatusBadge({
  funds,
  confirmed,
  investigationStatus,
}: {
  funds: PortfolioFund[];
  confirmed: boolean;
  investigationStatus: Map<string, InvestigationStatus>;
}) {
  if (!funds.length) return null;

  if (!confirmed) {
    return (
      <StatusBadge variant="amber" label="⏳ Pendiente de confirmación" />
    );
  }

  const total = funds.length;
  const done = funds.filter(
    (f) => investigationStatus.get(f.name) === "done",
  ).length;

  if (done === total && total > 0) {
    return <StatusBadge variant="green" label="✅ Análisis completo" />;
  }

  return (
    <StatusBadge
      variant="blue"
      label={`🔄 Investigando ${done}/${total} fondos`}
    />
  );
}

// ---------------------------------------------------------------------------
// Fund row
// ---------------------------------------------------------------------------

const SEGMENT_COLORS = [
  "#1A365D",
  "#D4A847",
  "#2563EB",
  "#16A34A",
  "#7C3AED",
  "#EA580C",
  "#0891B2",
  "#BE185D",
];

function FundRow({
  fund,
  colorIndex,
}: {
  fund: PortfolioFund;
  colorIndex: number;
}) {
  const color = SEGMENT_COLORS[colorIndex % SEGMENT_COLORS.length];

  return (
    <div className="flex items-center justify-between gap-2 py-2">
      <div className="flex items-center gap-2 min-w-0">
        {/* Color swatch matching the donut segment */}
        <span
          className="h-2.5 w-2.5 shrink-0 rounded-full"
          style={{ backgroundColor: color }}
          aria-hidden="true"
        />
        <span className="truncate text-sm text-[#1E293B] font-medium">
          {fund.name}
        </span>
      </div>
      <div className="flex flex-col items-end shrink-0">
        <span className="tabular-nums text-sm font-semibold text-[#D4A847]">
          {formatMoney(fund.amount, fund.currency)}
        </span>
        <span className="tabular-nums text-xs text-[#64748B]">
          {fund.percentage.toFixed(1)}%
        </span>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main panel
// ---------------------------------------------------------------------------

export function PortfolioPanel() {
  const { funds, confirmed, investigationStatus } = usePortfolio();

  const isEmpty = funds.length === 0;

  return (
    <aside className="flex flex-col gap-4 overflow-y-auto border-l border-slate-100 bg-[#F8FAFC] p-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-[#1E293B]">
          Tu portafolio
        </h2>
        {!isEmpty && (
          <span className="tabular-nums text-xs text-[#64748B]">
            {funds.length} {funds.length === 1 ? "fondo" : "fondos"}
          </span>
        )}
      </div>

      {/* Status badge */}
      {!isEmpty && (
        <PortfolioStatusBadge
          funds={funds}
          confirmed={confirmed}
          investigationStatus={investigationStatus}
        />
      )}

      {isEmpty ? (
        // Empty state
        <div className="flex flex-1 flex-col items-center justify-center gap-3 py-12 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-2xl">
            📊
          </div>
          <p className="text-sm leading-relaxed text-[#64748B]">
            Tu portafolio aparecerá aquí conforme compartas tu información
          </p>
        </div>
      ) : (
        <>
          {/* Donut chart */}
          <div className="rounded-xl bg-white p-3 shadow-sm">
            <PortfolioDonut funds={funds} />
          </div>

          {/* Fund list */}
          <div className="rounded-xl bg-white px-3 shadow-sm">
            <div className="divide-y divide-slate-100">
              {funds.map((fund, index) => (
                <FundRow
                  key={`${fund.name}-${index}`}
                  fund={fund}
                  colorIndex={index}
                />
              ))}
            </div>
          </div>
        </>
      )}
    </aside>
  );
}
