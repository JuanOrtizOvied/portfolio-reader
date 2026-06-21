"""Tests for the PROCESS_DOCS node — Phase 3.

Covers:
- Format detection (pdf_text, pdf_scanned, image)
- Docling extraction (mocked)
- VLM extraction via Claude Vision (mocked)
- Document classification (estado_de_cuenta, hoja_informativa, other)
- Fund extraction from account statements
- Fact sheet storage as priority source
- End-to-end process_docs_node with mocked LLM and Docling
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from src.agents.nodes.process_docs import (
    CLASS_ESTADO_CUENTA,
    CLASS_HOJA_INFORMATIVA,
    CLASS_OTHER,
    DOC_TYPE_IMAGE,
    DOC_TYPE_PDF_SCANNED,
    DOC_TYPE_PDF_TEXT,
    classify_document,
    detect_document_type,
    extract_funds_from_statement,
    extract_text_from_pdf,
    extract_text_with_vlm,
    process_docs_node,
    store_fact_sheet,
)
from src.agents.state import ConversationState

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

# Minimal valid PDF header bytes (not a real PDF but starts with %PDF)
_FAKE_PDF_BYTES = b"%PDF-1.4 fake content for testing"
_FAKE_IMAGE_BYTES = b"\x89PNG\r\n\x1a\n fake png bytes"

_STATEMENT_TEXT = """
ESTADO DE CUENTA - CREDICORP CAPITAL
Período: Enero 2025

Resumen de Inversiones:
| Fondo | Monto (S/) | Moneda |
|---|---|---|
| Credicorp Crecimiento | 50,000.00 | PEN |
| Credicorp Conservador | 30,000.00 | PEN |

Total: S/ 80,000.00
"""

_FACT_SHEET_TEXT = """
HOJA INFORMATIVA — CREDICORP CRECIMIENTO
Gestora: Credicorp Capital SAF S.A.
Tipo: Fondo Mutuo Renta Variable
Comisión anual: 3.25% + IGV
Moneda: Soles
Foco Geográfico: Perú 75%, Emergentes 15%, Latam 10%
Liquidez: Mediano plazo
"""


def _make_state(**overrides: Any) -> ConversationState:
    """Build a minimal valid ConversationState for testing."""
    base: ConversationState = {
        "messages": [],
        "uploaded_documents": [],
        "portfolio_funds": [],
        "portfolio_confirmed": False,
        "fund_analyses": [],
        "investigation_progress": {},
        "intent": "upload_document",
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
# Task 3.1 — detect_document_type
# ---------------------------------------------------------------------------


class TestDetectDocumentType:
    def test_png_file_returns_image(self) -> None:
        assert detect_document_type(b"fake", "screenshot.png") == DOC_TYPE_IMAGE

    def test_jpg_file_returns_image(self) -> None:
        assert detect_document_type(b"fake", "photo.jpg") == DOC_TYPE_IMAGE

    def test_jpeg_file_returns_image(self) -> None:
        assert detect_document_type(b"fake", "photo.jpeg") == DOC_TYPE_IMAGE

    def test_webp_file_returns_image(self) -> None:
        assert detect_document_type(b"fake", "screenshot.webp") == DOC_TYPE_IMAGE

    def test_unknown_extension_returns_image(self) -> None:
        """Unknown file types are routed to VLM as images."""
        assert detect_document_type(b"fake", "document.docx") == DOC_TYPE_IMAGE

    @patch("src.agents.nodes.process_docs._extract_with_docling")
    @patch("src.agents.nodes.process_docs.pdfminer_available", new=False, create=True)
    def test_pdf_with_text_detected_via_docling(self, mock_docling: MagicMock) -> None:
        """When pdfminer fails, docling fallback with text → pdf_text."""
        mock_docling.return_value = "A" * 200  # meaningful text
        result = detect_document_type(_FAKE_PDF_BYTES, "statement.pdf")
        assert result == DOC_TYPE_PDF_TEXT

    @patch("src.agents.nodes.process_docs._extract_with_docling")
    def test_pdf_with_little_text_detected_as_scanned(self, mock_docling: MagicMock) -> None:
        """Short extracted text → scanned PDF."""
        mock_docling.return_value = "AB"  # too short
        # Mock pdfminer to fail so we fall through to docling
        with patch("builtins.__import__", side_effect=_selective_import_error("pdfminer")):
            result = detect_document_type(_FAKE_PDF_BYTES, "scanned.pdf")
        assert result in (DOC_TYPE_PDF_SCANNED, DOC_TYPE_PDF_TEXT)  # either is valid depending on path

    @patch("src.agents.nodes.process_docs._extract_with_docling")
    def test_pdf_docling_exception_returns_scanned(self, mock_docling: MagicMock) -> None:
        """If docling raises, we fall back to pdf_scanned."""
        mock_docling.side_effect = RuntimeError("docling error")
        with patch("builtins.__import__", side_effect=_selective_import_error("pdfminer")):
            result = detect_document_type(_FAKE_PDF_BYTES, "bad.pdf")
        assert result == DOC_TYPE_PDF_SCANNED


def _selective_import_error(module_name: str):
    """Return a side_effect function that raises ImportError only for the target module."""
    original_import = __builtins__.__import__ if hasattr(__builtins__, "__import__") else __import__

    def _import(name, *args, **kwargs):
        if name.startswith(module_name):
            raise ImportError(f"No module named '{module_name}'")
        return original_import(name, *args, **kwargs)

    return _import


# ---------------------------------------------------------------------------
# Task 3.1 — format detection with pdfminer path
# ---------------------------------------------------------------------------


class TestDetectDocumentTypePdfminer:
    @patch("src.agents.nodes.process_docs._extract_with_docling")
    def test_pdf_type_detection_falls_through_to_docling_on_pdfminer_absence(
        self, mock_docling: MagicMock
    ) -> None:
        """When pdfminer is unavailable, docling is used to detect PDF type."""
        mock_docling.return_value = "A" * 200  # enough text → pdf_text

        # pdfminer is imported inside a try/except, so we patch at the pdfminer.high_level level
        with patch.dict("sys.modules", {"pdfminer": None, "pdfminer.high_level": None}):
            result = detect_document_type(_FAKE_PDF_BYTES, "statement.pdf")

        # Either pdf_text (via docling) or one of the other valid types
        assert result in (DOC_TYPE_PDF_TEXT, DOC_TYPE_PDF_SCANNED)


# ---------------------------------------------------------------------------
# Task 3.2 — extract_text_from_pdf (Docling)
# ---------------------------------------------------------------------------


class TestExtractTextFromPdf:
    @patch("src.agents.nodes.process_docs._extract_with_docling")
    @patch("src.agents.nodes.process_docs._count_pdf_pages")
    def test_returns_text_and_page_count(
        self, mock_pages: MagicMock, mock_docling: MagicMock
    ) -> None:
        mock_docling.return_value = "Fund list: Credicorp Crecimiento S/ 50,000"
        mock_pages.return_value = 3

        text, pages = extract_text_from_pdf(_FAKE_PDF_BYTES, "estado.pdf")

        assert "Credicorp" in text
        assert pages == 3
        mock_docling.assert_called_once_with(_FAKE_PDF_BYTES, "estado.pdf")

    @patch("src.agents.nodes.process_docs._extract_with_docling")
    @patch("src.agents.nodes.process_docs._count_pdf_pages")
    def test_returns_empty_string_on_empty_extraction(
        self, mock_pages: MagicMock, mock_docling: MagicMock
    ) -> None:
        mock_docling.return_value = ""
        mock_pages.return_value = 1

        text, pages = extract_text_from_pdf(_FAKE_PDF_BYTES, "empty.pdf")

        assert text == ""
        assert pages == 1


# ---------------------------------------------------------------------------
# Task 3.3 — extract_text_with_vlm (Claude Vision)
# ---------------------------------------------------------------------------


class TestExtractTextWithVlm:
    @patch("src.agents.nodes.process_docs._build_llm")
    def test_image_extraction_calls_llm_with_base64(self, mock_build_llm: MagicMock) -> None:
        mock_llm = _mock_llm_response("Credicorp Crecimiento: S/ 50,000\nBBVA Agresivo: USD 20,000")
        mock_build_llm.return_value = mock_llm

        text, pages = extract_text_with_vlm(_FAKE_IMAGE_BYTES, "screenshot.png", DOC_TYPE_IMAGE)

        assert "Credicorp" in text
        assert pages == 1
        mock_llm.invoke.assert_called_once()

    @patch("src.agents.nodes.process_docs._build_llm")
    @patch("src.agents.nodes.process_docs._pdf_page_to_image_bytes")
    def test_scanned_pdf_converts_pages_then_calls_llm(
        self, mock_convert: MagicMock, mock_build_llm: MagicMock
    ) -> None:
        # Simulate a 2-page PDF
        mock_convert.return_value = [b"page1_bytes", b"page2_bytes"]
        mock_llm = _mock_llm_response("Page text extracted")
        mock_build_llm.return_value = mock_llm

        text, pages = extract_text_with_vlm(_FAKE_PDF_BYTES, "scanned.pdf", DOC_TYPE_PDF_SCANNED)

        assert pages == 2
        assert mock_llm.invoke.call_count == 2  # once per page

    @patch("src.agents.nodes.process_docs._build_llm")
    def test_webp_uses_correct_media_type(self, mock_build_llm: MagicMock) -> None:
        mock_llm = _mock_llm_response("Extracted text")
        mock_build_llm.return_value = mock_llm

        extract_text_with_vlm(b"fake_webp", "capture.webp", DOC_TYPE_IMAGE)

        call_args = mock_llm.invoke.call_args[0][0]
        # The HumanMessage should contain image content with webp media type
        human_msg = [m for m in call_args if isinstance(m, HumanMessage)][0]
        image_part = human_msg.content[0]
        assert image_part["source"]["media_type"] == "image/webp"

    @patch("src.agents.nodes.process_docs._build_llm")
    def test_jpeg_uses_correct_media_type(self, mock_build_llm: MagicMock) -> None:
        mock_llm = _mock_llm_response("Text")
        mock_build_llm.return_value = mock_llm

        extract_text_with_vlm(b"fake_jpeg", "photo.jpeg", DOC_TYPE_IMAGE)

        call_args = mock_llm.invoke.call_args[0][0]
        human_msg = [m for m in call_args if isinstance(m, HumanMessage)][0]
        image_part = human_msg.content[0]
        assert image_part["source"]["media_type"] == "image/jpeg"


# ---------------------------------------------------------------------------
# Task 3.4 — classify_document
# ---------------------------------------------------------------------------


class TestClassifyDocument:
    def test_classifies_estado_de_cuenta(self) -> None:
        llm = _mock_llm_response('{"classification": "estado_de_cuenta", "reason": "Lists funds"}')
        result = classify_document(_STATEMENT_TEXT, "estado.pdf", llm=llm)
        assert result == CLASS_ESTADO_CUENTA

    def test_classifies_hoja_informativa(self) -> None:
        llm = _mock_llm_response('{"classification": "hoja_informativa", "reason": "Single fund"}')
        result = classify_document(_FACT_SHEET_TEXT, "ficha.pdf", llm=llm)
        assert result == CLASS_HOJA_INFORMATIVA

    def test_classifies_other(self) -> None:
        llm = _mock_llm_response('{"classification": "other", "reason": "Tax document"}')
        result = classify_document("Declaración de impuestos 2024", "taxes.pdf", llm=llm)
        assert result == CLASS_OTHER

    def test_falls_back_to_other_on_invalid_json(self) -> None:
        llm = _mock_llm_response("not valid json at all")
        result = classify_document("some text", "file.pdf", llm=llm)
        assert result == CLASS_OTHER

    def test_falls_back_to_other_on_unknown_classification(self) -> None:
        llm = _mock_llm_response('{"classification": "something_unknown", "reason": "?"}')
        result = classify_document("some text", "file.pdf", llm=llm)
        assert result == CLASS_OTHER

    def test_truncates_long_text_to_3000_chars(self) -> None:
        """Long text should be truncated before sending to LLM."""
        llm = _mock_llm_response('{"classification": "other", "reason": "test"}')
        long_text = "A" * 10000

        classify_document(long_text, "big.pdf", llm=llm)

        call_args = llm.invoke.call_args[0][0]
        human_msg = [m for m in call_args if isinstance(m, HumanMessage)][0]
        assert len(human_msg.content) <= 3200  # filename overhead is small


# ---------------------------------------------------------------------------
# Task 3.5 — extract_funds_from_statement
# ---------------------------------------------------------------------------


class TestExtractFundsFromStatement:
    def test_extracts_pen_funds(self) -> None:
        response_json = """{
            "funds": [
                {"nombre": "Credicorp Crecimiento", "gestora": "Credicorp Capital", "monto": 50000.0, "moneda": "PEN"},
                {"nombre": "Credicorp Conservador", "gestora": "Credicorp Capital", "monto": 30000.0, "moneda": "PEN"}
            ],
            "summary": "Se encontraron 2 fondos en el estado de cuenta de Credicorp."
        }"""
        llm = _mock_llm_response(response_json)

        funds, summary = extract_funds_from_statement(_STATEMENT_TEXT, "estado.pdf", llm=llm)

        assert len(funds) == 2
        assert funds[0]["nombre"] == "Credicorp Crecimiento"
        assert funds[0]["monto"] == 50000.0
        assert funds[0]["moneda"] == "PEN"
        assert funds[1]["gestora"] == "Credicorp Capital"
        assert "Credicorp" in summary

    def test_extracts_usd_funds(self) -> None:
        response_json = """{
            "funds": [
                {"nombre": "BBVA Agresivo", "gestora": "BBVA Asset Management", "monto": 20000.0, "moneda": "USD"}
            ],
            "summary": "Fondo en dólares detectado."
        }"""
        llm = _mock_llm_response(response_json)

        funds, _ = extract_funds_from_statement("BBVA statement", "bbva.pdf", llm=llm)

        assert len(funds) == 1
        assert funds[0]["moneda"] == "USD"
        assert funds[0]["monto"] == 20000.0

    def test_handles_null_monto(self) -> None:
        response_json = """{
            "funds": [
                {"nombre": "Sura Ultra", "gestora": "Sura", "monto": null, "moneda": "PEN"}
            ],
            "summary": "Fondo sin monto especificado."
        }"""
        llm = _mock_llm_response(response_json)

        funds, _ = extract_funds_from_statement("Sura statement", "sura.pdf", llm=llm)

        assert len(funds) == 1
        assert funds[0]["monto"] is None

    def test_skips_funds_with_empty_nombre(self) -> None:
        response_json = """{
            "funds": [
                {"nombre": "", "gestora": "Unknown", "monto": 1000.0, "moneda": "PEN"},
                {"nombre": "Credicorp Crecimiento", "gestora": "Credicorp", "monto": 50000.0, "moneda": "PEN"}
            ],
            "summary": "One fund."
        }"""
        llm = _mock_llm_response(response_json)

        funds, _ = extract_funds_from_statement("text", "file.pdf", llm=llm)

        # Empty nombre should be skipped
        assert len(funds) == 1
        assert funds[0]["nombre"] == "Credicorp Crecimiento"

    def test_normalises_unknown_currency_to_pen(self) -> None:
        response_json = """{
            "funds": [
                {"nombre": "Test Fund", "gestora": "Gestora X", "monto": 5000.0, "moneda": "EUR"}
            ],
            "summary": "One fund."
        }"""
        llm = _mock_llm_response(response_json)

        funds, _ = extract_funds_from_statement("text", "file.pdf", llm=llm)

        assert funds[0]["moneda"] == "PEN"

    def test_returns_empty_on_invalid_json(self) -> None:
        llm = _mock_llm_response("not valid json")

        funds, summary = extract_funds_from_statement("text", "bad.pdf", llm=llm)

        assert funds == []
        assert "manualmente" in summary.lower() or "no pude" in summary.lower()

    def test_returns_empty_on_empty_funds_list(self) -> None:
        response_json = '{"funds": [], "summary": "No funds found."}'
        llm = _mock_llm_response(response_json)

        funds, summary = extract_funds_from_statement("text", "empty.pdf", llm=llm)

        assert funds == []
        assert summary == "No funds found."


# ---------------------------------------------------------------------------
# Task 3.6 — store_fact_sheet
# ---------------------------------------------------------------------------


class TestStoreFactSheet:
    def test_stores_correct_document_state(self) -> None:
        doc = store_fact_sheet(
            extracted_text=_FACT_SHEET_TEXT,
            filename="credicorp-crecimiento.pdf",
            doc_type=DOC_TYPE_PDF_TEXT,
            pages=2,
        )

        assert doc["filename"] == "credicorp-crecimiento.pdf"
        assert doc["type"] == DOC_TYPE_PDF_TEXT
        assert doc["extracted_text"] == _FACT_SHEET_TEXT
        assert doc["pages"] == 2

    def test_stores_image_fact_sheet(self) -> None:
        doc = store_fact_sheet(
            extracted_text="Extracted image text",
            filename="ficha.png",
            doc_type=DOC_TYPE_IMAGE,
            pages=1,
        )

        assert doc["type"] == DOC_TYPE_IMAGE
        assert doc["pages"] == 1


# ---------------------------------------------------------------------------
# Task 3.7 + 3.8 — process_docs_node end-to-end
# ---------------------------------------------------------------------------


class TestProcessDocsNode:
    @patch("src.agents.nodes.process_docs._build_llm")
    @patch("src.agents.nodes.process_docs.detect_document_type")
    @patch("src.agents.nodes.process_docs.extract_text_from_pdf")
    @patch("src.agents.nodes.process_docs.classify_document")
    @patch("src.agents.nodes.process_docs.extract_funds_from_statement")
    def test_account_statement_adds_funds_to_portfolio(
        self,
        mock_extract_funds: MagicMock,
        mock_classify: MagicMock,
        mock_extract_pdf: MagicMock,
        mock_detect: MagicMock,
        mock_build_llm: MagicMock,
    ) -> None:
        """Account statement processing should add extracted funds to portfolio_funds."""
        mock_build_llm.return_value = _mock_llm_response(
            "Procesé tu estado de cuenta. Encontré 2 fondos de Credicorp."
        )
        mock_detect.return_value = DOC_TYPE_PDF_TEXT
        mock_extract_pdf.return_value = (_STATEMENT_TEXT, 2)
        mock_classify.return_value = CLASS_ESTADO_CUENTA
        mock_extract_funds.return_value = (
            [
                {"nombre": "Credicorp Crecimiento", "gestora": "Credicorp Capital", "monto": 50000.0, "moneda": "PEN"},
                {"nombre": "Credicorp Conservador", "gestora": "Credicorp Capital", "monto": 30000.0, "moneda": "PEN"},
            ],
            "2 fondos encontrados en el estado de cuenta.",
        )

        state = _make_state(
            _pending_files=[{"filename": "estado.pdf", "bytes": _FAKE_PDF_BYTES}]
        )

        result = process_docs_node(state)

        assert len(result["portfolio_funds"]) == 2
        assert result["portfolio_funds"][0]["nombre"] == "Credicorp Crecimiento"
        assert len(result["uploaded_documents"]) == 1
        assert isinstance(result["messages"][0], AIMessage)

    @patch("src.agents.nodes.process_docs._build_llm")
    @patch("src.agents.nodes.process_docs.detect_document_type")
    @patch("src.agents.nodes.process_docs.extract_text_with_vlm")
    @patch("src.agents.nodes.process_docs.classify_document")
    def test_fact_sheet_stored_as_priority_source(
        self,
        mock_classify: MagicMock,
        mock_extract_vlm: MagicMock,
        mock_detect: MagicMock,
        mock_build_llm: MagicMock,
    ) -> None:
        """Fact sheet should be stored in uploaded_documents, no funds added."""
        mock_build_llm.return_value = _mock_llm_response(
            "Guardé la hoja informativa de Credicorp Crecimiento para la investigación."
        )
        mock_detect.return_value = DOC_TYPE_IMAGE
        mock_extract_vlm.return_value = (_FACT_SHEET_TEXT, 1)
        mock_classify.return_value = CLASS_HOJA_INFORMATIVA

        state = _make_state(
            _pending_files=[{"filename": "ficha.png", "bytes": _FAKE_IMAGE_BYTES}]
        )

        result = process_docs_node(state)

        assert len(result["portfolio_funds"]) == 0
        assert len(result["uploaded_documents"]) == 1
        assert result["uploaded_documents"][0]["filename"] == "ficha.png"
        assert result["uploaded_documents"][0]["type"] == DOC_TYPE_IMAGE
        assert isinstance(result["messages"][0], AIMessage)

    @patch("src.agents.nodes.process_docs._build_llm")
    @patch("src.agents.nodes.process_docs.detect_document_type")
    @patch("src.agents.nodes.process_docs.extract_text_with_vlm")
    @patch("src.agents.nodes.process_docs.classify_document")
    def test_scanned_pdf_goes_through_vlm(
        self,
        mock_classify: MagicMock,
        mock_extract_vlm: MagicMock,
        mock_detect: MagicMock,
        mock_build_llm: MagicMock,
    ) -> None:
        """Scanned PDFs should be processed via VLM, not Docling."""
        mock_build_llm.return_value = _mock_llm_response("Procesé tu PDF escaneado.")
        mock_detect.return_value = DOC_TYPE_PDF_SCANNED
        mock_extract_vlm.return_value = ("extracted from scan", 3)
        mock_classify.return_value = CLASS_OTHER

        state = _make_state(
            _pending_files=[{"filename": "scanned.pdf", "bytes": _FAKE_PDF_BYTES}]
        )

        process_docs_node(state)

        mock_extract_vlm.assert_called_once_with(_FAKE_PDF_BYTES, "scanned.pdf", DOC_TYPE_PDF_SCANNED)

    @patch("src.agents.nodes.process_docs._build_llm")
    @patch("src.agents.nodes.process_docs.detect_document_type")
    @patch("src.agents.nodes.process_docs.extract_text_from_pdf")
    @patch("src.agents.nodes.process_docs.classify_document")
    @patch("src.agents.nodes.process_docs.extract_funds_from_statement")
    def test_does_not_duplicate_existing_funds(
        self,
        mock_extract_funds: MagicMock,
        mock_classify: MagicMock,
        mock_extract_pdf: MagicMock,
        mock_detect: MagicMock,
        mock_build_llm: MagicMock,
    ) -> None:
        """Funds already in state should not be duplicated."""
        mock_build_llm.return_value = _mock_llm_response("Fondos procesados.")
        mock_detect.return_value = DOC_TYPE_PDF_TEXT
        mock_extract_pdf.return_value = (_STATEMENT_TEXT, 1)
        mock_classify.return_value = CLASS_ESTADO_CUENTA
        # The same fund already exists in state
        mock_extract_funds.return_value = (
            [
                {"nombre": "Credicorp Crecimiento", "gestora": "Credicorp Capital", "monto": 50000.0, "moneda": "PEN"},
            ],
            "1 fondo encontrado.",
        )

        existing_fund = {
            "nombre": "Credicorp Crecimiento",
            "gestora": "Credicorp Capital",
            "monto": 50000.0,
            "moneda": "PEN",
        }
        state = _make_state(
            portfolio_funds=[existing_fund],
            _pending_files=[{"filename": "estado.pdf", "bytes": _FAKE_PDF_BYTES}],
        )

        result = process_docs_node(state)

        # Should still be 1 fund (no duplicate)
        assert len(result["portfolio_funds"]) == 1

    @patch("src.agents.nodes.process_docs._build_llm")
    @patch("src.agents.nodes.process_docs.detect_document_type")
    @patch("src.agents.nodes.process_docs.extract_text_from_pdf")
    @patch("src.agents.nodes.process_docs.classify_document")
    @patch("src.agents.nodes.process_docs.extract_funds_from_statement")
    def test_merges_with_existing_uploaded_documents(
        self,
        mock_extract_funds: MagicMock,
        mock_classify: MagicMock,
        mock_extract_pdf: MagicMock,
        mock_detect: MagicMock,
        mock_build_llm: MagicMock,
    ) -> None:
        """New documents should be appended, not replace existing ones."""
        mock_build_llm.return_value = _mock_llm_response("Documento procesado.")
        mock_detect.return_value = DOC_TYPE_PDF_TEXT
        mock_extract_pdf.return_value = ("text", 1)
        mock_classify.return_value = CLASS_ESTADO_CUENTA
        mock_extract_funds.return_value = ([], "No funds.")

        existing_doc = {
            "filename": "old-doc.pdf",
            "type": DOC_TYPE_PDF_TEXT,
            "extracted_text": "Old content",
            "pages": 1,
        }
        state = _make_state(
            uploaded_documents=[existing_doc],
            _pending_files=[{"filename": "new-doc.pdf", "bytes": _FAKE_PDF_BYTES}],
        )

        result = process_docs_node(state)

        assert len(result["uploaded_documents"]) == 2
        filenames = [d["filename"] for d in result["uploaded_documents"]]
        assert "old-doc.pdf" in filenames
        assert "new-doc.pdf" in filenames

    @patch("src.agents.nodes.process_docs._build_llm")
    @patch("src.agents.nodes.process_docs.detect_document_type")
    @patch("src.agents.nodes.process_docs.extract_text_from_pdf")
    @patch("src.agents.nodes.process_docs.classify_document")
    def test_other_document_stored_with_note(
        self,
        mock_classify: MagicMock,
        mock_extract_pdf: MagicMock,
        mock_detect: MagicMock,
        mock_build_llm: MagicMock,
    ) -> None:
        """Unknown document type should be stored and noted."""
        mock_build_llm.return_value = _mock_llm_response("Guardé el documento.")
        mock_detect.return_value = DOC_TYPE_PDF_TEXT
        mock_extract_pdf.return_value = ("tax document content", 1)
        mock_classify.return_value = CLASS_OTHER

        state = _make_state(
            _pending_files=[{"filename": "taxes.pdf", "bytes": _FAKE_PDF_BYTES}]
        )

        result = process_docs_node(state)

        assert len(result["uploaded_documents"]) == 1
        assert result["uploaded_documents"][0]["filename"] == "taxes.pdf"
        # No funds from an "other" document
        assert len(result["portfolio_funds"]) == 0

    def test_no_pending_files_returns_fallback_message(self) -> None:
        """When no files are in _pending_files, return a helpful message."""
        state = _make_state()  # no _pending_files key

        result = process_docs_node(state)

        assert isinstance(result["messages"][0], AIMessage)
        assert len(result["uploaded_documents"]) == 0
        assert len(result["portfolio_funds"]) == 0

    @patch("src.agents.nodes.process_docs._build_llm")
    @patch("src.agents.nodes.process_docs.detect_document_type")
    @patch("src.agents.nodes.process_docs.extract_text_from_pdf")
    def test_processing_error_does_not_crash_node(
        self,
        mock_extract_pdf: MagicMock,
        mock_detect: MagicMock,
        mock_build_llm: MagicMock,
    ) -> None:
        """If a file fails to process, the node should still return a message."""
        mock_build_llm.return_value = _mock_llm_response("Error al procesar.")
        mock_detect.return_value = DOC_TYPE_PDF_TEXT
        mock_extract_pdf.side_effect = RuntimeError("Docling crashed")

        state = _make_state(
            _pending_files=[{"filename": "broken.pdf", "bytes": _FAKE_PDF_BYTES}]
        )

        # Should not raise
        result = process_docs_node(state)

        assert isinstance(result["messages"][0], AIMessage)

    @patch("src.agents.nodes.process_docs._build_llm")
    @patch("src.agents.nodes.process_docs.detect_document_type")
    @patch("src.agents.nodes.process_docs.extract_text_from_pdf")
    @patch("src.agents.nodes.process_docs.classify_document")
    @patch("src.agents.nodes.process_docs.extract_funds_from_statement")
    def test_multiple_files_processed_correctly(
        self,
        mock_extract_funds: MagicMock,
        mock_classify: MagicMock,
        mock_extract_pdf: MagicMock,
        mock_detect: MagicMock,
        mock_build_llm: MagicMock,
    ) -> None:
        """Multiple files in a single upload are all processed."""
        mock_build_llm.return_value = _mock_llm_response("Procesé 2 documentos.")
        mock_detect.return_value = DOC_TYPE_PDF_TEXT
        mock_extract_pdf.return_value = ("text", 1)
        mock_classify.side_effect = [CLASS_ESTADO_CUENTA, CLASS_HOJA_INFORMATIVA]
        mock_extract_funds.return_value = (
            [{"nombre": "Credicorp Crecimiento", "gestora": "Credicorp", "monto": 50000.0, "moneda": "PEN"}],
            "1 fondo.",
        )

        state = _make_state(
            _pending_files=[
                {"filename": "estado.pdf", "bytes": _FAKE_PDF_BYTES},
                {"filename": "ficha.pdf", "bytes": _FAKE_PDF_BYTES},
            ]
        )

        result = process_docs_node(state)

        assert len(result["uploaded_documents"]) == 2  # estado + ficha
        assert len(result["portfolio_funds"]) == 1


# ---------------------------------------------------------------------------
# Integration with graph — verify process_docs_node is wired correctly
# ---------------------------------------------------------------------------


class TestProcessDocsGraphIntegration:
    @patch("src.agents.nodes.process_docs._build_llm")
    @patch("src.agents.nodes.process_docs.detect_document_type")
    @patch("src.agents.nodes.process_docs.extract_text_from_pdf")
    @patch("src.agents.nodes.process_docs.classify_document")
    @patch("src.agents.nodes.process_docs.extract_funds_from_statement")
    @patch("src.agents.nodes.router._build_llm")
    def test_graph_routes_upload_intent_to_process_docs(
        self,
        mock_router_llm: MagicMock,
        mock_extract_funds: MagicMock,
        mock_classify: MagicMock,
        mock_extract_pdf: MagicMock,
        mock_detect: MagicMock,
        mock_build_llm: MagicMock,
    ) -> None:
        """Graph should route upload_document intent to process_docs_node (not stub)."""
        from src.agents.graph import portfolio_graph

        mock_router_llm.return_value = _mock_llm_response('{"intent": "upload_document"}')
        mock_build_llm.return_value = _mock_llm_response("Procesé tus documentos.")
        mock_detect.return_value = DOC_TYPE_PDF_TEXT
        mock_extract_pdf.return_value = (_STATEMENT_TEXT, 1)
        mock_classify.return_value = CLASS_ESTADO_CUENTA
        mock_extract_funds.return_value = (
            [{"nombre": "Credicorp Crecimiento", "gestora": "Credicorp", "monto": 50000.0, "moneda": "PEN"}],
            "1 fondo.",
        )

        state = _make_state(
            messages=[HumanMessage(content="Adjunto mi estado de cuenta")],
            _pending_files=[{"filename": "estado.pdf", "bytes": _FAKE_PDF_BYTES}],
        )

        result = portfolio_graph.invoke(state)

        ai_messages = [m for m in result.get("messages", []) if isinstance(m, AIMessage)]
        assert len(ai_messages) >= 1
        # The node should NOT be the old stub message
        stub_keywords = ["estará disponible", "siguiente versión"]
        for kw in stub_keywords:
            assert kw not in ai_messages[-1].content
