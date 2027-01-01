from typing import Optional, Literal
from pydantic import BaseModel, Field


TransactionType = Literal["expense", "income", "savings"]


class TransactionCreate(BaseModel):
    amount: float = Field(gt=0)
    type: TransactionType = "expense"
    category_id: int
    date: str  # YYYY-MM-DD
    note: Optional[str] = ""
    payment_method: Optional[str] = "UPI"


class TransactionUpdate(BaseModel):
    amount: Optional[float] = Field(default=None, gt=0)
    type: Optional[TransactionType] = None
    category_id: Optional[int] = None
    date: Optional[str] = None
    note: Optional[str] = None
    payment_method: Optional[str] = None


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    color: str = "#6366f1"
    type: TransactionType = "expense"
    monthly_budget: float = Field(default=0, ge=0)


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    color: Optional[str] = None
    monthly_budget: Optional[float] = Field(default=None, ge=0)


class GoalCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    target_amount: float = Field(gt=0)
    current_amount: float = Field(default=0, ge=0)
    target_date: str  # YYYY-MM-DD
    color: Optional[str] = "#10b981"


class GoalUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    target_amount: Optional[float] = Field(default=None, gt=0)
    target_date: Optional[str] = None
    color: Optional[str] = None


class GoalContributionCreate(BaseModel):
    amount: float = Field(gt=0)
    date: str  # YYYY-MM-DD
    note: Optional[str] = ""


class SettingsUpdate(BaseModel):
    currency_code: Optional[str] = None
    currency_symbol: Optional[str] = None
    monthly_income_target: Optional[float] = Field(default=None, ge=0)
    theme: Optional[Literal["light", "dark"]] = None
    llm_provider: Optional[Literal["gemini", "groq", "openrouter", "openai", "custom"]] = None
    llm_model: Optional[str] = None
    llm_base_url: Optional[str] = None
    llm_api_key: Optional[str] = None
