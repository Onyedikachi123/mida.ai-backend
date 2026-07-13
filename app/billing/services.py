import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.services import AuditService
from app.billing.catalog import PLANS, PLANS_BY_ID
from app.billing.exceptions import PlanNotFoundError
from app.billing.models import Invoice, InvoiceStatus
from app.billing.repositories import InvoiceRepository
from app.billing.schemas import SubscribeRequest
from app.common.pagination import Page
from app.images.models import Image
from app.notifications.models import NotificationKind
from app.notifications.services import NotificationService
from app.studios.exceptions import StudioNotFoundError
from app.studios.models import Studio
from app.studios.repositories import StudioRepository


class BillingService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.invoices = InvoiceRepository(session)
        self.studios = StudioRepository(session)

    @staticmethod
    def list_plans() -> list:
        return PLANS

    async def get_studio(self, studio_id: uuid.UUID) -> Studio:
        studio = await self.studios.get_by_id(studio_id)
        if studio is None:
            raise StudioNotFoundError()
        return studio

    async def subscribe(self, studio_id: uuid.UUID, actor_user_id: uuid.UUID, payload: SubscribeRequest) -> Invoice:
        plan = PLANS_BY_ID.get(payload.plan_id)
        if plan is None:
            raise PlanNotFoundError()

        studio = await self.get_studio(studio_id)
        studio.plan = plan.id
        studio.image_credits_remaining = plan.image_credit_allowance

        price = plan.annual_price if payload.billing_cycle == "annual" else plan.monthly_price
        plan_label = f"{plan.name} ({payload.billing_cycle})"
        invoice = Invoice(studio_id=studio_id, amount=price, status=InvoiceStatus.PAID, plan=plan_label)
        await self.invoices.add(invoice)
        await self.session.commit()

        await NotificationService(self.session).notify(
            studio_id, NotificationKind.BILLING, "Invoice paid", f"Your {plan_label} plan invoice was paid successfully."
        )
        await AuditService(self.session).log(
            studio_id, actor_user_id, "billing.subscribed", "studio", studio_id, metadata={"planId": plan.id}
        )
        return invoice

    async def list_invoices(self, studio_id: uuid.UUID, *, cursor: str | None, limit: int) -> Page:
        return await self.invoices.list_invoices(studio_id, cursor=cursor, limit=limit)

    async def get_usage(self, studio_id: uuid.UUID) -> tuple[Studio, int]:
        studio = await self.get_studio(studio_id)
        result = await self.session.execute(select(func.count(Image.id)).where(Image.studio_id == studio_id))
        images_used_total = result.scalar_one()
        return studio, images_used_total
