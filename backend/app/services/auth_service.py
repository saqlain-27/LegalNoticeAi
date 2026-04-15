from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import hash_password, verify_password, create_access_token, create_refresh_token
from app.models.user import UserModel
from app.schemas.auth import RegisterRequest, LoginRequest


async def register_user(payload: RegisterRequest, db: AsyncIOMotorDatabase) -> UserModel:
    existing = await db["users"].find_one({"email": payload.email})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = UserModel(
        full_name=payload.full_name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
    )

    await db["users"].insert_one(user.model_dump(by_alias=True))
    return user


async def login_user(payload: LoginRequest, db: AsyncIOMotorDatabase) -> tuple[UserModel, str, str]:
    doc = await db["users"].find_one({"email": payload.email})
    if not doc or not verify_password(payload.password, doc["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not doc.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive.",
        )

    user = UserModel(**doc)
    access_token = create_access_token(subject=user.id, extra={"role": user.role})
    refresh_token = create_refresh_token(subject=user.id)

    return user, access_token, refresh_token
