from app.services.memory_service import _messages_text, update_summary


def test_memory_transcript_includes_attachment_text():
    transcript = _messages_text([{
        "role": "user", "content": "حلل الملف", "attachment_name": "notes.docx",
        "attachment_text": "محتوى تجريبي", "attachment_data": None,
    }])
    assert "المستخدم" in transcript
    assert "notes.docx" in transcript
    assert "محتوى تجريبي" in transcript


def test_memory_falls_back_to_ollama(monkeypatch):
    from app.services import memory_service
    monkeypatch.setattr(memory_service, "_gemini_summary", lambda prompt: None)
    monkeypatch.setattr(memory_service, "_ollama_summary", lambda prompt: "ملخص محفوظ")
    assert update_summary("", [{"role": "user", "content": "مشروعي"}]) == "ملخص محفوظ"


def test_empty_memory_transcript_returns_default_summary():
    assert update_summary("", []) == "لا توجد معلومات مستمرة بعد."
