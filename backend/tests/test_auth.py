from datetime import timedelta

from app.auth import create_access_token
from tests.conftest import auth, register


def test_register_login_and_me(client):
    created = register(client, "owner@shop-a.test", "Shop A")
    token = created["access_token"]
    assert created["token_type"] == "bearer"
    assert created["user"]["email"] == "owner@shop-a.test"
    assert created["user"]["shop"]["name"] == "Shop A"
    assert created["user"]["shop"]["books_are_sample"] is False
    assert created["user"]["shop"]["market_key"] == "salem"

    me = client.get("/api/auth/me", headers=auth(token))
    assert me.status_code == 200
    assert me.json()["shop"]["id"] == created["user"]["shop"]["id"]

    logged = client.post("/api/auth/login", json={"email": "owner@shop-a.test", "password": "password123"})
    assert logged.status_code == 200
    assert logged.json()["user"]["shop"]["name"] == "Shop A"


def test_login_rejects_bad_password_and_duplicate_email(client):
    register(client, "owner@shop-a.test", "Shop A")
    bad = client.post("/api/auth/login", json={"email": "owner@shop-a.test", "password": "wrong-password"})
    assert bad.status_code == 401
    unknown = client.post("/api/auth/login", json={"email": "missing@shop-a.test", "password": "password123"})
    assert unknown.status_code == 401
    assert bad.json()["detail"] == unknown.json()["detail"]
    again = client.post(
        "/api/auth/register",
        json={
            "email": "owner@shop-a.test",
            "password": "password123",
            "full_name": "Owner",
            "shop_name": "Other",
        },
    )
    assert again.status_code == 409


def test_missing_and_expired_token(client):
    assert client.get("/api/auth/me").status_code == 401
    created = register(client, "owner@shop-a.test", "Shop A")
    user_id = created["user"]["id"]
    expired = create_access_token(user_id, expires_delta=timedelta(minutes=-5))
    rejected = client.get("/api/auth/me", headers=auth(expired))
    assert rejected.status_code == 401
    forged = client.get("/api/auth/me", headers=auth("not-a-real-token"))
    assert forged.status_code == 401
