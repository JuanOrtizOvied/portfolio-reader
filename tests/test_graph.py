"""Tests for the conversational graph — Fase 2.

Covers:
- Graph compilation
- Router intent classification (with mocked LLM)
- CHAT node response (with mocked LLM)
- CONFIRM_PORTFOLIO node (with mocked LLM)
- UPDATE_PORTFOLIO node (with mocked LLM)
- End-to-end flow: greeting → verbal portfolio description → confirmation
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from src.agents.graph import build_graph, portfolio_graph
from src.agents.nodes.router import (
    ASK_QUESTION,
    CONFIRM_PORTFOLIO,
    GENERAL_CHAT,
    MODIFY_PORTFOLIO,
    UPLOAD_DOCUMENT,
    _classify_intent,
)
from src.agents.state import ConversationState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_state(**overrides: Any) -> ConversationState:
    """Build a minimal valid ConversationState for testing."""
    base: ConversationState = {
        "messages": [],
        "uploaded_documents": [],
        "portfolio_funds": [],
        "portfolio_confirmed": False,
        "fund_analyses": [],
        "investigation_progress": {},
        "intent": GENERAL_CHAT,
        "session_id": "test-session",
        "web_search_cache": {},
    }
    base.update(overrides)  # type: ignore[typeddict-item]
    return base


def _mock_llm_response(text: str) -> MagicMock:
    """Return a mock LLM whose .invoke() returns an AIMessage with text."""
    llm = MagicMock()
    llm.invoke.return_value = AIMessage(content=text)
    return llm


# ---------------------------------------------------------------------------
# 2.6 — Graph structure
# ---------------------------------------------------------------------------


def test_graph_compiles() -> None:
    """The portfolio_graph singleton must compile without errors."""
    assert portfolio_graph is not None


def test_build_graph_returns_compiled_graph() -> None:
    """build_graph() must return a compilable graph each time."""
    g = build_graph().compile()
    assert g is not None


# ---------------------------------------------------------------------------
# 2.2 — ROUTER: intent classification
# ---------------------------------------------------------------------------


def test_classify_intent_returns_upload_document_when_has_files() -> None:
    """Files present → always upload_document, no LLM call needed."""
    llm = _mock_llm_response('{"intent": "general_chat"}')
    intent = _classify_intent("here are my documents", has_files=True, llm=llm)
    assert intent == UPLOAD_DOCUMENT
    llm.invoke.assert_not_called()


def test_classify_intent_uses_llm_when_no_files() -> None:
    """No files → the LLM is called to classify intent."""
    llm = _mock_llm_response('{"intent": "modify_portfolio"}')
    intent = _classify_intent("I want to change the amount", has_files=False, llm=llm)
    assert intent == MODIFY_PORTFOLIO
    llm.invoke.assert_called_once()


def test_classify_intent_falls_back_to_general_chat_on_invalid_json() -> None:
    """If the LLM returns invalid JSON, fallback is general_chat."""
    llm = _mock_llm_response("this is not json at all")
    intent = _classify_intent("hello", has_files=False, llm=llm)
    assert intent == GENERAL_CHAT


def test_classify_intent_falls_back_on_unknown_intent() -> None:
    """If the LLM returns an unknown intent, fallback is general_chat."""
    llm = _mock_llm_response('{"intent": "do_something_weird"}')
    intent = _classify_intent("something weird", has_files=False, llm=llm)
    assert intent == GENERAL_CHAT


def test_classify_intent_confirm_portfolio() -> None:
    """LLM returning confirm_portfolio is honoured."""
    llm = _mock_llm_response('{"intent": "confirm_portfolio"}')
    intent = _classify_intent("Yes, that is correct", has_files=False, llm=llm)
    assert intent == CONFIRM_PORTFOLIO


def test_classify_intent_ask_question() -> None:
    """LLM returning ask_question is honoured."""
    llm = _mock_llm_response('{"intent": "ask_question"}')
    intent = _classify_intent("What is the fee of Credicorp Crecimiento?", has_files=False, llm=llm)
    assert intent == ASK_QUESTION


# ---------------------------------------------------------------------------
# 2.3 — CHAT node
# ---------------------------------------------------------------------------


@patch("src.agents.nodes.chat._build_llm")
def test_chat_node_appends_ai_message(mock_build_llm: MagicMock) -> None:
    """chat_node must return a dict with an AIMessage in messages."""
    mock_build_llm.return_value = _mock_llm_response(
        "Hola! Estoy aquí para ayudarte con tu portafolio."
    )

    from src.agents.nodes.chat import chat_node

    state = _make_state(messages=[HumanMessage(content="Hola")])
    result = chat_node(state)

    assert "messages" in result
    assert len(result["messages"]) == 1
    assert isinstance(result["messages"][0], AIMessage)
    assert "portafolio" in result["messages"][0].content.lower()


@patch("src.agents.nodes.chat._build_llm")
def test_chat_node_includes_portfolio_in_system_prompt(mock_build_llm: MagicMock) -> None:
    """The LLM must receive a message containing the portfolio context."""
    mock_llm = _mock_llm_response("Te ayudo.")
    mock_build_llm.return_value = mock_llm

    from src.agents.nodes.chat import chat_node

    funds = [{"nombre": "Credicorp Crecimiento", "gestora": "Credicorp", "monto": 50000, "moneda": "PEN"}]
    state = _make_state(
        messages=[HumanMessage(content="¿Qué comisión tiene mi fondo?")],
        portfolio_funds=funds,
    )
    chat_node(state)

    # The LLM must have been called
    mock_llm.invoke.assert_called_once()
    # The first message in the call should be the system prompt
    call_args = mock_llm.invoke.call_args[0][0]
    system_content = call_args[0].content
    assert "Credicorp Crecimiento" in system_content


# ---------------------------------------------------------------------------
# 2.4 — CONFIRM_PORTFOLIO node
# ---------------------------------------------------------------------------


@patch("src.agents.nodes.confirm_portfolio._build_llm")
def test_confirm_portfolio_sets_confirmed_true(mock_build_llm: MagicMock) -> None:
    """When LLM returns confirmed=true, portfolio_confirmed must be True in result."""
    mock_build_llm.return_value = _mock_llm_response(
        '{"confirmed": true, "message": "Perfecto, tu portafolio está confirmado."}'
    )

    from src.agents.nodes.confirm_portfolio import confirm_portfolio_node

    funds = [{"nombre": "Credicorp Crecimiento", "gestora": "Credicorp", "monto": 50000, "moneda": "PEN"}]
    state = _make_state(
        messages=[HumanMessage(content="Sí, eso es correcto.")],
        portfolio_funds=funds,
    )
    result = confirm_portfolio_node(state)

    assert result.get("portfolio_confirmed") is True
    assert isinstance(result["messages"][0], AIMessage)


@patch("src.agents.nodes.confirm_portfolio._build_llm")
def test_confirm_portfolio_does_not_confirm_when_false(mock_build_llm: MagicMock) -> None:
    """When LLM returns confirmed=false, portfolio_confirmed must not be set True."""
    mock_build_llm.return_value = _mock_llm_response(
        '{"confirmed": false, "message": "¿Tienes fondos en otras gestoras?"}'
    )

    from src.agents.nodes.confirm_portfolio import confirm_portfolio_node

    funds = [{"nombre": "Credicorp Crecimiento", "gestora": "Credicorp", "monto": 50000, "moneda": "PEN"}]
    state = _make_state(
        messages=[HumanMessage(content="Tengo fondos en Credicorp.")],
        portfolio_funds=funds,
    )
    result = confirm_portfolio_node(state)

    assert result.get("portfolio_confirmed") is not True


@patch("src.agents.nodes.confirm_portfolio._build_llm")
def test_confirm_portfolio_already_confirmed_returns_ack(mock_build_llm: MagicMock) -> None:
    """If portfolio_confirmed is already True, return acknowledgement without LLM call."""
    mock_llm = _mock_llm_response("should not be called")
    mock_build_llm.return_value = mock_llm

    from src.agents.nodes.confirm_portfolio import confirm_portfolio_node

    state = _make_state(portfolio_confirmed=True)
    result = confirm_portfolio_node(state)

    mock_llm.invoke.assert_not_called()
    assert isinstance(result["messages"][0], AIMessage)


# ---------------------------------------------------------------------------
# 2.5 — UPDATE_PORTFOLIO node
# ---------------------------------------------------------------------------


@patch("src.agents.nodes.update_portfolio._build_llm")
def test_update_portfolio_adds_fund(mock_build_llm: MagicMock) -> None:
    """update_portfolio_node must return an updated fund list from LLM output."""
    updated_funds = [
        {"nombre": "Credicorp Crecimiento", "gestora": "Credicorp", "monto": 50000, "moneda": "PEN"},
        {"nombre": "BBVA Agresivo", "gestora": "BBVA", "monto": 20000, "moneda": "USD"},
    ]
    mock_build_llm.return_value = _mock_llm_response(
        f'{{"updated_funds": {__import__("json").dumps(updated_funds)}, "summary": "Agregué BBVA Agresivo."}}'
    )

    from src.agents.nodes.update_portfolio import update_portfolio_node

    state = _make_state(
        messages=[HumanMessage(content="Agrega el fondo BBVA Agresivo con 20 mil dólares.")],
        portfolio_funds=[
            {"nombre": "Credicorp Crecimiento", "gestora": "Credicorp", "monto": 50000, "moneda": "PEN"}
        ],
    )
    result = update_portfolio_node(state)

    assert len(result["portfolio_funds"]) == 2
    assert result["portfolio_confirmed"] is False
    assert isinstance(result["messages"][0], AIMessage)
    assert "BBVA" in result["messages"][0].content


@patch("src.agents.nodes.update_portfolio._build_llm")
def test_update_portfolio_resets_confirmation(mock_build_llm: MagicMock) -> None:
    """Updating the portfolio must reset portfolio_confirmed to False."""
    mock_build_llm.return_value = _mock_llm_response(
        '{"updated_funds": [], "summary": "Portafolio vacío."}'
    )

    from src.agents.nodes.update_portfolio import update_portfolio_node

    state = _make_state(
        messages=[HumanMessage(content="Quita todos los fondos.")],
        portfolio_confirmed=True,
    )
    result = update_portfolio_node(state)

    assert result["portfolio_confirmed"] is False


# ---------------------------------------------------------------------------
# 2.7 — End-to-end conversational flow (mocked LLM)
# ---------------------------------------------------------------------------


@patch("src.agents.nodes.update_portfolio._build_llm")
@patch("src.agents.nodes.confirm_portfolio._build_llm")
@patch("src.agents.nodes.chat._build_llm")
@patch("src.agents.nodes.router._build_llm")
def test_greeting_flow(
    mock_router_llm: MagicMock,
    mock_chat_llm: MagicMock,
    mock_confirm_llm: MagicMock,
    mock_update_llm: MagicMock,
) -> None:
    """Greeting message → ROUTER classifies as general_chat → CHAT responds."""
    mock_router_llm.return_value = _mock_llm_response('{"intent": "general_chat"}')
    mock_chat_llm.return_value = _mock_llm_response(
        "Hola! Soy tu asesor financiero virtual. ¿Cuéntame sobre tus inversiones?"
    )

    initial_state = _make_state(messages=[HumanMessage(content="Hola!")])
    result = portfolio_graph.invoke(initial_state)

    messages = result.get("messages", [])
    ai_messages = [m for m in messages if isinstance(m, AIMessage)]
    assert len(ai_messages) >= 1
    assert "asesor" in ai_messages[-1].content.lower() or len(ai_messages[-1].content) > 0


@patch("src.agents.nodes.update_portfolio._build_llm")
@patch("src.agents.nodes.confirm_portfolio._build_llm")
@patch("src.agents.nodes.chat._build_llm")
@patch("src.agents.nodes.router._build_llm")
def test_verbal_portfolio_description_flow(
    mock_router_llm: MagicMock,
    mock_chat_llm: MagicMock,
    mock_confirm_llm: MagicMock,
    mock_update_llm: MagicMock,
) -> None:
    """Verbal description → ROUTER classifies as modify_portfolio → UPDATE_PORTFOLIO runs."""
    mock_router_llm.return_value = _mock_llm_response('{"intent": "modify_portfolio"}')
    updated_funds = [
        {"nombre": "Credicorp Crecimiento", "gestora": "Credicorp", "monto": 50000, "moneda": "PEN"}
    ]
    import json
    mock_update_llm.return_value = _mock_llm_response(
        f'{{"updated_funds": {json.dumps(updated_funds)}, "summary": "Registré Credicorp Crecimiento con S/ 50,000."}}'
    )

    message = "Tengo el fondo Credicorp Crecimiento con 50 mil soles."
    initial_state = _make_state(messages=[HumanMessage(content=message)])
    result = portfolio_graph.invoke(initial_state)

    # Portfolio must have one fund now
    assert len(result.get("portfolio_funds", [])) == 1
    assert result["portfolio_funds"][0]["nombre"] == "Credicorp Crecimiento"
    # Confirmed must be reset to False
    assert result.get("portfolio_confirmed") is False


@patch("src.agents.nodes.update_portfolio._build_llm")
@patch("src.agents.nodes.confirm_portfolio._build_llm")
@patch("src.agents.nodes.chat._build_llm")
@patch("src.agents.nodes.router._build_llm")
def test_confirmation_flow(
    mock_router_llm: MagicMock,
    mock_chat_llm: MagicMock,
    mock_confirm_llm: MagicMock,
    mock_update_llm: MagicMock,
) -> None:
    """Confirmation message → ROUTER → CONFIRM_PORTFOLIO → portfolio_confirmed=True."""
    mock_router_llm.return_value = _mock_llm_response('{"intent": "confirm_portfolio"}')
    mock_confirm_llm.return_value = _mock_llm_response(
        '{"confirmed": true, "message": "Tu portafolio está confirmado. Procedo a investigar."}'
    )

    funds = [{"nombre": "Credicorp Crecimiento", "gestora": "Credicorp", "monto": 50000, "moneda": "PEN"}]
    initial_state = _make_state(
        messages=[HumanMessage(content="Sí, es correcto. Confirmo.")],
        portfolio_funds=funds,
    )
    result = portfolio_graph.invoke(initial_state)

    assert result.get("portfolio_confirmed") is True
    ai_messages = [m for m in result.get("messages", []) if isinstance(m, AIMessage)]
    assert len(ai_messages) >= 1
