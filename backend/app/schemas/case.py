from datetime import datetime
from pydantic import BaseModel, field_validator

from app.models.case import NoticeStructured, NextStepsStructured, JurisdictionBlock


class CaseCreateRequest(BaseModel):
    # Issue description
    raw_input: str

    # Sender (user) details
    sender_name: str
    sender_address: str
    sender_phone: str
    sender_email: str

    # Receiver (opposite party) details
    receiver_name: str
    receiver_address: str

    # Location context for accurate next steps
    city: str
    state: str

    @field_validator("raw_input")
    @classmethod
    def input_not_empty(cls, v: str) -> str:
        if len(v.strip()) < 20:
            raise ValueError("Please describe your issue in at least 20 characters.")
        return v.strip()

    @field_validator("sender_name", "sender_address", "sender_phone", "sender_email",
                     "receiver_name", "receiver_address", "city", "state")
    @classmethod
    def not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("This field cannot be empty.")
        return v.strip()


class CaseResponse(BaseModel):
    id: str
    user_id: str
    raw_input: str
    sender_name: str | None
    sender_address: str | None
    sender_phone: str | None
    sender_email: str | None
    receiver_name: str | None
    receiver_address: str | None
    city: str | None
    state: str | None
    category: str | None
    category_reason: str | None
    notice_type: str | None
    rights_explanation: list[str]
    notice: NoticeStructured | None
    next_steps: NextStepsStructured | None
    jurisdiction: JurisdictionBlock | None
    confidence: float | None
    status: str
    created_at: datetime
    updated_at: datetime
