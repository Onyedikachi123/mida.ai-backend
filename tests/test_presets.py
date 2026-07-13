from httpx import AsyncClient


async def _create_preset(client: AsyncClient, headers: dict, **overrides) -> dict:
    payload = {
        "name": "Quiet Portrait",
        "category": "portrait",
        "description": "Neutral skin tones",
        "adjustments": {"exposure": 0.2, "contrast": 10},
        **overrides,
    }
    response = await client.post("/api/v1/presets", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["data"]


async def test_create_and_get_preset(app_client: AsyncClient, auth_headers: dict):
    preset = await _create_preset(app_client, auth_headers)
    assert preset["category"] == "portrait"
    assert preset["adjustments"]["exposure"] == 0.2
    assert preset["adjustments"]["grain"] == 0
    assert preset["usageCount"] == 0
    assert preset["isAiGenerated"] is False

    response = await app_client.get(f"/api/v1/presets/{preset['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["data"]["name"] == "Quiet Portrait"


async def test_list_presets_filters_by_category(app_client: AsyncClient, auth_headers: dict):
    await _create_preset(app_client, auth_headers, name="A", category="film")
    await _create_preset(app_client, auth_headers, name="B", category="editorial")

    response = await app_client.get("/api/v1/presets", params={"category": "film"}, headers=auth_headers)
    data = response.json()["data"]
    assert all(p["category"] == "film" for p in data)
    assert any(p["name"] == "A" for p in data)


async def test_update_and_delete_preset(app_client: AsyncClient, auth_headers: dict):
    preset = await _create_preset(app_client, auth_headers)

    updated = await app_client.patch(
        f"/api/v1/presets/{preset['id']}", json={"name": "Renamed", "adjustments": {"exposure": 0.5}}, headers=auth_headers
    )
    assert updated.json()["data"]["name"] == "Renamed"
    assert updated.json()["data"]["adjustments"]["exposure"] == 0.5

    deleted = await app_client.delete(f"/api/v1/presets/{preset['id']}", headers=auth_headers)
    assert deleted.status_code == 204

    after_delete = await app_client.get(f"/api/v1/presets/{preset['id']}", headers=auth_headers)
    assert after_delete.status_code == 404


async def test_generate_preset_job_completes_and_creates_preset(app_client: AsyncClient, auth_headers: dict):
    response = await app_client.post(
        "/api/v1/presets/generate",
        json={"name": "AI Amber Grade", "category": "wedding", "description": "learned from studio catalog"},
        headers=auth_headers,
    )
    assert response.status_code == 202
    job = response.json()["data"]

    job_resp = await app_client.get(f"/api/v1/ai/jobs/{job['jobId']}", headers=auth_headers)
    job_data = job_resp.json()["data"]
    assert job_data["status"] == "completed"
    preset_id = job_data["result"]["presetId"]

    preset_resp = await app_client.get(f"/api/v1/presets/{preset_id}", headers=auth_headers)
    preset = preset_resp.json()["data"]
    assert preset["name"] == "AI Amber Grade"
    assert preset["isAiGenerated"] is True


async def test_generate_preset_is_deterministic_for_same_name_and_category(app_client: AsyncClient, auth_headers: dict):
    first = await app_client.post(
        "/api/v1/presets/generate", json={"name": "Repeatable Style", "category": "film"}, headers=auth_headers
    )
    second = await app_client.post(
        "/api/v1/presets/generate", json={"name": "Repeatable Style", "category": "film"}, headers=auth_headers
    )

    first_job = (await app_client.get(f"/api/v1/ai/jobs/{first.json()['data']['jobId']}", headers=auth_headers)).json()["data"]
    second_job = (await app_client.get(f"/api/v1/ai/jobs/{second.json()['data']['jobId']}", headers=auth_headers)).json()["data"]

    first_preset = (await app_client.get(f"/api/v1/presets/{first_job['result']['presetId']}", headers=auth_headers)).json()["data"]
    second_preset = (await app_client.get(f"/api/v1/presets/{second_job['result']['presetId']}", headers=auth_headers)).json()["data"]

    assert first_preset["adjustments"] == second_preset["adjustments"]
