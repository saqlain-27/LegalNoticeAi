from fastapi import Depends, Response
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import set_auth_cookies, clear_auth_cookies
from app.db.mongodb import get_db
from app.schemas.auth import RegisterRequest, LoginRequest, AuthResponse
from app.services.auth_service import register_user, login_user


async def register(
    payload: RegisterRequest,
    response: Response,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AuthResponse:
    user = await register_user(payload, db)
    return AuthResponse(
        message="Registration successful.",
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
    )


async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AuthResponse:
    user, access_token, refresh_token = await login_user(payload, db)
    set_auth_cookies(response, access_token, refresh_token)
    return AuthResponse(
        message="Login successful.",
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
    )


async def logout(response: Response) -> dict:
    clear_auth_cookies(response)
    return {"message": "Logged out successfully."}
