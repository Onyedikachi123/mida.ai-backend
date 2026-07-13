from httpx import AsyncClient


async def _create_project_with_image(client: AsyncClient, headers: dict) -> tuple[str, str]:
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
    image_id = images_resp.json()["data"][0]["id"]
    return project["id"], image_id


async def test_batch_apply_preset_marks_images_edited_and_bumps_usage(app_client: AsyncClient, auth_headers: dict):
    project_id, image_id = await _create_project_with_image(app_client, auth_headers)

    preset_resp = await app_client.post(
        "/api/v1/presets",
        json={"name": "Studio Clean", "category": "signature", "adjustments": {}},
        headers=auth_headers,
    )
    preset = preset_resp.json()["data"]

    batch_resp = await app_client.post(
        "/api/v1/batch/apply",
        json={"projectId": project_id, "targetType": "preset", "targetId": preset["id"], "imageIds": [image_id]},
        headers=auth_headers,
    )
    assert batch_resp.status_code == 202
    job_id = batch_resp.json()["data"]["jobId"]

    job_resp = await app_client.get(f"/api/v1/ai/jobs/{job_id}", headers=auth_headers)
    job_data = job_resp.json()["data"]
    assert job_data["status"] == "completed"
    assert job_data["result"]["appliedCount"] == 1
    assert job_data["result"]["targetType"] == "preset"

    image_resp = await app_client.get(f"/api/v1/images/{image_id}", headers=auth_headers)
    assert image_resp.json()["data"]["edited"] is True

    preset_resp = await app_client.get(f"/api/v1/presets/{preset['id']}", headers=auth_headers)
    assert preset_resp.json()["data"]["usageCount"] == 1


async def test_batch_apply_defaults_to_all_project_images_when_none_specified(app_client: AsyncClient, auth_headers: dict):
    project_id, image_id = await _create_project_with_image(app_client, auth_headers)

    action_resp = await app_client.post(
        "/api/v1/actions",
        json={"name": "Editorial B&W Convert", "category": "Effects", "steps": 10},
        headers=auth_headers,
    )
    action = action_resp.json()["data"]

    batch_resp = await app_client.post(
        "/api/v1/batch/apply",
        json={"projectId": project_id, "targetType": "action", "targetId": action["id"]},
        headers=auth_headers,
    )
    job_id = batch_resp.json()["data"]["jobId"]

    job_resp = await app_client.get(f"/api/v1/ai/jobs/{job_id}", headers=auth_headers)
    assert job_resp.json()["data"]["result"]["appliedCount"] == 1

    action_resp = await app_client.get(f"/api/v1/actions/{action['id']}", headers=auth_headers)
    assert action_resp.json()["data"]["runCount"] == 1


async def test_batch_apply_rejects_unknown_target(app_client: AsyncClient, auth_headers: dict):
    project_id, _ = await _create_project_with_image(app_client, auth_headers)

    response = await app_client.post(
        "/api/v1/batch/apply",
        json={
            "projectId": project_id,
            "targetType": "preset",
            "targetId": "00000000-0000-0000-0000-000000000000",
        },
        headers=auth_headers,
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "PRESET_NOT_FOUND"
