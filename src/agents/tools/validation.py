"""Business rule validation for extracted fund attributes.

Implements Req-7 (commission without IGV) and design validation rules:
- Geographic focus percentages sum to ~100%
- Asset class percentages sum to ~100%
- Commission in reasonable range (0-5% annually, without IGV)
- Currency must be 'PEN' or 'USD'
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

PERCENTAGE_SUM_TOLERANCE_LOW = 90.0
PERCENTAGE_SUM_TOLERANCE_HIGH = 110.0

COMMISSION_MIN = 0.0
COMMISSION_MAX = 5.0  # annual, without IGV

IGV_RATE = 1.18  # Peru VAT rate

VALID_CURRENCIES = {"PEN", "USD"}


# ---------------------------------------------------------------------------
# Validation result type
# ---------------------------------------------------------------------------


class ValidationIssue:
    """A single validation finding on an extracted attribute."""

    def __init__(self, attribute: str, message: str, severity: str = "warning") -> None:
        self.attribute = attribute
        self.message = message
        self.severity = severity  # "error" | "warning" | "info"

    def __repr__(self) -> str:
        return f"ValidationIssue({self.attribute!r}: {self.message!r})"


class ValidationResult:
    """Outcome of validating all attributes for a single fund."""

    def __init__(self) -> None:
        self.issues: list[ValidationIssue] = []

    @property
    def is_valid(self) -> bool:
        return not any(i.severity == "error" for i in self.issues)

    def add(self, attribute: str, message: str, severity: str = "warning") -> None:
        self.issues.append(ValidationIssue(attribute, message, severity))

    def __repr__(self) -> str:
        return f"ValidationResult(valid={self.is_valid}, issues={self.issues})"


# ---------------------------------------------------------------------------
# Individual validators
# ---------------------------------------------------------------------------


def validate_percentage_dict(
    value: Any,
    attribute_name: str,
    result: ValidationResult,
) -> Any:
    """Validate that a dict of percentages sums to ~100%.

    If the dict is "No disponible" or not a dict, validation is skipped.
    If the sum is out of range, the values are normalized and a warning added.

    Returns the (possibly normalized) value.
    """
    if value == "No disponible" or not isinstance(value, dict):
        return value

    if not value:
        result.add(attribute_name, "Percentage dict is empty.", "warning")
        return value

    total = sum(float(v) for v in value.values())

    if total == 0:
        result.add(attribute_name, "All percentages are 0.", "warning")
        return value

    if PERCENTAGE_SUM_TOLERANCE_LOW <= total <= PERCENTAGE_SUM_TOLERANCE_HIGH:
        # Within acceptable range — no issue
        return value

    # Outside tolerance — normalize and record warning
    result.add(
        attribute_name,
        f"Percentages sum to {total:.1f}% (expected ~100%). Values were normalized.",
        "warning",
    )
    normalized = {k: round((float(v) / total) * 100, 2) for k, v in value.items()}
    return normalized


def validate_commission(
    value: Any,
    result: ValidationResult,
    source_includes_igv: bool = False,
) -> Any:
    """Validate the annual commission (without IGV).

    If source_includes_igv is True, divides by IGV_RATE before validating.
    Returns the validated (and possibly IGV-adjusted) value.
    """
    if value == "No disponible" or value is None:
        return value

    try:
        commission = float(value)
    except (TypeError, ValueError):
        result.add("comision_sin_igv", f"Commission value is not numeric: {value!r}", "error")
        return value

    if source_includes_igv:
        commission = round(commission / IGV_RATE, 4)
        result.add(
            "comision_sin_igv",
            f"Commission divided by IGV (1.18): {value} → {commission}",
            "info",
        )

    if commission < COMMISSION_MIN or commission > COMMISSION_MAX:
        result.add(
            "comision_sin_igv",
            (
                f"Commission {commission:.4f}% is outside expected range "
                f"({COMMISSION_MIN}%–{COMMISSION_MAX}% annually without IGV). "
                "Please verify the source data."
            ),
            "warning",
        )

    return commission


def validate_currency(value: Any, result: ValidationResult) -> Any:
    """Validate that currency is PEN or USD."""
    if value == "No disponible" or value is None:
        return value

    if str(value).upper() not in VALID_CURRENCIES:
        result.add(
            "moneda",
            f"Unexpected currency '{value}'. Expected 'PEN' or 'USD'.",
            "error",
        )
    return value


# ---------------------------------------------------------------------------
# Main validation entry point
# ---------------------------------------------------------------------------


def validate_fund_extraction(extraction: dict[str, Any]) -> tuple[dict[str, Any], ValidationResult]:
    """Run all business rule validations on an extracted fund attribute dict.

    Expects a dict structured like FundExtractionResult.model_dump() where
    each attribute is {"value": ..., "confidence": ..., "source": ..., "source_detail": ...}.

    Mutates percentage dicts in-place if normalization is needed.

    Returns:
        (validated_extraction, validation_result)
    """
    result = ValidationResult()

    # Validate foco_geografico percentages
    if "foco_geografico" in extraction:
        attr = extraction["foco_geografico"]
        attr["value"] = validate_percentage_dict(attr.get("value"), "foco_geografico", result)

    # Validate clase_activo percentages
    if "clase_activo" in extraction:
        attr = extraction["clase_activo"]
        attr["value"] = validate_percentage_dict(attr.get("value"), "clase_activo", result)

    # Validate commission
    if "comision_sin_igv" in extraction:
        attr = extraction["comision_sin_igv"]
        attr["value"] = validate_commission(attr.get("value"), result, source_includes_igv=False)

    # Validate currency
    if "moneda" in extraction:
        attr = extraction["moneda"]
        attr["value"] = validate_currency(attr.get("value"), result)

    return extraction, result


__all__ = [
    "IGV_RATE",
    "VALID_CURRENCIES",
    "ValidationIssue",
    "ValidationResult",
    "validate_commission",
    "validate_currency",
    "validate_fund_extraction",
    "validate_percentage_dict",
]
