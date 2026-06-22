"""Main LangGraph StateGraph for the portfolio advisor agent.

Graph topology (Fase 2-5):

    START → ROUTER → conditional_edge → {CHAT, CONFIRM_PORTFOLIO, UPDATE_PORTFOLIO,
                                          PROCESS_DOCS, PRESENT_RESULTS}

    CONFIRM_PORTFOLIO → conditional_edge → INVESTIGATE (if confirmed) | END

Task 6.1: The graph now accepts an optional LangGraph checkpointer so that
interrupted conversations can be recovered from PostgreSQL.  When no
checkpointer is provided (dev / test mode), the graph runs with in-memory
state only — behaviour is identical to previous phases.
"""

from __future__ import annotations

from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from src.agents.nodes.chat import chat_node
from src.agents.nodes.confirm_portfolio import confirm_portfolio_node
from src.agents.nodes.investigate import investigate_node
from src.agents.nodes.present_results import present_results_node
from src.agents.nodes.process_docs import process_docs_node
from src.agents.nodes.router import (
    ASK_QUESTION,
    CONFIRM_PORTFOLIO,
    GENERAL_CHAT,
    MODIFY_PORTFOLIO,
    REQUEST_EXPORT,
    UPLOAD_DOCUMENT,
    router_node,
)
from src.agents.nodes.update_portfolio import update_portfolio_node
from src.agents.state import ConversationState

# ---------------------------------------------------------------------------
# Node name constants
# ---------------------------------------------------------------------------

NODE_ROUTER = "router"
NODE_CHAT = "chat"
NODE_CONFIRM_PORTFOLIO = "confirm_portfolio"
NODE_UPDATE_PORTFOLIO = "update_portfolio"
NODE_PROCESS_DOCS = "process_docs"
NODE_INVESTIGATE = "investigate"
NODE_PRESENT_RESULTS = "present_results"


# ---------------------------------------------------------------------------
# Conditional routing logic
# ---------------------------------------------------------------------------


def _route_by_intent(state: ConversationState) -> str:
    """Read the intent set by ROUTER and return the target node name."""
    intent = state.get("intent", GENERAL_CHAT)

    routing: dict[str, str] = {
        UPLOAD_DOCUMENT: NODE_PROCESS_DOCS,
        MODIFY_PORTFOLIO: NODE_UPDATE_PORTFOLIO,
        CONFIRM_PORTFOLIO: NODE_CONFIRM_PORTFOLIO,
        ASK_QUESTION: NODE_CHAT,
        REQUEST_EXPORT: NODE_PRESENT_RESULTS,
        GENERAL_CHAT: NODE_CHAT,
    }

    return routing.get(intent, NODE_CHAT)


def _route_after_confirm(state: ConversationState) -> str:
    """After CONFIRM_PORTFOLIO, proceed to INVESTIGATE if portfolio is confirmed."""
    if state.get("portfolio_confirmed", False):
        return NODE_INVESTIGATE
    return END


# ---------------------------------------------------------------------------
# Graph assembly
# ---------------------------------------------------------------------------


def build_graph(checkpointer: BaseCheckpointSaver | None = None) -> Any:
    """Construct and compile the portfolio advisor StateGraph.

    Args:
        checkpointer: Optional LangGraph checkpoint saver.  Pass a
            ``PostgresSaver`` instance to enable persistent session recovery.
            When ``None`` the compiled graph uses in-memory state (suitable
            for development and testing).

    Returns:
        A compiled LangGraph ``CompiledGraph``.
    """
    graph = StateGraph(ConversationState)

    # Add all nodes
    graph.add_node(NODE_ROUTER, router_node)
    graph.add_node(NODE_CHAT, chat_node)
    graph.add_node(NODE_CONFIRM_PORTFOLIO, confirm_portfolio_node)
    graph.add_node(NODE_UPDATE_PORTFOLIO, update_portfolio_node)
    graph.add_node(NODE_PROCESS_DOCS, process_docs_node)
    graph.add_node(NODE_INVESTIGATE, investigate_node)
    graph.add_node(NODE_PRESENT_RESULTS, present_results_node)

    # Entry point → ROUTER
    graph.add_edge(START, NODE_ROUTER)

    # ROUTER → conditional dispatch
    graph.add_conditional_edges(
        NODE_ROUTER,
        _route_by_intent,
        {
            NODE_CHAT: NODE_CHAT,
            NODE_CONFIRM_PORTFOLIO: NODE_CONFIRM_PORTFOLIO,
            NODE_UPDATE_PORTFOLIO: NODE_UPDATE_PORTFOLIO,
            NODE_PROCESS_DOCS: NODE_PROCESS_DOCS,
            NODE_PRESENT_RESULTS: NODE_PRESENT_RESULTS,
        },
    )

    # Terminal edges
    graph.add_edge(NODE_CHAT, END)
    graph.add_edge(NODE_UPDATE_PORTFOLIO, END)
    graph.add_edge(NODE_PROCESS_DOCS, END)
    graph.add_edge(NODE_INVESTIGATE, END)
    graph.add_edge(NODE_PRESENT_RESULTS, END)

    # CONFIRM_PORTFOLIO → INVESTIGATE (if confirmed) or END
    graph.add_conditional_edges(
        NODE_CONFIRM_PORTFOLIO,
        _route_after_confirm,
        {
            NODE_INVESTIGATE: NODE_INVESTIGATE,
            END: END,
        },
    )

    return graph.compile(checkpointer=checkpointer)


# ---------------------------------------------------------------------------
# Module-level singleton — no checkpointer (in-memory, backward compatible)
# ---------------------------------------------------------------------------

# The lifespan hook in main.py will call build_graph(checkpointer=...) and
# replace this reference when a PostgreSQL connection is available.
portfolio_graph = build_graph()

__all__ = ["build_graph", "portfolio_graph"]
