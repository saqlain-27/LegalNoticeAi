from fastapi import Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.dependencies import get_current_active_user
from app.db.mongodb import get_db
from app.schemas.user import UserResponse, UpdateProfileRequest
from app.services.user_service import update_user_profile


async def get_me(
    current_user: dict = Depends(get_current_active_user),
) -> UserResponse:
    return UserResponse(
        id=current_user["_id"],
        full_name=current_user["full_name"],
        email=current_user["email"],
        role=current_user["role"],
        is_active=current_user["is_active"],
        created_at=current_user["created_at"],
    )


async def update_me(
    payload: UpdateProfileRequest,
    current_user: dict = Depends(get_current_active_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> UserResponse:
    user = await update_user_profile(current_user["_id"], payload, db)
    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
    )
