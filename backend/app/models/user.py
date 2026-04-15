from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated

from bson import ObjectId
from pydantic import BaseModel, EmailStr, Field


class UserRole(StrEnum):
    USER = "user"
    ADMIN = "admin"


class UserModel(BaseModel):
    id: Annotated[str, Field(default_factory=lambda: str(ObjectId()), alias="_id")]
    full_name: str
    email: EmailStr
    hashed_password: str
    role: UserRole = UserRole.USER
    is_active: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True}
