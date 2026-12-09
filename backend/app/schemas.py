import uuid
from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field


class MagicLinkRequest(BaseModel):
    email: EmailStr


class MagicLinkResponse(BaseModel):
    ok: bool
    dev_token: str | None = None  # только в dev


class ConsumeRequest(BaseModel):
    token: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: uuid.UUID
    email: EmailStr
    display_name: str | None
    features: list[str]


class CategoryOut(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    icon: str
    color: str
    is_default: bool

    model_config = {"from_attributes": True}


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    icon: str = "circle"
    color: str = "#6B6862"


class TransactionCreate(BaseModel):
    amount: float = Field(gt=0)
    currency: str = "RUB"
    category_id: uuid.UUID | None = None
    spent_on: date
    merchant: str | None = None
    note: str | None = None


class TransactionOut(BaseModel):
    id: uuid.UUID
    amount: float
    currency: str
    category_id: uuid.UUID | None
    spent_on: date
    merchant: str | None
    note: str | None
    source: str
    created_at: datetime

    model_config = {"from_attributes": True}