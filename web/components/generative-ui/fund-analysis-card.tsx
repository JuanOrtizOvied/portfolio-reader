"use client";

/**
 * FundAnalysisCard — displays all 10 attributes for a single fund.
 *
 * Features:
 * - Fund name header with "Copiar" icon button
 * - Table of 10 attributes with confidence dot + source badge per row
 * - Pie charts for foco_geografico and clase_activo when percentage data exists
 * - Collapsible "📎 Fuentes" section at bottom
 */

import { useState } from "react";
import { CopyIcon, ChevronDownIcon, ChevronUpIcon, CheckIcon } from "lucide-react";
import { ConfidenceBadge } from "@/components/charts/confidence-badge";
import { SourceCitation } from "@/components/generative-ui/source-citation";
import { GeographicPie } from "@/components/charts/geographic-pie";
import { AssetClassPie } from "@/components/charts/asset-class-pie";
import type { FundAnalysisData, FundAttribute } from "@/lib/types";
import { ATTRIBUTE_LABELS, ATTRIBUTE_KEYS } from "@/lib/types";

// ---------------------------------------------------------------------------
// Source detail row for the collapsible "Fuentes" section
// ---------------------------------------------------------------------------

function SourceRow({ attr, label }: { attr: FundAttribute; label: string }) {
  if (!attr.source_detail && attr.source === "inference") {
    return (
      <div className="flex items-start gap-2 py-1">
        <span className="text-xs text-[#64748B]">
          <span className="font-medium text-[#1E293B]">{label}:</span> Inferido
          por el modelo
        </span>
      </div>
    );
  }

  if (!attr.source_detail) return null;

  if (attr.source === "web") {
    return (
      <div className="flex items-start gap-2 py-1">
        <span className="text-xs text-[#64748B]">
          <span className="font-medium text-[#1E293B]">{label}:</span>{" "}
          <a
            href={attr.source_detail}
            target="_blank"
            rel="noopener noreferrer"
            className="text-purple-600 underline hover:text-purple-800"
          >
            {attr.source_detail}
          </a>
        </span>
      </div>
    );
  }

  return (
    <div className="flex items-start gap-2 py-1">
      <span className="text-xs text-[#64748B]">
        <span className="font-medium text-[#1E293B]">{label}:</span>{" "}
        {attr.source_detail}
      </span>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Attribute row
// ---------------------------------------------------------------------------

function AttributeRow({
  attrKey,
  attr,
}: {
  attrKey: string;
  attr: FundAttribute;
}) {
  const label = ATTRIBUTE_LABELS[attrKey] ?? attrKey;

  return (
    <tr className="border-b border-slate-100 last:border-0">
      <td className="py-2 pr-3 text-xs text-[#64748B] align-top whitespace-nowrap">
        {label}
      </td>
      <td className="py-2 pr-3 text-xs text-[#1E293B] align-top">
        {attr.value}
      </td>
      <td className="py-2 pr-2 align-middle">
        <ConfidenceBadge
          confidence={attr.confidence}
          source={attr.source}
          sourceDetail={attr.source_detail}
        />
      </td>
      <td className="py-2 align-middle">
        <SourceCitation source={attr.source} sourceDetail={attr.source_detail} />
      </td>
    </tr>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export function FundAnalysisCard({ fund_name, attributes }: FundAnalysisData) {
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [copied, setCopied] = useState(false);

  // Build ordered list of attributes using canonical key order
  const orderedAttrs = ATTRIBUTE_KEYS.map((key) => ({
    key,
    attr: attributes[key] ?? null,
  })).filter((entry) => entry.attr !== null) as Array<{
    key: string;
    attr: FundAttribute;
  }>;

  const handleCopy = async () => {
    const lines = orderedAttrs.map(
      ({ key, attr }) =>
        `${ATTRIBUTE_LABELS[key] ?? key}\t${attr.value}`,
    );
    const text = `${fund_name}\n${lines.join("\n")}`;

    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard not available — silently fail
    }
  };

  const geoAttr = attributes["foco_geografico"];
  const assetAttr = attributes["clase_activo"];

  // Sources with actual detail or inference origin
  const sourcesWithDetail = orderedAttrs.filter(
    ({ attr }) =>
      attr.source_detail || attr.source === "inference",
  );

  return (
    <div className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-100 bg-[#F8FAFC] px-4 py-3">
        <h3 className="text-sm font-semibold text-[#1A365D] leading-tight">
          {fund_name}
        </h3>
        <button
          type="button"
          onClick={handleCopy}
          aria-label="Copiar datos del fondo"
          className="flex items-center gap-1 rounded-md px-2 py-1 text-xs text-[#64748B] transition-colors hover:bg-slate-100 hover:text-[#1A365D]"
        >
          {copied ? (
            <>
              <CheckIcon className="h-3.5 w-3.5 text-green-600" />
              <span className="text-green-600">Copiado</span>
            </>
          ) : (
            <>
              <CopyIcon className="h-3.5 w-3.5" />
              <span>Copiar</span>
            </>
          )}
        </button>
      </div>

      {/* Pie charts — only when percentage data is available */}
      {(geoAttr || assetAttr) && (
        <div className="flex flex-wrap justify-around gap-4 px-4">
          {geoAttr && <GeographicPie value={geoAttr.value} />}
          {assetAttr && <AssetClassPie value={assetAttr.value} />}
        </div>
      )}

      {/* Attributes table */}
      <div className="overflow-x-auto px-4">
        <table className="w-full table-auto">
          <tbody>
            {orderedAttrs.map(({ key, attr }) => (
              <AttributeRow key={key} attrKey={key} attr={attr} />
            ))}
          </tbody>
        </table>
      </div>

      {/* Collapsible sources section */}
      {sourcesWithDetail.length > 0 && (
        <div className="border-t border-slate-100">
          <button
            type="button"
            onClick={() => setSourcesOpen((prev) => !prev)}
            className="flex w-full items-center justify-between px-4 py-2.5 text-xs font-medium text-[#64748B] transition-colors hover:bg-slate-50"
            aria-expanded={sourcesOpen}
          >
            <span>📎 Fuentes</span>
            {sourcesOpen ? (
              <ChevronUpIcon className="h-3.5 w-3.5" />
            ) : (
              <ChevronDownIcon className="h-3.5 w-3.5" />
            )}
          </button>

          {sourcesOpen && (
            <div className="border-t border-slate-100 bg-[#F8FAFC] px-4 py-3">
              <div className="flex flex-col gap-0.5">
                {sourcesWithDetail.map(({ key, attr }) => (
                  <SourceRow
                    key={key}
                    attr={attr}
                    label={ATTRIBUTE_LABELS[key] ?? key}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
