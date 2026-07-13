from httpx import AsyncClient


async def _create_project_with_image(client: AsyncClient, headers: dict) -> tuple[str, str]:
    project_resp = await client.post(
        "/api/v1/projects",
        json={
            "name": "Reyes Wedding",
            "client": "Reyes Family",
            "type": "wedding",
            "location": "Big Sur, CA",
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
        files={"file": ("ceremony.jpg", b"fake-bytes", "image/jpeg")},
        headers=headers,
    )
    await client.post(f"/api/v1/imports/sessions/{session['id']}/finalize", headers=headers)

    images_resp = await client.get(f"/api/v1/projects/{project['id']}/images", headers=headers)
    image_id = images_resp.json()["data"][0]["id"]
    return project["id"], image_id


async def test_create_and_list_gallery(app_client: AsyncClient, auth_headers: dict):
    project_id, image_id = await _create_project_with_image(app_client, auth_headers)

    create_resp = await app_client.post(
        f"/api/v1/projects/{project_id}/galleries",
        json={"title": "Reyes — Client Gallery", "imageIds": [image_id]},
        headers=auth_headers,
    )
    assert create_resp.status_code == 201
    gallery = create_resp.json()["data"]
    assert gallery["clientName"] == "Reyes Family"
    assert gallery["status"] == "draft"
    assert image_id in gallery["imageIds"]
    assert len(gallery["token"]) == 16

    list_resp = await app_client.get(f"/api/v1/projects/{project_id}/galleries", headers=auth_headers)
    assert any(g["id"] == gallery["id"] for g in list_resp.json()["data"])


async def test_update_gallery_status_and_download_flag(app_client: AsyncClient, auth_headers: dict):
    project_id, _ = await _create_project_with_image(app_client, auth_headers)
    gallery = (
        await app_client.post(
            f"/api/v1/projects/{project_id}/galleries", json={"title": "Gallery"}, headers=auth_headers
        )
    ).json()["data"]

    update_resp = await app_client.patch(
        f"/api/v1/galleries/{gallery['id']}",
        json={"status": "shared", "downloadEnabled": False},
        headers=auth_headers,
    )
    updated = update_resp.json()["data"]
    assert updated["status"] == "shared"
    assert updated["downloadEnabled"] is False


async def test_delete_gallery(app_client: AsyncClient, auth_headers: dict):
    project_id, _ = await _create_project_with_image(app_client, auth_headers)
    gallery = (
        await app_client.post(
            f"/api/v1/projects/{project_id}/galleries", json={"title": "Gallery"}, headers=auth_headers
        )
    ).json()["data"]

    delete_resp = await app_client.delete(f"/api/v1/galleries/{gallery['id']}", headers=auth_headers)
    assert delete_resp.status_code == 204

    get_resp = await app_client.get(f"/api/v1/galleries/{gallery['id']}", headers=auth_headers)
    assert get_resp.status_code == 404
    assert get_resp.json()["error"]["code"] == "GALLERY_NOT_FOUND"


async def test_public_gallery_view_and_favorite_flow(app_client: AsyncClient, auth_headers: dict):
    project_id, image_id = await _create_project_with_image(app_client, auth_headers)
    gallery = (
        await app_client.post(
            f"/api/v1/projects/{project_id}/galleries",
            json={"title": "Gallery", "imageIds": [image_id]},
            headers=auth_headers,
        )
    ).json()["data"]
    token = gallery["token"]

    public_resp = await app_client.get(f"/api/v1/public/galleries/{token}")
    assert public_resp.status_code == 200
    public_data = public_resp.json()["data"]
    assert public_data["title"] == "Gallery"
    assert len(public_data["images"]) == 1
    assert public_data["images"][0]["id"] == image_id
    assert public_data["images"][0]["favorite"] is False

    favorite_resp = await app_client.post(
        f"/api/v1/public/galleries/{token}/favorite", json={"imageId": image_id}
    )
    assert favorite_resp.json()["data"]["images"][0]["favorite"] is True

    unfavorite_resp = await app_client.post(
        f"/api/v1/public/galleries/{token}/favorite", json={"imageId": image_id}
    )
    assert unfavorite_resp.json()["data"]["images"][0]["favorite"] is False

    view_resp = await app_client.post(f"/api/v1/public/galleries/{token}/view")
    assert view_resp.json()["data"]["viewCount"] == 1

    view_resp_2 = await app_client.post(f"/api/v1/public/galleries/{token}/view")
    assert view_resp_2.json()["data"]["viewCount"] == 2


async def test_public_gallery_unknown_token_returns_404(app_client: AsyncClient):
    response = await app_client.get("/api/v1/public/galleries/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "GALLERY_NOT_FOUND"
