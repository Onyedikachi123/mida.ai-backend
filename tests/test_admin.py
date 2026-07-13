from httpx import AsyncClient


async def test_admin_overview_reports_studio_counts(app_client: AsyncClient, auth_headers: dict):
    await app_client.post(
        "/api/v1/projects",
        json={
            "name": "Admin Test",
            "client": "Client",
            "type": "wedding",
            "location": "Nowhere",
            "shootDate": "2026-05-01T00:00:00Z",
        },
        headers=auth_headers,
    )

    response = await app_client.get("/api/v1/admin/overview", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["plan"] == "free"
    assert data["imageCreditsRemaining"] == 500
    assert data["projectCount"] == 1
    assert data["memberCount"] >= 1
    assert data["storageUsedBytes"] == 12_345
    assert data["storageObjectCount"] == 3


async def test_admin_queue_status_shape(app_client: AsyncClient, auth_headers: dict):
    response = await app_client.get("/api/v1/admin/queue", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert "workers" in data
    assert "totalActiveTasks" in data
    assert isinstance(data["workers"], list)
