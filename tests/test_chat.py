from app.database import get_db


def test_chat_saves_user_and_assistant_messages(client, helpers, monkeypatch):
    helpers["register"](client, "chatadmin")
    from app.routes import chat as chat_routes
    monkeypatch.setattr(chat_routes, "generate_answer", lambda *a, **k: ("إجابة تجريبية", "Mock Model"))
    response = client.post("/api/chat", json={"message": "اشرح قواعد البيانات", "provider": "auto"}, headers=helpers["api_headers"](client))
    assert response.status_code == 200
    data = response.get_json()
    assert data["answer"] == "إجابة تجريبية"
    assert data["model"] == "Mock Model"
    messages = client.get(f"/api/conversations/{data['conversation_id']}/messages").get_json()
    assert [m["role"] for m in messages] == ["user", "assistant"]


def test_empty_chat_is_rejected(client, helpers):
    helpers["register"](client, "emptychat")
    response = client.post("/api/chat", json={"message": "   "}, headers=helpers["api_headers"](client))
    assert response.status_code == 400


def test_user_cannot_open_or_rename_another_users_conversation(app, helpers, monkeypatch):
    owner = app.test_client()
    intruder = app.test_client()
    helpers["register"](owner, "owneruser")
    from app.routes import chat as chat_routes
    monkeypatch.setattr(chat_routes, "generate_answer", lambda *a, **k: ("ok", "Mock"))
    created = owner.post("/api/chat", json={"message": "private"}, headers=helpers["api_headers"](owner)).get_json()
    conversation_id = created["conversation_id"]
    helpers["register"](intruder, "intruder")
    assert intruder.get(f"/chat/{conversation_id}").status_code == 404
    assert intruder.patch(f"/api/conversations/{conversation_id}", json={"title": "stolen"}, headers=helpers["api_headers"](intruder)).status_code == 404


def test_rename_and_delete_conversation(client, helpers, monkeypatch):
    helpers["register"](client, "managechat")
    from app.routes import chat as chat_routes
    monkeypatch.setattr(chat_routes, "generate_answer", lambda *a, **k: ("ok", "Mock"))
    data = client.post("/api/chat", json={"message": "hello"}, headers=helpers["api_headers"](client)).get_json()
    cid = data["conversation_id"]
    renamed = client.patch(f"/api/conversations/{cid}", json={"title": "عنوان جديد"}, headers=helpers["api_headers"](client))
    assert renamed.status_code == 200
    assert renamed.get_json()["title"] == "عنوان جديد"
    deleted = client.delete(f"/api/conversations/{cid}", headers=helpers["api_headers"](client))
    assert deleted.status_code == 200
    assert client.get(f"/api/conversations/{cid}/messages").get_json() == []


def test_chat_provider_error_returns_service_unavailable(client, helpers, monkeypatch):
    helpers["register"](client, "providererr")
    from app.routes import chat as chat_routes
    def fail(*args, **kwargs):
        raise RuntimeError("provider unavailable")
    monkeypatch.setattr(chat_routes, "generate_answer", fail)
    response = client.post("/api/chat", json={"message": "hello"}, headers=helpers["api_headers"](client))
    assert response.status_code == 503
