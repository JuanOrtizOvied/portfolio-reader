"""CONFIRM_PORTFOLIO node — present portfolio summary and request confirmation.

This node is triggered when the router detects a confirm_portfolio intent.
It formats the current portfolio and asks the investor for explicit confirmation.
Once the investor confirms, it sets portfolio_confirmed = True.
"""

from __future__ import annotations

import json

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, SystemMessage

from src.agents.state import ConversationState, PortfolioFundState
from src.core.config import get_settings

# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

_CONFIRMATION_SYSTEM = """You are a financial advisor helping a Peruvian investor confirm their investment fund portfolio.

Your task:
1. If the portfolio list is empty, explain that no funds have been registered yet and ask the investor to describe their portfolio.
2. If funds are present, format them clearly and ask for explicit confirmation.
3. If the investor's last message sounds like an explicit confirmation (yes, correcto, sí, confirmo, etc.), reply confirming you will proceed to research.

Always respond in Spanish using a professional but warm tone.

Reply with a JSON object:
{
  "confirmed": true | false,
  "message": "<your response to the investor>"
}"""

_PRESENT_PORTFOLIO_TEMPLATE = """The investor's current portfolio is:

{portfolio_list}

Their last message was: "{last_message}"

Determine whether this is an explicit confirmation or if you should present the summary and ask for confirmation."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _format_portfolio(funds: list[PortfolioFundState]) -> str:
    if not funds:
        return "(empty)"
    lines = []
    for i, fund in enumerate(funds, 1):
        monto_str = (
            f"{fund['moneda']} {fund['monto']:,.0f}"
            if fund.get("monto") is not None
            else "monto no especificado"
        )
        lines.append(f"{i}. {fund['nombre']} ({fund['gestora']}) — {monto_str}")
    return "\n".join(lines)


def _get_last_user_message(state: ConversationState) -> str:
    for msg in reversed(state.get("messages", [])):
        if hasattr(msg, "type") and msg.type == "human":
            return str(msg.content)
    return ""


def _build_llm() -> ChatAnthropic:
    settings = get_settings()
    return ChatAnthropic(
        model=settings.claude_model,
        api_key=settings.anthropic_api_key,
        max_tokens=512,
        temperature=0.1,
    )


# ---------------------------------------------------------------------------
# Node function
# ---------------------------------------------------------------------------


def confirm_portfolio_node(state: ConversationState) -> dict:
    """Present the portfolio and ask for — or acknowledge — confirmation.

    Returns a partial state update with:
    - messages: [AIMessage] with the confirmation response
    - portfolio_confirmed: True if the investor explicitly confirmed
    """
    funds = state.get("portfolio_funds", [])
    last_message = _get_last_user_message(state)
    already_confirmed = state.get("portfolio_confirmed", False)

    # If already confirmed, just acknowledge
    if already_confirmed:
        reply = (
            "Tu portafolio ya está confirmado. Puedo proceder a investigar cada fondo "
            "cuando me lo indiques."
        )
        return {"messages": [AIMessage(content=reply)]}

    llm = _build_llm()
    portfolio_list = _format_portfolio(funds)

    user_content = _PRESENT_PORTFOLIO_TEMPLATE.format(
        portfolio_list=portfolio_list,
        last_message=last_message,
    )

    messages = [
        SystemMessage(content=_CONFIRMATION_SYSTEM),
        *state.get("messages", []),
        # Inject portfolio context as a system-level hint
        SystemMessage(content=f"Current portfolio:\n{portfolio_list}"),
    ]

    # Replace the full history with just the context + last message to keep it focused
    focused_messages = [
        SystemMessage(content=_CONFIRMATION_SYSTEM),
        SystemMessage(content=user_content),
    ]

    response = llm.invoke(focused_messages)
    raw = response.content.strip()

    # Parse the JSON response
    try:
        parsed = json.loads(raw)
        confirmed = bool(parsed.get("confirmed", False))
        reply_text = parsed.get("message", raw)
    except (json.JSONDecodeError, AttributeError):
        # Fallback: treat as plain text, do not confirm
        confirmed = False
        reply_text = raw

    updates: dict = {"messages": [AIMessage(content=reply_text)]}
    if confirmed:
        updates["portfolio_confirmed"] = True

    return updates


__all__ = ["confirm_portfolio_node"]
