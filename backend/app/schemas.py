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
    onboarding_completed_at: datetime | None = None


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

class BudgetOut(BaseModel):
    id: uuid.UUID
    period: str
    amount: float
    currency: str
    updated_at: datetime

    model_config = {"from_attributes": True}


class BudgetUpsert(BaseModel):
    amount: float = Field(gt=0)
    currency: str = "RUB"
    period: str = "month"


class GoalOut(BaseModel):
    id: uuid.UUID
    title: str
    target_amount: float
    current_amount: float
    currency: str
    deadline: date | None
    created_at: datetime

    model_config = {"from_attributes": True}


class GoalCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    target_amount: float = Field(gt=0)
    currency: str = "RUB"
    deadline: date | None = None


class OnboardingCompleteOut(BaseModel):
    ok: bool
    completed_at: datetime

class InsightOut(BaseModel):
    id: str
    type: str
    title: str
    description: str
    severity: str  # info | success | warning | danger
    meta: dict = {}

class GoalContribute(BaseModel):
    amount: float = Field(gt=0)

class StreakOut(BaseModel):
    days: int
    last_date: date | None

class ReminderSettingsOut(BaseModel):
    enabled: bool
    hour: int

    model_config = {"from_attributes": True}


class ReminderSettingsUpsert(BaseModel):
    enabled: bool
    hour: int = Field(ge=0, le=23)


class ReminderDueOut(BaseModel):
    due: bool
    reason: str | None = None

class TransactionListOut(BaseModel):
    items: list[TransactionOut]
    total: int
    limit: int
    offset: int


class UserUpdate(BaseModel):
    display_name: str | None = Field(None, max_length=120)


class UserStatsOut(BaseModel):
    member_since: datetime
    transactions_count: int
    avg_check: float
    top_category_name: str | None
    top_category_amount: float | None


class ImportJobOut(BaseModel):
    id: uuid.UUID
    status: str
    original_filename: str
    mime: str
    rows_total: int
    columns: list[str]
    rows_preview: list[dict[str, str]]
    auto_mapping: dict[str, str | None]
    error: str | None = None


class ImportMapping(BaseModel):
    date: str
    amount: str
    merchant: str | None = None
    note: str | None = None


class ImportCommitRequest(BaseModel):
    mapping: ImportMapping
    default_category_id: uuid.UUID | None = None


class ImportCommitResult(BaseModel):
    imported: int
    skipped: int
    errors: list[str] = []


class ImportCommitResult(BaseModel):
    imported: int
    skipped: int
    errors: list[str] = []
    auto_categorized: int = 0