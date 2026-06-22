/**
 * Generative UI component registry — JSX renderers.
 *
 * Each key matches the first argument passed to push_ui_message() in
 * the LangGraph backend. The runtime calls the corresponding renderer
 * when it receives a UI message with that type.
 */

import { PortfolioSummary } from "./portfolio-summary";
import { FundAnalysisCard } from "./fund-analysis-card";
import { InvestigationProgress } from "./investigation-progress";
import { ExportButton } from "./export-button";
import type {
  PortfolioSummaryData,
  FundAnalysisData,
  InvestigationProgressData,
  ExportButtonData,
} from "@/lib/types";

// ---------------------------------------------------------------------------
// Registry
// ---------------------------------------------------------------------------

export const uiComponents = {
  renderers: {
    portfolio_summary: ({ data }: { data: PortfolioSummaryData }) => (
      <PortfolioSummary {...data} />
    ),

    fund_analysis: ({ data }: { data: FundAnalysisData }) => (
      <FundAnalysisCard {...data} />
    ),

    investigation_progress: ({ data }: { data: InvestigationProgressData }) => (
      <InvestigationProgress {...data} />
    ),

    export_button: ({ data }: { data: ExportButtonData }) => (
      <ExportButton
        sessionId={data.session_id}
        downloadUrl={data.download_url}
      />
    ),
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  } as Record<string, any>,
};
