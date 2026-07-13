from httpx import AsyncClient


async def _create_project(http_client: AsyncClient, headers: dict, **overrides) -> dict:
    payload = {
        "name": "Reyes Wedding",
        "client": "Reyes Family",
        "type": "wedding",
        "location": "Big Sur, CA",
        "shootDate": "2026-05-01T00:00:00Z",
        **overrides,
    }
    response = await http_client.post("/api/v1/projects", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def test_create_and_get_project(app_client: AsyncClient, auth_headers: dict):
    project = await _create_project(app_client, auth_headers)
    assert project["status"] == "importing"
    assert project["imageCount"] == 0
    assert project["pickCount"] == 0

    response = await app_client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["data"]["name"] == "Reyes Wedding"


async def test_get_missing_project_returns_envelope_error(app_client: AsyncClient, auth_headers: dict):
    response = await app_client.get(
        "/api/v1/projects/00000000-0000-0000-0000-000000000000", headers=auth_headers
    )
    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "PROJECT_NOT_FOUND"


async def test_list_projects_filters_by_status_and_search(app_client: AsyncClient, auth_headers: dict):
    await _create_project(app_client, auth_headers, name="Alpha Wedding", client="Alpha", type="wedding")
    portrait = await _create_project(app_client, auth_headers, name="Beta Portrait", client="Beta", type="portrait")

    await app_client.patch(
        f"/api/v1/projects/{portrait['id']}", json={"status": "editing"}, headers=auth_headers
    )

    response = await app_client.get("/api/v1/projects", params={"type": "portrait"}, headers=auth_headers)
    data = response.json()["data"]
    assert all(p["type"] == "portrait" for p in data)
    assert any(p["id"] == portrait["id"] for p in data)

    response = await app_client.get("/api/v1/projects", params={"q": "Alpha"}, headers=auth_headers)
    data = response.json()["data"]
    assert len(data) == 1
    assert data[0]["name"] == "Alpha Wedding"

    response = await app_client.get("/api/v1/projects", params={"status": "editing"}, headers=auth_headers)
    data = response.json()["data"]
    assert all(p["status"] == "editing" for p in data)


async def test_list_projects_pagination(app_client: AsyncClient, auth_headers: dict):
    for i in range(5):
        await _create_project(app_client, auth_headers, name=f"Project {i}", client=f"Client {i}")

    first_page = await app_client.get("/api/v1/projects", params={"limit": 2}, headers=auth_headers)
    body = first_page.json()
    assert len(body["data"]) == 2
    assert body["pagination"]["hasMore"] is True
    next_cursor = body["pagination"]["nextCursor"]
    assert next_cursor

    second_page = await app_client.get(
        "/api/v1/projects", params={"limit": 2, "cursor": next_cursor}, headers=auth_headers
    )
    second_body = second_page.json()
    first_ids = {p["id"] for p in body["data"]}
    second_ids = {p["id"] for p in second_body["data"]}
    assert first_ids.isdisjoint(second_ids)


async def test_update_and_delete_project(app_client: AsyncClient, auth_headers: dict):
    project = await _create_project(app_client, auth_headers)

    updated = await app_client.patch(
        f"/api/v1/projects/{project['id']}", json={"name": "Renamed"}, headers=auth_headers
    )
    assert updated.json()["data"]["name"] == "Renamed"

    deleted = await app_client.delete(f"/api/v1/projects/{project['id']}", headers=auth_headers)
    assert deleted.status_code == 204

    after_delete = await app_client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers)
    assert after_delete.status_code == 404


async def test_projects_are_scoped_per_studio(app_client: AsyncClient, auth_headers: dict, registered_user: dict):
    project = await _create_project(app_client, auth_headers)

    other_register = await app_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Other Owner",
            "studioName": "Other Studio",
            "email": "other-studio-owner@example.com",
            "password": "supersecret123",
        },
    )
    other_headers = {"Authorization": f"Bearer {other_register.json()['data']['accessToken']}"}

    response = await app_client.get(f"/api/v1/projects/{project['id']}", headers=other_headers)
    assert response.status_code == 404
