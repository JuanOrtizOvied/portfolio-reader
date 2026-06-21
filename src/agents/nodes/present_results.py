"""PRESENT_RESULTS node — format the complete fund analysis as a conversational summary.

Task 5.1: Reads fund_analyses from state and produces a readable, cited response.
Offers the user the option to export the results to Excel.
"""

from __future__ import annotations

import logging
from typing import Any

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from src.agents.state import ConversationState, FundAnalysisState
from src.core.config import get_settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_CONFIDENCE_LABELS: dict[str, str] = {
    "high": "alta",
    "medium": "media",
    "low": "baja",
}

_SOURCE_LABELS: dict[str, str] = {
    "document": "documento del inversionista",
    "web": "búsqueda web",
    "inferred": "inferido",
}

_ATTRIBUTE_LABELS: dict[str, str] = {
    "nombre_producto": "Nombre del producto",
    "foco_geografico": "Foco geográfico",
    "clase_activo": "Clase de activo",
    "subyacente": "Subyacente",
    "comision_sin_igv": "Comisión anual (sin IGV)",
    "moneda": "Moneda",
    "nombre_administrador": "Administrador (SAF)",
    "nombre_gestor": "Gestor",
    "liquidez": "Liquidez",
    "rentabilidad": "Rentabilidad",
}

_ATTRIBUTE_KEYS = list(_ATTRIBUTE_LABELS.keys())


def _format_value(key: str, value: Any) -> str:
    """Format an attribute value as a human-readable string."""
    if value == "No disponible" or value is None:
        return "No disponible"

    if key == "comision_sin_igv":
        if isinstance(value, (int, float)):
            return f"{value:.2f}%"
        return str(value)

    if key in ("foco_geografico", "clase_activo", "subyacente"):
        if isinstance(value, dict):
            if not value:
                return "No disponible"
            parts = [f"{k}: {v:.1f}%" if isinstance(v, (int, float)) else f"{k}: {v}" for k, v in value.items()]
            return ", ".join(parts)
        return str(value)

    if key == "rentabilidad":
        if isinstance(value, dict):
            parts = [f"{period}: {ret:.2f}%" if isinstance(ret, (int, float)) else f"{period}: {ret}" for period, ret in value.items()]
            return ", ".join(parts)
        if isinstance(value, (int, float)):
            return f"{value:.2f}%"
        return str(value)

    return str(value)


def _format_source_citation(source: str, source_detail: str) -> str:
    """Build a short citation string from source metadata."""
    label = _SOURCE_LABELS.get(source, source)
    if source_detail:
        return f"*Fuente: {label} — {source_detail}*"
    return f"*Fuente: {label}*"


def _build_fund_summary(analysis: FundAnalysisState) -> str:
    """Build the text block for a single fund analysis."""
    fund = analysis["fund"]
    monto_str = (
        f"{fund.get('moneda', 'PEN')} {fund.get('monto', 0):,.0f}"
        if fund.get("monto")
        else "monto no especificado"
    )

    lines: list[str] = [
        f"### {fund['nombre']}",
        f"Gestora: {fund.get('gestora', 'No especificada')} | Inversión: {monto_str}",
        "",
    ]

    for attr_key in _ATTRIBUTE_KEYS:
        attr = analysis.get(attr_key)  # type: ignore[call-overload]
        if attr is None:
            continue

        label = _ATTRIBUTE_LABELS[attr_key]
        value_str = _format_value(attr_key, attr.get("value"))
        confidence = _CONFIDENCE_LABELS.get(attr.get("confidence", "low"), "baja")
        citation = _format_source_citation(attr.get("source", "inferred"), attr.get("source_detail", ""))

        lines.append(f"**{label}:** {value_str}")
        lines.append(f"  Confianza: {confidence} | {citation}")
        lines.append("")

    return "\n".join(lines)


def _build_presentation_prompt(analyses: list[FundAnalysisState]) -> str:
    """Build the data block passed to Claude for the final narrative."""
    fund_summaries = []
    for analysis in analyses:
        fund_summaries.append(_build_fund_summary(analysis))

    return "\n\n---\n\n".join(fund_summaries)


def _build_llm() -> ChatAnthropic:
    settings = get_settings()
    return ChatAnthropic(
        model=settings.claude_model,
        api_key=settings.anthropic_api_key,
        max_tokens=2048,
        temperature=0.2,
    )


# ---------------------------------------------------------------------------
# Node function
# ---------------------------------------------------------------------------


def present_results_node(state: ConversationState) -> dict:
    """PRESENT_RESULTS node entry point.

    Formats the investigation results from fund_analyses into a readable,
    conversational summary that cites sources for each data point.
    Offers the user the option to export to Excel.

    Returns a partial state update with:
    - messages: [AIMessage] with the formatted analysis
    """
    analyses = state.get("fund_analyses", [])

    if not analyses:
        return {
            "messages": [
                AIMessage(
                    content=(
                        "No hay resultados de investigación disponibles todavía. "
                        "Primero confirma el portafolio para que pueda investigar cada fondo."
                    )
                )
            ]
        }

    # Check if any fund is still pending
    progress = state.get("investigation_progress", {})
    pending = [f for f, s in progress.items() if s != "done"]
    if pending:
        pending_list = ", ".join(pending)
        return {
            "messages": [
                AIMessage(
                    content=(
                        f"La investigación aún está en progreso. "
                        f"Fondos pendientes: {pending_list}. "
                        "Espera a que termine para ver el análisis completo."
                    )
                )
            ]
        }

    # Build raw data block
    data_block = _build_presentation_prompt(analyses)

    # Use LLM to produce a polished, conversational narrative
    system_prompt = (
        "Eres un asesor financiero virtual especializado en el mercado peruano. "
        "Tu tarea es presentar los resultados de investigación de fondos de inversión "
        "de forma clara, profesional y conversacional. "
        "Incluye todos los datos relevantes y sus fuentes. "
        "Al final, ofrece exportar el análisis a Excel."
    )

    user_prompt = (
        "Presenta el siguiente análisis de fondos de inversión de forma clara y profesional. "
        "Organiza la información por fondo. Incluye todas las fuentes citadas. "
        "Menciona los niveles de confianza cuando sean medios o bajos. "
        "Al final, informa que el inversionista puede escribir 'exportar' para descargar el análisis en Excel.\n\n"
        f"{data_block}"
    )

    try:
        llm = _build_llm()
        response = llm.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
        )
        reply = str(response.content)
    except Exception as exc:
        logger.error("LLM call failed in present_results_node: %s", exc, exc_info=True)
        # Fall back to the raw structured data block if LLM fails
        fund_count = len(analyses)
        reply = (
            f"Aquí está el análisis de tus {fund_count} fondo(s) de inversión:\n\n"
            f"{data_block}\n\n"
            "Escribe **'exportar'** para descargar el análisis completo en Excel."
        )

    return {"messages": [AIMessage(content=reply)]}


__all__ = ["present_results_node"]
