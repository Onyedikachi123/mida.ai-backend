import uuid

from httpx import AsyncClient

from app.studios.models import Studio


async def test_list_plans(app_client: AsyncClient, auth_headers: dict):
    response = await app_client.get("/api/v1/billing/plans", headers=auth_headers)
    plans = response.json()["data"]
    assert {p["id"] for p in plans} == {"free", "creator", "professional", "studio"}
    studio_plan = next(p for p in plans if p["id"] == "studio")
    assert studio_plan["monthlyPrice"] == 79


async def test_usage_reflects_free_trial_defaults(app_client: AsyncClient, auth_headers: dict):
    response = await app_client.get("/api/v1/billing/usage", headers=auth_headers)
    data = response.json()["data"]
    assert data["plan"] == "free"
    assert data["imageCreditsRemaining"] == 500
    assert data["imagesUsedTotal"] == 0


async def test_subscribe_updates_plan_credits_and_creates_invoice(app_client: AsyncClient, auth_headers: dict):
    response = await app_client.post(
        "/api/v1/billing/subscribe", json={"planId": "creator", "billingCycle": "monthly"}, headers=auth_headers
    )
    assert response.status_code == 201
    invoice = response.json()["data"]
    assert invoice["amount"] == 8
    assert invoice["status"] == "paid"

    usage = (await app_client.get("/api/v1/billing/usage", headers=auth_headers)).json()["data"]
    assert usage["plan"] == "creator"
    assert usage["imageCreditsRemaining"] == 5_000

    invoices = (await app_client.get("/api/v1/billing/invoices", headers=auth_headers)).json()["data"]
    assert any(inv["id"] == invoice["id"] for inv in invoices)

    notifications = (await app_client.get("/api/v1/notifications", headers=auth_headers)).json()["data"]
    assert any(n["kind"] == "billing" for n in notifications)


async def test_subscribe_rejects_unknown_plan(app_client: AsyncClient, auth_headers: dict):
    response = await app_client.post("/api/v1/billing/subscribe", json={"planId": "enterprise"}, headers=auth_headers)
    assert response.status_code == 422


async def test_import_blocked_once_studio_has_no_image_credits(
    app_client: AsyncClient, auth_headers: dict, registered_user: dict, session_factory
):
    project_resp = await app_client.post(
        "/api/v1/projects",
        json={
            "name": "Credit Test",
            "client": "Client",
            "type": "wedding",
            "location": "Nowhere",
            "shootDate": "2026-05-01T00:00:00Z",
        },
        headers=auth_headers,
    )
    project_id = project_resp.json()["data"]["id"]
    studio_id = uuid.UUID(registered_user["studioId"])

    async with session_factory() as session:
        # Drain this studio's trial credits directly to exercise the gate
        # without actually importing 500 images through the API.
        studio = await session.get(Studio, studio_id)
        studio.image_credits_remaining = 0
        await session.commit()

    response = await app_client.post(
        "/api/v1/imports/sessions", params={"projectId": project_id}, headers=auth_headers
    )
    assert response.status_code == 402
    assert response.json()["error"]["code"] == "INSUFFICIENT_IMAGE_CREDITS"
