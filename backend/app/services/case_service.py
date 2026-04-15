from datetime import datetime, timezone

from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.case import CaseModel, CaseStatus
from app.services.agent_service import run_legal_pipeline


async def create_and_analyze_case(
    user_id: str,
    payload,
    db: AsyncIOMotorDatabase,
) -> CaseModel:
    case = CaseModel(
        user_id=user_id,
        raw_input=payload.raw_input,
        sender_name=payload.sender_name,
        sender_address=payload.sender_address,
        sender_phone=payload.sender_phone,
        sender_email=payload.sender_email,
        receiver_name=payload.receiver_name,
        receiver_address=payload.receiver_address,
        city=payload.city,
        state=payload.state,
        status=CaseStatus.PROCESSING,
    )
    await db["cases"].insert_one(case.model_dump(by_alias=True))

    try:
        result = await run_legal_pipeline(
            issue=payload.raw_input,
            sender_name=payload.sender_name,
            sender_address=payload.sender_address,
            sender_phone=payload.sender_phone,
            sender_email=payload.sender_email,
            receiver_name=payload.receiver_name,
            receiver_address=payload.receiver_address,
            city=payload.city,
            state=payload.state,
        )
        await update_case_result(case.id, db=db, **result)
        case.category = result["category"]
        case.category_reason = result["category_reason"]
        case.notice_type = result["notice_type"]
        case.rights_explanation = result["rights_explanation"]
        case.notice = result["notice"]
        case.next_steps = result["next_steps"]
        case.jurisdiction = result["jurisdiction"]
        case.confidence = result["confidence"]
        case.status = CaseStatus.COMPLETED
    except Exception as e:
        await db["cases"].update_one(
            {"_id": case.id},
            {"$set": {"status": CaseStatus.FAILED, "updated_at": datetime.now(timezone.utc)}},
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI pipeline failed: {str(e)}",
        )

    return case


async def get_cases_by_user(user_id: str, db: AsyncIOMotorDatabase) -> list[CaseModel]:
    cursor = db["cases"].find({"user_id": user_id}).sort("created_at", -1)
    return [CaseModel(**doc) async for doc in cursor]


async def get_case_by_id(case_id: str, user_id: str, db: AsyncIOMotorDatabase) -> CaseModel:
    doc = await db["cases"].find_one({"_id": case_id, "user_id": user_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")
    return CaseModel(**doc)


async def delete_case(case_id: str, user_id: str, db: AsyncIOMotorDatabase) -> None:
    result = await db["cases"].delete_one({"_id": case_id, "user_id": user_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")


async def update_case_result(
    case_id: str,
    category: str,
    category_reason: str,
    notice_type: str,
    rights_explanation: list,
    notice: dict,
    next_steps: dict,
    jurisdiction: dict,
    confidence: float,
    db: AsyncIOMotorDatabase,
) -> None:
    await db["cases"].update_one(
        {"_id": case_id},
        {
            "$set": {
                "category": category,
                "category_reason": category_reason,
                "notice_type": notice_type,
                "rights_explanation": rights_explanation,
                "notice": notice,
                "next_steps": next_steps,
                "jurisdiction": jurisdiction,
                "confidence": confidence,
                "status": CaseStatus.COMPLETED,
                "updated_at": datetime.now(timezone.utc),
            }
        },
    )
