from httpx import AsyncClient


async def _create_project(client: AsyncClient, headers: dict) -> dict:
    payload = {
        "name": "Halloran Wedding",
        "client": "Halloran Family",
        "type": "wedding",
        "location": "Lake Como, Italy",
        "shootDate": "2026-06-15T00:00:00Z",
    }
    response = await client.post("/api/v1/projects", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def _import_two_images(client: AsyncClient, headers: dict, project_id: str) -> dict:
    session_resp = await client.post(
        "/api/v1/imports/sessions", params={"projectId": project_id}, headers=headers
    )
    assert session_resp.status_code == 201, session_resp.text
    session = session_resp.json()["data"]

    for name in ("DSC_0001.jpg", "DSC_0002.jpg"):
        # Distinct content per file so checksum-based duplicate detection
        # doesn't (correctly) collapse them into one registered image.
        upload_resp = await client.post(
            f"/api/v1/imports/sessions/{session['id']}/files",
            files={"file": (name, f"fake-bytes-for-test-{name}".encode(), "image/jpeg")},
            headers=headers,
        )
        assert upload_resp.status_code == 201, upload_resp.text

    finalize_resp = await client.post(
        f"/api/v1/imports/sessions/{session['id']}/finalize", headers=headers
    )
    assert finalize_resp.status_code == 200, finalize_resp.text
    return finalize_resp.json()["data"]


async def test_import_pipeline_registers_images_and_runs_culling(app_client: AsyncClient, auth_headers: dict):
    project = await _create_project(app_client, auth_headers)
    finalized = await _import_two_images(app_client, auth_headers, project["id"])
    assert finalized["status"] == "completed"
    assert finalized["registeredCount"] == 2

    project_resp = await app_client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers)
    project_data = project_resp.json()["data"]
    assert project_data["imageCount"] == 2
    assert project_data["status"] == "culling"
    assert project_data["coverImageId"] is not None

    images_resp = await app_client.get(f"/api/v1/projects/{project['id']}/images", headers=auth_headers)
    images = images_resp.json()["data"]
    assert len(images) == 2
    for image in images:
        # Culling ran eagerly (task_always_eager in tests), so scores are populated.
        assert image["aiScore"] is not None
        assert image["confidence"] is not None
        assert image["cullFlag"] == "unflagged"
        assert image["previewUrl"].startswith("https://storage.test/")

    jobs_resp = await app_client.get(
        "/api/v1/ai/jobs", params={"projectId": project["id"]}, headers=auth_headers
    )
    jobs = jobs_resp.json()["data"]
    assert len(jobs) == 1
    assert jobs[0]["status"] == "completed"
    assert jobs[0]["progress"] == 100
    assert jobs[0]["result"]["scored"] == 2


async def test_set_flag_updates_project_pick_count(app_client: AsyncClient, auth_headers: dict):
    project = await _create_project(app_client, auth_headers)
    await _import_two_images(app_client, auth_headers, project["id"])

    images_resp = await app_client.get(f"/api/v1/projects/{project['id']}/images", headers=auth_headers)
    images = images_resp.json()["data"]
    first_image_id = images[0]["id"]

    flag_resp = await app_client.patch(
        f"/api/v1/images/{first_image_id}/flag", json={"flag": "pick"}, headers=auth_headers
    )
    assert flag_resp.status_code == 200
    assert flag_resp.json()["data"]["cullFlag"] == "pick"

    project_resp = await app_client.get(f"/api/v1/projects/{project['id']}", headers=auth_headers)
    assert project_resp.json()["data"]["pickCount"] == 1


async def test_identical_bytes_are_detected_as_duplicates(app_client: AsyncClient, auth_headers: dict):
    project = await _create_project(app_client, auth_headers)
    session_resp = await app_client.post(
        "/api/v1/imports/sessions", params={"projectId": project["id"]}, headers=auth_headers
    )
    session = session_resp.json()["data"]

    for name in ("first.jpg", "second.jpg"):
        await app_client.post(
            f"/api/v1/imports/sessions/{session['id']}/files",
            files={"file": (name, b"identical-content", "image/jpeg")},
            headers=auth_headers,
        )

    finalize_resp = await app_client.post(
        f"/api/v1/imports/sessions/{session['id']}/finalize", headers=auth_headers
    )
    data = finalize_resp.json()["data"]
    assert data["registeredCount"] == 1
    assert data["duplicateCount"] == 1

    # Both uploads become real, reviewable images (frontend's culling UI has a
    # dedicated "duplicate" filter tab) — duplicate detection flags, not drops.
    images_resp = await app_client.get(f"/api/v1/projects/{project['id']}/images", headers=auth_headers)
    images = images_resp.json()["data"]
    assert len(images) == 2
    duplicate_flagged = [img for img in images if img["isDuplicate"]]
    assert len(duplicate_flagged) == 1
    assert duplicate_flagged[0]["duplicateGroupId"] is not None


async def test_get_import_session_status_before_finalize(app_client: AsyncClient, auth_headers: dict):
    project = await _create_project(app_client, auth_headers)
    session_resp = await app_client.post(
        "/api/v1/imports/sessions", params={"projectId": project["id"]}, headers=auth_headers
    )
    session_id = session_resp.json()["data"]["id"]

    await app_client.post(
        f"/api/v1/imports/sessions/{session_id}/files",
        files={"file": ("one.jpg", b"fake-bytes", "image/jpeg")},
        headers=auth_headers,
    )

    status_resp = await app_client.get(f"/api/v1/imports/sessions/{session_id}", headers=auth_headers)
    assert status_resp.status_code == 200
    data = status_resp.json()["data"]
    assert data["status"] == "open"
    assert data["fileCount"] == 1
    assert data["registeredCount"] == 0


async def test_direct_cull_job_and_alias_route(app_client: AsyncClient, auth_headers: dict):
    project = await _create_project(app_client, auth_headers)
    await _import_two_images(app_client, auth_headers, project["id"])
    images_resp = await app_client.get(f"/api/v1/projects/{project['id']}/images", headers=auth_headers)
    image_ids = [img["id"] for img in images_resp.json()["data"]]

    cull_resp = await app_client.post(
        "/api/v1/ai/cull", json={"projectId": project["id"], "imageIds": image_ids}, headers=auth_headers
    )
    assert cull_resp.status_code == 202
    job_id = cull_resp.json()["data"]["jobId"]

    via_ai_jobs = await app_client.get(f"/api/v1/ai/jobs/{job_id}", headers=auth_headers)
    via_alias = await app_client.get(f"/api/v1/jobs/{job_id}", headers=auth_headers)
    assert via_ai_jobs.status_code == 200
    assert via_alias.status_code == 200
    assert via_ai_jobs.json()["data"] == via_alias.json()["data"]
    assert via_alias.json()["data"]["status"] == "completed"


async def test_bulk_flag_reset(app_client: AsyncClient, auth_headers: dict):
    project = await _create_project(app_client, auth_headers)
    await _import_two_images(app_client, auth_headers, project["id"])

    images_resp = await app_client.get(f"/api/v1/projects/{project['id']}/images", headers=auth_headers)
    image_ids = [img["id"] for img in images_resp.json()["data"]]

    bulk_resp = await app_client.post(
        f"/api/v1/projects/{project['id']}/images/bulk-flag",
        json={"imageIds": image_ids, "flag": "reject"},
        headers=auth_headers,
    )
    assert bulk_resp.status_code == 200
    assert bulk_resp.json()["data"]["affected"] == 2

    reset_resp = await app_client.post(
        f"/api/v1/projects/{project['id']}/images/bulk-flag",
        json={"action": "reset"},
        headers=auth_headers,
    )
    assert reset_resp.json()["data"]["affected"] == 2

    images_resp = await app_client.get(f"/api/v1/projects/{project['id']}/images", headers=auth_headers)
    assert all(img["cullFlag"] == "unflagged" for img in images_resp.json()["data"])
