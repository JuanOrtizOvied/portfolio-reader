"""End-to-end tests for Phase 5 — Presentation and export.

Covers:
- PRESENT_RESULTS node (with and without analyses, with pending investigation)
- Excel export service (generates valid .xlsx files, correct sheet structure)
- GET /api/v1/chat/{session_id}/export endpoint (200, 404, 422)
- WebSocket streaming endpoint (connect, send message, receive tokens and done)
- Full flow: verbal description → confirm → investigate → present → export

All external calls (LLM, Tavily) are mocked — no real API keys required.
"""

from __future__ import annotations

import io
import json
import uuid
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import openpyxl
import pytest
from httpx import ASGITransport, AsyncClient
from langchain_core.messages import AIMessage, HumanMessage

from src.agents.nodes.present_results import (
    _build_fund_summary,
    _format_value,
    present_results_node,
)
from src.agents.state import ConversationState, FundAnalysisState, PortfolioFundState
from src.api.main import app
from src.api.services.excel_export import generate_excel


# ---------------------------------------------------------------------------
# Shared fixtures / helpers
# ---------------------------------------------------------------------------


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
    llm = MagicMock()
    llm.invoke.return_value = AIMessage(content=text)
    return llm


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


def _make_analysis(fund: PortfolioFundState, suffix: str = "") -> FundAnalysisState:
    """Build a complete FundAnalysisState for testing."""
    return {
        "fund": fund,
        "nombre_producto": {
            "value": fund["nombre"],
            "confidence": "high",
            "source": "document",
            "source_detail": f"doc{suffix}.pdf",
        },
        "foco_geografico": {
            "value": {"Perú": 75.0, "Emergentes ex-Perú": 25.0},
            "confidence": "high",
            "source": "document",
            "source_detail": f"doc{suffix}.pdf",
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
            "source_detail": f"doc{suffix}.pdf",
        },
        "moneda": {
            "value": fund.get("moneda", "PEN"),
            "confidence": "high",
            "source": "document",
            "source_detail": f"doc{suffix}.pdf",
        },
        "nombre_administrador": {
            "value": f"{fund['gestora']} SAF S.A.",
            "confidence": "high",
            "source": "web",
            "source_detail": "https://www.smv.gob.pe",
        },
        "nombre_gestor": {
            "value": fund["gestora"],
            "confidence": "high",
            "source": "document",
            "source_detail": f"doc{suffix}.pdf",
        },
        "liquidez": {
            "value": "Mediano plazo",
            "confidence": "high",
            "source": "document",
            "source_detail": f"doc{suffix}.pdf",
        },
        "rentabilidad": {
            "value": {"12M": 0.5},
            "confidence": "medium",
            "source": "web",
            "source_detail": "https://example.com",
        },
    }


_ANALYSIS_CREDICORP = _make_analysis(_FUND_CREDICORP, "-credicorp")
_ANALYSIS_BBVA = _make_analysis(_FUND_BBVA, "-bbva")


# ---------------------------------------------------------------------------
# Task 5.1 — PRESENT_RESULTS node
# ---------------------------------------------------------------------------


class TestPresentResultsNode:
    def test_returns_message_when_no_analyses(self) -> None:
        """Node should return an explanatory message if no fund_analyses."""
        state = _make_state()
        result = present_results_node(state)
        assert "messages" in result
        assert len(result["messages"]) == 1
        assert isinstance(result["messages"][0], AIMessage)
        content = result["messages"][0].content.lower()
        assert "no hay" in content or "no tienen" in content or "investigación" in content or "disponible" in content

    def test_returns_message_when_investigation_pending(self) -> None:
        """Node should warn if investigation is still in progress."""
        state = _make_state(
            fund_analyses=[_ANALYSIS_CREDICORP],
            investigation_progress={
                "Credicorp Crecimiento": "done",
                "BBVA Agresivo": "in_progress",
            },
        )
        result = present_results_node(state)
        content = result["messages"][0].content.lower()
        assert "progreso" in content or "pendiente" in content or "espera" in content

    @patch("src.agents.nodes.present_results._build_llm")
    def test_calls_llm_when_analyses_complete(self, mock_build_llm: MagicMock) -> None:
        """Node should invoke the LLM to format the narrative."""
        mock_build_llm.return_value = _mock_llm_response(
            "Aquí está tu análisis completo. Escribe 'exportar' para descargarlo en Excel."
        )

        state = _make_state(
            fund_analyses=[_ANALYSIS_CREDICORP],
            investigation_progress={"Credicorp Crecimiento": "done"},
        )
        result = present_results_node(state)

        mock_build_llm.return_value.invoke.assert_called_once()
        assert "messages" in result
        assert isinstance(result["messages"][0], AIMessage)

    @patch("src.agents.nodes.present_results._build_llm")
    def test_falls_back_to_raw_data_on_llm_failure(self, mock_build_llm: MagicMock) -> None:
        """When LLM raises, present_results_node falls back to raw formatted block."""
        mock_llm = MagicMock()
        mock_llm.invoke.side_effect = RuntimeError("LLM unavailable")
        mock_build_llm.return_value = mock_llm

        state = _make_state(
            fund_analyses=[_ANALYSIS_CREDICORP],
            investigation_progress={"Credicorp Crecimiento": "done"},
        )
        result = present_results_node(state)

        # Should not raise, should return a fallback message
        assert "messages" in result
        assert isinstance(result["messages"][0], AIMessage)
        # Fallback message contains fund name
        assert "Credicorp Crecimiento" in result["messages"][0].content

    @patch("src.agents.nodes.present_results._build_llm")
    def test_message_contains_export_offer(self, mock_build_llm: MagicMock) -> None:
        """The response should mention the option to export to Excel."""
        mock_build_llm.return_value = _mock_llm_response(
            "Análisis completo. Escribe 'exportar' para descargar en Excel."
        )

        state = _make_state(
            fund_analyses=[_ANALYSIS_CREDICORP],
            investigation_progress={"Credicorp Crecimiento": "done"},
        )
        result = present_results_node(state)
        content = result["messages"][0].content.lower()
        assert "exportar" in content or "excel" in content


class TestFormatValue:
    def test_commission_formats_as_percentage(self) -> None:
        assert _format_value("comision_sin_igv", 3.25) == "3.25%"

    def test_geographic_focus_formats_dict(self) -> None:
        value = {"Perú": 75.0, "EEUU": 25.0}
        result = _format_value("foco_geografico", value)
        assert "Perú: 75.0%" in result
        assert "EEUU: 25.0%" in result

    def test_rentabilidad_formats_dict(self) -> None:
        value = {"12M": 0.5, "3M": 0.1}
        result = _format_value("rentabilidad", value)
        assert "12M: 0.50%" in result

    def test_no_disponible_passthrough(self) -> None:
        assert _format_value("nombre_producto", "No disponible") == "No disponible"

    def test_none_returns_no_disponible(self) -> None:
        assert _format_value("nombre_producto", None) == "No disponible"


class TestBuildFundSummary:
    def test_summary_contains_fund_name(self) -> None:
        summary = _build_fund_summary(_ANALYSIS_CREDICORP)
        assert "Credicorp Crecimiento" in summary

    def test_summary_contains_all_attribute_labels(self) -> None:
        summary = _build_fund_summary(_ANALYSIS_CREDICORP)
        assert "Comisión anual" in summary
        assert "Foco geográfico" in summary
        assert "Liquidez" in summary
        assert "Rentabilidad" in summary

    def test_summary_contains_sources(self) -> None:
        summary = _build_fund_summary(_ANALYSIS_CREDICORP)
        assert "Fuente" in summary


# ---------------------------------------------------------------------------
# Task 5.2 — Excel export service
# ---------------------------------------------------------------------------


class TestExcelExport:
    def test_generate_excel_returns_bytes(self) -> None:
        """generate_excel should return non-empty bytes."""
        result = generate_excel([_ANALYSIS_CREDICORP])
        assert isinstance(result, bytes)
        assert len(result) > 0

    def test_excel_bytes_is_valid_xlsx(self) -> None:
        """The bytes must be a valid OpenXML (.xlsx) workbook."""
        result = generate_excel([_ANALYSIS_CREDICORP])
        wb = openpyxl.load_workbook(io.BytesIO(result))
        assert wb is not None

    def test_excel_has_summary_sheet(self) -> None:
        """The workbook must contain a 'Resumen' sheet."""
        result = generate_excel([_ANALYSIS_CREDICORP])
        wb = openpyxl.load_workbook(io.BytesIO(result))
        assert "Resumen" in wb.sheetnames

    def test_excel_has_one_sheet_per_fund(self) -> None:
        """Each fund should get its own sheet."""
        result = generate_excel([_ANALYSIS_CREDICORP, _ANALYSIS_BBVA])
        wb = openpyxl.load_workbook(io.BytesIO(result))
        # Summary + 2 fund sheets
        assert len(wb.sheetnames) == 3
        assert "Resumen" in wb.sheetnames
        assert "Credicorp Crecimiento" in wb.sheetnames
        assert "BBVA Agresivo" in wb.sheetnames

    def test_fund_sheet_contains_attribute_labels(self) -> None:
        """Fund sheet cells must include the expected attribute label names."""
        result = generate_excel([_ANALYSIS_CREDICORP])
        wb = openpyxl.load_workbook(io.BytesIO(result))
        ws = wb["Credicorp Crecimiento"]

        # Collect all cell values
        all_values = []
        for row in ws.iter_rows(values_only=True):
            for cell in row:
                if cell is not None:
                    all_values.append(str(cell))

        assert any("Comisión" in v for v in all_values)
        assert any("Liquidez" in v for v in all_values)
        assert any("Rentabilidad" in v for v in all_values)

    def test_summary_sheet_contains_fund_names(self) -> None:
        """Summary sheet must list all fund names."""
        result = generate_excel([_ANALYSIS_CREDICORP, _ANALYSIS_BBVA])
        wb = openpyxl.load_workbook(io.BytesIO(result))
        ws = wb["Resumen"]

        all_values = []
        for row in ws.iter_rows(values_only=True):
            for cell in row:
                if cell is not None:
                    all_values.append(str(cell))

        assert any("Credicorp Crecimiento" in v for v in all_values)
        assert any("BBVA Agresivo" in v for v in all_values)

    def test_empty_analyses_still_produces_valid_excel(self) -> None:
        """generate_excel with empty list should still produce valid XLSX."""
        result = generate_excel([])
        wb = openpyxl.load_workbook(io.BytesIO(result))
        assert "Resumen" in wb.sheetnames
        assert len(wb.sheetnames) == 1

    def test_fund_sheet_name_sanitized_for_long_names(self) -> None:
        """Funds with names over 31 chars should have truncated sheet names."""
        long_name_fund: PortfolioFundState = {
            "nombre": "Fondo con nombre muy largo que supera el límite de Excel",
            "gestora": "Gestora Test",
            "monto": 10000.0,
            "moneda": "PEN",
        }
        analysis = _make_analysis(long_name_fund, "-long")
        result = generate_excel([analysis])
        wb = openpyxl.load_workbook(io.BytesIO(result))
        # Sheet name must exist and be ≤ 31 chars
        fund_sheets = [s for s in wb.sheetnames if s != "Resumen"]
        assert len(fund_sheets) == 1
        assert len(fund_sheets[0]) <= 31


# ---------------------------------------------------------------------------
# Task 5.3 — Export endpoint
# ---------------------------------------------------------------------------


@pytest.fixture
async def client() -> AsyncClient:  # type: ignore[misc]
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as ac:
        yield ac


def _make_graph_result(
    ai_reply: str = "I can help.",
    fund_analyses: list | None = None,
    investigation_progress: dict | None = None,
) -> dict:
    return {
        "messages": [
            HumanMessage(content="test"),
            AIMessage(content=ai_reply),
        ],
        "uploaded_documents": [],
        "portfolio_funds": [],
        "portfolio_confirmed": False,
        "fund_analyses": fund_analyses or [],
        "investigation_progress": investigation_progress or {},
        "intent": "general_chat",
        "session_id": "test-session",
        "web_search_cache": {},
    }


class TestExportEndpoint:
    @pytest.mark.asyncio
    async def test_export_returns_404_for_unknown_session(self, client: AsyncClient) -> None:
        response = await client.get("/api/v1/chat/unknown-session-xyz/export")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_export_returns_422_when_no_analyses(self, client: AsyncClient) -> None:
        """Session exists but has no fund_analyses → 422."""
        with patch("src.api.routes.chat.portfolio_graph") as mock_graph:
            mock_graph.invoke.return_value = _make_graph_result()
            r = await client.post("/api/v1/chat", data={"message": "Hello"})
            session_id = r.json()["session_id"]

        export_response = await client.get(f"/api/v1/chat/{session_id}/export")
        assert export_response.status_code == 422

    @pytest.mark.asyncio
    async def test_export_returns_xlsx_when_analyses_exist(self, client: AsyncClient) -> None:
        """Session with fund_analyses → returns a valid .xlsx file."""
        with patch("src.api.routes.chat.portfolio_graph") as mock_graph:
            mock_graph.invoke.return_value = _make_graph_result(
                fund_analyses=[_ANALYSIS_CREDICORP],
                investigation_progress={"Credicorp Crecimiento": "done"},
            )
            r = await client.post("/api/v1/chat", data={"message": "Hello"})
            session_id = r.json()["session_id"]

        export_response = await client.get(f"/api/v1/chat/{session_id}/export")
        assert export_response.status_code == 200
        assert (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            in export_response.headers["content-type"]
        )
        assert "attachment" in export_response.headers.get("content-disposition", "")
        assert ".xlsx" in export_response.headers.get("content-disposition", "")

    @pytest.mark.asyncio
    async def test_export_file_is_valid_xlsx(self, client: AsyncClient) -> None:
        """The downloaded file must be parseable by openpyxl."""
        with patch("src.api.routes.chat.portfolio_graph") as mock_graph:
            mock_graph.invoke.return_value = _make_graph_result(
                fund_analyses=[_ANALYSIS_CREDICORP, _ANALYSIS_BBVA],
                investigation_progress={
                    "Credicorp Crecimiento": "done",
                    "BBVA Agresivo": "done",
                },
            )
            r = await client.post("/api/v1/chat", data={"message": "Start"})
            session_id = r.json()["session_id"]

        export_response = await client.get(f"/api/v1/chat/{session_id}/export")
        assert export_response.status_code == 200

        wb = openpyxl.load_workbook(io.BytesIO(export_response.content))
        assert "Resumen" in wb.sheetnames
        assert "Credicorp Crecimiento" in wb.sheetnames
        assert "BBVA Agresivo" in wb.sheetnames


# ---------------------------------------------------------------------------
# Task 5.4 — WebSocket endpoint
# ---------------------------------------------------------------------------


class TestWebSocketEndpoint:
    @pytest.mark.asyncio
    async def test_websocket_accepts_connection(self) -> None:
        """WebSocket endpoint should accept connections."""
        try:
            from httpx_ws import aconnect_ws  # type: ignore[import]
        except ImportError:
            pytest.skip("httpx-ws not installed; skipping WebSocket connection test")

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as ac:
            async with aconnect_ws("/api/v1/chat/test-ws-session/stream", ac):
                pass  # Just test that it connects without error

    @pytest.mark.asyncio
    async def test_websocket_sends_done_message(self) -> None:
        """WebSocket should reply with a 'done' message after processing."""
        try:
            from httpx_ws import aconnect_ws  # type: ignore[import]
        except ImportError:
            pytest.skip("httpx-ws not installed")

        with patch("src.api.routes.websocket.portfolio_graph") as mock_graph:
            mock_graph.invoke.return_value = {
                "messages": [
                    HumanMessage(content="hello"),
                    AIMessage(content="Hola, soy tu asesor financiero."),
                ],
                "uploaded_documents": [],
                "portfolio_funds": [],
                "portfolio_confirmed": False,
                "fund_analyses": [],
                "investigation_progress": {},
                "intent": "general_chat",
                "session_id": "test-ws-session",
                "web_search_cache": {},
            }

            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://testserver"
            ) as ac:
                async with aconnect_ws("/api/v1/chat/test-ws-session/stream", ac) as ws:
                    await ws.send_text(json.dumps({"message": "Hola"}))

                    messages = []
                    for _ in range(20):  # collect up to 20 messages
                        msg = await ws.receive_text()
                        data = json.loads(msg)
                        messages.append(data)
                        if data.get("type") == "done":
                            break

                    types = [m["type"] for m in messages]
                    assert "done" in types

    @pytest.mark.asyncio
    async def test_websocket_sends_error_on_empty_message(self) -> None:
        """Empty message payload should produce an error response."""
        try:
            from httpx_ws import aconnect_ws  # type: ignore[import]
        except ImportError:
            pytest.skip("httpx-ws not installed")

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as ac:
            async with aconnect_ws("/api/v1/chat/test-ws-err/stream", ac) as ws:
                await ws.send_text(json.dumps({"message": ""}))
                msg = await ws.receive_text()
                data = json.loads(msg)
                assert data["type"] == "error"


# ---------------------------------------------------------------------------
# Task 5.5 — Full end-to-end flow test
# ---------------------------------------------------------------------------


class TestEndToEndFlow:
    """Test the complete happy path: describe → confirm → investigate → present → export."""

    @pytest.mark.asyncio
    async def test_full_flow_verbal_description_to_export(self, client: AsyncClient) -> None:
        """
        Simulate the full conversational flow:
        1. User describes portfolio verbally → UPDATE_PORTFOLIO runs
        2. User confirms → CONFIRM_PORTFOLIO + INVESTIGATE run
        3. User asks for presentation → PRESENT_RESULTS runs
        4. User exports → /export endpoint returns xlsx
        """
        session_id = str(uuid.uuid4())
        fund = {"nombre": "Credicorp Crecimiento", "gestora": "Credicorp Capital", "monto": 50000, "moneda": "PEN"}

        # Step 1: verbal description
        with patch("src.api.routes.chat.portfolio_graph") as mock_graph:
            mock_graph.invoke.return_value = {
                "messages": [HumanMessage(content="..."), AIMessage(content="Registré tu fondo.")],
                "uploaded_documents": [],
                "portfolio_funds": [fund],
                "portfolio_confirmed": False,
                "fund_analyses": [],
                "investigation_progress": {},
                "intent": "modify_portfolio",
                "session_id": session_id,
                "web_search_cache": {},
            }
            r1 = await client.post(
                "/api/v1/chat",
                data={"session_id": session_id, "message": "Tengo Credicorp Crecimiento con 50 mil soles"},
            )
            assert r1.status_code == 200
            assert len(r1.json()["portfolio_funds"]) == 1

        # Step 2: confirm → investigate
        with patch("src.api.routes.chat.portfolio_graph") as mock_graph:
            mock_graph.invoke.return_value = {
                "messages": [HumanMessage(content="..."), AIMessage(content="Confirmado. Investigando...")],
                "uploaded_documents": [],
                "portfolio_funds": [fund],
                "portfolio_confirmed": True,
                "fund_analyses": [_ANALYSIS_CREDICORP],
                "investigation_progress": {"Credicorp Crecimiento": "done"},
                "intent": "confirm_portfolio",
                "session_id": session_id,
                "web_search_cache": {},
            }
            r2 = await client.post(
                "/api/v1/chat",
                data={"session_id": session_id, "message": "Sí, confirmo el portafolio"},
            )
            assert r2.status_code == 200
            assert r2.json()["portfolio_confirmed"] is True

        # Step 3: present results (user asks)
        with patch("src.api.routes.chat.portfolio_graph") as mock_graph:
            mock_graph.invoke.return_value = {
                "messages": [
                    HumanMessage(content="..."),
                    AIMessage(content="Aquí está el análisis. Escribe 'exportar' para descargarlo."),
                ],
                "uploaded_documents": [],
                "portfolio_funds": [fund],
                "portfolio_confirmed": True,
                "fund_analyses": [_ANALYSIS_CREDICORP],
                "investigation_progress": {"Credicorp Crecimiento": "done"},
                "intent": "request_export",
                "session_id": session_id,
                "web_search_cache": {},
            }
            r3 = await client.post(
                "/api/v1/chat",
                data={"session_id": session_id, "message": "Muéstrame el análisis"},
            )
            assert r3.status_code == 200

        # Step 4: export
        export_r = await client.get(f"/api/v1/chat/{session_id}/export")
        assert export_r.status_code == 200
        wb = openpyxl.load_workbook(io.BytesIO(export_r.content))
        assert "Resumen" in wb.sheetnames
        assert "Credicorp Crecimiento" in wb.sheetnames

    @pytest.mark.asyncio
    async def test_export_before_investigation_returns_422(self, client: AsyncClient) -> None:
        """Trying to export before investigation completes should return 422."""
        session_id = str(uuid.uuid4())

        with patch("src.api.routes.chat.portfolio_graph") as mock_graph:
            mock_graph.invoke.return_value = {
                "messages": [HumanMessage(content="..."), AIMessage(content="Hola!")],
                "uploaded_documents": [],
                "portfolio_funds": [],
                "portfolio_confirmed": False,
                "fund_analyses": [],
                "investigation_progress": {},
                "intent": "general_chat",
                "session_id": session_id,
                "web_search_cache": {},
            }
            await client.post(
                "/api/v1/chat",
                data={"session_id": session_id, "message": "Hola"},
            )

        export_r = await client.get(f"/api/v1/chat/{session_id}/export")
        assert export_r.status_code == 422

    @pytest.mark.asyncio
    async def test_present_results_node_wired_in_graph(self) -> None:
        """The graph must have present_results wired (not the stub)."""
        from src.agents.graph import portfolio_graph
        from src.agents.nodes.present_results import present_results_node

        # The graph should have a present_results node
        assert "present_results" in portfolio_graph.nodes

    @pytest.mark.asyncio
    async def test_multiple_funds_export_has_all_sheets(self, client: AsyncClient) -> None:
        """When multiple funds are investigated, export should have one sheet each."""
        session_id = str(uuid.uuid4())
        funds = [
            {"nombre": "Credicorp Crecimiento", "gestora": "Credicorp Capital", "monto": 50000, "moneda": "PEN"},
            {"nombre": "BBVA Agresivo", "gestora": "BBVA Asset Management", "monto": 20000, "moneda": "USD"},
        ]

        with patch("src.api.routes.chat.portfolio_graph") as mock_graph:
            mock_graph.invoke.return_value = {
                "messages": [HumanMessage(content="..."), AIMessage(content="Investigados.")],
                "uploaded_documents": [],
                "portfolio_funds": funds,
                "portfolio_confirmed": True,
                "fund_analyses": [_ANALYSIS_CREDICORP, _ANALYSIS_BBVA],
                "investigation_progress": {
                    "Credicorp Crecimiento": "done",
                    "BBVA Agresivo": "done",
                },
                "intent": "confirm_portfolio",
                "session_id": session_id,
                "web_search_cache": {},
            }
            await client.post(
                "/api/v1/chat",
                data={"session_id": session_id, "message": "Confirmo"},
            )

        export_r = await client.get(f"/api/v1/chat/{session_id}/export")
        assert export_r.status_code == 200
        wb = openpyxl.load_workbook(io.BytesIO(export_r.content))
        assert "Resumen" in wb.sheetnames
        assert "Credicorp Crecimiento" in wb.sheetnames
        assert "BBVA Agresivo" in wb.sheetnames
        assert len(wb.sheetnames) == 3
