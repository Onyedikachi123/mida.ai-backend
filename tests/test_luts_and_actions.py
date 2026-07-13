from httpx import AsyncClient


async def test_create_list_update_delete_lut(app_client: AsyncClient, auth_headers: dict):
    create_resp = await app_client.post(
        "/api/v1/luts",
        json={"name": "Midnight Teal", "intensity": "medium", "mood": "Cool & Cinematic"},
        headers=auth_headers,
    )
    assert create_resp.status_code == 201
    lut = create_resp.json()["data"]
    assert lut["fileFormat"] == ".cube"
    assert lut["usageCount"] == 0

    list_resp = await app_client.get("/api/v1/luts", headers=auth_headers)
    assert any(item["id"] == lut["id"] for item in list_resp.json()["data"])

    update_resp = await app_client.patch(
        f"/api/v1/luts/{lut['id']}", json={"intensity": "strong"}, headers=auth_headers
    )
    assert update_resp.json()["data"]["intensity"] == "strong"

    delete_resp = await app_client.delete(f"/api/v1/luts/{lut['id']}", headers=auth_headers)
    assert delete_resp.status_code == 204

    get_resp = await app_client.get(f"/api/v1/luts/{lut['id']}", headers=auth_headers)
    assert get_resp.status_code == 404
    assert get_resp.json()["error"]["code"] == "LUT_NOT_FOUND"


async def test_create_list_update_delete_photoshop_action(app_client: AsyncClient, auth_headers: dict):
    create_resp = await app_client.post(
        "/api/v1/actions",
        json={"name": "Dodge & Burn Portrait", "category": "Retouching", "steps": 18},
        headers=auth_headers,
    )
    assert create_resp.status_code == 201
    action = create_resp.json()["data"]
    assert action["runCount"] == 0

    list_resp = await app_client.get("/api/v1/actions", headers=auth_headers)
    assert any(item["id"] == action["id"] for item in list_resp.json()["data"])

    update_resp = await app_client.patch(
        f"/api/v1/actions/{action['id']}", json={"steps": 24}, headers=auth_headers
    )
    assert update_resp.json()["data"]["steps"] == 24

    delete_resp = await app_client.delete(f"/api/v1/actions/{action['id']}", headers=auth_headers)
    assert delete_resp.status_code == 204

    get_resp = await app_client.get(f"/api/v1/actions/{action['id']}", headers=auth_headers)
    assert get_resp.status_code == 404
    assert get_resp.json()["error"]["code"] == "PHOTOSHOP_ACTION_NOT_FOUND"
