"""UPDATE_PORTFOLIO node — add, modify, or remove funds from the portfolio state.

Triggered by the modify_portfolio intent. Uses Claude to parse the investor's
natural-language correction and returns an updated portfolio_funds list.
"""

from __future__ import annotations

import json

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, SystemMessage

from src.agents.state import ConversationState, PortfolioFundState
from src.core.config import get_settings

# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """You are an assistant that maintains an investment fund portfolio list for a Peruvian investor.

Given the CURRENT portfolio and the investor's message, return the UPDATED portfolio.

OPERATIONS:
- add: add a new fund
- modify: update an existing fund's amount, currency, or gestora
- remove: remove a fund by name

CURRENCY RULES:
- "soles" or "S/" → "PEN"
- "dólares", "USD", "US$" → "USD"
- Default to "PEN" if not specified

Reply with a JSON object and NOTHING ELSE:
{
  "updated_funds": [
    {"nombre": "...", "gestora": "...", "monto": <number or null>, "moneda": "PEN"|"USD"}
  ],
  "summary": "<one-sentence summary of what changed in Spanish>"
}"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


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
        max_tokens=1024,
        temperature=0,
    )


# ---------------------------------------------------------------------------
# Node function
# ---------------------------------------------------------------------------


def update_portfolio_node(state: ConversationState) -> dict:
    """Parse the investor's correction and return an updated portfolio list.

    Returns a partial state update with:
    - portfolio_funds: updated list
    - portfolio_confirmed: reset to False (portfolio changed, needs re-confirmation)
    - messages: [AIMessage] confirming what changed
    """
    current_funds = state.get("portfolio_funds", [])
    last_message = _get_last_user_message(state)

    current_funds_json = json.dumps(current_funds, ensure_ascii=False, indent=2)
    user_content = (
        f"CURRENT PORTFOLIO:\n{current_funds_json}\n\n"
        f"INVESTOR MESSAGE: {last_message}"
    )

    llm = _build_llm()
    messages = [
        SystemMessage(content=_SYSTEM_PROMPT),
        SystemMessage(content=user_content),
    ]

    response = llm.invoke(messages)
    raw = response.content.strip()

    try:
        parsed = json.loads(raw)
        updated_funds: list[PortfolioFundState] = parsed.get("updated_funds", current_funds)
        summary: str = parsed.get("summary", "Portfolio updated.")
    except (json.JSONDecodeError, AttributeError):
        # Fallback: keep current funds, report an error
        updated_funds = current_funds
        summary = "No pude procesar tu corrección. ¿Puedes repetirla de otra forma?"

    return {
        "portfolio_funds": updated_funds,
        # Portfolio changed — investor needs to re-confirm
        "portfolio_confirmed": False,
        "messages": [AIMessage(content=summary)],
    }


__all__ = ["update_portfolio_node"]
