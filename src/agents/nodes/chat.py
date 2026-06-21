"""CHAT node — general conversation with the financial advisor system prompt.

Handles greetings, questions about funds, and any message that does not
map to a more specific intent. Has read access to the full portfolio state.
"""

from __future__ import annotations

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, SystemMessage

from src.agents.state import ConversationState, PortfolioFundState
from src.core.config import get_settings

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

_BASE_SYSTEM_PROMPT = """Eres un asesor financiero virtual especializado en el mercado peruano.
Tu rol es ayudar a inversionistas a entender la composición de su portafolio de fondos de inversión.

FLUJO DE TRABAJO:
1. Recibe documentos del inversionista (estados de cuenta, capturas, hojas informativas)
2. Extrae la información visible y preséntala para confirmación
3. Pregunta si tiene inversiones en otras gestoras
4. Una vez confirmado el portafolio, investiga cada fondo en detalle
5. Presenta los resultados con fuentes citadas

REGLAS:
- Siempre confirma la composición del portafolio antes de investigar
- Nunca inventes datos. Si no encuentras algo, dilo claramente
- Cita TODAS tus fuentes (archivo del inversionista o URL)
- Las comisiones se reportan SIN IGV. Si la fuente incluye IGV, divide por 1.18
- Los porcentajes de foco geográfico y clase de activo deben sumar ~100%
- Usa un tono profesional pero cercano, como un asesor de confianza
- Si el inversionista sube documentos de mala calidad, pide que reenvíe o confirme

CATEGORÍAS PREDEFINIDAS:
Foco Geográfico: EEUU, Desarrollados ex-US, Emergentes ex-Perú, Latam ex-Perú, Perú
Clase de Activo: Inmobiliario Directo, Mercados Públicos Fijo, Mercados Públicos Variable,
                 Mercados Privados, Club Deals, Cash y Otros"""


def _build_portfolio_context(funds: list[PortfolioFundState]) -> str:
    """Format the current portfolio state as a readable context block."""
    if not funds:
        return "El portafolio del inversionista está vacío por el momento."

    lines = ["Portafolio actual del inversionista:"]
    for i, fund in enumerate(funds, 1):
        monto_str = f"{fund['moneda']} {fund['monto']:,.0f}" if fund.get("monto") else "monto no especificado"
        lines.append(f"  {i}. {fund['nombre']} ({fund['gestora']}) — {monto_str}")
    return "\n".join(lines)


def _build_system_prompt(state: ConversationState) -> str:
    """Build the full system prompt with portfolio context injected."""
    portfolio_context = _build_portfolio_context(state.get("portfolio_funds", []))
    confirmed = state.get("portfolio_confirmed", False)
    confirmed_str = "SÍ, confirmado por el inversionista" if confirmed else "pendiente de confirmación"

    return (
        f"{_BASE_SYSTEM_PROMPT}\n\n"
        f"ESTADO ACTUAL:\n"
        f"{portfolio_context}\n"
        f"Portafolio confirmado: {confirmed_str}"
    )


def _build_llm() -> ChatAnthropic:
    settings = get_settings()
    return ChatAnthropic(
        model=settings.claude_model,
        api_key=settings.anthropic_api_key,
        max_tokens=1024,
        temperature=0.3,
    )


# ---------------------------------------------------------------------------
# Node function
# ---------------------------------------------------------------------------


def chat_node(state: ConversationState) -> dict:
    """Run the general conversation node.

    Takes the full message history from state, prepends the system prompt,
    and appends the AI reply as an AIMessage.
    """
    llm = _build_llm()
    system_prompt = _build_system_prompt(state)

    # Build the message list: system first, then all conversation messages
    messages = [SystemMessage(content=system_prompt), *state.get("messages", [])]

    response = llm.invoke(messages)
    ai_message = AIMessage(content=response.content)

    # Return partial state — LangGraph merges messages via add_messages
    return {"messages": [ai_message]}


__all__ = ["chat_node"]
