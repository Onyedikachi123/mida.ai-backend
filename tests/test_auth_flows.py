import uuid

from httpx import AsyncClient
from sqlalchemy import select

from app.auth.models import EmailVerificationToken, PasswordResetToken


async def test_oauth_login_creates_new_user_and_studio(app_client: AsyncClient):
    response = await app_client.post(
        "/api/v1/auth/oauth/google",
        json={"fullName": "OAuth Person", "email": "oauth-new@example.com", "studioName": "OAuth Studio"},
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["role"] == "owner"
    assert data["user"]["email"] == "oauth-new@example.com"


async def test_oauth_login_existing_user_reuses_account(app_client: AsyncClient):
    first = await app_client.post(
        "/api/v1/auth/oauth/google", json={"fullName": "Repeat Person", "email": "oauth-repeat@example.com"}
    )
    second = await app_client.post(
        "/api/v1/auth/oauth/google", json={"fullName": "Repeat Person", "email": "oauth-repeat@example.com"}
    )
    assert first.json()["data"]["studioId"] == second.json()["data"]["studioId"]
    assert first.json()["data"]["user"]["id"] == second.json()["data"]["user"]["id"]


async def test_logout_revokes_refresh_token(app_client: AsyncClient, registered_user: dict):
    refresh_token = registered_user["refreshToken"]

    logout_resp = await app_client.post("/api/v1/auth/logout", json={"refreshToken": refresh_token})
    assert logout_resp.status_code == 204

    refresh_resp = await app_client.post("/api/v1/auth/refresh", json={"refreshToken": refresh_token})
    assert refresh_resp.status_code == 401


async def test_password_reset_flow(app_client: AsyncClient, session_factory):
    register_resp = await app_client.post(
        "/api/v1/auth/register",
        json={"fullName": "Reset Person", "studioName": "Reset Studio", "email": "reset-me@example.com", "password": "old-password-123"},
    )
    assert register_resp.status_code == 201

    await app_client.post("/api/v1/auth/password-reset/request", json={"email": "reset-me@example.com"})

    async with session_factory() as session:
        token_row = (await session.execute(select(PasswordResetToken))).scalars().first()
        assert token_row is not None
        token = token_row.token

    confirm_resp = await app_client.post(
        "/api/v1/auth/password-reset/confirm", json={"token": token, "newPassword": "new-password-456"}
    )
    assert confirm_resp.status_code == 200

    old_login = await app_client.post("/api/v1/auth/login", json={"email": "reset-me@example.com", "password": "old-password-123"})
    assert old_login.status_code == 401

    new_login = await app_client.post("/api/v1/auth/login", json={"email": "reset-me@example.com", "password": "new-password-456"})
    assert new_login.status_code == 200


async def test_password_reset_request_for_unknown_email_does_not_error(app_client: AsyncClient):
    response = await app_client.post("/api/v1/auth/password-reset/request", json={"email": "nobody@example.com"})
    assert response.status_code == 200


async def test_email_verification_confirm(app_client: AsyncClient, session_factory):
    register_resp = await app_client.post(
        "/api/v1/auth/register",
        json={"fullName": "Verify Person", "studioName": "Verify Studio", "email": "verify-me@example.com", "password": "supersecret123"},
    )
    token_data = register_resp.json()["data"]
    headers = {"Authorization": f"Bearer {token_data['accessToken']}"}

    before = await app_client.get("/api/v1/auth/me", headers=headers)
    assert before.json()["data"]["isVerified"] is False

    async with session_factory() as session:
        token_row = (await session.execute(select(EmailVerificationToken))).scalars().first()
        assert token_row is not None
        token = token_row.token

    confirm_resp = await app_client.post("/api/v1/auth/verify-email/confirm", json={"token": token})
    assert confirm_resp.status_code == 200

    after = await app_client.get("/api/v1/auth/me", headers=headers)
    assert after.json()["data"]["isVerified"] is True


async def test_list_studios_and_switch_studio(app_client: AsyncClient, auth_headers: dict, registered_user: dict):
    invite_email = "switcher@example.com"
    await app_client.post("/api/v1/teams/invite", json={"email": invite_email, "role": "editor"}, headers=auth_headers)

    invited_register = await app_client.post(
        "/api/v1/auth/register",
        json={"fullName": "Switcher", "studioName": "Switcher's Own Studio", "email": invite_email, "password": "supersecret123"},
    )
    invited_token = invited_register.json()["data"]["accessToken"]
    invited_headers = {"Authorization": f"Bearer {invited_token}"}
    own_studio_id = invited_register.json()["data"]["studioId"]
    inviter_studio_id = registered_user["studioId"]

    await app_client.post(f"/api/v1/teams/{inviter_studio_id}/accept", headers=invited_headers)

    studios_resp = await app_client.get("/api/v1/auth/studios", headers=invited_headers)
    studio_ids = {s["studioId"] for s in studios_resp.json()["data"]}
    assert studio_ids == {own_studio_id, inviter_studio_id}

    switch_resp = await app_client.post(
        "/api/v1/auth/switch-studio", json={"studioId": inviter_studio_id}, headers=invited_headers
    )
    assert switch_resp.status_code == 200
    switched = switch_resp.json()["data"]
    assert switched["studioId"] == inviter_studio_id
    assert switched["role"] == "editor"

    new_headers = {"Authorization": f"Bearer {switched['accessToken']}"}
    me_resp = await app_client.get("/api/v1/auth/me", headers=new_headers)
    assert me_resp.json()["data"]["studioId"] == inviter_studio_id
    assert me_resp.json()["data"]["role"] == "editor"


async def test_switch_studio_rejects_non_member(app_client: AsyncClient, auth_headers: dict):
    response = await app_client.post(
        "/api/v1/auth/switch-studio", json={"studioId": str(uuid.uuid4())}, headers=auth_headers
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_A_STUDIO_MEMBER"
