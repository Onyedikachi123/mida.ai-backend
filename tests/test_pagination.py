from httpx import AsyncClient


def _assert_pages_disjoint(first_page: dict, second_page: dict) -> None:
    first_ids = {item["id"] for item in first_page["data"]}
    second_ids = {item["id"] for item in second_page["data"]}
    assert first_ids.isdisjoint(second_ids)


async def test_presets_list_paginates(app_client: AsyncClient, auth_headers: dict):
    for i in range(5):
        await app_client.post(
            "/api/v1/presets", json={"name": f"Preset {i}", "category": "portrait", "adjustments": {}}, headers=auth_headers
        )

    first = await app_client.get("/api/v1/presets", params={"limit": 2}, headers=auth_headers)
    first_body = first.json()
    assert len(first_body["data"]) == 2
    assert first_body["pagination"]["hasMore"] is True
    next_cursor = first_body["pagination"]["nextCursor"]
    assert next_cursor

    second = await app_client.get("/api/v1/presets", params={"limit": 2, "cursor": next_cursor}, headers=auth_headers)
    _assert_pages_disjoint(first_body, second.json())


async def test_luts_list_paginates(app_client: AsyncClient, auth_headers: dict):
    for i in range(5):
        await app_client.post(
            "/api/v1/luts", json={"name": f"Lut {i}", "intensity": "medium", "mood": "Cool"}, headers=auth_headers
        )

    first = await app_client.get("/api/v1/luts", params={"limit": 2}, headers=auth_headers)
    first_body = first.json()
    assert len(first_body["data"]) == 2
    assert first_body["pagination"]["hasMore"] is True
    next_cursor = first_body["pagination"]["nextCursor"]

    second = await app_client.get("/api/v1/luts", params={"limit": 2, "cursor": next_cursor}, headers=auth_headers)
    _assert_pages_disjoint(first_body, second.json())


async def test_actions_list_paginates(app_client: AsyncClient, auth_headers: dict):
    for i in range(5):
        await app_client.post(
            "/api/v1/actions", json={"name": f"Action {i}", "category": "Retouching", "steps": 10}, headers=auth_headers
        )

    first = await app_client.get("/api/v1/actions", params={"limit": 2}, headers=auth_headers)
    first_body = first.json()
    assert len(first_body["data"]) == 2
    assert first_body["pagination"]["hasMore"] is True
    next_cursor = first_body["pagination"]["nextCursor"]

    second = await app_client.get("/api/v1/actions", params={"limit": 2, "cursor": next_cursor}, headers=auth_headers)
    _assert_pages_disjoint(first_body, second.json())


async def test_invoices_list_paginates(app_client: AsyncClient, auth_headers: dict):
    for plan_id in ("creator", "professional", "studio"):
        await app_client.post("/api/v1/billing/subscribe", json={"planId": plan_id}, headers=auth_headers)

    first = await app_client.get("/api/v1/billing/invoices", params={"limit": 2}, headers=auth_headers)
    first_body = first.json()
    assert len(first_body["data"]) == 2
    assert first_body["pagination"]["hasMore"] is True
    next_cursor = first_body["pagination"]["nextCursor"]

    second = await app_client.get("/api/v1/billing/invoices", params={"limit": 2, "cursor": next_cursor}, headers=auth_headers)
    _assert_pages_disjoint(first_body, second.json())


async def test_audit_logs_list_paginates(app_client: AsyncClient, auth_headers: dict):
    for i in range(5):
        await app_client.post(
            "/api/v1/projects",
            json={"name": f"Audit Page {i}", "client": "X", "type": "event", "location": "Nowhere", "shootDate": "2026-05-01T00:00:00Z"},
            headers=auth_headers,
        )

    first = await app_client.get("/api/v1/audit-logs", params={"limit": 2}, headers=auth_headers)
    first_body = first.json()
    assert len(first_body["data"]) == 2
    assert first_body["pagination"]["hasMore"] is True
    next_cursor = first_body["pagination"]["nextCursor"]

    second = await app_client.get("/api/v1/audit-logs", params={"limit": 2, "cursor": next_cursor}, headers=auth_headers)
    _assert_pages_disjoint(first_body, second.json())


async def test_notifications_list_paginates(app_client: AsyncClient, auth_headers: dict):
    for i in range(3):
        project_resp = await app_client.post(
            "/api/v1/projects",
            json={"name": f"Notif Page {i}", "client": "X", "type": "portrait", "location": "Nowhere", "shootDate": "2026-05-01T00:00:00Z"},
            headers=auth_headers,
        )
        project_id = project_resp.json()["data"]["id"]
        session_resp = await app_client.post(
            "/api/v1/imports/sessions", params={"projectId": project_id}, headers=auth_headers
        )
        session_id = session_resp.json()["data"]["id"]
        await app_client.post(
            f"/api/v1/imports/sessions/{session_id}/files",
            files={"file": (f"photo-{i}.jpg", f"bytes-{i}".encode(), "image/jpeg")},
            headers=auth_headers,
        )
        await app_client.post(f"/api/v1/imports/sessions/{session_id}/finalize", headers=auth_headers)

    first = await app_client.get("/api/v1/notifications", params={"limit": 2}, headers=auth_headers)
    first_body = first.json()
    assert len(first_body["data"]) == 2
    assert first_body["pagination"]["hasMore"] is True
    next_cursor = first_body["pagination"]["nextCursor"]

    second = await app_client.get("/api/v1/notifications", params={"limit": 2, "cursor": next_cursor}, headers=auth_headers)
    _assert_pages_disjoint(first_body, second.json())


async def test_ai_jobs_list_paginates(app_client: AsyncClient, auth_headers: dict):
    for i in range(3):
        project_resp = await app_client.post(
            "/api/v1/projects",
            json={"name": f"Jobs Page {i}", "client": "X", "type": "content", "location": "Nowhere", "shootDate": "2026-05-01T00:00:00Z"},
            headers=auth_headers,
        )
        project_id = project_resp.json()["data"]["id"]
        session_resp = await app_client.post(
            "/api/v1/imports/sessions", params={"projectId": project_id}, headers=auth_headers
        )
        session_id = session_resp.json()["data"]["id"]
        await app_client.post(
            f"/api/v1/imports/sessions/{session_id}/files",
            files={"file": (f"photo-{i}.jpg", f"bytes-{i}".encode(), "image/jpeg")},
            headers=auth_headers,
        )
        await app_client.post(f"/api/v1/imports/sessions/{session_id}/finalize", headers=auth_headers)

    first = await app_client.get("/api/v1/ai/jobs", params={"limit": 2}, headers=auth_headers)
    first_body = first.json()
    assert len(first_body["data"]) == 2
    assert first_body["pagination"]["hasMore"] is True
    next_cursor = first_body["pagination"]["nextCursor"]

    second = await app_client.get("/api/v1/ai/jobs", params={"limit": 2, "cursor": next_cursor}, headers=auth_headers)
    _assert_pages_disjoint(first_body, second.json())
