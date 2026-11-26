import pytest
from app.services import ai_service


def test_invalid_provider_is_rejected():
    with pytest.raises(RuntimeError, match="غير صالح"):
        ai_service.generate_answer("hello", provider="unknown")


def test_ollama_provider_returns_local_model(monkeypatch):
    monkeypatch.setattr(ai_service, "_ollama_request", lambda messages: ("local answer", "Ollama · test-model"))
    answer, model = ai_service.generate_answer("hello", provider="ollama")
    assert answer == "local answer"
    assert model.startswith("Ollama")


def test_gemini_provider_uses_gemini_and_returns_answer(monkeypatch):
    monkeypatch.setattr(ai_service, "_gemini_request", lambda messages, multimodal_input=None: (("cloud answer", "gemini-test"), None))
    answer, model = ai_service.generate_answer("hello", provider="gemini")
    assert (answer, model) == ("cloud answer", "gemini-test")


def test_auto_falls_back_to_ollama_when_gemini_unavailable(monkeypatch):
    monkeypatch.setattr(ai_service, "_gemini_request", lambda *a, **k: (None, "offline"))
    monkeypatch.setattr(ai_service, "_ollama_request", lambda messages: ("fallback", "Ollama · test"))
    assert ai_service.generate_answer("hello", provider="auto") == ("fallback", "Ollama · test")


def test_ollama_refuses_images(monkeypatch):
    with pytest.raises(RuntimeError, match="لا يدعم تحليل الصور"):
        ai_service.generate_answer("describe", attachment_image=b"fake", attachment_image_mime_type="image/jpeg", provider="ollama")


def test_openai_provider_requires_api_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    with pytest.raises(RuntimeError, match="مفتاح OpenAI"):
        ai_service.generate_answer("hello", provider="openai")


def test_gemini_input_marks_image_as_multimodal():
    parts, has_image = ai_service._build_gemini_input("describe", attachment_image=b"abc", attachment_image_mime_type="image/jpeg")
    assert has_image is True
    assert parts[-1]["type"] == "image"
