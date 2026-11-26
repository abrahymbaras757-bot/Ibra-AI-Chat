import pytest

from app import create_app
from app.config import Config


@pytest.fixture()
def app(tmp_path, monkeypatch):
    db_path = tmp_path / "test_ibra_ai.db"
    monkeypatch.setenv("SECRET_KEY", "test-only-secret-key-that-is-long-enough-123456")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setattr(Config, "DATABASE_PATH", str(db_path))
    application = create_app()
    application.config.update(TESTING=True)
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


def csrf(client):
    # اتبع التحويل حتى يتم عرض الصفحة المناسبة
    # سواء كانت صفحة تسجيل الدخول أو الصفحة الرئيسية.
    client.get("/", follow_redirects=True)

    with client.session_transaction() as session:
        return session["csrf_token"]


def register(client, username, password="StrongPass123"):
    token = csrf(client)
    return client.post(
        "/register",
        data={
            "username": username,
            "email": f"{username}@example.test",
            "password": password,
            "confirm_password": password,
            "csrf_token": token,
        },
        follow_redirects=False,
    )


def api_headers(client):
    return {"X-CSRFToken": csrf(client)}


@pytest.fixture()
def helpers():
    return {"csrf": csrf, "register": register, "api_headers": api_headers}
