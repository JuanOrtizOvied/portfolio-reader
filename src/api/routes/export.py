"""Export endpoint.

GET /api/v1/chat/{session_id}/export — download the fund analysis as an Excel file.

Task 5.3: Looks up fund_analyses from the in-memory session store, generates
an Excel workbook via the excel_export service, and returns it as a
StreamingResponse with the correct Content-Disposition header.
"""

from __future__ import annotations

import io

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

from src.api.services.excel_export import generate_excel

router = APIRouter(tags=["export"])


def _get_sessions() -> dict:
    """Import the live session store from the chat module.

    Using a lazy import avoids circular dependency at module load time.
    """
    from src.api.routes.chat import _sessions  # noqa: PLC0415

    return _sessions


@router.get(
    "/chat/{session_id}/export",
    summary="Export fund analysis to Excel",
    response_class=StreamingResponse,
)
async def export_excel(session_id: str) -> StreamingResponse:
    """Download the investigation results for a session as an Excel file.

    Returns:
        A downloadable .xlsx file with one sheet per fund and a summary sheet.

    Raises:
        404 if the session does not exist.
        422 if investigation has not been completed for this session.
    """
    sessions = _get_sessions()

    if session_id not in sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' not found.",
        )

    session = sessions[session_id]
    analyses = session.get("fund_analyses", [])

    if not analyses:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "No fund analysis available for this session. "
                "Please confirm your portfolio and wait for the investigation to complete."
            ),
        )

    excel_bytes = generate_excel(analyses)

    filename = f"portfolio-analysis-{session_id[:8]}.xlsx"
    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"',
    }

    return StreamingResponse(
        content=io.BytesIO(excel_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )


__all__ = ["router"]
