"""INVESTIGATE node — orchestrates fund research for all confirmed portfolio funds.

Task 4.7: This node activates ONLY when portfolio_confirmed = True.
For each fund in portfolio_funds it:
1. Runs the fund_research sub-graph to collect and extract attributes
2. Updates fund_analyses and investigation_progress in state
3. Reports progress to the investor via messages
"""

from __future__ import annotations

import logging

from langchain_core.messages import AIMessage

from src.agents.state import ConversationState, FundAnalysisState
from src.agents.subgraphs.fund_research import research_fund

logger = logging.getLogger(__name__)


def investigate_node(state: ConversationState) -> dict:
    """INVESTIGATE node entry point.

    Only runs when portfolio_confirmed = True. Iterates through each fund
    in portfolio_funds, runs fund_research, and accumulates results.

    Returns partial state update with:
    - fund_analyses: list of FundAnalysisState (complete, replaces current)
    - investigation_progress: {fund_name: "done" | "pending"}
    - web_search_cache: updated cache
    - messages: [AIMessage] with progress report
    """
    if not state.get("portfolio_confirmed", False):
        return {
            "messages": [
                AIMessage(
                    content=(
                        "El portafolio aún no ha sido confirmado. "
                        "Por favor confirma la composición de tu portafolio antes de investigar."
                    )
                )
            ]
        }

    funds = state.get("portfolio_funds", [])
    if not funds:
        return {
            "messages": [
                AIMessage(
                    content=(
                        "No hay fondos en tu portafolio para investigar. "
                        "Cuéntame qué fondos tienes."
                    )
                )
            ]
        }

    uploaded_documents = state.get("uploaded_documents", [])
    web_search_cache: dict = dict(state.get("web_search_cache", {}))

    # Initialize progress tracking
    progress: dict[str, str] = dict(state.get("investigation_progress", {}))
    for fund in funds:
        fund_name = fund["nombre"]
        if fund_name not in progress:
            progress[fund_name] = "pending"

    # Research each fund
    analyses: list[FundAnalysisState] = list(state.get("fund_analyses", []))
    already_done = {
        a["fund"]["nombre"]
        for a in analyses
        if progress.get(a["fund"]["nombre"]) == "done"
    }

    newly_completed: list[str] = []
    errors: list[str] = []

    for fund in funds:
        fund_name = fund["nombre"]

        # Skip if already investigated
        if fund_name in already_done:
            logger.debug("Skipping already-investigated fund: %s", fund_name)
            continue

        progress[fund_name] = "in_progress"
        logger.info("Investigating fund: %s", fund_name)

        try:
            analysis, web_search_cache = research_fund(
                fund=fund,
                uploaded_documents=uploaded_documents,
                web_search_cache=web_search_cache,
            )

            # Replace or append analysis for this fund
            analyses = [a for a in analyses if a["fund"]["nombre"] != fund_name]
            analyses.append(analysis)

            progress[fund_name] = "done"
            newly_completed.append(fund_name)
            logger.info("Completed research for fund: %s", fund_name)

        except Exception as exc:
            logger.error(
                "Research failed for fund '%s': %s",
                fund_name,
                exc,
                exc_info=True,
            )
            progress[fund_name] = "pending"
            errors.append(fund_name)

    # Build progress report message
    total = len(funds)
    done_count = sum(1 for v in progress.values() if v == "done")

    message_parts: list[str] = []

    if newly_completed:
        message_parts.append(
            f"Investigué {len(newly_completed)} fondo(s): "
            + ", ".join(f"**{n}**" for n in newly_completed)
            + "."
        )

    if errors:
        message_parts.append(
            f"No pude investigar: {', '.join(errors)}. "
            "Puedes intentarlo de nuevo o agregar más información."
        )

    if done_count == total:
        message_parts.append(
            f"\nInvestigación completa: {done_count}/{total} fondos analizados. "
            "¿Quieres que te presente el análisis completo del portafolio?"
        )
    else:
        pending = [f["nombre"] for f in funds if progress.get(f["nombre"]) != "done"]
        message_parts.append(
            f"\nProgreso: {done_count}/{total} fondos completados. "
            f"Pendientes: {', '.join(pending)}."
        )

    reply = "\n".join(message_parts) or (
        "La investigación está en curso. Te avisaré cuando esté lista."
    )

    return {
        "fund_analyses": analyses,
        "investigation_progress": progress,
        "web_search_cache": web_search_cache,
        "messages": [AIMessage(content=reply)],
    }


__all__ = ["investigate_node"]
