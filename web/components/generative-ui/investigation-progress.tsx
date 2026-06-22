"use client";

/**
 * InvestigationProgress — shows per-fund investigation status during analysis.
 *
 * Statuses: pending (⏳), investigating (🔄 X/10), done (✅).
 * Updates in place — the component re-renders as props change.
 * Transitions use a subtle CSS fade when a fund moves to "done".
 */

const TOTAL_ATTRIBUTES = 10;

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface InvestigationProgressFund {
  name: string;
  status: "pending" | "investigating" | "done";
  attributesCompleted: number;
}

export interface InvestigationProgressProps {
  funds: Array<{
    name: string;
    status: "pending" | "investigating" | "done";
    attributes_completed: number;
  }>;
}

// ---------------------------------------------------------------------------
// Status icon + label
// ---------------------------------------------------------------------------

function StatusIndicator({
  status,
  attributesCompleted,
}: {
  status: InvestigationProgressFund["status"];
  attributesCompleted: number;
}) {
  if (status === "done") {
    return (
      <span
        className="flex items-center gap-1 text-xs font-medium text-[#16A34A] transition-all duration-500 ease-in"
      >
        ✅ <span>Completado</span>
      </span>
    );
  }

  if (status === "investigating") {
    return (
      <span className="flex items-center gap-1 text-xs font-medium text-blue-600">
        🔄{" "}
        <span className="tabular-nums">
          {attributesCompleted}/{TOTAL_ATTRIBUTES} atributos
        </span>
      </span>
    );
  }

  return (
    <span className="flex items-center gap-1 text-xs text-[#64748B]">
      ⏳ <span>Pendiente</span>
    </span>
  );
}

// ---------------------------------------------------------------------------
// Progress bar
// ---------------------------------------------------------------------------

function ProgressBar({
  status,
  attributesCompleted,
}: {
  status: InvestigationProgressFund["status"];
  attributesCompleted: number;
}) {
  const percent =
    status === "done"
      ? 100
      : status === "investigating"
        ? Math.round((attributesCompleted / TOTAL_ATTRIBUTES) * 100)
        : 0;

  const barColor =
    status === "done"
      ? "#16A34A"
      : status === "investigating"
        ? "#1A365D"
        : "#E2E8F0";

  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
      <div
        className="h-full rounded-full transition-all duration-700 ease-out"
        style={{ width: `${percent}%`, backgroundColor: barColor }}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// Fund row
// ---------------------------------------------------------------------------

function FundProgressRow({
  fund,
}: {
  fund: InvestigationProgressFund;
}) {
  return (
    <div className="flex flex-col gap-1 rounded-lg border border-slate-100 bg-white px-3 py-2.5">
      <div className="flex items-center justify-between gap-2">
        <span className="truncate text-sm font-medium text-[#1E293B]">
          {fund.name}
        </span>
        <StatusIndicator
          status={fund.status}
          attributesCompleted={fund.attributesCompleted}
        />
      </div>
      <ProgressBar
        status={fund.status}
        attributesCompleted={fund.attributesCompleted}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export function InvestigationProgress({ funds }: InvestigationProgressProps) {
  const doneCount = funds.filter((f) => f.status === "done").length;
  const total = funds.length;

  const normalizedFunds: InvestigationProgressFund[] = funds.map((f) => ({
    name: f.name,
    status: f.status,
    attributesCompleted: f.attributes_completed,
  }));

  return (
    <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-[#F8FAFC] p-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-[#1E293B]">
          Investigando fondos
        </h3>
        <span className="tabular-nums text-xs text-[#64748B]">
          {doneCount}/{total} completados
        </span>
      </div>

      {/* Overall progress */}
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
        <div
          className="h-full rounded-full bg-[#1A365D] transition-all duration-700 ease-out"
          style={{ width: `${total > 0 ? (doneCount / total) * 100 : 0}%` }}
        />
      </div>

      {/* Fund rows */}
      <div className="flex flex-col gap-2">
        {normalizedFunds.map((fund) => (
          <FundProgressRow key={fund.name} fund={fund} />
        ))}
      </div>
    </div>
  );
}
