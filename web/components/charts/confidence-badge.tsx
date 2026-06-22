"use client";

/**
 * ConfidenceBadge — colored dot indicating attribute confidence level.
 *
 * Colors: green (high), yellow (medium), red (low).
 * Shows a tooltip on hover with confidence level, source type, and source detail.
 */

import { useState } from "react";
import type { FundAttribute } from "@/lib/types";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

type Confidence = FundAttribute["confidence"];
type SourceType = FundAttribute["source"];

// ---------------------------------------------------------------------------
// Config
// ---------------------------------------------------------------------------

const CONFIDENCE_CONFIG: Record<
  Confidence,
  { color: string; label: string }
> = {
  high: { color: "#16A34A", label: "Alta confianza" },
  medium: { color: "#EAB308", label: "Confianza media" },
  low: { color: "#DC2626", label: "Baja confianza" },
};

const SOURCE_LABELS: Record<SourceType, string> = {
  document: "Documento",
  web: "Web",
  inference: "Inferido",
};

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export interface ConfidenceBadgeProps {
  confidence: Confidence;
  source: SourceType;
  sourceDetail?: string;
}

export function ConfidenceBadge({
  confidence,
  source,
  sourceDetail,
}: ConfidenceBadgeProps) {
  const [open, setOpen] = useState(false);
  const config = CONFIDENCE_CONFIG[confidence];
  const isWebSource = source === "web" && sourceDetail;

  return (
    <span className="relative inline-flex items-center">
      <button
        type="button"
        className="h-3 w-3 rounded-full focus:outline-none focus:ring-2 focus:ring-offset-1"
        style={{ backgroundColor: config.color, boxShadow: `0 0 0 2px ${config.color}22` }}
        onMouseEnter={() => setOpen(true)}
        onMouseLeave={() => setOpen(false)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        aria-label={`${config.label} — ${SOURCE_LABELS[source]}`}
      />

      {open && (
        <span
          role="tooltip"
          className="absolute bottom-full left-1/2 z-50 mb-2 -translate-x-1/2 min-w-max max-w-xs rounded-lg bg-gray-900 px-3 py-2 text-xs text-white shadow-lg"
        >
          <span className="flex flex-col gap-0.5">
            <span className="font-medium">{config.label}</span>
            <span className="text-gray-400">
              Fuente: {SOURCE_LABELS[source]}
            </span>
            {sourceDetail && isWebSource ? (
              <a
                href={sourceDetail}
                target="_blank"
                rel="noopener noreferrer"
                className="underline text-purple-300 hover:text-purple-200 truncate"
                onClick={(e) => e.stopPropagation()}
              >
                {sourceDetail}
              </a>
            ) : sourceDetail ? (
              <span className="text-gray-300">{sourceDetail}</span>
            ) : null}
          </span>
          {/* Arrow */}
          <span className="absolute left-1/2 top-full h-0 w-0 -translate-x-1/2 border-x-4 border-t-4 border-x-transparent border-t-gray-900" />
        </span>
      )}
    </span>
  );
}
