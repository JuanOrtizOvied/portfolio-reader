"""ROUTER node — classifies the investor's intent using Claude.

Intent categories:
- upload_document   : message arrives with file attachments
- modify_portfolio  : investor corrects/adds/removes a fund
- confirm_portfolio : investor confirms the portfolio is complete
- ask_question      : general question about a fund or the portfolio
- request_export    : investor requests an Excel export
- general_chat      : greeting, small talk, or anything else
"""

from __future__ import annotations

import json

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from src.agents.state import ConversationState
from src.core.config import get_settings

# ---------------------------------------------------------------------------
# Intent literals
# ---------------------------------------------------------------------------

UPLOAD_DOCUMENT = "upload_document"
MODIFY_PORTFOLIO = "modify_portfolio"
CONFIRM_PORTFOLIO = "confirm_portfolio"
ASK_QUESTION = "ask_question"
REQUEST_EXPORT = "request_export"
GENERAL_CHAT = "general_chat"

ALL_INTENTS = [
    UPLOAD_DOCUMENT,
    MODIFY_PORTFOLIO,
    CONFIRM_PORTFOLIO,
    ASK_QUESTION,
    REQUEST_EXPORT,
    GENERAL_CHAT,
]

# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """You are an intent classifier for a financial advisor chatbot.

Given the investor's last message and conversation context, classify the intent
into EXACTLY ONE of these categories:

- upload_document   : The investor mentions uploading or attaching files (statements, PDFs, screenshots).
- modify_portfolio  : The investor wants to add, remove, or correct a fund or amount in their portfolio.
- confirm_portfolio : The investor explicitly confirms that their portfolio list is complete and correct.
- ask_question      : The investor asks a question about a fund, the portfolio, or financial concepts.
- request_export    : The investor wants to export the analysis to Excel or download a report.
- general_chat      : Greeting, small talk, thanks, or anything that does not fit the above.

Reply with a JSON object and nothing else:
{"intent": "<one of the categories above>"}"""


# ---------------------------------------------------------------------------
# Node function
# ---------------------------------------------------------------------------


def _build_llm() -> ChatAnthropic:
    settings = get_settings()
    return ChatAnthropic(
        model=settings.claude_model,
        api_key=settings.anthropic_api_key,
        max_tokens=64,
        temperature=0,
    )


def _classify_intent(last_message: str, has_files: bool, llm: ChatAnthropic) -> str:
    """Call Claude to classify the intent. Returns one of ALL_INTENTS."""
    if has_files:
        # File uploads are unambiguous — skip the LLM call
        return UPLOAD_DOCUMENT

    messages = [
        SystemMessage(content=_SYSTEM_PROMPT),
        HumanMessage(content=f"Investor message: {last_message}"),
    ]
    response = llm.invoke(messages)
    raw = response.content.strip()

    try:
        parsed = json.loads(raw)
        intent = parsed.get("intent", GENERAL_CHAT)
        if intent in ALL_INTENTS:
            return intent
    except (json.JSONDecodeError, AttributeError):
        pass

    return GENERAL_CHAT


def router_node(state: ConversationState) -> dict:
    """Classify the last user message and add the intent to state.

    Returns a partial state update dict with the `intent` key.
    LangGraph passes this through the conditional edge to route execution.
    """
    messages = state.get("messages", [])
    # Extract the content of the last human message
    last_user_message = ""
    for msg in reversed(messages):
        if hasattr(msg, "type") and msg.type == "human":
            last_user_message = str(msg.content)
            break

    # Check whether the last message carries file attachments
    # (conveyed via content being a list with image/file parts)
    has_files = False
    if messages:
        last = messages[-1]
        if hasattr(last, "content") and isinstance(last.content, list):
            has_files = any(
                isinstance(part, dict) and part.get("type") in ("image_url", "document")
                for part in last.content
            )

    llm = _build_llm()
    intent = _classify_intent(last_user_message, has_files, llm)

    # Store intent in state so the conditional edge can read it
    return {"intent": intent}


__all__ = [
    "ALL_INTENTS",
    "ASK_QUESTION",
    "CONFIRM_PORTFOLIO",
    "GENERAL_CHAT",
    "MODIFY_PORTFOLIO",
    "REQUEST_EXPORT",
    "UPLOAD_DOCUMENT",
    "router_node",
]
