"""fund_research sub-graph — investigates a single fund.

Implements tasks 4.2 and 4.4:
- Searches investor's uploaded documents for matching fund information
- Searches web via Tavily
- Applies source priority: document > web > inferred
- Extracts the 10 fund attributes using the extraction prompt + Claude
- Validates results via business rules

The sub-graph is a pure function (not compiled as a separate LangGraph) because
LangGraph sub-graphs require independent state definitions, and in this case
the fund_research logic is simple enough to implement as a callable node
function that the INVESTIGATE node orchestrates in a loop.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from src.agents.state import FundAnalysisState, FundAttributeState, PortfolioFundState
from src.agents.tools.tavily_search import search_fund_web
from src.agents.tools.validation import validate_fund_extraction
from src.core.config import get_settings
from src.core.resilience import llm_retry
from src.prompts.extraction import (
    EXTRACTION_SYSTEM_PROMPT,
    FundExtractionResult,
    build_extraction_user_prompt,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# LLM factory
# ---------------------------------------------------------------------------

_UNAVAILABLE_ATTRIBUTE: FundAttributeState = {
    "value": "No disponible",
    "confidence": "low",
    "source": "inferred",
    "source_detail": "",
}


def _build_llm(max_tokens: int = 4096, temperature: float = 0) -> ChatAnthropic:
    settings = get_settings()
    return ChatAnthropic(
        model=settings.claude_model,
        api_key=settings.anthropic_api_key,
        max_tokens=max_tokens,
        temperature=temperature,
    )


# ---------------------------------------------------------------------------
# Task 4.4 — Source priority: document > web > inferred
# ---------------------------------------------------------------------------


def _find_matching_documents(
    fund_name: str,
    gestora: str,
    uploaded_documents: list[dict[str, Any]],
) -> list[str]:
    """Return extracted_text from documents that likely correspond to this fund.

    Matching heuristic: the document's extracted_text contains the fund name
    or gestora name (case-insensitive). Prefers hojas informativas.

    Args:
        fund_name: Fund name to match.
        gestora: Gestora name to match.
        uploaded_documents: All uploaded documents from ConversationState.

    Returns:
        List of extracted_text strings, highest-priority first.
    """
    fund_lower = fund_name.lower()
    gestora_lower = gestora.lower() if gestora else ""

    exact_matches: list[str] = []  # contains fund name
    gestora_matches: list[str] = []  # contains gestora but not fund name

    for doc in uploaded_documents:
        text = doc.get("extracted_text", "")
        text_lower = text.lower()

        if fund_lower and fund_lower in text_lower:
            exact_matches.append(text)
        elif gestora_lower and gestora_lower in text_lower:
            gestora_matches.append(text)

    # Priority: exact match first, then gestora-level match
    return exact_matches + gestora_matches


def _merge_attributes_by_priority(
    extracted: dict[str, Any],
    attribute_name: str,
    current_best: FundAttributeState | None,
) -> FundAttributeState:
    """Apply source priority rule: document > web > inferred.

    Given a newly extracted attribute, compare it to the current best
    and return the one with higher priority.

    Priority order: "document" (3) > "web" (2) > "inferred" (1)
    """
    _priority = {"document": 3, "web": 2, "inferred": 1}

    attr = extracted.get(attribute_name)
    if attr is None:
        return current_best or dict(_UNAVAILABLE_ATTRIBUTE)

    new_priority = _priority.get(attr.get("source", "inferred"), 1)

    if current_best is None:
        return _attr_to_state(attr)

    current_priority = _priority.get(current_best.get("source", "inferred"), 1)

    if new_priority > current_priority:
        return _attr_to_state(attr)
    return current_best


def _attr_to_state(attr: dict[str, Any]) -> FundAttributeState:
    """Convert a raw extracted attribute dict to FundAttributeState."""
    return FundAttributeState(
        value=attr.get("value", "No disponible"),
        confidence=attr.get("confidence", "low"),
        source=attr.get("source", "inferred"),
        source_detail=attr.get("source_detail", ""),
    )


# ---------------------------------------------------------------------------
# LLM extraction
# ---------------------------------------------------------------------------

_ATTRIBUTE_KEYS = [
    "nombre_producto",
    "foco_geografico",
    "clase_activo",
    "subyacente",
    "comision_sin_igv",
    "moneda",
    "nombre_administrador",
    "nombre_gestor",
    "liquidez",
    "rentabilidad",
]


def _extract_attributes_via_llm(
    fund_name: str,
    gestora: str,
    document_texts: list[str],
    web_results: list[dict[str, Any]],
    llm: ChatAnthropic | None = None,
) -> dict[str, Any]:
    """Call Claude to extract the 10 fund attributes from gathered text.

    Returns a raw dict matching FundExtractionResult structure.
    Falls back to all-unavailable attributes if LLM fails after retries.
    The inner ``_invoke`` function is decorated with ``llm_retry`` for
    automatic exponential back-off on transient Anthropic API errors.
    """
    if llm is None:
        llm = _build_llm()

    user_prompt = build_extraction_user_prompt(
        fund_name=fund_name,
        gestora=gestora,
        document_texts=document_texts,
        web_results=web_results,
    )

    @llm_retry
    def _invoke() -> str:
        response = llm.invoke([  # type: ignore[union-attr]
            SystemMessage(content=EXTRACTION_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ])
        return str(response.content).strip()

    try:
        raw = _invoke()

        # Strip markdown code fences if present
        if raw.startswith("```"):
            lines = raw.split("\n")
            raw = "\n".join(lines[1:-1]) if len(lines) > 2 else raw

        parsed = json.loads(raw)
        return parsed

    except (json.JSONDecodeError, Exception) as exc:
        logger.warning(
            "LLM extraction failed for fund '%s' after retries: %s",
            fund_name,
            exc,
        )
        return _make_unavailable_extraction()


def _make_unavailable_extraction() -> dict[str, Any]:
    """Return a dict where all 10 attributes are marked as unavailable."""
    return {
        key: {
            "value": "No disponible",
            "confidence": "low",
            "source": "inferred",
            "source_detail": "",
        }
        for key in _ATTRIBUTE_KEYS
    }


# ---------------------------------------------------------------------------
# Main fund research function (task 4.2)
# ---------------------------------------------------------------------------


def research_fund(
    fund: PortfolioFundState,
    uploaded_documents: list[dict[str, Any]],
    web_search_cache: dict[str, Any],
    llm: ChatAnthropic | None = None,
) -> tuple[FundAnalysisState, dict[str, Any]]:
    """Investigate a single fund and return its analysis.

    Steps:
    1. Search investor documents for matching fund info (priority: document)
    2. Search web via Tavily for additional info (priority: web)
    3. Extract 10 attributes via LLM with extraction prompt
    4. Apply source priority: document > web > inferred
    5. Validate: percentages, commission, currency

    Args:
        fund: The fund to investigate (PortfolioFundState).
        uploaded_documents: All documents uploaded by investor.
        web_search_cache: Current session web search cache (mutated in-place).
        llm: Optional ChatAnthropic instance (injectable for testing).

    Returns:
        Tuple of (FundAnalysisState, updated_web_search_cache).
    """
    fund_name = fund["nombre"]
    gestora = fund.get("gestora", "")

    logger.info("Starting research for fund: %s (gestora: %s)", fund_name, gestora)

    # Step 1 — search investor documents
    document_texts = _find_matching_documents(fund_name, gestora, uploaded_documents)
    logger.debug(
        "Found %d matching document(s) for fund '%s'",
        len(document_texts),
        fund_name,
    )

    # Step 2 — search web via Tavily
    web_results: list[dict[str, Any]] = []
    try:
        web_results, web_search_cache = search_fund_web(
            fund_name=fund_name,
            gestora=gestora,
            cache=web_search_cache,
        )
        logger.debug(
            "Got %d web result(s) for fund '%s'",
            len(web_results),
            fund_name,
        )
    except Exception as exc:
        logger.warning("Web search failed for fund '%s': %s", fund_name, exc)

    # Step 3 — extract attributes via LLM (document sources first, then web)
    extraction = _extract_attributes_via_llm(
        fund_name=fund_name,
        gestora=gestora,
        document_texts=document_texts,
        web_results=web_results,
        llm=llm,
    )

    # Step 4 — validate and normalize
    extraction, validation_result = validate_fund_extraction(extraction)

    if not validation_result.is_valid:
        logger.warning(
            "Validation issues for fund '%s': %s",
            fund_name,
            validation_result.issues,
        )

    # Step 5 — build FundAnalysisState
    def _get_attr(key: str) -> FundAttributeState:
        raw = extraction.get(key)
        if raw is None:
            return dict(_UNAVAILABLE_ATTRIBUTE)  # type: ignore[return-value]
        return FundAttributeState(
            value=raw.get("value", "No disponible"),
            confidence=raw.get("confidence", "low"),
            source=raw.get("source", "inferred"),
            source_detail=raw.get("source_detail", ""),
        )

    analysis = FundAnalysisState(
        fund=fund,
        nombre_producto=_get_attr("nombre_producto"),
        foco_geografico=_get_attr("foco_geografico"),
        clase_activo=_get_attr("clase_activo"),
        subyacente=_get_attr("subyacente"),
        comision_sin_igv=_get_attr("comision_sin_igv"),
        moneda=_get_attr("moneda"),
        nombre_administrador=_get_attr("nombre_administrador"),
        nombre_gestor=_get_attr("nombre_gestor"),
        liquidez=_get_attr("liquidez"),
        rentabilidad=_get_attr("rentabilidad"),
    )

    logger.info("Research complete for fund: %s", fund_name)
    return analysis, web_search_cache


__all__ = [
    "research_fund",
]
