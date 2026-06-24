/**
 * Shared TypeScript types for Generative UI component data contracts.
 *
 * These interfaces represent the payload shape the LangGraph backend sends
 * via push_ui_message(type, data). Keep in sync with the Python backend.
 */

import type { PortfolioFund } from "@/components/portfolio/portfolio-context";

// ---------------------------------------------------------------------------
// FundAttribute — backend analysis result for a single fund attribute
// ---------------------------------------------------------------------------

export interface FundAttribute {
  value: string;
  confidence: "high" | "medium" | "low";
  source: "document" | "web" | "inference";
  source_detail?: string; // filename or URL
}

// ---------------------------------------------------------------------------
// Generative UI data contracts (one per push_ui_message type)
// ---------------------------------------------------------------------------

/** push_ui_message("portfolio_summary", data) */
export interface PortfolioSummaryData {
  funds: PortfolioFund[];
  confirmed: boolean;
}

/** push_ui_message("fund_analysis", data) */
export interface FundAnalysisData {
  fund_name: string;
  attributes: Record<string, FundAttribute>;
}

/** push_ui_message("investigation_progress", data) */
export interface InvestigationProgressData {
  funds: Array<{
    name: string;
    status: "pending" | "investigating" | "done";
    attributes_completed: number;
  }>;
}

/** push_ui_message("export_button", data) */
export interface ExportButtonData {
  session_id: string;
  download_url: string;
}

// ---------------------------------------------------------------------------
// Human-readable Spanish labels for each of the 10 fund attributes
// ---------------------------------------------------------------------------

export const ATTRIBUTE_LABELS: Record<string, string> = {
  nombre_producto: "Nombre del producto",
  foco_geografico: "Foco geográfico",
  clase_activo: "Clase de activo",
  subyacente: "Subyacente",
  comision_sin_igv: "Comisión (sin IGV)",
  moneda: "Moneda",
  nombre_administrador: "Administrador",
  nombre_gestor: "Gestor",
  liquidez: "Liquidez",
  rentabilidad: "Rentabilidad",
};

export const ATTRIBUTE_KEYS = Object.keys(ATTRIBUTE_LABELS);
