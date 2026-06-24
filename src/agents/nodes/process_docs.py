"""PROCESS_DOCS node — document processing pipeline (Phase 3).

Responsibilities:
1. Detect file format: PDF with selectable text, scanned PDF, or image.
2. Extract text from PDFs using Docling; from images/scanned PDFs using Claude Vision.
3. Classify each document: "estado_de_cuenta" | "hoja_informativa" | "other".
4. For account statements — extract fund names + amounts into portfolio_funds.
5. For fund fact sheets — store as priority source in uploaded_documents.
6. Return a conversational summary of what was found.
"""

from __future__ import annotations

import base64
import io
import json
import logging
import tempfile
from pathlib import Path
from typing import Any

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from src.agents.state import (
    ConversationState,
    PortfolioFundState,
    UploadedDocumentState,
)
from src.core.config import get_settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Document type constants
# ---------------------------------------------------------------------------

DOC_TYPE_PDF_TEXT = "pdf_text"
DOC_TYPE_PDF_SCANNED = "pdf_scanned"
DOC_TYPE_IMAGE = "image"

# Classification results
CLASS_ESTADO_CUENTA = "estado_de_cuenta"
CLASS_HOJA_INFORMATIVA = "hoja_informativa"
CLASS_OTHER = "other"

# ---------------------------------------------------------------------------
# LLM factory
# ---------------------------------------------------------------------------


def _build_llm(max_tokens: int = 2048, temperature: float = 0) -> ChatAnthropic:
    settings = get_settings()
    return ChatAnthropic(
        model=settings.claude_model,
        api_key=settings.anthropic_api_key,
        max_tokens=max_tokens,
        temperature=temperature,
    )


# ---------------------------------------------------------------------------
# Task 3.1 — Format detection
# ---------------------------------------------------------------------------


def detect_document_type(file_bytes: bytes, filename: str) -> str:
    """Return "pdf_text", "pdf_scanned", or "image" for the given file.

    Detection strategy:
    - Non-PDF mime type by extension → "image"
    - PDF: try to extract text with PyPDF2/pdfminer presence check;
      if meaningful text is found → "pdf_text", else → "pdf_scanned".
    """
    lower = filename.lower()
    if lower.endswith((".png", ".jpg", ".jpeg", ".webp")):
        return DOC_TYPE_IMAGE

    if not lower.endswith(".pdf"):
        # Treat unknown formats as images (pass to VLM)
        return DOC_TYPE_IMAGE

    # For PDFs, check whether the file contains selectable text using pdfminer
    try:
        from pdfminer.high_level import extract_text as pdfminer_extract  # type: ignore[import]

        text = pdfminer_extract(io.BytesIO(file_bytes))
        # Heuristic: if we get at least 50 meaningful characters → selectable text
        cleaned = " ".join(text.split())
        if len(cleaned) >= 50:
            return DOC_TYPE_PDF_TEXT
        return DOC_TYPE_PDF_SCANNED
    except Exception:
        # pdfminer not installed or parse failed — fall back to Docling detection
        pass

    # Fallback: try docling
    try:
        _text = _extract_with_docling(file_bytes, filename)
        if len(_text.strip()) >= 50:
            return DOC_TYPE_PDF_TEXT
        return DOC_TYPE_PDF_SCANNED
    except Exception:
        return DOC_TYPE_PDF_SCANNED


# ---------------------------------------------------------------------------
# Task 3.2 — Docling extraction for PDFs with text
# ---------------------------------------------------------------------------


def _extract_with_docling(file_bytes: bytes, filename: str) -> str:
    """Extract text from a PDF using Docling.

    Writes the bytes to a temporary file (Docling requires a file path),
    then converts and exports to Markdown/text.
    """
    from docling.document_converter import DocumentConverter  # type: ignore[import]

    converter = DocumentConverter()

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = Path(tmp.name)

    try:
        result = converter.convert(str(tmp_path))
        # Export to markdown — preserves tables and structure better than plain text
        text = result.document.export_to_markdown()
        return text or ""
    finally:
        tmp_path.unlink(missing_ok=True)


def extract_text_from_pdf(file_bytes: bytes, filename: str) -> tuple[str, int]:
    """Extract text and page count from a PDF with selectable text via Docling.

    Returns (extracted_text, page_count).
    """
    text = _extract_with_docling(file_bytes, filename)

    # Estimate page count from Docling result if possible
    pages = _count_pdf_pages(file_bytes)
    return text, pages


def _count_pdf_pages(file_bytes: bytes) -> int:
    """Return the page count for a PDF, or 1 as a fallback."""
    try:
        from pdfminer.pdfdocument import PDFDocument  # type: ignore[import]
        from pdfminer.pdfparser import PDFParser  # type: ignore[import]
        from pdfminer.pdfpage import PDFPage  # type: ignore[import]

        count = sum(1 for _ in PDFPage.get_pages(io.BytesIO(file_bytes)))
        return max(count, 1)
    except Exception:
        return 1


# ---------------------------------------------------------------------------
# Task 3.3 — Claude Vision for images and scanned PDFs
# ---------------------------------------------------------------------------

_VLM_SYSTEM_PROMPT = """You are a document text extractor for a Peruvian financial portfolio advisor.

Extract ALL visible text from the provided image or document scan. Preserve:
- Fund names (nombres de fondos)
- Investment amounts and currencies (montos en soles S/ y dólares USD)
- Table structures (use markdown tables)
- Percentages and dates
- Asset management company names (gestoras)

Be thorough and accurate. If text is partially visible or blurry, transcribe what you can see
and note uncertainty with [?].

Return the raw extracted text — do NOT add any commentary or formatting beyond what is in the document."""


def _pdf_page_to_image_bytes(file_bytes: bytes) -> list[bytes]:
    """Convert PDF pages to PNG images using pdf2image.

    Returns a list of PNG byte strings, one per page.
    Falls back to returning the raw PDF bytes in a single-item list if
    pdf2image / poppler are not available.
    """
    try:
        from pdf2image import convert_from_bytes  # type: ignore[import]

        images = convert_from_bytes(file_bytes, fmt="png", dpi=150)
        result = []
        for img in images:
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            result.append(buf.getvalue())
        return result
    except Exception:
        # pdf2image / poppler not available — return raw bytes
        return [file_bytes]


def extract_text_with_vlm(file_bytes: bytes, filename: str, doc_type: str) -> tuple[str, int]:
    """Use Claude Vision to extract text from an image or scanned PDF.

    Returns (extracted_text, page_count).
    """
    llm = _build_llm(max_tokens=4096)

    if doc_type == DOC_TYPE_PDF_SCANNED:
        image_pages = _pdf_page_to_image_bytes(file_bytes)
    else:
        # Plain image
        image_pages = [file_bytes]

    pages_text: list[str] = []

    for i, img_bytes in enumerate(image_pages):
        b64 = base64.standard_b64encode(img_bytes).decode("utf-8")

        # Determine media type
        if filename.lower().endswith(".pdf") or doc_type == DOC_TYPE_PDF_SCANNED:
            media_type = "image/png"  # converted from PDF
        elif filename.lower().endswith(".webp"):
            media_type = "image/webp"
        elif filename.lower().endswith(".jpg") or filename.lower().endswith(".jpeg"):
            media_type = "image/jpeg"
        else:
            media_type = "image/png"

        message = HumanMessage(
            content=[
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": media_type,
                        "data": b64,
                    },
                },
                {
                    "type": "text",
                    "text": (
                        f"Extract all text from this document image (page {i + 1} of {len(image_pages)})."
                    ),
                },
            ]
        )

        response = llm.invoke([SystemMessage(content=_VLM_SYSTEM_PROMPT), message])
        pages_text.append(str(response.content))

    full_text = "\n\n--- PAGE BREAK ---\n\n".join(pages_text)
    return full_text, len(image_pages)


# ---------------------------------------------------------------------------
# Task 3.4 — Document classifier
# ---------------------------------------------------------------------------

_CLASSIFIER_SYSTEM_PROMPT = """You are a document classifier for a Peruvian financial portfolio advisor.

Classify the following extracted document text into ONE of these categories:

- "estado_de_cuenta": An account statement that lists multiple investment funds with their
  current balances and amounts. Typically shows a table with fund names and amounts/values.
  Examples: "estado de cuenta", "resumen de inversiones", "saldo de fondos".

- "hoja_informativa": A fund fact sheet or informational document about a SINGLE investment fund.
  Contains details like investment strategy, geographic focus, asset allocation, fees, and manager info.
  Examples: "hoja informativa", "ficha técnica", "fact sheet", "información del fondo".

- "other": Anything that does not fit the above categories (e.g., tax documents, identity docs,
  news articles, etc.).

Reply with a JSON object and NOTHING ELSE:
{"classification": "estado_de_cuenta" | "hoja_informativa" | "other", "reason": "<brief reason>"}"""


def classify_document(extracted_text: str, filename: str, llm: ChatAnthropic | None = None) -> str:
    """Classify a document as estado_de_cuenta, hoja_informativa, or other.

    Returns the classification string.
    """
    if llm is None:
        llm = _build_llm(max_tokens=256)

    # Truncate to avoid huge payloads — 3000 chars is enough to classify
    text_sample = extracted_text[:3000] if len(extracted_text) > 3000 else extracted_text

    content = (
        f"FILENAME: {filename}\n\n"
        f"DOCUMENT TEXT (first 3000 chars):\n{text_sample}"
    )

    response = llm.invoke([
        SystemMessage(content=_CLASSIFIER_SYSTEM_PROMPT),
        HumanMessage(content=content),
    ])

    raw = str(response.content).strip()
    try:
        parsed = json.loads(raw)
        classification = parsed.get("classification", CLASS_OTHER)
        if classification in (CLASS_ESTADO_CUENTA, CLASS_HOJA_INFORMATIVA, CLASS_OTHER):
            return classification
    except (json.JSONDecodeError, AttributeError):
        pass

    return CLASS_OTHER


# ---------------------------------------------------------------------------
# Task 3.5 — Extract funds from account statements
# ---------------------------------------------------------------------------

_FUND_EXTRACTION_SYSTEM_PROMPT = """You are a data extractor for a Peruvian financial portfolio advisor.

Given the text of an account statement ("estado de cuenta"), extract ALL investment funds and their
current balances. This is about "fondos de inversión" (investment funds) in Peru.

For each fund, extract:
- nombre: the fund name exactly as it appears
- gestora: the asset management company (e.g., Credicorp Capital, BBVA Asset Management, Sura, etc.)
- monto: the invested/current balance as a float number (null if not found)
- moneda: "PEN" for soles (S/) or "USD" for dollars

IMPORTANT:
- "soles", "S/", "PEN" → moneda = "PEN"
- "dólares", "USD", "US$" → moneda = "USD"
- Look for tables with fund names, series, amounts, or balances
- If gestora is not explicit, infer it from the fund name or document header

Reply with a JSON object and NOTHING ELSE:
{
  "funds": [
    {"nombre": "...", "gestora": "...", "monto": <float or null>, "moneda": "PEN" or "USD"}
  ],
  "summary": "<brief description in Spanish of what was found>"
}"""


def extract_funds_from_statement(
    extracted_text: str,
    filename: str,
    llm: ChatAnthropic | None = None,
) -> tuple[list[PortfolioFundState], str]:
    """Extract fund list from an account statement.

    Returns (list_of_funds, summary_message).
    """
    if llm is None:
        llm = _build_llm(max_tokens=2048)

    content = f"FILENAME: {filename}\n\nACCOUNT STATEMENT TEXT:\n{extracted_text}"

    response = llm.invoke([
        SystemMessage(content=_FUND_EXTRACTION_SYSTEM_PROMPT),
        HumanMessage(content=content),
    ])

    raw = str(response.content).strip()
    try:
        parsed = json.loads(raw)
        funds_raw: list[dict[str, Any]] = parsed.get("funds", [])
        summary: str = parsed.get("summary", "Fondos extraídos del estado de cuenta.")

        funds: list[PortfolioFundState] = []
        for f in funds_raw:
            nombre = str(f.get("nombre", "")).strip()
            gestora = str(f.get("gestora", "")).strip()
            monto_raw = f.get("monto")
            monto: float | None = float(monto_raw) if monto_raw is not None else None
            moneda = str(f.get("moneda", "PEN")).strip().upper()
            if moneda not in ("PEN", "USD"):
                moneda = "PEN"

            if nombre:  # skip empty names
                funds.append(
                    PortfolioFundState(
                        nombre=nombre,
                        gestora=gestora,
                        monto=monto,
                        moneda=moneda,
                    )
                )

        return funds, summary

    except (json.JSONDecodeError, AttributeError, ValueError) as exc:
        logger.warning("Fund extraction JSON parse failed: %s", exc)
        return [], "No pude extraer los fondos del estado de cuenta. Por favor, descríbelos manualmente."


# ---------------------------------------------------------------------------
# Task 3.6 — Store fund fact sheets as priority source
# ---------------------------------------------------------------------------


def store_fact_sheet(
    extracted_text: str,
    filename: str,
    doc_type: str,
    pages: int,
) -> UploadedDocumentState:
    """Wrap an extracted fact sheet in an UploadedDocumentState for later use."""
    return UploadedDocumentState(
        filename=filename,
        type=doc_type,
        extracted_text=extracted_text,
        pages=pages,
    )


# ---------------------------------------------------------------------------
# Task 3.1 — PROCESS_DOCS node (orchestrator)
# ---------------------------------------------------------------------------

_RESPONSE_SYSTEM_PROMPT = """You are a Peruvian financial portfolio advisor assistant.

Summarize in friendly, professional Spanish what you found in the processed documents.
Be specific about fund names and amounts found. If you added funds to the portfolio, say which ones.
If documents were saved for later investigation, mention that.
Ask if the investor has documents from other asset managers.

Keep the response concise (3-5 sentences max)."""


def _extract_files_from_messages(state: ConversationState) -> list[dict[str, Any]]:
    """Extract file bytes from image_url content parts in the last HumanMessage.

    When running behind LangGraph Platform (langgraph dev), attachments arrive
    as base64 data URLs inside the message content — not via _pending_files.
    """
    messages = state.get("messages", [])
    for msg in reversed(messages):
        if hasattr(msg, "type") and msg.type == "human" and isinstance(msg.content, list):
            files: list[dict[str, Any]] = []
            for i, part in enumerate(msg.content):
                if not isinstance(part, dict):
                    continue
                url: str | None = None
                if part.get("type") == "image_url":
                    inner = part.get("image_url", {})
                    url = inner.get("url", "") if isinstance(inner, dict) else ""
                elif part.get("type") == "image":
                    source = part.get("source", {})
                    if isinstance(source, dict) and source.get("type") == "base64":
                        media = source.get("media_type", "image/png")
                        url = f"data:{media};base64,{source.get('data', '')}"

                if url and url.startswith("data:"):
                    try:
                        header, b64data = url.split(",", 1)
                        mime = header.split(":")[1].split(";")[0] if ":" in header else "image/png"
                        ext_map = {
                            "image/png": ".png",
                            "image/jpeg": ".jpg",
                            "image/webp": ".webp",
                            "application/pdf": ".pdf",
                        }
                        ext = ext_map.get(mime, ".png")
                        files.append({
                            "filename": f"attachment_{i + 1}{ext}",
                            "bytes": base64.b64decode(b64data),
                        })
                    except Exception:
                        continue
            if files:
                return files
    return []


def process_docs_node(state: ConversationState) -> dict:
    """PROCESS_DOCS node — entry point for document processing.

    Processes documents from:
    1. state["_pending_files"] (injected by custom FastAPI layer), or
    2. base64 image_url parts in the last HumanMessage (LangGraph Platform).

    Returns partial state update with:
    - uploaded_documents: updated list (appended with new docs)
    - portfolio_funds: updated list (appended with newly extracted funds)
    - messages: [AIMessage] summarising what was processed
    """
    pending_files: list[dict[str, Any]] = state.get("_pending_files", [])  # type: ignore[typeddict-item]
    if not pending_files:
        pending_files = _extract_files_from_messages(state)

    existing_documents: list[UploadedDocumentState] = list(state.get("uploaded_documents", []))
    existing_funds: list[PortfolioFundState] = list(state.get("portfolio_funds", []))

    new_documents: list[UploadedDocumentState] = []
    new_funds: list[PortfolioFundState] = []
    processing_notes: list[str] = []

    llm = _build_llm()

    for file_info in pending_files:
        filename: str = file_info.get("filename", "unknown")
        file_bytes: bytes = file_info.get("bytes", b"")

        if not file_bytes:
            logger.warning("Skipping file %s — no bytes provided", filename)
            continue

        try:
            # Task 3.1 — detect format
            doc_type = detect_document_type(file_bytes, filename)

            # Task 3.2 / 3.3 — extract text
            if doc_type == DOC_TYPE_PDF_TEXT:
                extracted_text, pages = extract_text_from_pdf(file_bytes, filename)
            else:
                # Scanned PDF or image → use VLM
                extracted_text, pages = extract_text_with_vlm(file_bytes, filename, doc_type)

            # Task 3.4 — classify document
            classification = classify_document(extracted_text, filename, llm)

            if classification == CLASS_ESTADO_CUENTA:
                # Task 3.5 — extract funds from account statement
                funds, summary = extract_funds_from_statement(extracted_text, filename, llm)
                new_funds.extend(funds)
                processing_notes.append(
                    f"'{filename}' (estado de cuenta): {summary}"
                )
                # Also store the document itself
                new_documents.append(
                    UploadedDocumentState(
                        filename=filename,
                        type=doc_type,
                        extracted_text=extracted_text,
                        pages=pages,
                    )
                )

            elif classification == CLASS_HOJA_INFORMATIVA:
                # Task 3.6 — store as priority source for investigation
                doc_state = store_fact_sheet(extracted_text, filename, doc_type, pages)
                new_documents.append(doc_state)
                processing_notes.append(
                    f"'{filename}' (hoja informativa): guardada como fuente prioritaria "
                    f"para investigación."
                )

            else:
                # Other document — store but note it
                new_documents.append(
                    UploadedDocumentState(
                        filename=filename,
                        type=doc_type,
                        extracted_text=extracted_text,
                        pages=pages,
                    )
                )
                processing_notes.append(
                    f"'{filename}': tipo de documento no reconocido; guardado para referencia."
                )

        except Exception as exc:
            logger.error("Error processing file %s: %s", filename, exc, exc_info=True)
            processing_notes.append(
                f"'{filename}': error al procesar — {exc!s}. "
                "Por favor, verifica que el archivo no esté dañado."
            )

    # Merge new data with existing
    updated_documents = existing_documents + new_documents

    # Merge funds: avoid duplicates by fund name (case-insensitive)
    existing_names = {f["nombre"].lower() for f in existing_funds}
    for fund in new_funds:
        if fund["nombre"].lower() not in existing_names:
            existing_funds.append(fund)
            existing_names.add(fund["nombre"].lower())

    # Generate conversational summary via LLM
    if not pending_files:
        # No files to process (edge case)
        reply_text = (
            "Recibí tu mensaje con archivos adjuntos, pero no pude acceder al contenido. "
            "Por favor, intenta enviarlos nuevamente."
        )
    elif processing_notes:
        notes_str = "\n".join(f"- {note}" for note in processing_notes)
        funds_added = len(new_funds)
        portfolio_total = len(existing_funds)

        context = (
            f"Processing results:\n{notes_str}\n\n"
            f"Funds added to portfolio: {funds_added}\n"
            f"Total funds in portfolio now: {portfolio_total}"
        )

        response = llm.invoke([
            SystemMessage(content=_RESPONSE_SYSTEM_PROMPT),
            HumanMessage(content=context),
        ])
        reply_text = str(response.content)
    else:
        reply_text = (
            "Procesé tus documentos pero no encontré información de fondos de inversión. "
            "¿Puedes describirme verbalmente qué fondos tienes?"
        )

    return {
        "uploaded_documents": updated_documents,
        "portfolio_funds": existing_funds,
        "messages": [AIMessage(content=reply_text)],
    }


__all__ = [
    "CLASS_ESTADO_CUENTA",
    "CLASS_HOJA_INFORMATIVA",
    "CLASS_OTHER",
    "DOC_TYPE_IMAGE",
    "DOC_TYPE_PDF_SCANNED",
    "DOC_TYPE_PDF_TEXT",
    "classify_document",
    "detect_document_type",
    "extract_funds_from_statement",
    "extract_text_from_pdf",
    "extract_text_with_vlm",
    "process_docs_node",
    "store_fact_sheet",
]
