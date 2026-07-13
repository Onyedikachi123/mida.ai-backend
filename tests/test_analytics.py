from httpx import AsyncClient


async def _create_project_with_image(client: AsyncClient, headers: dict) -> tuple[str, str]:
    project_resp = await client.post(
        "/api/v1/projects",
        json={
            "name": "Analytics Test",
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

    images_resp = await client.get(f"/api/v1/projects/{project['id']}/images", headers=headers)
    return project["id"], images_resp.json()["data"][0]["id"]


async def test_ai_activity_includes_culling_and_export_entries(app_client: AsyncClient, auth_headers: dict):
    project_id, image_id = await _create_project_with_image(app_client, auth_headers)
    await app_client.post(
        f"/api/v1/projects/{project_id}/exports", json={"format": "JPEG", "imageIds": [image_id]}, headers=auth_headers
    )

    response = await app_client.get("/api/v1/analytics/ai-activity", headers=auth_headers)
    entries = response.json()["data"]

    culling_entries = [e for e in entries if e["action"] == "AI Culling"]
    export_entries = [e for e in entries if e["action"] == "Batch Export"]
    assert len(culling_entries) == 1
    assert culling_entries[0]["status"] == "completed"
    assert culling_entries[0]["projectId"] == project_id
    assert len(export_entries) == 1
    assert export_entries[0]["imageCount"] == 1


async def test_analytics_overview_counts(app_client: AsyncClient, auth_headers: dict):
    await _create_project_with_image(app_client, auth_headers)

    response = await app_client.get("/api/v1/analytics/overview", headers=auth_headers)
    data = response.json()["data"]
    assert data["totalProjects"] == 1
    assert data["totalImages"] == 1
    assert data["jobsCompletedLast30Days"] >= 1
    assert len(data["dailyJobCounts"]) == 15
    assert sum(d["count"] for d in data["dailyJobCounts"]) >= 1
