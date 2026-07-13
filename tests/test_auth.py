import uuid

from httpx import AsyncClient


async def test_register_creates_studio_with_trial_credits(app_client: AsyncClient):
    email = f"studio-owner-{uuid.uuid4().hex[:8]}@example.com"
    response = await app_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "dami emmanuels",
            "studioName": "Mida Photography",
            "email": email,
            "password": "correct-horse-battery",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["user"]["email"] == email.lower()
    assert data["role"] == "owner"
    assert "accessToken" in data and "refreshToken" in data

    studio_response = await app_client.get(
        "/api/v1/studios/me", headers={"Authorization": f"Bearer {data['accessToken']}"}
    )
    assert studio_response.status_code == 200
    studio = studio_response.json()["data"]
    assert studio["plan"] == "free"
    assert studio["imageCreditsRemaining"] == 500


async def test_register_duplicate_email_conflicts(app_client: AsyncClient):
    email = f"dup-{uuid.uuid4().hex[:8]}@example.com"
    payload = {"fullName": "A", "studioName": "S", "email": email, "password": "supersecret123"}
    first = await app_client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    second = await app_client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409
    body = second.json()
    assert body["success"] is False
    assert body["error"]["code"] == "EMAIL_ALREADY_REGISTERED"


async def test_login_wrong_password_rejected(app_client: AsyncClient):
    email = f"login-{uuid.uuid4().hex[:8]}@example.com"
    await app_client.post(
        "/api/v1/auth/register",
        json={"fullName": "A", "studioName": "S", "email": email, "password": "supersecret123"},
    )
    response = await app_client.post("/api/v1/auth/login", json={"email": email, "password": "wrong-password"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


async def test_refresh_rotates_token_and_old_one_is_dead(app_client: AsyncClient, registered_user: dict):
    refresh_token = registered_user["refreshToken"]
    response = await app_client.post("/api/v1/auth/refresh", json={"refreshToken": refresh_token})
    assert response.status_code == 200
    new_tokens = response.json()["data"]
    assert new_tokens["refreshToken"] != refresh_token

    reuse_response = await app_client.post("/api/v1/auth/refresh", json={"refreshToken": refresh_token})
    assert reuse_response.status_code == 401


async def test_me_requires_bearer_token(app_client: AsyncClient):
    response = await app_client.get("/api/v1/auth/me")
    assert response.status_code == 403 or response.status_code == 401


async def test_me_returns_current_user(app_client: AsyncClient, auth_headers: dict):
    response = await app_client.get("/api/v1/auth/me", headers=auth_headers)
    assert response.status_code == 200
    assert "email" in response.json()["data"]
