from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated

from bson import ObjectId
from pydantic import BaseModel, Field


class CaseStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class NoticeStructured(BaseModel):
    subject: str | None = None
    date: str | None = None
    body: str | None = None
    demands: list[str] = Field(default_factory=list)
    deadline_days: int | None = None
    legal_references: list[str] = Field(default_factory=list)


class NextStepsStructured(BaseModel):
    authority: str | None = None
    location: str | None = None
    expected_timeline: str | None = None
    procedure: list[str] = Field(default_factory=list)
    documents_required: list[str] = Field(default_factory=list)


class JurisdictionBlock(BaseModel):
    city: str
    state: str


class CaseModel(BaseModel):
    id: Annotated[str, Field(default_factory=lambda: str(ObjectId()), alias="_id")]
    user_id: str
    raw_input: str

    # Party details
    sender_name: str | None = None
    sender_address: str | None = None
    sender_phone: str | None = None
    sender_email: str | None = None
    receiver_name: str | None = None
    receiver_address: str | None = None
    city: str | None = None
    state: str | None = None

    # AI results
    category: str | None = None
    category_reason: str | None = None
    notice_type: str | None = None
    rights_explanation: list[str] = Field(default_factory=list)
    notice: NoticeStructured | None = None
    next_steps: NextStepsStructured | None = None
    jurisdiction: JurisdictionBlock | None = None
    confidence: float | None = None

    status: CaseStatus = CaseStatus.PENDING
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True}
