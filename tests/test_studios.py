from httpx import AsyncClient


async def test_get_current_studio(app_client: AsyncClient, auth_headers: dict, registered_user: dict):
    response = await app_client.get("/api/v1/studios/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["id"] == registered_user["studioId"]
    assert data["plan"] == "free"
    assert data["imageCreditsRemaining"] == 500


async def test_get_current_studio_requires_auth(app_client: AsyncClient):
    response = await app_client.get("/api/v1/studios/me")
    assert response.status_code in (401, 403)
