from datetime import datetime, timezone

from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.user import UserModel
from app.schemas.user import UpdateProfileRequest


async def update_user_profile(
    user_id: str,
    payload: UpdateProfileRequest,
    db: AsyncIOMotorDatabase,
) -> UserModel:
    updates = payload.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update.")

    updates["updated_at"] = datetime.now(timezone.utc)
    result = await db["users"].find_one_and_update(
        {"_id": user_id},
        {"$set": updates},
        return_document=True,
    )
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return UserModel(**result)
