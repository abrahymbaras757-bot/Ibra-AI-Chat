
def test_speech_requires_login(client, helpers):
    headers = {"X-CSRFToken": helpers["csrf"](client)}
    response = client.post(
        "/api/speech",
        json={"text": "مرحبا", "language": "ar"},
        headers=headers
    )
    assert response.status_code == 401


def test_speech_rejects_invalid_language(client, helpers):
    helpers["register"](client, "ttsuser")
    response = client.post(
        "/api/speech",
        json={"text": "hello", "language": "fr"},
        headers=helpers["api_headers"](client)
    )
    assert response.status_code == 400


def test_speech_rejects_empty_text(client, helpers):
    helpers["register"](client, "ttsempty")
    response = client.post(
        "/api/speech",
        json={"text": " ", "language": "ar"},
        headers=helpers["api_headers"](client)
    )
    assert response.status_code == 400


def test_speech_returns_mp3_when_generator_succeeds(client, helpers, monkeypatch):
    helpers["register"](client, "ttsok")

    from app.routes import chat as chat_routes

    async def fake_audio(text, language):
        return b"fake-mp3-audio"

    monkeypatch.setattr(chat_routes, "_generate_speech_audio", fake_audio)

    response = client.post(
        "/api/speech",
        json={"text": "مرحبا", "language": "ar"},
        headers=helpers["api_headers"](client)
    )

    assert response.status_code == 200
    assert response.mimetype == "audio/mpeg"
    assert response.data == b"fake-mp3-audio"
