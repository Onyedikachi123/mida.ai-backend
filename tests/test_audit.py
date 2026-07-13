from httpx import AsyncClient


async def test_audit_log_created_on_project_and_preset_mutations(app_client: AsyncClient, auth_headers: dict):
    project_resp = await app_client.post(
        "/api/v1/projects",
        json={
            "name": "Audit Test",
            "client": "Client",
            "type": "wedding",
            "location": "Nowhere",
            "shootDate": "2026-05-01T00:00:00Z",
        },
        headers=auth_headers,
    )
    project_id = project_resp.json()["data"]["id"]

    await app_client.patch(f"/api/v1/projects/{project_id}", json={"name": "Renamed"}, headers=auth_headers)

    preset_resp = await app_client.post(
        "/api/v1/presets",
        json={"name": "Audit Preset", "category": "portrait", "adjustments": {}},
        headers=auth_headers,
    )
    preset_id = preset_resp.json()["data"]["id"]
    await app_client.delete(f"/api/v1/presets/{preset_id}", headers=auth_headers)

    response = await app_client.get("/api/v1/audit-logs", headers=auth_headers)
    assert response.status_code == 200
    logs = response.json()["data"]
    actions = [log["action"] for log in logs]

    assert "project.created" in actions
    assert "project.updated" in actions
    assert "preset.created" in actions
    assert "preset.deleted" in actions

    created_log = next(log for log in logs if log["action"] == "project.created")
    assert created_log["entityType"] == "project"
    assert created_log["entityId"] == project_id
    assert created_log["actorName"]


async def test_audit_logs_filter_by_entity_type(app_client: AsyncClient, auth_headers: dict):
    await app_client.post(
        "/api/v1/projects",
        json={
            "name": "Filter Test",
            "client": "Client",
            "type": "wedding",
            "location": "Nowhere",
            "shootDate": "2026-05-01T00:00:00Z",
        },
        headers=auth_headers,
    )
    await app_client.post(
        "/api/v1/luts", json={"name": "Filter LUT", "intensity": "medium", "mood": "Cool"}, headers=auth_headers
    )

    response = await app_client.get("/api/v1/audit-logs", params={"entityType": "lut"}, headers=auth_headers)
    logs = response.json()["data"]
    assert all(log["entityType"] == "lut" for log in logs)
    assert len(logs) == 1
