from werkzeug.security import check_password_hash
from app.database import get_db


def test_first_registered_account_becomes_admin(client, helpers):
    response = helpers["register"](client, "firstuser")
    assert response.status_code == 302
    with client.application.app_context():
        row = get_db().execute("SELECT role,password_hash FROM users WHERE username='firstuser'").fetchone()
        assert row["role"] == "admin"
        assert check_password_hash(row["password_hash"], "StrongPass123")
        assert row["password_hash"] != "StrongPass123"


def test_second_account_is_regular_user(app, helpers):
    first = app.test_client()
    second = app.test_client()
    helpers["register"](first, "adminone")
    helpers["register"](second, "userone")
    with app.app_context():
        roles = [r[0] for r in get_db().execute("SELECT role FROM users ORDER BY id")]
    assert roles == ["admin", "user"]


def test_registration_rejects_short_password(client, helpers):
    token = helpers["csrf"](client)
    response = client.post("/register", data={
        "username": "validuser", "password": "short", "confirm_password": "short",
        "csrf_token": token,
    })
    assert response.status_code == 200
    assert b"10" in response.data


def test_login_and_logout(client, helpers):
    helpers["register"](client, "loginuser")
    client.post("/logout", headers=helpers["api_headers"](client))
    token = helpers["csrf"](client)
    response = client.post("/login", data={"identity": "loginuser", "password": "StrongPass123", "csrf_token": token})
    assert response.status_code == 302
    assert client.get("/").status_code == 200


def test_post_without_csrf_is_rejected(client):
    response = client.post("/register", data={"username": "abc", "password": "StrongPass123", "confirm_password": "StrongPass123"})
    assert response.status_code == 400


def test_api_requires_login(client):
    assert client.get("/api/conversations").status_code == 401
