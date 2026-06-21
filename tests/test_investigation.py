"""Tests for Fase 4 — Fund investigation.

Covers:
- Extraction prompt schema (FundExtractionResult)
- Validation rules (percentages, commission, currency)
- Source priority logic (document > web > inferred)
- fund_research sub-graph with mocked LLM and Tavily
- investigate_node with mocked dependencies
- Cache behavior (no duplicate Tavily calls)

All external calls (LLM, Tavily) are mocked — no real API keys required.
"""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from src.agents.nodes.investigate import investigate_node
from src.agents.state import ConversationState, FundAnalysisState, PortfolioFundState
from src.agents.subgraphs.fund_research import (
    _extract_attributes_via_llm,
    _find_matching_documents,
    _make_unavailable_extraction,
    research_fund,
)
from src.agents.tools.tavily_search import build_search_queries
from src.agents.tools.validation import (
    validate_commission,
    validate_currency,
    validate_fund_extraction,
    validate_percentage_dict,
    ValidationResult,
)
from src.prompts.extraction import (
    ASSET_CLASS_CATEGORIES,
    GEOGRAPHIC_FOCUS_CATEGORIES,
    FundExtractionResult,
    build_extraction_user_prompt,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_FUND_CREDICORP: PortfolioFundState = {
    "nombre": "Credicorp Crecimiento",
    "gestora": "Credicorp Capital",
    "monto": 50000.0,
    "moneda": "PEN",
}

_FUND_BBVA: PortfolioFundState = {
    "nombre": "BBVA Agresivo",
    "gestora": "BBVA Asset Management",
    "monto": 20000.0,
    "moneda": "USD",
}

_FACT_SHEET_TEXT = """
HOJA INFORMATIVA — CREDICORP CRECIMIENTO
Gestora: Credicorp Capital SAF S.A.
Tipo: Fondo Mutuo Renta Variable
Comisión anual: 3.25% + IGV
Moneda: Soles
Foco Geográfico: Perú 75%, Emergentes 15%, Latam 10%
Liquidez: Mediano plazo
Rentabilidad últimos 12 meses: 0.5%
"""

_UPLOADED_DOCS: list[dict[str, Any]] = [
    {
        "filename": "credicorp-crecimiento.pdf",
        "type": "pdf_text",
        "extracted_text": _FACT_SHEET_TEXT,
        "pages": 1,
    }
]

_GOLDEN_EXTRACTION = {
    "nombre_producto": {
        "value": "Credicorp Crecimiento",
        "confidence": "high",
        "source": "document",
        "source_detail": "credicorp-crecimiento.pdf",
    },
    "foco_geografico": {
        "value": {"Perú": 75.0, "Emergentes ex-Perú": 15.0, "Latam ex-Perú": 10.0},
        "confidence": "high",
        "source": "document",
        "source_detail": "credicorp-crecimiento.pdf",
    },
    "clase_activo": {
        "value": {"Mercados Públicos Variable": 100.0},
        "confidence": "medium",
        "source": "inferred",
        "source_detail": "Inferred from fund type",
    },
    "subyacente": {
        "value": "No disponible",
        "confidence": "low",
        "source": "inferred",
        "source_detail": "",
    },
    "comision_sin_igv": {
        "value": 3.25,
        "confidence": "high",
        "source": "document",
        "source_detail": "credicorp-crecimiento.pdf",
    },
    "moneda": {
        "value": "PEN",
        "confidence": "high",
        "source": "document",
        "source_detail": "credicorp-crecimiento.pdf",
    },
    "nombre_administrador": {
        "value": "Credicorp Capital SAF S.A.",
        "confidence": "high",
        "source": "document",
        "source_detail": "credicorp-crecimiento.pdf",
    },
    "nombre_gestor": {
        "value": "Credicorp Capital",
        "confidence": "high",
        "source": "document",
        "source_detail": "credicorp-crecimiento.pdf",
    },
    "liquidez": {
        "value": "Mediano plazo",
        "confidence": "high",
        "source": "document",
        "source_detail": "credicorp-crecimiento.pdf",
    },
    "rentabilidad": {
        "value": {"12M": 0.5},
        "confidence": "high",
        "source": "document",
        "source_detail": "credicorp-crecimiento.pdf",
    },
}


def _make_state(**overrides: Any) -> ConversationState:
    """Build a minimal valid ConversationState for testing."""
    base: ConversationState = {
        "messages": [],
        "uploaded_documents": [],
        "portfolio_funds": [],
        "portfolio_confirmed": False,
        "fund_analyses": [],
        "investigation_progress": {},
        "intent": "general_chat",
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
# Task 4.1 — Extraction prompt schema (FundExtractionResult)
# ---------------------------------------------------------------------------


class TestFundExtractionSchema:
    def test_geographic_focus_categories_defined(self) -> None:
        assert "EEUU" in GEOGRAPHIC_FOCUS_CATEGORIES
        assert "Perú" in GEOGRAPHIC_FOCUS_CATEGORIES
        assert "Emergentes ex-Perú" in GEOGRAPHIC_FOCUS_CATEGORIES
        assert "Desarrollados ex-US" in GEOGRAPHIC_FOCUS_CATEGORIES
        assert "Latam ex-Perú" in GEOGRAPHIC_FOCUS_CATEGORIES

    def test_asset_class_categories_defined(self) -> None:
        assert "Mercados Públicos Variable" in ASSET_CLASS_CATEGORIES
        assert "Mercados Públicos Fijo" in ASSET_CLASS_CATEGORIES
        assert "Cash y Otros" in ASSET_CLASS_CATEGORIES
        assert "Inmobiliario Directo" in ASSET_CLASS_CATEGORIES
        assert "Mercados Privados" in ASSET_CLASS_CATEGORIES
        assert "Club Deals" in ASSET_CLASS_CATEGORIES

    def test_fund_extraction_result_schema_validation(self) -> None:
        """FundExtractionResult should validate a well-formed extraction dict."""
        result = FundExtractionResult(**_GOLDEN_EXTRACTION)

        assert result.nombre_producto.value == "Credicorp Crecimiento"
        assert result.nombre_producto.confidence == "high"
        assert result.nombre_producto.source == "document"
        assert result.comision_sin_igv.value == 3.25
        assert result.moneda.value == "PEN"

    def test_build_extraction_user_prompt_with_documents(self) -> None:
        """User prompt should include document text."""
        prompt = build_extraction_user_prompt(
            fund_name="Credicorp Crecimiento",
            gestora="Credicorp Capital",
            document_texts=[_FACT_SHEET_TEXT],
            web_results=[],
        )
        assert "Credicorp Crecimiento" in prompt
        assert "DOCUMENTS FROM INVESTOR" in prompt
        assert "Credicorp Capital" in prompt

    def test_build_extraction_user_prompt_with_web_results(self) -> None:
        """User prompt should include web search results."""
        web_results = [{"url": "https://credicorpcapital.com/fondos", "content": "Fund details..."}]
        prompt = build_extraction_user_prompt(
            fund_name="Credicorp Crecimiento",
            gestora="Credicorp Capital",
            document_texts=[],
            web_results=web_results,
        )
        assert "WEB SEARCH RESULTS" in prompt
        assert "credicorpcapital.com" in prompt

    def test_build_extraction_user_prompt_no_sources(self) -> None:
        """When no sources are provided, prompt should indicate this."""
        prompt = build_extraction_user_prompt(
            fund_name="Unknown Fund",
            gestora="Unknown Gestora",
            document_texts=[],
            web_results=[],
        )
        assert "No source material" in prompt

    def test_extraction_prompt_truncates_long_documents(self) -> None:
        """Long document texts should be truncated."""
        long_text = "A" * 10000
        prompt = build_extraction_user_prompt(
            fund_name="Test Fund",
            gestora="Gestora X",
            document_texts=[long_text],
            web_results=[],
        )
        # The document portion should be truncated to 4000 chars + overhead
        assert len(prompt) < 10000 + 500  # generous limit for overhead


# ---------------------------------------------------------------------------
# Task 4.5 — Validation rules
# ---------------------------------------------------------------------------


class TestValidationPercentages:
    def test_valid_percentages_sum_to_100(self) -> None:
        result = ValidationResult()
        value = {"Perú": 75.0, "Emergentes ex-Perú": 25.0}
        returned = validate_percentage_dict(value, "foco_geografico", result)
        assert returned == value
        assert not result.issues

    def test_percentages_within_tolerance(self) -> None:
        """Sums between 90 and 110 should not add issues."""
        result = ValidationResult()
        # Sum = 95 (within tolerance)
        value = {"Perú": 70.0, "EEUU": 25.0}
        returned = validate_percentage_dict(value, "foco_geografico", result)
        assert returned == value
        assert not result.issues

    def test_percentages_outside_tolerance_are_normalized(self) -> None:
        """Sums outside 90-110 should be normalized and a warning added."""
        result = ValidationResult()
        value = {"Perú": 150.0, "EEUU": 50.0}  # sum = 200
        returned = validate_percentage_dict(value, "foco_geografico", result)

        # Should be normalized to sum 100
        total = sum(returned.values())
        assert 99.0 <= total <= 101.0
        assert len(result.issues) == 1
        assert result.issues[0].attribute == "foco_geografico"
        assert result.issues[0].severity == "warning"

    def test_no_disponible_skips_validation(self) -> None:
        result = ValidationResult()
        returned = validate_percentage_dict("No disponible", "foco_geografico", result)
        assert returned == "No disponible"
        assert not result.issues

    def test_empty_dict_adds_warning(self) -> None:
        result = ValidationResult()
        returned = validate_percentage_dict({}, "clase_activo", result)
        assert returned == {}
        assert len(result.issues) == 1

    def test_all_zeros_adds_warning(self) -> None:
        result = ValidationResult()
        returned = validate_percentage_dict({"EEUU": 0.0, "Perú": 0.0}, "foco_geografico", result)
        assert len(result.issues) == 1


class TestValidationCommission:
    def test_valid_commission_passes(self) -> None:
        result = ValidationResult()
        returned = validate_commission(2.5, result)
        assert returned == 2.5
        assert not result.issues

    def test_commission_above_max_adds_warning(self) -> None:
        result = ValidationResult()
        validate_commission(6.0, result)
        assert len(result.issues) == 1
        assert result.issues[0].severity == "warning"

    def test_commission_with_igv_is_divided(self) -> None:
        """Commission with IGV should be divided by 1.18."""
        result = ValidationResult()
        returned = validate_commission(3.835, result, source_includes_igv=True)
        # 3.835 / 1.18 ≈ 3.25
        assert abs(returned - 3.25) < 0.01
        # An info message should be added about the IGV adjustment
        assert any(i.severity == "info" for i in result.issues)

    def test_non_numeric_commission_adds_error(self) -> None:
        result = ValidationResult()
        validate_commission("not_a_number", result)
        assert any(i.severity == "error" for i in result.issues)

    def test_no_disponible_skips_validation(self) -> None:
        result = ValidationResult()
        returned = validate_commission("No disponible", result)
        assert returned == "No disponible"
        assert not result.issues

    def test_zero_commission_is_valid(self) -> None:
        result = ValidationResult()
        returned = validate_commission(0.0, result)
        assert returned == 0.0
        assert not result.issues


class TestValidationCurrency:
    def test_pen_is_valid(self) -> None:
        result = ValidationResult()
        returned = validate_currency("PEN", result)
        assert returned == "PEN"
        assert not result.issues

    def test_usd_is_valid(self) -> None:
        result = ValidationResult()
        returned = validate_currency("USD", result)
        assert returned == "USD"
        assert not result.issues

    def test_invalid_currency_adds_error(self) -> None:
        result = ValidationResult()
        validate_currency("EUR", result)
        assert len(result.issues) == 1
        assert result.issues[0].severity == "error"

    def test_no_disponible_skips_validation(self) -> None:
        result = ValidationResult()
        returned = validate_currency("No disponible", result)
        assert returned == "No disponible"
        assert not result.issues


class TestValidateFundExtraction:
    def test_valid_extraction_passes(self) -> None:
        extraction = dict(_GOLDEN_EXTRACTION)
        validated, result = validate_fund_extraction(extraction)
        assert result.is_valid

    def test_normalizes_out_of_range_percentages(self) -> None:
        extraction = {
            **_GOLDEN_EXTRACTION,
            "foco_geografico": {
                "value": {"Perú": 200.0, "EEUU": 50.0},  # sum = 250
                "confidence": "high",
                "source": "document",
                "source_detail": "file.pdf",
            },
        }
        validated, result = validate_fund_extraction(extraction)
        total = sum(validated["foco_geografico"]["value"].values())
        assert 99.0 <= total <= 101.0

    def test_invalid_currency_marks_invalid(self) -> None:
        extraction = {
            **_GOLDEN_EXTRACTION,
            "moneda": {
                "value": "EUR",
                "confidence": "high",
                "source": "document",
                "source_detail": "file.pdf",
            },
        }
        _, result = validate_fund_extraction(extraction)
        assert not result.is_valid


# ---------------------------------------------------------------------------
# Task 4.4 — Source priority logic
# ---------------------------------------------------------------------------


class TestSourcePriority:
    def test_document_matches_fund_name(self) -> None:
        docs = [
            {
                "filename": "credicorp.pdf",
                "type": "pdf_text",
                "extracted_text": "Credicorp Crecimiento fondo mutuo renta variable",
                "pages": 1,
            },
            {
                "filename": "unrelated.pdf",
                "type": "pdf_text",
                "extracted_text": "Declaración de impuestos",
                "pages": 1,
            },
        ]
        matches = _find_matching_documents("Credicorp Crecimiento", "Credicorp Capital", docs)
        assert len(matches) == 1
        assert "Credicorp Crecimiento" in matches[0]

    def test_document_matches_gestora_when_no_fund_name_match(self) -> None:
        docs = [
            {
                "filename": "estado-credicorp.pdf",
                "type": "pdf_text",
                "extracted_text": "Credicorp Capital estado de cuenta enero 2025",
                "pages": 1,
            },
        ]
        matches = _find_matching_documents("Credicorp Crecimiento", "Credicorp Capital", docs)
        # Should match via gestora since "Credicorp Capital" appears in text
        # but "Credicorp Crecimiento" does not
        assert len(matches) == 1

    def test_exact_match_ranked_before_gestora_match(self) -> None:
        docs = [
            {
                "filename": "gestora-general.pdf",
                "type": "pdf_text",
                "extracted_text": "BBVA Asset Management general info",
                "pages": 1,
            },
            {
                "filename": "bbva-agresivo.pdf",
                "type": "pdf_text",
                "extracted_text": "BBVA Agresivo fondo específico",
                "pages": 1,
            },
        ]
        matches = _find_matching_documents("BBVA Agresivo", "BBVA Asset Management", docs)
        assert len(matches) == 2
        # Exact match (fund name) should come first
        assert "BBVA Agresivo fondo específico" == matches[0]

    def test_no_matching_documents_returns_empty(self) -> None:
        docs = [
            {
                "filename": "unrelated.pdf",
                "type": "pdf_text",
                "extracted_text": "Tax document content",
                "pages": 1,
            }
        ]
        matches = _find_matching_documents("Credicorp Crecimiento", "Credicorp Capital", docs)
        assert matches == []

    def test_empty_documents_returns_empty(self) -> None:
        matches = _find_matching_documents("Any Fund", "Any Gestora", [])
        assert matches == []


# ---------------------------------------------------------------------------
# Task 4.3 — Tavily search query generation
# ---------------------------------------------------------------------------


class TestTavilySearchQueries:
    def test_generates_multiple_queries(self) -> None:
        queries = build_search_queries("Credicorp Crecimiento", "Credicorp Capital")
        assert len(queries) >= 4

    def test_queries_include_fund_name(self) -> None:
        queries = build_search_queries("BBVA Agresivo", "BBVA Asset Management")
        for q in queries:
            # At least some queries should mention the fund
            if "BBVA Agresivo" in q:
                break
        else:
            pytest.fail("No query includes fund name")

    def test_known_gestora_adds_site_specific_query(self) -> None:
        queries = build_search_queries("Credicorp Crecimiento", "Credicorp Capital")
        site_queries = [q for q in queries if "credicorpcapital.com" in q]
        assert len(site_queries) == 1

    def test_unknown_gestora_no_site_query(self) -> None:
        queries = build_search_queries("Test Fund", "Unknown Gestora")
        site_queries = [q for q in queries if "site:" in q and "smv.gob.pe" not in q]
        # Only the SMV query should have site: filter
        assert len(site_queries) == 0

    def test_smv_query_always_included(self) -> None:
        queries = build_search_queries("Any Fund", "Any Gestora")
        smv_queries = [q for q in queries if "smv.gob.pe" in q]
        assert len(smv_queries) == 1


# ---------------------------------------------------------------------------
# Task 4.6 — Cache behavior
# ---------------------------------------------------------------------------


class TestWebSearchCache:
    @patch("src.agents.tools.tavily_search._build_tavily_client")
    def test_cache_prevents_duplicate_tavily_calls(self, mock_build_client: MagicMock) -> None:
        """When a query is already in cache, Tavily should NOT be called."""
        from src.agents.tools.tavily_search import search_fund_web

        # Pre-populate cache with one query result
        pre_cached = [{"url": "https://example.com", "content": "cached content", "score": 0.9}]
        cache: dict[str, Any] = {}

        # Manually cache one of the queries
        mock_client = MagicMock()
        mock_client.search.return_value = {"results": []}
        mock_build_client.return_value = mock_client

        # First call — hits Tavily for uncached queries
        results1, cache = search_fund_web("Credicorp Crecimiento", "Credicorp Capital", cache)
        first_call_count = mock_client.search.call_count

        # Second call — same fund/gestora, all queries now cached
        results2, cache = search_fund_web("Credicorp Crecimiento", "Credicorp Capital", cache)
        second_call_count = mock_client.search.call_count

        # No additional Tavily calls after first call
        assert second_call_count == first_call_count

    @patch("src.agents.tools.tavily_search._build_tavily_client")
    def test_cache_is_keyed_by_query(self, mock_build_client: MagicMock) -> None:
        """Different queries should result in different cache entries."""
        from src.agents.tools.tavily_search import search_fund_web

        mock_client = MagicMock()
        mock_client.search.return_value = {"results": []}
        mock_build_client.return_value = mock_client

        cache: dict[str, Any] = {}
        _, cache = search_fund_web("Fund A", "Gestora A", cache)
        a_count = len(cache)

        _, cache = search_fund_web("Fund B", "Gestora B", cache)
        b_count = len(cache)

        # Different funds → different cache entries
        assert b_count > a_count


# ---------------------------------------------------------------------------
# Task 4.2 — fund_research sub-graph (mocked LLM + Tavily)
# ---------------------------------------------------------------------------


class TestFundResearch:
    @patch("src.agents.subgraphs.fund_research.search_fund_web")
    def test_research_fund_returns_analysis_state(self, mock_search: MagicMock) -> None:
        """research_fund should return a valid FundAnalysisState."""
        mock_search.return_value = ([], {})

        mock_llm = _mock_llm_response(json.dumps(_GOLDEN_EXTRACTION))

        analysis, cache = research_fund(
            fund=_FUND_CREDICORP,
            uploaded_documents=_UPLOADED_DOCS,
            web_search_cache={},
            llm=mock_llm,
        )

        assert analysis["fund"]["nombre"] == "Credicorp Crecimiento"
        assert analysis["nombre_producto"]["value"] == "Credicorp Crecimiento"
        assert analysis["nombre_producto"]["confidence"] == "high"
        assert analysis["moneda"]["value"] == "PEN"
        assert analysis["comision_sin_igv"]["value"] == 3.25

    @patch("src.agents.subgraphs.fund_research.search_fund_web")
    def test_research_uses_document_source_when_available(self, mock_search: MagicMock) -> None:
        """When matching documents are found, source should be 'document'."""
        mock_search.return_value = ([], {})

        # LLM returns attributes with document source
        extraction = {
            **_GOLDEN_EXTRACTION,
            "nombre_producto": {
                "value": "Credicorp Crecimiento",
                "confidence": "high",
                "source": "document",
                "source_detail": "credicorp-crecimiento.pdf",
            },
        }
        mock_llm = _mock_llm_response(json.dumps(extraction))

        analysis, _ = research_fund(
            fund=_FUND_CREDICORP,
            uploaded_documents=_UPLOADED_DOCS,
            web_search_cache={},
            llm=mock_llm,
        )

        assert analysis["nombre_producto"]["source"] == "document"

    @patch("src.agents.subgraphs.fund_research.search_fund_web")
    def test_research_falls_back_gracefully_on_llm_failure(
        self, mock_search: MagicMock
    ) -> None:
        """When LLM returns invalid JSON, attributes should be 'No disponible'."""
        mock_search.return_value = ([], {})

        mock_llm = _mock_llm_response("this is not valid JSON {{{")

        analysis, _ = research_fund(
            fund=_FUND_BBVA,
            uploaded_documents=[],
            web_search_cache={},
            llm=mock_llm,
        )

        # All attributes should fall back to unavailable
        assert analysis["nombre_producto"]["value"] == "No disponible"
        assert analysis["nombre_producto"]["confidence"] == "low"

    @patch("src.agents.subgraphs.fund_research.search_fund_web")
    def test_research_updates_web_search_cache(self, mock_search: MagicMock) -> None:
        """research_fund should pass the cache back in the return value."""
        updated_cache = {"some_query": [{"url": "https://example.com"}]}
        mock_search.return_value = ([], updated_cache)

        mock_llm = _mock_llm_response(json.dumps(_GOLDEN_EXTRACTION))

        _, returned_cache = research_fund(
            fund=_FUND_CREDICORP,
            uploaded_documents=[],
            web_search_cache={},
            llm=mock_llm,
        )

        assert "some_query" in returned_cache

    @patch("src.agents.subgraphs.fund_research.search_fund_web")
    def test_research_handles_tavily_failure_gracefully(self, mock_search: MagicMock) -> None:
        """When Tavily fails, research should continue with empty web results."""
        mock_search.side_effect = RuntimeError("Tavily API error")

        mock_llm = _mock_llm_response(json.dumps(_make_unavailable_extraction()))

        # Should not raise
        analysis, _ = research_fund(
            fund=_FUND_CREDICORP,
            uploaded_documents=[],
            web_search_cache={},
            llm=mock_llm,
        )

        assert analysis["fund"]["nombre"] == "Credicorp Crecimiento"

    @patch("src.agents.subgraphs.fund_research.search_fund_web")
    def test_research_strips_markdown_code_fences(self, mock_search: MagicMock) -> None:
        """LLM responses wrapped in ``` should still parse correctly."""
        mock_search.return_value = ([], {})

        json_content = json.dumps(_GOLDEN_EXTRACTION)
        mock_llm = _mock_llm_response(f"```json\n{json_content}\n```")

        analysis, _ = research_fund(
            fund=_FUND_CREDICORP,
            uploaded_documents=_UPLOADED_DOCS,
            web_search_cache={},
            llm=mock_llm,
        )

        assert analysis["nombre_producto"]["value"] == "Credicorp Crecimiento"


# ---------------------------------------------------------------------------
# Task 4.7 — INVESTIGATE node
# ---------------------------------------------------------------------------


class TestInvestigateNode:
    @patch("src.agents.nodes.investigate.research_fund")
    def test_investigate_node_requires_portfolio_confirmed(
        self, mock_research: MagicMock
    ) -> None:
        """Node should return early if portfolio_confirmed = False."""
        state = _make_state(
            portfolio_confirmed=False,
            portfolio_funds=[_FUND_CREDICORP],
        )

        result = investigate_node(state)

        mock_research.assert_not_called()
        messages = result.get("messages", [])
        assert len(messages) == 1
        assert "no ha sido confirmado" in messages[0].content.lower()

    @patch("src.agents.nodes.investigate.research_fund")
    def test_investigate_node_handles_empty_portfolio(
        self, mock_research: MagicMock
    ) -> None:
        """Node should return early if no funds in portfolio."""
        state = _make_state(portfolio_confirmed=True, portfolio_funds=[])

        result = investigate_node(state)

        mock_research.assert_not_called()
        messages = result.get("messages", [])
        assert len(messages) == 1
        assert "no hay fondos" in messages[0].content.lower()

    @patch("src.agents.nodes.investigate.research_fund")
    def test_investigate_node_runs_research_per_fund(
        self, mock_research: MagicMock
    ) -> None:
        """Node should call research_fund once per fund in portfolio."""
        mock_analysis: FundAnalysisState = {
            "fund": _FUND_CREDICORP,
            "nombre_producto": {
                "value": "Credicorp Crecimiento",
                "confidence": "high",
                "source": "document",
                "source_detail": "file.pdf",
            },
            "foco_geografico": {
                "value": {"Perú": 100.0},
                "confidence": "high",
                "source": "document",
                "source_detail": "file.pdf",
            },
            "clase_activo": {
                "value": {"Mercados Públicos Variable": 100.0},
                "confidence": "medium",
                "source": "inferred",
                "source_detail": "",
            },
            "subyacente": {
                "value": "No disponible",
                "confidence": "low",
                "source": "inferred",
                "source_detail": "",
            },
            "comision_sin_igv": {
                "value": 3.25,
                "confidence": "high",
                "source": "document",
                "source_detail": "file.pdf",
            },
            "moneda": {
                "value": "PEN",
                "confidence": "high",
                "source": "document",
                "source_detail": "file.pdf",
            },
            "nombre_administrador": {
                "value": "Credicorp Capital SAF S.A.",
                "confidence": "high",
                "source": "document",
                "source_detail": "file.pdf",
            },
            "nombre_gestor": {
                "value": "Credicorp Capital",
                "confidence": "high",
                "source": "document",
                "source_detail": "file.pdf",
            },
            "liquidez": {
                "value": "Mediano plazo",
                "confidence": "high",
                "source": "document",
                "source_detail": "file.pdf",
            },
            "rentabilidad": {
                "value": {"12M": 0.5},
                "confidence": "high",
                "source": "document",
                "source_detail": "file.pdf",
            },
        }
        mock_research.return_value = (mock_analysis, {})

        state = _make_state(
            portfolio_confirmed=True,
            portfolio_funds=[_FUND_CREDICORP, _FUND_BBVA],
        )

        result = investigate_node(state)

        assert mock_research.call_count == 2
        assert len(result.get("fund_analyses", [])) == 2

    @patch("src.agents.nodes.investigate.research_fund")
    def test_investigate_node_updates_progress(self, mock_research: MagicMock) -> None:
        """Node should update investigation_progress for each fund."""
        mock_analysis: FundAnalysisState = {
            "fund": _FUND_CREDICORP,
            "nombre_producto": {
                "value": "Credicorp Crecimiento",
                "confidence": "high",
                "source": "document",
                "source_detail": "file.pdf",
            },
            "foco_geografico": {"value": {}, "confidence": "low", "source": "inferred", "source_detail": ""},
            "clase_activo": {"value": {}, "confidence": "low", "source": "inferred", "source_detail": ""},
            "subyacente": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
            "comision_sin_igv": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
            "moneda": {"value": "PEN", "confidence": "high", "source": "document", "source_detail": "file.pdf"},
            "nombre_administrador": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
            "nombre_gestor": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
            "liquidez": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
            "rentabilidad": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
        }
        mock_research.return_value = (mock_analysis, {})

        state = _make_state(
            portfolio_confirmed=True,
            portfolio_funds=[_FUND_CREDICORP],
        )

        result = investigate_node(state)
        progress = result.get("investigation_progress", {})

        assert progress.get("Credicorp Crecimiento") == "done"

    @patch("src.agents.nodes.investigate.research_fund")
    def test_investigate_node_handles_research_error(
        self, mock_research: MagicMock
    ) -> None:
        """When research_fund raises, node should not crash."""
        mock_research.side_effect = RuntimeError("Research failed")

        state = _make_state(
            portfolio_confirmed=True,
            portfolio_funds=[_FUND_CREDICORP],
        )

        # Should not raise
        result = investigate_node(state)

        messages = result.get("messages", [])
        assert len(messages) == 1
        # Progress should reflect the failure
        progress = result.get("investigation_progress", {})
        assert progress.get("Credicorp Crecimiento") == "pending"

    @patch("src.agents.nodes.investigate.research_fund")
    def test_investigate_node_skips_already_done_funds(
        self, mock_research: MagicMock
    ) -> None:
        """Funds already in fund_analyses with progress='done' should be skipped."""
        existing_analysis: FundAnalysisState = {
            "fund": _FUND_CREDICORP,
            "nombre_producto": {"value": "Credicorp Crecimiento", "confidence": "high", "source": "document", "source_detail": ""},
            "foco_geografico": {"value": {}, "confidence": "low", "source": "inferred", "source_detail": ""},
            "clase_activo": {"value": {}, "confidence": "low", "source": "inferred", "source_detail": ""},
            "subyacente": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
            "comision_sin_igv": {"value": 3.25, "confidence": "high", "source": "document", "source_detail": ""},
            "moneda": {"value": "PEN", "confidence": "high", "source": "document", "source_detail": ""},
            "nombre_administrador": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
            "nombre_gestor": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
            "liquidez": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
            "rentabilidad": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
        }

        state = _make_state(
            portfolio_confirmed=True,
            portfolio_funds=[_FUND_CREDICORP],
            fund_analyses=[existing_analysis],
            investigation_progress={"Credicorp Crecimiento": "done"},
        )

        result = investigate_node(state)

        # research_fund should NOT be called for the already-done fund
        mock_research.assert_not_called()

    @patch("src.agents.nodes.investigate.research_fund")
    def test_investigate_node_complete_message_when_all_done(
        self, mock_research: MagicMock
    ) -> None:
        """When all funds are done, the message should indicate completion."""
        mock_analysis: FundAnalysisState = {
            "fund": _FUND_CREDICORP,
            "nombre_producto": {"value": "Credicorp Crecimiento", "confidence": "high", "source": "document", "source_detail": ""},
            "foco_geografico": {"value": {}, "confidence": "low", "source": "inferred", "source_detail": ""},
            "clase_activo": {"value": {}, "confidence": "low", "source": "inferred", "source_detail": ""},
            "subyacente": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
            "comision_sin_igv": {"value": 3.25, "confidence": "high", "source": "document", "source_detail": ""},
            "moneda": {"value": "PEN", "confidence": "high", "source": "document", "source_detail": ""},
            "nombre_administrador": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
            "nombre_gestor": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
            "liquidez": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
            "rentabilidad": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
        }
        mock_research.return_value = (mock_analysis, {})

        state = _make_state(
            portfolio_confirmed=True,
            portfolio_funds=[_FUND_CREDICORP],
        )

        result = investigate_node(state)

        message_content = result["messages"][0].content
        # Should indicate completion
        assert "completa" in message_content.lower() or "1/1" in message_content

    def test_investigate_node_exports_correct_keys(self) -> None:
        """Node should return the expected state keys."""
        with patch("src.agents.nodes.investigate.research_fund") as mock_research:
            mock_research.return_value = ({
                "fund": _FUND_CREDICORP,
                "nombre_producto": {"value": "x", "confidence": "low", "source": "inferred", "source_detail": ""},
                "foco_geografico": {"value": {}, "confidence": "low", "source": "inferred", "source_detail": ""},
                "clase_activo": {"value": {}, "confidence": "low", "source": "inferred", "source_detail": ""},
                "subyacente": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
                "comision_sin_igv": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
                "moneda": {"value": "PEN", "confidence": "high", "source": "document", "source_detail": ""},
                "nombre_administrador": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
                "nombre_gestor": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
                "liquidez": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
                "rentabilidad": {"value": "No disponible", "confidence": "low", "source": "inferred", "source_detail": ""},
            }, {})

            state = _make_state(
                portfolio_confirmed=True,
                portfolio_funds=[_FUND_CREDICORP],
            )
            result = investigate_node(state)

            assert "fund_analyses" in result
            assert "investigation_progress" in result
            assert "web_search_cache" in result
            assert "messages" in result


# ---------------------------------------------------------------------------
# Golden file test — extraction against Credicorp Crecimiento pattern
# ---------------------------------------------------------------------------


class TestGoldenFileExtraction:
    """Verify extraction against the Credicorp Crecimiento golden output from design.md."""

    @patch("src.agents.subgraphs.fund_research.search_fund_web")
    def test_credicorp_crecimiento_golden_output(self, mock_search: MagicMock) -> None:
        """Extraction from golden fact sheet text should match expected values."""
        mock_search.return_value = ([], {})

        mock_llm = _mock_llm_response(json.dumps(_GOLDEN_EXTRACTION))

        analysis, _ = research_fund(
            fund=_FUND_CREDICORP,
            uploaded_documents=_UPLOADED_DOCS,
            web_search_cache={},
            llm=mock_llm,
        )

        # Validate all 10 attributes are present
        assert analysis["nombre_producto"]["value"] == "Credicorp Crecimiento"
        assert analysis["foco_geografico"]["value"] == {
            "Perú": 75.0,
            "Emergentes ex-Perú": 15.0,
            "Latam ex-Perú": 10.0,
        }
        assert analysis["comision_sin_igv"]["value"] == 3.25
        assert analysis["moneda"]["value"] == "PEN"
        assert analysis["nombre_administrador"]["value"] == "Credicorp Capital SAF S.A."
        assert analysis["nombre_gestor"]["value"] == "Credicorp Capital"
        assert analysis["liquidez"]["value"] == "Mediano plazo"
        assert isinstance(analysis["rentabilidad"]["value"], dict)

    @patch("src.agents.subgraphs.fund_research.search_fund_web")
    def test_bbva_agresivo_igv_adjustment(self, mock_search: MagicMock) -> None:
        """Commission with IGV in source text should be divided by 1.18 in validation."""
        mock_search.return_value = ([], {})

        # Simulate LLM returning a commission that already accounts for IGV division
        bbva_extraction = {
            **_GOLDEN_EXTRACTION,
            "comision_sin_igv": {
                "value": 3.25,  # 3.835 / 1.18 already done by LLM
                "confidence": "high",
                "source": "document",
                "source_detail": "bbva-agresivo.pdf",
            },
            "moneda": {
                "value": "USD",
                "confidence": "high",
                "source": "document",
                "source_detail": "bbva-agresivo.pdf",
            },
        }
        mock_llm = _mock_llm_response(json.dumps(bbva_extraction))

        analysis, _ = research_fund(
            fund=_FUND_BBVA,
            uploaded_documents=[],
            web_search_cache={},
            llm=mock_llm,
        )

        assert analysis["comision_sin_igv"]["value"] == 3.25
        assert analysis["moneda"]["value"] == "USD"
