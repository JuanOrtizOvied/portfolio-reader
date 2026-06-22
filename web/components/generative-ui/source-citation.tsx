"use client";

/**
 * SourceCitation — clickable badge with tooltip showing source detail.
 *
 * - "doc" badge: shows filename and page number
 * - "web" badge: shows clickable URL (opens in new tab)
 * - "inferido" badge: shows "Dato inferido por el modelo"
 */

import { useState } from "react";
import type { FundAttribute } from "@/lib/types";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

type SourceType = FundAttribute["source"];

// ---------------------------------------------------------------------------
// Badge config per source type
// ---------------------------------------------------------------------------

const SOURCE_CONFIG: Record<
  SourceType,
  { label: string; bgClass: string; textClass: string }
> = {
  document: {
    label: "doc",
    bgClass: "bg-blue-50",
    textClass: "text-blue-700",
  },
  web: {
    label: "web",
    bgClass: "bg-purple-50",
    textClass: "text-purple-700",
  },
  inference: {
    label: "inferido",
    bgClass: "bg-slate-100",
    textClass: "text-slate-600",
  },
};

// ---------------------------------------------------------------------------
// Tooltip content
// ---------------------------------------------------------------------------

function TooltipContent({
  source,
  sourceDetail,
}: {
  source: SourceType;
  sourceDetail?: string;
}) {
  if (source === "document") {
    return (
      <span>
        {sourceDetail ? (
          <>
            <span className="font-medium">Documento:</span> {sourceDetail}
          </>
        ) : (
          "Documento adjunto"
        )}
      </span>
    );
  }

  if (source === "web") {
    return sourceDetail ? (
      <a
        href={sourceDetail}
        target="_blank"
        rel="noopener noreferrer"
        className="underline text-purple-300 hover:text-purple-200"
        onClick={(e) => e.stopPropagation()}
      >
        {sourceDetail}
      </a>
    ) : (
      <span>Fuente web</span>
    );
  }

  return <span>Dato inferido por el modelo</span>;
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export interface SourceCitationProps {
  source: SourceType;
  sourceDetail?: string;
}

export function SourceCitation({ source, sourceDetail }: SourceCitationProps) {
  const [open, setOpen] = useState(false);
  const config = SOURCE_CONFIG[source];

  return (
    <span className="relative inline-block">
      <button
        type="button"
        className={`inline-flex items-center rounded px-1.5 py-0.5 text-xs font-medium transition-opacity hover:opacity-80 ${config.bgClass} ${config.textClass}`}
        onMouseEnter={() => setOpen(true)}
        onMouseLeave={() => setOpen(false)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        aria-label={`Fuente: ${config.label}`}
      >
        {config.label}
      </button>

      {open && (
        <span
          role="tooltip"
          className="absolute bottom-full left-0 z-50 mb-1 min-w-max max-w-xs rounded-lg bg-gray-900 px-3 py-2 text-xs text-white shadow-lg"
        >
          <TooltipContent source={source} sourceDetail={sourceDetail} />
          {/* Arrow */}
          <span className="absolute left-3 top-full h-0 w-0 border-x-4 border-t-4 border-x-transparent border-t-gray-900" />
        </span>
      )}
    </span>
  );
}
