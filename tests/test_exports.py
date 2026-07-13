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


async def test_export_job_runs_to_completion_with_download_url(app_client: AsyncClient, auth_headers: dict):
    project_id, image_id = await _create_project_with_image(app_client, auth_headers)

    create_resp = await app_client.post(
        f"/api/v1/projects/{project_id}/exports",
        json={"format": "JPEG", "imageIds": [image_id]},
        headers=auth_headers,
    )
    assert create_resp.status_code == 202
    export = create_resp.json()["data"]
    assert export["imageCount"] == 1

    # The POST response reflects the export row as of dispatch time (before
    # the eager Celery task's own DB session commits its updates); poll a
    # fresh GET for the final state, same pattern as the AI job endpoints.
    get_resp = await app_client.get(f"/api/v1/exports/{export['id']}", headers=auth_headers)
    completed = get_resp.json()["data"]
    assert completed["status"] == "completed"
    assert completed["progress"] == 100
    assert completed["downloadUrl"] is not None

    list_resp = await app_client.get("/api/v1/exports", params={"projectId": project_id}, headers=auth_headers)
    assert any(item["id"] == export["id"] for item in list_resp.json()["data"])


async def test_export_defaults_to_picked_images(app_client: AsyncClient, auth_headers: dict):
    project_id, image_id = await _create_project_with_image(app_client, auth_headers)
    await app_client.patch(f"/api/v1/images/{image_id}/flag", json={"flag": "pick"}, headers=auth_headers)

    create_resp = await app_client.post(
        f"/api/v1/projects/{project_id}/exports", json={"format": "PNG"}, headers=auth_headers
    )
    export = create_resp.json()["data"]
    assert export["imageCount"] == 1
    assert export["format"] == "PNG"
