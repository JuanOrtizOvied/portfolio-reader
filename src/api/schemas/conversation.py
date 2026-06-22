"""Pydantic models for chat API request/response and conversation state."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field
from typing_extensions import TypedDict

from src.api.schemas.portfolio import FundAnalysis, PortfolioFund


# ---------------------------------------------------------------------------
# LangGraph state (TypedDict — used internally by the graph)
# ---------------------------------------------------------------------------


class UploadedDocument(TypedDict):
    """Metadata + extracted content for a single uploaded file."""

    filename: str
    type: str          # "pdf_text" | "pdf_scanned" | "image"
    extracted_text: str
    pages: int


class ConversationState(TypedDict):
    """Full state managed by the LangGraph conversation graph."""

    messages: Annotated[list[AnyMessage], add_messages]

    # Uploaded documents with extracted text
    uploaded_documents: list[UploadedDocument]

    # Portfolio being built iteratively
    portfolio_funds: list[PortfolioFund]
    portfolio_confirmed: bool  # True once the investor explicitly confirms

    # Investigation results
    fund_analyses: list[FundAnalysis]
    investigation_progress: dict[str, str]  # {fund_name: "pending"|"in_progress"|"done"}

    # Metadata
    session_id: str
    web_search_cache: dict[str, Any]  # keyed by query string


# ---------------------------------------------------------------------------
# API request / response models (Pydantic BaseModel — used by FastAPI)
# ---------------------------------------------------------------------------


class ChatRequest(BaseModel):
    """
    Body schema for POST /api/v1/chat.

    Delivered as multipart/form-data so files can accompany the message.
    The message and files fields are both optional but at least one must
    be present (validated at the endpoint level).
    """

    session_id: str | None = Field(
        None,
        description=(
            "Existing session ID. If omitted a new session is created "
            "and the ID is returned in the response."
        ),
    )
    message: str | None = Field(None, description="Text from the investor")


class MessageRecord(BaseModel):
    """A single message in the conversation history."""

    role: Literal["user", "assistant"]
    content: str
    timestamp: str | None = None


class ChatResponse(BaseModel):
    """Response from POST /api/v1/chat."""

    session_id: str = Field(..., description="Session identifier — store this for subsequent calls")
    message: str = Field(..., description="Agent reply in natural language")
    portfolio_funds: list[PortfolioFund] = Field(
        default_factory=list,
        description="Current portfolio state after processing this message",
    )
    portfolio_confirmed: bool = Field(
        False,
        description="True once the investor has explicitly confirmed the portfolio composition",
    )
    investigation_complete: bool = Field(
        False,
        description=(
            "True when the agent has finished researching all funds. "
            "At this point the /export endpoint is available."
        ),
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "session_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
                "message": "He encontrado 3 fondos en su estado de cuenta. ¿Es correcto?",
                "portfolio_funds": [
                    {"nombre": "Credicorp Crecimiento", "gestora": "Credicorp Capital", "monto": 25000.0, "moneda": "PEN"}
                ],
                "portfolio_confirmed": False,
                "investigation_complete": False,
            }
        }
    }


class HistoryResponse(BaseModel):
    """Response from GET /api/v1/chat/{session_id}/history."""

    session_id: str = Field(..., description="Session identifier")
    messages: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Conversation messages in chronological order (role + content)",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "session_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
                "messages": [
                    {"role": "user", "content": "Hola, quiero analizar mi portafolio."},
                    {"role": "assistant", "content": "¡Con gusto! Suba su estado de cuenta."},
                ],
            }
        }
    }
