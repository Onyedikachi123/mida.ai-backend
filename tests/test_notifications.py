from httpx import AsyncClient


async def _create_project_with_image(client: AsyncClient, headers: dict) -> str:
    project_resp = await client.post(
        "/api/v1/projects",
        json={
            "name": "Notif Test",
            "client": "Client",
            "type": "wedding",
            "location": "Nowhere",
            "shootDate": "2026-05-01T00:00:00Z",
        },
        headers=headers,
    )
    project = project_resp.json()["data"]

    session_resp = await client.post(
        "/api/v1/imports/sessions", params={"projectId": project["id"]}, headers=headers
    )
    session = session_resp.json()["data"]
    await client.post(
        f"/api/v1/imports/sessions/{session['id']}/files",
        files={"file": ("photo.jpg", b"fake-bytes", "image/jpeg")},
        headers=headers,
    )
    await client.post(f"/api/v1/imports/sessions/{session['id']}/finalize", headers=headers)
    return project["id"]


async def test_ai_complete_notification_emitted_on_culling_job(app_client: AsyncClient, auth_headers: dict):
    await _create_project_with_image(app_client, auth_headers)

    response = await app_client.get("/api/v1/notifications", headers=auth_headers)
    notifications = response.json()["data"]
    ai_complete = [n for n in notifications if n["kind"] == "ai-complete"]
    assert len(ai_complete) == 1
    assert "Notif Test" in ai_complete[0]["body"]
    assert ai_complete[0]["read"] is False
    assert ai_complete[0]["archived"] is False


async def test_mark_read_and_mark_all_read(app_client: AsyncClient, auth_headers: dict):
    await _create_project_with_image(app_client, auth_headers)
    notifications = (await app_client.get("/api/v1/notifications", headers=auth_headers)).json()["data"]
    notification_id = notifications[0]["id"]

    read_resp = await app_client.patch(f"/api/v1/notifications/{notification_id}/read", headers=auth_headers)
    assert read_resp.json()["data"]["read"] is True

    await app_client.post("/api/v1/notifications/mark-all-read", headers=auth_headers)
    all_notifications = (
        await app_client.get("/api/v1/notifications", params={"unreadOnly": True}, headers=auth_headers)
    ).json()["data"]
    assert all_notifications == []


async def test_archive_notification_excluded_by_default(app_client: AsyncClient, auth_headers: dict):
    await _create_project_with_image(app_client, auth_headers)
    notifications = (await app_client.get("/api/v1/notifications", headers=auth_headers)).json()["data"]
    notification_id = notifications[0]["id"]

    archive_resp = await app_client.patch(f"/api/v1/notifications/{notification_id}/archive", headers=auth_headers)
    assert archive_resp.json()["data"]["archived"] is True

    default_list = (await app_client.get("/api/v1/notifications", headers=auth_headers)).json()["data"]
    assert all(n["id"] != notification_id for n in default_list)

    with_archived = (
        await app_client.get("/api/v1/notifications", params={"includeArchived": True}, headers=auth_headers)
    ).json()["data"]
    assert any(n["id"] == notification_id for n in with_archived)
