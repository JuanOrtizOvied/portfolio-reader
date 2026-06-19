"""Pydantic models for portfolio domain entities."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class PortfolioFund(BaseModel):
    """A single mutual fund in the investor's portfolio."""

    nombre: str = Field(..., description="Fund name as it appears in statements")
    gestora: str = Field(..., description="Asset management company name")
    monto: float | None = Field(None, description="Invested amount")
    moneda: Literal["PEN", "USD"] = Field(..., description="Currency code")


class FundAttribute(BaseModel):
    """A single extracted attribute for a fund with provenance metadata."""

    value: Any = Field(..., description="The extracted value")
    confidence: Literal["high", "medium", "low"] = Field(
        ..., description="Confidence level of the extracted value"
    )
    source: Literal["document", "web", "inferred"] = Field(
        ..., description="Origin of the data"
    )
    source_detail: str = Field(
        ..., description="File name or URL where the value was found"
    )


class FundAnalysis(BaseModel):
    """Full analysis of a single fund with all 10 required attributes."""

    fund: PortfolioFund

    # Attribute 1 — product name
    nombre_producto: FundAttribute

    # Attribute 2 — geographic focus (dict[category, percentage])
    # Categories: EEUU, Desarrollados ex-US, Emergentes ex-Perú, Latam ex-Perú, Perú
    foco_geografico: FundAttribute

    # Attribute 3 — asset class breakdown (dict[category, percentage])
    # Categories: Inmobiliario Directo, Mercados Públicos Fijo, Mercados Públicos Variable,
    #             Mercados Privados, Club Deals, Cash y Otros
    clase_activo: FundAttribute

    # Attribute 4 — underlying assets (dict[asset_name, percentage]) — free-form categories
    subyacente: FundAttribute

    # Attribute 5 — annual management fee excluding VAT (float percentage)
    comision_sin_igv: FundAttribute

    # Attribute 6 — fund currency (str: "USD" or "PEN")
    moneda: FundAttribute

    # Attribute 7 — legal administrator name (SAF legal name)
    nombre_administrador: FundAttribute

    # Attribute 8 — fund manager / gestora
    nombre_gestor: FundAttribute

    # Attribute 9 — liquidity / redemption term
    liquidez: FundAttribute

    # Attribute 10 — return percentage (float or dict by period)
    rentabilidad: FundAttribute
