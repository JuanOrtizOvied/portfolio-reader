"""Excel export service for portfolio fund analysis results.

Task 5.2: Generates an Excel workbook using openpyxl with:
- One sheet per fund (all 10 attributes, values, confidence, sources)
- A summary sheet with portfolio overview (all funds, key metrics)
- Proper formatting (headers, column widths, colors)
"""

from __future__ import annotations

import io
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.agents.state import FundAnalysisState

# ---------------------------------------------------------------------------
# Style constants
# ---------------------------------------------------------------------------

_HEADER_FILL = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
_SUBHEADER_FILL = PatternFill(start_color="2E75B6", end_color="2E75B6", fill_type="solid")
_ALT_ROW_FILL = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")
_SUMMARY_HEADER_FILL = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")

_HEADER_FONT = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
_TITLE_FONT = Font(name="Calibri", bold=True, color="FFFFFF", size=13)
_BOLD_FONT = Font(name="Calibri", bold=True, size=10)
_NORMAL_FONT = Font(name="Calibri", size=10)

_CONFIDENCE_COLORS: dict[str, str] = {
    "high": "70AD47",    # green
    "medium": "FFC000",  # amber
    "low": "FF0000",     # red
}

_CONFIDENCE_LABELS: dict[str, str] = {
    "high": "Alta",
    "medium": "Media",
    "low": "Baja",
}

_SOURCE_LABELS: dict[str, str] = {
    "document": "Documento",
    "web": "Web",
    "inferred": "Inferido",
}

_ATTRIBUTE_LABELS: dict[str, str] = {
    "nombre_producto": "Nombre del producto",
    "foco_geografico": "Foco geográfico",
    "clase_activo": "Clase de activo",
    "subyacente": "Subyacente",
    "comision_sin_igv": "Comisión anual (sin IGV)",
    "moneda": "Moneda",
    "nombre_administrador": "Administrador (SAF)",
    "nombre_gestor": "Gestor",
    "liquidez": "Liquidez",
    "rentabilidad": "Rentabilidad",
}

_ATTRIBUTE_KEYS = list(_ATTRIBUTE_LABELS.keys())


# ---------------------------------------------------------------------------
# Value formatting helpers
# ---------------------------------------------------------------------------


def _format_value(key: str, value: Any) -> str:
    """Format an attribute value as a human-readable string for Excel cells."""
    if value is None or value == "No disponible":
        return "No disponible"

    if key == "comision_sin_igv":
        if isinstance(value, (int, float)):
            return f"{value:.2f}%"
        return str(value)

    if key in ("foco_geografico", "clase_activo", "subyacente"):
        if isinstance(value, dict):
            if not value:
                return "No disponible"
            return "\n".join(
                f"{k}: {v:.1f}%" if isinstance(v, (int, float)) else f"{k}: {v}"
                for k, v in value.items()
            )
        return str(value)

    if key == "rentabilidad":
        if isinstance(value, dict):
            return "\n".join(
                f"{period}: {ret:.2f}%" if isinstance(ret, (int, float)) else f"{period}: {ret}"
                for period, ret in value.items()
            )
        if isinstance(value, (int, float)):
            return f"{value:.2f}%"
        return str(value)

    return str(value)


def _sanitize_sheet_name(name: str) -> str:
    """Return a safe Excel sheet name (max 31 chars, no forbidden chars)."""
    forbidden = r"\/[]*?:"
    for ch in forbidden:
        name = name.replace(ch, "_")
    return name[:31]


# ---------------------------------------------------------------------------
# Per-fund sheet builder
# ---------------------------------------------------------------------------


def _build_fund_sheet(ws: Any, analysis: FundAnalysisState) -> None:
    """Populate a worksheet with the full analysis of a single fund."""
    fund = analysis["fund"]

    # Title row
    ws.append([f"Análisis de fondo: {fund['nombre']}"])
    title_cell = ws.cell(row=1, column=1)
    title_cell.font = _TITLE_FONT
    title_cell.fill = _HEADER_FILL
    title_cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.merge_cells("A1:E1")
    ws.row_dimensions[1].height = 24

    # Fund metadata row
    monto_str = (
        f"{fund.get('moneda', 'PEN')} {fund.get('monto', 0):,.0f}"
        if fund.get("monto")
        else "Monto no especificado"
    )
    ws.append(["Gestora", fund.get("gestora", ""), "Inversión", monto_str, ""])
    for col in range(1, 6):
        cell = ws.cell(row=2, column=col)
        cell.font = _BOLD_FONT
        cell.fill = _SUBHEADER_FILL
        cell.font = Font(name="Calibri", bold=col in (1, 3), color="FFFFFF", size=10)
    ws.row_dimensions[2].height = 18

    # Blank row
    ws.append([])

    # Column headers
    headers = ["Atributo", "Valor", "Confianza", "Fuente", "Detalle de fuente"]
    ws.append(headers)
    header_row = ws.max_row
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=header_row, column=col)
        cell.font = _HEADER_FONT
        cell.fill = _SUBHEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[header_row].height = 18

    # Attribute rows
    for i, attr_key in enumerate(_ATTRIBUTE_KEYS):
        attr = analysis.get(attr_key)  # type: ignore[call-overload]
        if attr is None:
            continue

        label = _ATTRIBUTE_LABELS[attr_key]
        value_str = _format_value(attr_key, attr.get("value"))
        confidence = attr.get("confidence", "low")
        source = attr.get("source", "inferred")
        source_detail = attr.get("source_detail", "")

        row_data = [
            label,
            value_str,
            _CONFIDENCE_LABELS.get(confidence, confidence),
            _SOURCE_LABELS.get(source, source),
            source_detail,
        ]
        ws.append(row_data)

        current_row = ws.max_row
        # Alternate row background
        if i % 2 == 1:
            for col in range(1, 6):
                ws.cell(row=current_row, column=col).fill = _ALT_ROW_FILL

        # Colour-code the confidence cell
        conf_cell = ws.cell(row=current_row, column=3)
        conf_color = _CONFIDENCE_COLORS.get(confidence, "FF0000")
        conf_cell.fill = PatternFill(start_color=conf_color, end_color=conf_color, fill_type="solid")
        conf_cell.font = Font(name="Calibri", bold=True, color="FFFFFF", size=10)
        conf_cell.alignment = Alignment(horizontal="center")

        # Apply normal font and wrap to all cells
        for col in range(1, 6):
            cell = ws.cell(row=current_row, column=col)
            if col != 3:
                cell.font = _NORMAL_FONT
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[current_row].height = 36

    # Column widths
    col_widths = [28, 40, 14, 14, 40]
    for col_idx, width in enumerate(col_widths, 1):
        ws.column_dimensions[get_column_letter(col_idx)].width = width


# ---------------------------------------------------------------------------
# Summary sheet builder
# ---------------------------------------------------------------------------


def _build_summary_sheet(ws: Any, analyses: list[FundAnalysisState]) -> None:
    """Populate the summary worksheet with a portfolio overview."""
    # Title
    ws.append(["Resumen del portafolio de fondos de inversión"])
    title_cell = ws.cell(row=1, column=1)
    title_cell.font = _TITLE_FONT
    title_cell.fill = _SUMMARY_HEADER_FILL
    title_cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.merge_cells("A1:G1")
    ws.row_dimensions[1].height = 28

    ws.append([])

    # Column headers
    headers = [
        "Fondo",
        "Gestora",
        "Inversión",
        "Comisión (sin IGV)",
        "Moneda",
        "Liquidez",
        "Rentabilidad",
    ]
    ws.append(headers)
    header_row = ws.max_row
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=header_row, column=col)
        cell.font = _HEADER_FONT
        cell.fill = _SUBHEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[header_row].height = 20

    # One row per fund
    total_pen = 0.0
    total_usd = 0.0
    for i, analysis in enumerate(analyses):
        fund = analysis["fund"]
        monto = fund.get("monto") or 0.0
        currency = fund.get("moneda", "PEN")

        comision_attr = analysis.get("comision_sin_igv")  # type: ignore[call-overload]
        comision_val = comision_attr.get("value") if comision_attr else None
        comision_str = f"{comision_val:.2f}%" if isinstance(comision_val, (int, float)) else "N/D"

        moneda_attr = analysis.get("moneda")  # type: ignore[call-overload]
        moneda_val = moneda_attr.get("value") if moneda_attr else currency

        liquidez_attr = analysis.get("liquidez")  # type: ignore[call-overload]
        liquidez_val = liquidez_attr.get("value") if liquidez_attr else "N/D"
        liquidez_str = str(liquidez_val) if liquidez_val and liquidez_val != "No disponible" else "N/D"

        rent_attr = analysis.get("rentabilidad")  # type: ignore[call-overload]
        rent_val = rent_attr.get("value") if rent_attr else None
        if isinstance(rent_val, dict):
            rent_str = ", ".join(
                f"{p}: {r:.2f}%" if isinstance(r, (int, float)) else f"{p}: {r}"
                for p, r in rent_val.items()
            )
        elif isinstance(rent_val, (int, float)):
            rent_str = f"{rent_val:.2f}%"
        else:
            rent_str = "N/D"

        monto_str = f"{currency} {monto:,.0f}" if monto else "N/E"

        row_data = [
            fund.get("nombre", ""),
            fund.get("gestora", ""),
            monto_str,
            comision_str,
            str(moneda_val) if moneda_val else currency,
            liquidez_str,
            rent_str,
        ]
        ws.append(row_data)

        current_row = ws.max_row
        if i % 2 == 1:
            for col in range(1, 8):
                ws.cell(row=current_row, column=col).fill = _ALT_ROW_FILL
        for col in range(1, 8):
            cell = ws.cell(row=current_row, column=col)
            cell.font = _NORMAL_FONT
            cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.row_dimensions[current_row].height = 18

        # Accumulate totals
        if currency == "PEN":
            total_pen += monto
        elif currency == "USD":
            total_usd += monto

    # Totals row
    ws.append([])
    total_row_data = ["TOTAL", "", "", "", "", "", ""]
    if total_pen:
        total_row_data[2] = f"PEN {total_pen:,.0f}"
    if total_usd:
        total_row_data[2] += f"{' + ' if total_pen else ''}USD {total_usd:,.0f}"
    ws.append(total_row_data)

    total_row = ws.max_row
    for col in range(1, 8):
        cell = ws.cell(row=total_row, column=col)
        cell.font = _BOLD_FONT
        cell.fill = _SUBHEADER_FILL
        cell.font = Font(name="Calibri", bold=True, color="FFFFFF", size=10)

    # Column widths
    col_widths = [35, 28, 20, 18, 10, 18, 30]
    for col_idx, width in enumerate(col_widths, 1):
        ws.column_dimensions[get_column_letter(col_idx)].width = width


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def generate_excel(analyses: list[FundAnalysisState]) -> bytes:
    """Generate an Excel workbook from a list of FundAnalysisState objects.

    Returns the workbook as raw bytes ready to be served as a file download.

    Sheet layout:
    - Sheet 0: "Resumen" — portfolio overview (all funds, key metrics)
    - Sheets 1..N: one sheet per fund with all 10 attributes
    """
    wb = openpyxl.Workbook()

    # Remove default sheet and create Summary first
    default_sheet = wb.active
    if default_sheet is not None:
        wb.remove(default_sheet)

    summary_ws = wb.create_sheet("Resumen")
    _build_summary_sheet(summary_ws, analyses)

    for analysis in analyses:
        fund_name = analysis["fund"].get("nombre", "Fondo")
        sheet_name = _sanitize_sheet_name(fund_name)
        fund_ws = wb.create_sheet(sheet_name)
        _build_fund_sheet(fund_ws, analysis)

    # Serialize to bytes
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer.read()


__all__ = ["generate_excel"]
