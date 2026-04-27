import time
from collections import defaultdict

from fastapi import Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from motor.motor_asyncio import AsyncIOMotorDatabase
import io

from app.core.dependencies import get_current_active_user
from app.db.mongodb import get_db
from app.schemas.case import CaseCreateRequest, CaseResponse
from app.services.case_service import create_and_analyze_case, get_cases_by_user, get_case_by_id, delete_case
from app.services.pdf_service import generate_legal_notice_pdf

# ---------------------------------------------------------------------------
# Simple in-process rate limiter: max 5 analyze calls per user per 60 seconds
# ---------------------------------------------------------------------------
_RATE_LIMIT_MAX = 5
_RATE_LIMIT_WINDOW = 60  # seconds
_user_call_times: dict[str, list[float]] = defaultdict(list)


def _check_rate_limit(user_id: str) -> None:
    now = time.monotonic()
    window_start = now - _RATE_LIMIT_WINDOW
    calls = _user_call_times[user_id]
    # Drop timestamps outside the window
    _user_call_times[user_id] = [t for t in calls if t > window_start]
    if len(_user_call_times[user_id]) >= _RATE_LIMIT_MAX:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Max {_RATE_LIMIT_MAX} analyses per minute.",
        )
    _user_call_times[user_id].append(now)


def _serialize(case) -> CaseResponse:
    return CaseResponse(
        id=case.id,
        user_id=case.user_id,
        raw_input=case.raw_input,
        sender_name=case.sender_name,
        sender_address=case.sender_address,
        sender_phone=case.sender_phone,
        sender_email=case.sender_email,
        receiver_name=case.receiver_name,
        receiver_address=case.receiver_address,
        city=case.city,
        state=case.state,
        category=case.category,
        category_reason=case.category_reason,
        notice_type=case.notice_type,
        rights_explanation=case.rights_explanation,
        notice=case.notice,
        next_steps=case.next_steps,
        jurisdiction=case.jurisdiction,
        confidence=case.confidence,
        status=case.status,
        created_at=case.created_at,
        updated_at=case.updated_at,
    )


async def analyze_case(
    payload: CaseCreateRequest,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CaseResponse:
    _check_rate_limit(current_user["_id"])
    case = await create_and_analyze_case(current_user["_id"], payload, db)
    return _serialize(case)


async def list_cases(
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> list[CaseResponse]:
    cases = await get_cases_by_user(current_user["_id"], db)
    return [_serialize(c) for c in cases]


async def get_case(
    case_id: str,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> CaseResponse:
    case = await get_case_by_id(case_id, current_user["_id"], db)
    return _serialize(case)


async def remove_case(
    case_id: str,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> dict:
    await delete_case(case_id, current_user["_id"], db)
    return {"message": "Case deleted successfully."}


async def download_notice_pdf(
    case_id: str,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> StreamingResponse:
    case = await get_case_by_id(case_id, current_user["_id"], db)

    if case.status != "completed" or not case.notice:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Case is not completed or notice is not available.",
        )

    pdf_bytes = generate_legal_notice_pdf(case)
    filename = f"legal_notice_{case.notice_type or case_id}.pdf"

    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
