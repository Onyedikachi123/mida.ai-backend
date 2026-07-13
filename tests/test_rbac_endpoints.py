from httpx import AsyncClient


async def _scoped_headers(app_client: AsyncClient, inviter_headers: dict, inviter_studio_id: str, email: str, role: str) -> dict:
    """Invites `email` into the inviter's studio with `role`, registers that
    email as its own account, accepts the invite, then switches into the
    inviter's studio — the only way (per the real invite flow) to get a
    token actually scoped to that studio with that role."""
    await app_client.post("/api/v1/teams/invite", json={"email": email, "role": role}, headers=inviter_headers)
    register_resp = await app_client.post(
        "/api/v1/auth/register",
        json={"fullName": "RBAC Test User", "studioName": f"{email}'s studio", "email": email, "password": "supersecret123"},
    )
    own_token = register_resp.json()["data"]["accessToken"]
    own_headers = {"Authorization": f"Bearer {own_token}"}

    await app_client.post(f"/api/v1/teams/{inviter_studio_id}/accept", headers=own_headers)
    switch_resp = await app_client.post(
        "/api/v1/auth/switch-studio", json={"studioId": inviter_studio_id}, headers=own_headers
    )
    scoped_token = switch_resp.json()["data"]["accessToken"]
    return {"Authorization": f"Bearer {scoped_token}"}


async def test_viewer_is_blocked_from_mutating_endpoints(app_client: AsyncClient, auth_headers: dict, registered_user: dict):
    studio_id = registered_user["studioId"]
    viewer_headers = await _scoped_headers(app_client, auth_headers, studio_id, "viewer-rbac@example.com", "viewer")

    project_resp = await app_client.post(
        "/api/v1/projects",
        json={"name": "Blocked", "client": "X", "type": "wedding", "location": "Nowhere", "shootDate": "2026-05-01T00:00:00Z"},
        headers=viewer_headers,
    )
    assert project_resp.status_code == 403
    assert project_resp.json()["error"]["code"] == "INSUFFICIENT_PERMISSIONS"

    preset_resp = await app_client.post(
        "/api/v1/presets", json={"name": "Blocked", "category": "portrait", "adjustments": {}}, headers=viewer_headers
    )
    assert preset_resp.status_code == 403

    gallery_project = await app_client.post(
        "/api/v1/projects",
        json={"name": "Gallery Owner Project", "client": "X", "type": "wedding", "location": "Nowhere", "shootDate": "2026-05-01T00:00:00Z"},
        headers=auth_headers,
    )
    gallery_project_id = gallery_project.json()["data"]["id"]
    gallery_resp = await app_client.post(
        f"/api/v1/projects/{gallery_project_id}/galleries", json={"title": "Blocked"}, headers=viewer_headers
    )
    assert gallery_resp.status_code == 403

    invite_resp = await app_client.post(
        "/api/v1/teams/invite", json={"email": "another@example.com", "role": "viewer"}, headers=viewer_headers
    )
    assert invite_resp.status_code == 403

    billing_resp = await app_client.post(
        "/api/v1/billing/subscribe", json={"planId": "creator"}, headers=viewer_headers
    )
    assert billing_resp.status_code == 403


async def test_editor_can_create_but_not_delete_project(app_client: AsyncClient, auth_headers: dict, registered_user: dict):
    studio_id = registered_user["studioId"]
    editor_headers = await _scoped_headers(app_client, auth_headers, studio_id, "editor-rbac@example.com", "editor")

    create_resp = await app_client.post(
        "/api/v1/projects",
        json={"name": "Editor Project", "client": "X", "type": "portrait", "location": "Nowhere", "shootDate": "2026-05-01T00:00:00Z"},
        headers=editor_headers,
    )
    assert create_resp.status_code == 201
    project_id = create_resp.json()["data"]["id"]

    delete_resp = await app_client.delete(f"/api/v1/projects/{project_id}", headers=editor_headers)
    assert delete_resp.status_code == 403
    assert delete_resp.json()["error"]["code"] == "INSUFFICIENT_PERMISSIONS"


async def test_admin_can_delete_project(app_client: AsyncClient, auth_headers: dict, registered_user: dict):
    studio_id = registered_user["studioId"]
    admin_headers = await _scoped_headers(app_client, auth_headers, studio_id, "admin-rbac@example.com", "admin")

    create_resp = await app_client.post(
        "/api/v1/projects",
        json={"name": "Admin Project", "client": "X", "type": "event", "location": "Nowhere", "shootDate": "2026-05-01T00:00:00Z"},
        headers=auth_headers,
    )
    project_id = create_resp.json()["data"]["id"]

    delete_resp = await app_client.delete(f"/api/v1/projects/{project_id}", headers=admin_headers)
    assert delete_resp.status_code == 204
