"""LangGraph conversation state — authoritative definition.

All nodes in the graph read from and write to ConversationState.
The TypedDict form is required by LangGraph (not Pydantic BaseModel).
"""

from __future__ import annotations

from typing import Annotated, Any

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class PortfolioFundState(TypedDict):
    """A single fund as stored inside the graph state."""

    nombre: str
    gestora: str
    monto: float | None
    moneda: str  # "PEN" | "USD"


class FundAttributeState(TypedDict):
    """A single extracted fund attribute with provenance metadata."""

    value: Any
    confidence: str  # "high" | "medium" | "low"
    source: str  # "document" | "web" | "inferred"
    source_detail: str  # file name or URL


class FundAnalysisState(TypedDict):
    """Full analysis result for a single fund."""

    fund: PortfolioFundState
    nombre_producto: FundAttributeState
    foco_geografico: FundAttributeState
    clase_activo: FundAttributeState
    subyacente: FundAttributeState
    comision_sin_igv: FundAttributeState
    moneda: FundAttributeState
    nombre_administrador: FundAttributeState
    nombre_gestor: FundAttributeState
    liquidez: FundAttributeState
    rentabilidad: FundAttributeState


class UploadedDocumentState(TypedDict):
    """Metadata and extracted content for a single uploaded file."""

    filename: str
    type: str  # "pdf_text" | "pdf_scanned" | "image"
    extracted_text: str
    pages: int


class ConversationState(TypedDict):
    """Full state managed by the LangGraph conversation graph.

    The `messages` field uses add_messages so LangGraph accumulates
    messages across graph invocations rather than replacing them.
    """

    messages: Annotated[list[AnyMessage], add_messages]

    # Documents uploaded by the investor
    uploaded_documents: list[UploadedDocumentState]

    # Portfolio being built iteratively through conversation
    portfolio_funds: list[PortfolioFundState]
    portfolio_confirmed: bool  # True once the investor explicitly confirms

    # Investigation results (populated in Phase 4)
    fund_analyses: list[FundAnalysisState]
    investigation_progress: dict[str, str]  # {fund_name: "pending"|"in_progress"|"done"}

    # Routing metadata (set by ROUTER node, consumed by conditional edge)
    intent: str  # one of the intent literals defined in nodes/router.py

    # Session metadata
    session_id: str
    web_search_cache: dict[str, Any]  # keyed by query string


__all__ = [
    "ConversationState",
    "FundAnalysisState",
    "FundAttributeState",
    "PortfolioFundState",
    "UploadedDocumentState",
]
