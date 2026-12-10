import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, model_validator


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
    ai_enabled: bool = True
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
    ai_enabled: bool | None = None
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
    amount: str | None = None
    debit: str | None = None
    credit: str | None = None
    merchant: str | None = None
    note: str | None = None

    @model_validator(mode="after")
    def require_expense_column(self):
        if not (self.amount or self.debit):
            raise ValueError("Укажите колонку суммы или расхода")
        return self


class ImportCommitRequest(BaseModel):
    mapping: ImportMapping
    default_category_id: uuid.UUID | None = None
    auto_categorize: bool = True


class ImportCommitResult(BaseModel):
    imported: int
    skipped: int
    errors: list[str] = Field(default_factory=list)
    auto_categorized: int = 0


class TrackEventProps(BaseModel):
    step: int | None = Field(default=None, ge=1, le=3)
    format: Literal["csv", "xlsx", "pdf"] | None = None
    imported: int | None = Field(default=None, ge=0, le=5000)
    auto_categorized: int | None = Field(default=None, ge=0, le=5000)


class TrackEventRequest(BaseModel):
    event: Literal[
        "app_opened", "onboarding_step_viewed", "import_upload_started",
        "import_commit_success", "insights_page_opened", "profile_opened",
    ]
    props: TrackEventProps = Field(default_factory=TrackEventProps)


class PushKeys(BaseModel):
    p256dh: str = Field(min_length=86, max_length=88, pattern=r"^[A-Za-z0-9_-]+={0,2}$")
    auth: str = Field(min_length=22, max_length=24, pattern=r"^[A-Za-z0-9_-]+={0,2}$")


class PushEndpoint(BaseModel):
    endpoint: str = Field(min_length=1, max_length=1024)


class PushSubscriptionIn(PushEndpoint):
    keys: PushKeys


class CategoryBudgetUpsert(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    period: Literal["month"] = "month"


class CategoryBudgetOut(BaseModel):
    category_id: uuid.UUID
    category_name: str
    amount: float
    period: Literal["month"]
    spent: float
