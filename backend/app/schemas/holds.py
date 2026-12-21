import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class HoldCreate(BaseModel):
    slot_id: uuid.UUID
    quantity: int = Field(default=1, ge=1, le=10)


class HoldOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slot_id: uuid.UUID
    quantity: int
    status: str
    expires_at: datetime
