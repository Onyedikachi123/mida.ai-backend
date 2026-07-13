from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import AuthContext, get_current_auth_context, require_role
from app.billing.schemas import InvoiceOut, PlanOut, SubscribeRequest, UsageOut
from app.billing.services import BillingService
from app.common.envelope import PaginationMeta, SuccessEnvelope, success
from app.common.pagination import CursorParams, pagination_params
from app.infrastructure.database import get_db_session
from app.teams.roles import Role

router = APIRouter(prefix="/billing", tags=["billing"])


@router.get("/plans", response_model=SuccessEnvelope[list[PlanOut]], summary="List available plans")
async def list_plans(context: AuthContext = Depends(get_current_auth_context)):
    plans = BillingService.list_plans()
    return success(
        [
            PlanOut(
                id=plan.id,
                name=plan.name,
                monthly_price=plan.monthly_price,
                annual_price=plan.annual_price,
                description=plan.description,
                image_credits=plan.image_credits,
                features=plan.features,
            ).dump()
            for plan in plans
        ]
    )


@router.post("/subscribe", status_code=status.HTTP_201_CREATED, response_model=SuccessEnvelope[InvoiceOut], summary="Change plan (mock Stripe checkout)")
async def subscribe(
    payload: SubscribeRequest,
    context: AuthContext = Depends(require_role(Role.ADMIN)),
    session: AsyncSession = Depends(get_db_session),
):
    invoice = await BillingService(session).subscribe(context.studio_id, context.user.id, payload)
    return success(
        InvoiceOut(id=str(invoice.id), date=invoice.created_at, amount=invoice.amount, status=invoice.status, plan=invoice.plan).dump(),
        message="Subscription updated",
    )


@router.get("/invoices", response_model=SuccessEnvelope[list[InvoiceOut]], summary="List invoices")
async def list_invoices(
    params: CursorParams = Depends(pagination_params),
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    service = BillingService(session)
    page = await service.list_invoices(context.studio_id, cursor=params.cursor, limit=params.limit)
    data = [
        InvoiceOut(id=str(inv.id), date=inv.created_at, amount=inv.amount, status=inv.status, plan=inv.plan).dump()
        for inv in page.items
    ]
    pagination = PaginationMeta(cursor=params.cursor, next_cursor=page.next_cursor, has_more=page.has_more, limit=params.limit)
    return success(data, pagination=pagination)


@router.get("/usage", response_model=SuccessEnvelope[UsageOut], summary="Get plan and image-credit usage")
async def get_usage(
    context: AuthContext = Depends(get_current_auth_context),
    session: AsyncSession = Depends(get_db_session),
):
    studio, images_used_total = await BillingService(session).get_usage(context.studio_id)
    return success(
        UsageOut(
            plan=studio.plan, image_credits_remaining=studio.image_credits_remaining, images_used_total=images_used_total
        ).dump()
    )
