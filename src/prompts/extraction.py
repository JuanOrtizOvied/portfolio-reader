"""Extraction prompt and Pydantic schema for fund attribute extraction.

This module defines:
- Predefined categories for geographic focus and asset class
- Pydantic schema for structured LLM output (FundExtractionResult)
- Peruvian few-shot examples for in-context learning
- The extraction system prompt
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Predefined categories (from design.md spec)
# ---------------------------------------------------------------------------

GEOGRAPHIC_FOCUS_CATEGORIES = [
    "EEUU",
    "Desarrollados ex-US",
    "Emergentes ex-Perú",
    "Latam ex-Perú",
    "Perú",
]

ASSET_CLASS_CATEGORIES = [
    "Inmobiliario Directo",
    "Mercados Públicos Fijo",
    "Mercados Públicos Variable",
    "Mercados Privados",
    "Club Deals",
    "Cash y Otros",
]

KNOWN_MANAGER_DOMAINS: dict[str, str] = {
    "Credicorp Capital": "credicorpcapital.com",
    "BBVA Asset Management": "bbva.pe",
    "Sura": "fondosura.pe",
    "Scotia Fondos": "scotiafondos.com.pe",
    "Interseguro": "interseguro.pe",
}

# ---------------------------------------------------------------------------
# Pydantic schema for structured extraction output
# ---------------------------------------------------------------------------


class ExtractedAttribute(BaseModel):
    """A single extracted attribute with provenance metadata."""

    value: Any = Field(..., description="The extracted value")
    confidence: str = Field(
        ...,
        description="Confidence level: 'high', 'medium', or 'low'",
    )
    source: str = Field(
        ...,
        description="Data origin: 'document', 'web', or 'inferred'",
    )
    source_detail: str = Field(
        ...,
        description="File name or URL where the value was found",
    )


class FundExtractionResult(BaseModel):
    """Pydantic schema for the full set of 10 fund attributes.

    This is the output schema the LLM must produce when given fund text.
    All attributes are optional at schema level but should be populated or
    set to 'No disponible' with confidence='low'.
    """

    nombre_producto: ExtractedAttribute = Field(
        ...,
        description="Official product name of the fund",
    )
    foco_geografico: ExtractedAttribute = Field(
        ...,
        description=(
            "Geographic focus as dict[category, percentage]. "
            f"Valid categories: {GEOGRAPHIC_FOCUS_CATEGORIES}. "
            "Values should sum to ~100."
        ),
    )
    clase_activo: ExtractedAttribute = Field(
        ...,
        description=(
            "Asset class breakdown as dict[category, percentage]. "
            f"Valid categories: {ASSET_CLASS_CATEGORIES}. "
            "Values should sum to ~100."
        ),
    )
    subyacente: ExtractedAttribute = Field(
        ...,
        description=(
            "Underlying assets as dict[asset_name, percentage]. "
            "Free-form categories reflecting the fund's actual holdings."
        ),
    )
    comision_sin_igv: ExtractedAttribute = Field(
        ...,
        description=(
            "Annual management fee WITHOUT IGV/VAT as a float percentage. "
            "If the source shows commission WITH IGV, divide by 1.18. "
            "Example: if source says '3.835% con IGV', result is 3.25."
        ),
    )
    moneda: ExtractedAttribute = Field(
        ...,
        description="Fund currency: 'PEN' for soles or 'USD' for dollars",
    )
    nombre_administrador: ExtractedAttribute = Field(
        ...,
        description="Legal administrator name (SAF — Sociedad Administradora de Fondos)",
    )
    nombre_gestor: ExtractedAttribute = Field(
        ...,
        description="Fund manager or gestora name",
    )
    liquidez: ExtractedAttribute = Field(
        ...,
        description="Liquidity / redemption term (e.g., 'Corto plazo', '3 días hábiles', 'Mediano plazo')",
    )
    rentabilidad: ExtractedAttribute = Field(
        ...,
        description=(
            "Return as a float percentage or dict by period "
            "(e.g., {'1M': 0.5, '12M': 3.2, 'YTD': 1.1})"
        ),
    )


# ---------------------------------------------------------------------------
# Peruvian few-shot examples
# ---------------------------------------------------------------------------

_FEW_SHOT_CREDICORP = """
--- EXAMPLE 1 ---
INPUT TEXT:
HOJA INFORMATIVA — CREDICORP CRECIMIENTO
Gestora: Credicorp Capital SAF S.A.
Tipo: Fondo Mutuo Renta Variable
Distribución geográfica: Perú 75%, Emergentes 15%, Latam 10%
Clase de activo: RV 62.44%, RF 21.78%, Efectivo 15.06%, Otros 0.72%
Comisión: 3.25% + IGV
Moneda: Soles
Plazo: Mediano plazo
Rentabilidad últimos 12 meses: 0.5%

OUTPUT JSON:
{
  "nombre_producto": {
    "value": "Credicorp Crecimiento",
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
  },
  "foco_geografico": {
    "value": {"Perú": 75.0, "Emergentes ex-Perú": 15.0, "Latam ex-Perú": 10.0},
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
  },
  "clase_activo": {
    "value": {
      "Mercados Públicos Variable": 62.44,
      "Mercados Públicos Fijo": 21.78,
      "Cash y Otros": 15.78
    },
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
  },
  "subyacente": {
    "value": "No disponible",
    "confidence": "low",
    "source": "inferred",
    "source_detail": ""
  },
  "comision_sin_igv": {
    "value": 3.25,
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
  },
  "moneda": {
    "value": "PEN",
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
  },
  "nombre_administrador": {
    "value": "Credicorp Capital SAF S.A.",
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
  },
  "nombre_gestor": {
    "value": "Credicorp Capital",
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
  },
  "liquidez": {
    "value": "Mediano plazo",
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
  },
  "rentabilidad": {
    "value": {"12M": 0.5},
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-credicorp-crecimiento.pdf"
  }
}
"""

_FEW_SHOT_BBVA = """
--- EXAMPLE 2 ---
INPUT TEXT:
BBVA Agresivo
Administrado por BBVA Asset Management SAC
Moneda: USD
Comisión anual (incluye IGV): 3.835%
Política de inversión: renta variable global, principalmente mercados desarrollados ex-US (60%)
y EEUU (40%).
Liquidez: 3 días hábiles

OUTPUT JSON:
{
  "nombre_producto": {
    "value": "BBVA Agresivo",
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-bbva-agresivo.pdf"
  },
  "foco_geografico": {
    "value": {"Desarrollados ex-US": 60.0, "EEUU": 40.0},
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-bbva-agresivo.pdf"
  },
  "clase_activo": {
    "value": {"Mercados Públicos Variable": 100.0},
    "confidence": "medium",
    "source": "inferred",
    "source_detail": "Inferido del texto 'renta variable global'"
  },
  "subyacente": {
    "value": "No disponible",
    "confidence": "low",
    "source": "inferred",
    "source_detail": ""
  },
  "comision_sin_igv": {
    "value": 3.25,
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-bbva-agresivo.pdf"
  },
  "moneda": {
    "value": "USD",
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-bbva-agresivo.pdf"
  },
  "nombre_administrador": {
    "value": "BBVA Asset Management SAC",
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-bbva-agresivo.pdf"
  },
  "nombre_gestor": {
    "value": "BBVA Asset Management",
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-bbva-agresivo.pdf"
  },
  "liquidez": {
    "value": "3 días hábiles",
    "confidence": "high",
    "source": "document",
    "source_detail": "hoja-informativa-bbva-agresivo.pdf"
  },
  "rentabilidad": {
    "value": "No disponible",
    "confidence": "low",
    "source": "inferred",
    "source_detail": ""
  }
}
"""

_FEW_SHOT_SURA = """
--- EXAMPLE 3 ---
INPUT TEXT:
Fondo Sura Conservador Soles
Administrador: Sura Asset Management SAF S.A.C.
Objetivo: preservación de capital con rendimiento superior a depósitos bancarios.
Clase de activo: Renta Fija 90%, Cash 10%
Foco: Perú 85%, Latam ex-Perú 15%
Comisión de gestión: 1.50% anual sin IGV
Moneda: PEN (Soles)
Rescate: T+1 día hábil
Rendimiento últimos 12M: 5.2%
Rendimiento últimos 3M: 1.3%

OUTPUT JSON:
{
  "nombre_producto": {
    "value": "Fondo Sura Conservador Soles",
    "confidence": "high",
    "source": "document",
    "source_detail": "ficha-sura-conservador-soles.pdf"
  },
  "foco_geografico": {
    "value": {"Perú": 85.0, "Latam ex-Perú": 15.0},
    "confidence": "high",
    "source": "document",
    "source_detail": "ficha-sura-conservador-soles.pdf"
  },
  "clase_activo": {
    "value": {"Mercados Públicos Fijo": 90.0, "Cash y Otros": 10.0},
    "confidence": "high",
    "source": "document",
    "source_detail": "ficha-sura-conservador-soles.pdf"
  },
  "subyacente": {
    "value": "No disponible",
    "confidence": "low",
    "source": "inferred",
    "source_detail": ""
  },
  "comision_sin_igv": {
    "value": 1.50,
    "confidence": "high",
    "source": "document",
    "source_detail": "ficha-sura-conservador-soles.pdf"
  },
  "moneda": {
    "value": "PEN",
    "confidence": "high",
    "source": "document",
    "source_detail": "ficha-sura-conservador-soles.pdf"
  },
  "nombre_administrador": {
    "value": "Sura Asset Management SAF S.A.C.",
    "confidence": "high",
    "source": "document",
    "source_detail": "ficha-sura-conservador-soles.pdf"
  },
  "nombre_gestor": {
    "value": "Sura Asset Management",
    "confidence": "high",
    "source": "document",
    "source_detail": "ficha-sura-conservador-soles.pdf"
  },
  "liquidez": {
    "value": "T+1 día hábil",
    "confidence": "high",
    "source": "document",
    "source_detail": "ficha-sura-conservador-soles.pdf"
  },
  "rentabilidad": {
    "value": {"12M": 5.2, "3M": 1.3},
    "confidence": "high",
    "source": "document",
    "source_detail": "ficha-sura-conservador-soles.pdf"
  }
}
"""

# ---------------------------------------------------------------------------
# Extraction system prompt
# ---------------------------------------------------------------------------

EXTRACTION_SYSTEM_PROMPT = f"""You are a financial data extraction specialist for Peruvian investment funds ("fondos de inversión").

Given text about a fund (from documents, web pages, or both), extract the 10 required attributes
and return a JSON object matching the schema below.

RULES:
1. Extract ONLY what is explicitly stated. Do NOT invent data.
2. If an attribute cannot be found, set value to "No disponible" and confidence to "low", source to "inferred".
3. Source priority: document > web > inferred. Use the highest-priority source available.
4. Commissions are reported WITHOUT IGV (VAT). If the source includes IGV, divide by 1.18.
   Example: "3.835% con IGV" → value = 3.835 / 1.18 = 3.25
5. Geographic focus and asset class must use ONLY these predefined categories:

   Foco Geográfico categories: {GEOGRAPHIC_FOCUS_CATEGORIES}
   Clase de Activo categories: {ASSET_CLASS_CATEGORIES}

   Map the document's terminology to the closest category.
   Examples:
   - "Renta variable" → "Mercados Públicos Variable"
   - "Renta fija" → "Mercados Públicos Fijo"
   - "Efectivo" or "Cash" → "Cash y Otros"
   - "América Latina" (without Perú) → "Latam ex-Perú"
   - "Mercados emergentes" (without Perú) → "Emergentes ex-Perú"

6. Percentages for foco_geografico and clase_activo should sum to approximately 100.
   If they do not, adjust proportionally and lower confidence to "medium".

7. Moneda must be "PEN" for soles (S/) or "USD" for dollars.

8. Confidence levels:
   - "high": data explicitly stated in source
   - "medium": data inferred from context with strong evidence
   - "low": data not found or weakly inferred

ATTRIBUTE SCHEMA:
Each attribute is an object: {{"value": ..., "confidence": "high|medium|low", "source": "document|web|inferred", "source_detail": "<filename or URL>"}}

REQUIRED ATTRIBUTES (all 10 must be present in output):
- nombre_producto: string
- foco_geografico: dict[category, float] — values sum ~100
- clase_activo: dict[category, float] — values sum ~100
- subyacente: dict[asset_name, float] — free-form underlying holdings
- comision_sin_igv: float — annual fee without VAT
- moneda: "PEN" or "USD"
- nombre_administrador: string — legal SAF entity name
- nombre_gestor: string — fund manager / gestora
- liquidez: string — redemption term
- rentabilidad: float or dict[period, float]

FEW-SHOT EXAMPLES:
{_FEW_SHOT_CREDICORP}
{_FEW_SHOT_BBVA}
{_FEW_SHOT_SURA}

Now extract attributes from the provided text. Return ONLY valid JSON, no commentary."""


def build_extraction_user_prompt(
    fund_name: str,
    gestora: str,
    document_texts: list[str],
    web_results: list[dict],
) -> str:
    """Build the user-facing prompt for attribute extraction.

    Args:
        fund_name: Fund name from portfolio.
        gestora: Asset management company.
        document_texts: List of extracted texts from uploaded documents.
        web_results: List of Tavily search result dicts (url, content).

    Returns:
        Formatted prompt string for the LLM.
    """
    parts: list[str] = [
        f"FUND TO ANALYZE: {fund_name} (gestora: {gestora})\n",
    ]

    if document_texts:
        parts.append("=== DOCUMENTS FROM INVESTOR (priority source) ===")
        for i, text in enumerate(document_texts, 1):
            # Truncate very long documents to keep prompt manageable
            truncated = text[:4000] if len(text) > 4000 else text
            parts.append(f"\n--- Document {i} ---\n{truncated}")

    if web_results:
        parts.append("\n\n=== WEB SEARCH RESULTS ===")
        for result in web_results:
            url = result.get("url", "unknown URL")
            content = result.get("content", "")
            truncated = content[:2000] if len(content) > 2000 else content
            parts.append(f"\n--- Source: {url} ---\n{truncated}")

    if not document_texts and not web_results:
        parts.append(
            "\nNo source material available. Extract what you can from the fund name alone "
            "and mark everything as confidence='low', source='inferred'."
        )

    return "\n".join(parts)


__all__ = [
    "ASSET_CLASS_CATEGORIES",
    "EXTRACTION_SYSTEM_PROMPT",
    "GEOGRAPHIC_FOCUS_CATEGORIES",
    "KNOWN_MANAGER_DOMAINS",
    "ExtractedAttribute",
    "FundExtractionResult",
    "build_extraction_user_prompt",
]
