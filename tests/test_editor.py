from httpx import AsyncClient


async def _create_project_with_image(client: AsyncClient, headers: dict) -> str:
    project_resp = await client.post(
        "/api/v1/projects",
        json={
            "name": "Ferro Resort Capsule",
            "client": "Ferro",
            "type": "fashion",
            "location": "Milan, Italy",
            "shootDate": "2026-03-01T00:00:00Z",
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
        files={"file": ("look1.jpg", b"fake-bytes", "image/jpeg")},
        headers=headers,
    )
    await client.post(f"/api/v1/imports/sessions/{session['id']}/finalize", headers=headers)

    images_resp = await client.get(f"/api/v1/projects/{project['id']}/images", headers=headers)
    return images_resp.json()["data"][0]["id"]


async def test_get_adjustments_returns_defaults(app_client: AsyncClient, auth_headers: dict):
    image_id = await _create_project_with_image(app_client, auth_headers)

    response = await app_client.get(f"/api/v1/images/{image_id}/adjustments", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["exposure"] == 0
    assert data["sharpening"] == 25
    assert data["noiseReduction"] == 10
    assert data["version"] == 1


async def test_update_adjustments_persists_and_bumps_version(app_client: AsyncClient, auth_headers: dict):
    image_id = await _create_project_with_image(app_client, auth_headers)

    update_resp = await app_client.put(
        f"/api/v1/images/{image_id}/adjustments",
        json={"exposure": 0.4, "contrast": 12, "noiseReduction": 30},
        headers=auth_headers,
    )
    assert update_resp.status_code == 200
    data = update_resp.json()["data"]
    assert data["exposure"] == 0.4
    assert data["contrast"] == 12
    assert data["noiseReduction"] == 30
    assert data["version"] == 2
    # Untouched fields keep their previous values (partial update).
    assert data["sharpening"] == 25

    get_resp = await app_client.get(f"/api/v1/images/{image_id}/adjustments", headers=auth_headers)
    assert get_resp.json()["data"]["exposure"] == 0.4

    image_resp = await app_client.get(f"/api/v1/images/{image_id}", headers=auth_headers)
    assert image_resp.json()["data"]["edited"] is True


async def test_retouch_job_runs_and_creates_non_destructive_layer(app_client: AsyncClient, auth_headers: dict):
    image_id = await _create_project_with_image(app_client, auth_headers)

    start_resp = await app_client.post(
        "/api/v1/ai/retouch/skin-retouch", json={"imageId": image_id}, headers=auth_headers
    )
    assert start_resp.status_code == 202
    job = start_resp.json()["data"]
    assert job["tool"] == "skin-retouch"

    job_resp = await app_client.get(f"/api/v1/ai/jobs/{job['jobId']}", headers=auth_headers)
    job_data = job_resp.json()["data"]
    assert job_data["status"] == "completed"
    assert job_data["result"]["nonDestructive"] is True

    layers_resp = await app_client.get(f"/api/v1/images/{image_id}/retouch-layers", headers=auth_headers)
    layers = layers_resp.json()["data"]
    assert len(layers) == 1
    assert layers[0]["tool"] == "skin-retouch"
    assert layers[0]["applied"] is True

    image_resp = await app_client.get(f"/api/v1/images/{image_id}", headers=auth_headers)
    assert image_resp.json()["data"]["edited"] is True


async def test_invalid_retouch_tool_rejected(app_client: AsyncClient, auth_headers: dict):
    image_id = await _create_project_with_image(app_client, auth_headers)

    response = await app_client.post(
        "/api/v1/ai/retouch/not-a-real-tool", json={"imageId": image_id}, headers=auth_headers
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_RETOUCH_TOOL"
