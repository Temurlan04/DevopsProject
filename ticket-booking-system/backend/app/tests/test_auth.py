import pytest


@pytest.mark.asyncio
async def test_register_login_and_me(client):
    reg = await client.post("/api/v1/auth/register", json={
        "full_name": "Jane Doe",
        "email": "jane@example.com",
        "password": "Password123",
    })
    assert reg.status_code == 201
    body = reg.json()
    assert body["success"] is True
    token = body["data"]["access_token"]

    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["data"]["email"] == "jane@example.com"

    login = await client.post("/api/v1/auth/login", json={"email": "jane@example.com", "password": "Password123"})
    assert login.status_code == 200
    assert "refresh_token" in login.json()["data"]


@pytest.mark.asyncio
async def test_authorization_blocks_customer_from_admin(client, seeded_data):
    res = await client.get("/api/v1/admin/dashboard", headers=seeded_data["cust_headers"])
    assert res.status_code == 403
    res_admin = await client.get("/api/v1/admin/dashboard", headers=seeded_data["admin_headers"])
    assert res_admin.status_code == 200
