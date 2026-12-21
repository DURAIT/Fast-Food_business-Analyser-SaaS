from sqlalchemy import inspect, text

from app.database import init_engine
from tests.conftest import auth, register


def test_startup_upgrades_legacy_users_table_without_data_loss(client):
    created = register(client, "owner@saltandpepper.example", "Salt & pepper fastfood", password="SaltPepper123")
    shop_name = created["user"]["shop"]["name"]

    from app.database import engine

    assert engine is not None
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS auth_otps"))
        conn.execute(text("ALTER TABLE users DROP COLUMN recovery_email"))
        conn.execute(text("ALTER TABLE users DROP COLUMN recovery_email_verified"))
        conn.execute(text("ALTER TABLE users DROP COLUMN two_factor_enabled"))

    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("users")}
    assert "two_factor_enabled" not in columns
    assert "auth_otps" not in inspector.get_table_names()

    init_engine()
    from app.database import engine as live_engine

    inspector = inspect(live_engine)
    columns = {column["name"] for column in inspector.get_columns("users")}
    assert {"recovery_email", "recovery_email_verified", "two_factor_enabled"} <= columns
    assert "auth_otps" in inspector.get_table_names()

    logged = client.post(
        "/api/auth/login",
        json={"email": "owner@saltandpepper.example", "password": "SaltPepper123"},
    )
    assert logged.status_code == 200, logged.text
    assert logged.json()["user"]["shop"]["name"] == shop_name
    assert logged.json()["user"]["two_factor_enabled"] is False
    me = client.get("/api/auth/me", headers=auth(logged.json()["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == "owner@saltandpepper.example"

    with live_engine.connect() as conn:
        count = conn.execute(text("SELECT COUNT(*) FROM users")).scalar()
        shop = conn.execute(text("SELECT name FROM shops WHERE id = 1")).scalar()
    assert count == 1
    assert shop == shop_name
