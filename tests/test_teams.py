from httpx import AsyncClient


async def test_list_members_starts_with_just_the_owner(app_client: AsyncClient, auth_headers: dict):
    response = await app_client.get("/api/v1/teams", headers=auth_headers)
    assert response.status_code == 200
    members = response.json()["data"]
    assert len(members) == 1
    assert members[0]["role"] == "owner"
    assert members[0]["status"] == "active"


async def test_invite_member_creates_pending_invite(app_client: AsyncClient, auth_headers: dict):
    response = await app_client.post(
        "/api/v1/teams/invite", json={"email": "new-editor@example.com", "role": "editor"}, headers=auth_headers
    )
    assert response.status_code == 201
    member = response.json()["data"]
    assert member["email"] == "new-editor@example.com"
    assert member["role"] == "editor"
    assert member["status"] == "invited"

    members = (await app_client.get("/api/v1/teams", headers=auth_headers)).json()["data"]
    assert len(members) == 2


async def test_invite_same_email_twice_conflicts(app_client: AsyncClient, auth_headers: dict):
    await app_client.post("/api/v1/teams/invite", json={"email": "dup@example.com", "role": "viewer"}, headers=auth_headers)
    response = await app_client.post(
        "/api/v1/teams/invite", json={"email": "dup@example.com", "role": "viewer"}, headers=auth_headers
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ALREADY_INVITED"


async def test_accept_invite_activates_membership(app_client: AsyncClient, auth_headers: dict, registered_user: dict):
    invite_email = "accepted-member@example.com"
    await app_client.post("/api/v1/teams/invite", json={"email": invite_email, "role": "editor"}, headers=auth_headers)

    invited_register = await app_client.post(
        "/api/v1/auth/register",
        json={"fullName": "Invited Person", "studioName": "Invited's Own Studio", "email": invite_email, "password": "supersecret123"},
    )
    assert invited_register.status_code == 201
    invited_token = invited_register.json()["data"]["accessToken"]

    inviter_studio_id = registered_user["studioId"]
    accept_resp = await app_client.post(
        f"/api/v1/teams/{inviter_studio_id}/accept", headers={"Authorization": f"Bearer {invited_token}"}
    )
    assert accept_resp.status_code == 200
    accepted = accept_resp.json()["data"]
    assert accepted["status"] == "active"
    assert accepted["email"] == invite_email

    members = (await app_client.get("/api/v1/teams", headers=auth_headers)).json()["data"]
    active_invited = next(m for m in members if m["email"] == invite_email)
    assert active_invited["status"] == "active"
    assert active_invited["role"] == "editor"


async def test_update_role_and_remove_member(app_client: AsyncClient, auth_headers: dict):
    invite_resp = await app_client.post(
        "/api/v1/teams/invite", json={"email": "role-change@example.com", "role": "viewer"}, headers=auth_headers
    )
    member_id = invite_resp.json()["data"]["id"]

    update_resp = await app_client.patch(f"/api/v1/teams/{member_id}/role", json={"role": "admin"}, headers=auth_headers)
    assert update_resp.status_code == 200
    assert update_resp.json()["data"]["role"] == "admin"

    delete_resp = await app_client.delete(f"/api/v1/teams/{member_id}", headers=auth_headers)
    assert delete_resp.status_code == 204

    members = (await app_client.get("/api/v1/teams", headers=auth_headers)).json()["data"]
    assert all(m["id"] != member_id for m in members)


async def test_cannot_remove_or_demote_the_owner(app_client: AsyncClient, auth_headers: dict):
    members = (await app_client.get("/api/v1/teams", headers=auth_headers)).json()["data"]
    owner_id = members[0]["id"]

    role_resp = await app_client.patch(f"/api/v1/teams/{owner_id}/role", json={"role": "viewer"}, headers=auth_headers)
    assert role_resp.status_code == 409
    assert role_resp.json()["error"]["code"] == "CANNOT_REMOVE_OWNER"

    remove_resp = await app_client.delete(f"/api/v1/teams/{owner_id}", headers=auth_headers)
    assert remove_resp.status_code == 409
    assert remove_resp.json()["error"]["code"] == "CANNOT_REMOVE_OWNER"
