from datetime import datetime
from typing import Literal

from app.billing.models import InvoiceStatus
from app.common.schema_utils import CamelModel, UUIDStr


class PlanOut(CamelModel):
    id: str
    name: str
    monthly_price: float
    annual_price: float
    description: str
    image_credits: str
    features: list[str]


class InvoiceOut(CamelModel):
    id: UUIDStr
    date: datetime
    amount: float
    status: InvoiceStatus
    plan: str


class SubscribeRequest(CamelModel):
    plan_id: Literal["free", "creator", "professional", "studio"]
    billing_cycle: Literal["monthly", "annual"] = "monthly"


class UsageOut(CamelModel):
    plan: str
    image_credits_remaining: int
    images_used_total: int
